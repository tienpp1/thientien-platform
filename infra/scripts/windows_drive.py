"""Local NTFS and WSL checks for the attended demo transfer only."""

import json
import os
import secrets
import shutil
import subprocess as sp
from pathlib import Path

from release import check

DEST = Path("/mnt/e/ThienTien-Backup")
# Windows ACLs are authoritative. chmod on DrvFs does not establish privacy.
PROBE = r"""
$ErrorActionPreference='Stop'
$vol=Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='E:'"
if ($vol.DriveType -ne 3 -or $vol.FileSystem -ne 'NTFS' -or $vol.ProviderName -or
    !$vol.VolumeSerialNumber -or !(Get-Partition -DriveLetter E)) { throw 'volume' }
if (Get-CimInstance Win32_Share | Where-Object {
    $_.Path -like 'E:*' -and $_.Name -ne 'E$'
}) { throw 'share' }
$dir='E:\ThienTien-Backup'
$me=[Security.Principal.WindowsIdentity]::GetCurrent().User
$sid=[Security.Principal.SecurityIdentifier]
if (!(Test-Path -LiteralPath $dir)) {
    $a=New-Object Security.AccessControl.DirectorySecurity
    $a.SetAccessRuleProtection($true,$false)
    $a.SetOwner($me)
    $a.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        $me,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
    [void][IO.Directory]::CreateDirectory($dir,$a)
}
$d=Get-Item -LiteralPath $dir -Force
if (!$d.PSIsContainer -or ($d.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'link' }
$acl=Get-Acl -LiteralPath $dir
if (!$acl.AreAccessRulesProtected -or $acl.GetOwner($sid).Value -ne $me.Value) { throw 'owner' }
$rules=@($acl.GetAccessRules($true,$true,$sid))
if (!$rules.Count) { throw 'acl' }
foreach ($ace in $rules) {
    if ($ace.IdentityReference.Value -notin @($me.Value,'S-1-5-18') -or
        $ace.AccessControlType -ne 'Allow') { throw 'acl' }
}
if (!($rules | Where-Object { $_.IdentityReference.Value -eq $me.Value -and
     [int]$_.InheritanceFlags -eq 3 -and [int]$_.PropagationFlags -eq 0 -and
     $_.FileSystemRights -eq 'FullControl' })) { throw 'inheritance' }
[Console]::WriteLine($vol.VolumeSerialNumber)
"""


def check_drive(minimum, serial=None):
    mount = json.loads(
        sp.check_output(
            ["findmnt", "-J", "-o", "SOURCE,FSTYPE,TARGET", "/mnt/e"], timeout=10
        )
    )["filesystems"]
    check(
        len(mount) == 1
        and mount[0]["source"].upper() == "E:\\"
        and mount[0]["fstype"] in {"9p", "drvfs"}
        and mount[0]["target"] == "/mnt/e",
        "Sai ổ E trong WSL.",
    )
    result = sp.run(
        [
            "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            PROBE,
        ],
        capture_output=True,
        timeout=60,
        check=False,
    )
    current = result.stdout.strip()
    check(
        result.returncode == 0 and current and (serial is None or current == serial),
        "Không xác minh được ổ NTFS riêng, chia sẻ, chuyển hướng hoặc quyền Windows.",
    )
    check(
        DEST.resolve(strict=True) == DEST
        and os.path.ismount(DEST.parent)
        and DEST.stat().st_dev == DEST.parent.stat().st_dev,
        "Sai thư mục E.",
    )
    check(shutil.disk_usage(DEST).free >= minimum, "Không đủ chỗ trống trên E.")
    return current


def prepare():
    serial = check_drive(8 << 30)
    sample = secrets.token_bytes(1024)
    probe = DEST / (".probe-" + secrets.token_hex(16))
    with probe.open("xb") as f:
        f.write(sample)
        f.flush()
        os.fsync(f.fileno())
    check(probe.read_bytes() == sample, "Không đọc lại được tệp kiểm tra.")
    probe.unlink()
    check_drive(8 << 30, serial)
    print(
        "E NTFS OK · thư mục riêng, ACL, ghi và đọc lại đúng. GiB trống:",
        shutil.disk_usage(DEST).free >> 30,
    )


if __name__ == "__main__":
    prepare()
