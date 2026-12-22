"""Attended WSL client. No receiver port, remote key forwarding or plaintext dump."""

import argparse
import contextlib
import json
import os
import re
import resource
import shlex
import shutil
import subprocess as sp
import threading
from pathlib import Path

from archive import digest
from attended import GIB, HEX, LIMIT, PHASES, proof
from release import check
from windows_drive import DEST, check_drive


def validate(offer, cfg, run_id, phase, sha):
    check(
        phase in PHASES
        and re.fullmatch("[a-f0-9]{32}", run_id)
        and re.fullmatch("[a-f0-9]{40}", sha)
        and offer["sha"] == sha
        and offer["run"] == run_id
        and offer["phase"] == phase
        and offer["target"] == cfg["id"]
        and offer["host"] == cfg["host"]
        and offer["machine"] == cfg["machine"]
        and cfg["mode"] == "demo"
        and offer["schema"] == ("0009" if phase == "after" else "0008")
        and re.fullmatch("[0-9a-f]{40}", offer["source"])
        and offer["version"].endswith(
            "-"
            + offer["source"][:12]
            + (
                "-work"
                if cfg["host"] == "localhost" and offer["version"].endswith("-work")
                else ""
            )
        )
        and all(
            re.fullmatch(HEX, offer[k])
            for k in ("nonce", "repo", "snapshot", "manifest", "digest")
        )
        and type(offer["size"]) is int
        and 0 < offer["size"] <= LIMIT,
        "Gói không khớp máy, phiên hoặc bản phát hành.",
    )


def receive(dest, offer, cfg, download, upload, space):
    check(
        dest.resolve(strict=True) == dest and dest.is_dir(),
        "Thư mục nhận bị chuyển hướng.",
    )
    space(offer["size"] + GIB)
    name = offer["phase"] + "-" + offer["nonce"]
    temp, complete = dest / (name + ".part"), dest / name
    check(not os.path.lexists(complete), "Không ghi đè đợt cũ.")
    temp.mkdir(mode=0o700)
    packet = temp / "vault.zip"
    with packet.open("xb") as f:
        download(f)
        f.flush()
        os.fsync(f.fileno())
    with (temp / "offer.json").open("x") as f:
        json.dump(offer, f)
        f.flush()
        os.fsync(f.fileno())
    check(
        packet.stat().st_size == offer["size"] and digest(packet) == offer["digest"],
        "Gói tải về không đầy đủ.",
    )
    space(GIB)
    temp.rename(complete)
    stored = complete / packet.name
    check(
        stored.resolve(strict=True) == stored
        and digest(stored) == offer["digest"]
        and json.loads((complete / "offer.json").read_bytes()) == offer,
        "Không đọc lại được bản đã chốt.",
    )
    reply = {"proof": proof(cfg, offer), "nonce": offer["nonce"]}
    with stored.open("rb") as f:
        upload(f, reply)
    return complete


# Each upload is new, and the server rechecks the full digest before extraction.
UPLOAD = """
import json,os,sys
from pathlib import Path
os.umask(0o077)
p=Path(sys.argv[1])
if p.resolve(strict=True)!=p or p.stat().st_uid!=os.getuid():sys.exit(1)
line=sys.stdin.buffer.readline(1024)
if not line.endswith(b'\\n'):sys.exit(1)
reply=json.loads(line)
with (p/'return.zip').open('xb') as f:
    size=json.loads((p/'offer.json').read_bytes())['size']
    if type(size)!=int or not 0<size<=(12<<30):sys.exit(1)
    while size:
        chunk=sys.stdin.buffer.read(min(1024*1024,size))
        if not chunk:sys.exit(1)
        size-=f.write(chunk)
    if sys.stdin.buffer.read(1):sys.exit(1)
    f.flush()
    os.fsync(f.fileno())
with (p/'received.tmp').open('x') as f:json.dump(reply,f)
os.link(p/'received.tmp',p/'received.json')
"""


def unlock(path):
    check(
        path.is_file()
        and path.resolve() == path
        and path.stat().st_uid == os.getuid()
        and not path.stat().st_mode & 0o077,
        "Cần tệp cấu hình mã hóa riêng.",
    )
    result = sp.run(
        ["gpg", "--quiet", "--no-symkey-cache", "--decrypt", str(path)],
        env=dict(os.environ, GPG_TTY=os.ttyname(0)),
        stdout=sp.PIPE,
        timeout=180,
        check=False,
    )
    check(result.returncode == 0, "Không mở được cấu hình khôi phục.")
    cfg = json.loads(result.stdout)
    check(
        cfg["owner"] == "thientien"
        and cfg["mode"] == "demo"
        and re.fullmatch(r"tt8-[a-z0-9-]+", cfg["name"])
        and re.fullmatch(r"demo[.-][a-z0-9.-]+[.][a-z]{2,}", cfg["host"]),
        "Sai cấu hình khôi phục.",
    )
    return cfg


def ssh_args(addr, port, key):
    return [
        "ssh",
        "-oBatchMode=yes",
        "-oForwardAgent=no",
        "-oClearAllForwardings=yes",
        "-oStrictHostKeyChecking=yes",
        "-oUpdateHostKeys=no",
        "-oIdentitiesOnly=yes",
        "-oControlPath=none",
        "-oConnectTimeout=12",
        "-oServerAliveInterval=15",
        "-oServerAliveCountMax=3",
        "-i",
        str(key),
        "-p",
        str(port),
        "--",
        addr,
    ]


def transfer(
    ssh, folder, dest, cfg, run_id, phase, sha, space, *, source, cutover=False
):
    def remote(*cmd):
        return [*ssh, shlex.join(cmd)]

    def download(sink):
        with sp.Popen(remote("cat", folder + "/vault.zip"), stdout=sp.PIPE) as proc:
            timer = threading.Timer(380, proc.kill)
            timer.start()
            try:
                remaining = offer["size"]
                while remaining:
                    chunk = proc.stdout.read(min(1024 * 1024, remaining))
                    check(chunk, "Gói bị ngắt giữa chừng.")
                    remaining -= sink.write(chunk)
                check(
                    not proc.stdout.read(1) and proc.wait(timeout=15) == 0,
                    "Sai kích thước hoặc đường truyền.",
                )
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()

    def upload(source, reply):
        # Never put recovery material in argv. Stream from the reopened E file.
        with sp.Popen(
            remote("python3", "-I", "-B", "-c", UPLOAD, folder),
            stdin=sp.PIPE,
            stdout=sp.DEVNULL,
        ) as proc:
            timer = threading.Timer(380, proc.kill)
            timer.start()
            try:
                proc.stdin.write(json.dumps(reply).encode() + b"\n")
                shutil.copyfileobj(source, proc.stdin, 1024 * 1024)
                proc.stdin.close()
                check(proc.wait(timeout=30) == 0, "Gửi lại không thành công.")
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()

    wait = """import time,sys,pathlib
p=pathlib.Path(sys.argv[1])
end=time.monotonic()+int(sys.argv[2])
while not p.is_file():
    if time.monotonic()>=end:sys.exit(2)
    time.sleep(1)
sys.stdout.buffer.write(p.read_bytes())
"""

    def fetch(name, seconds):
        raw = sp.check_output(
            remote(
                "python3", "-I", "-B", "-c", wait, folder + "/" + name, str(seconds)
            ),
            timeout=seconds + 30,
        )
        return json.loads(raw)

    offer = fetch("offer.json", 1800)
    validate(offer, cfg, run_id, phase, sha)
    check(offer["source"] == source, "Sai SHA của bản đang sao lưu.")
    try:
        complete = receive(dest, offer, cfg, download, upload, space)
    except (Exception, KeyboardInterrupt, SystemExit):
        # Best effort only. On complete link loss the server deadline still holds.
        with contextlib.suppress(OSError, sp.SubprocessError):
            sp.run(remote("touch", "--", folder + "/cancel"), timeout=15, check=True)
        raise
    check(fetch("restored.json", 1800) == offer, "Chưa khôi phục đúng gói.")
    space(GIB)
    with (complete / "restored.json").open("x") as f:
        json.dump(offer, f)
        f.flush()
        os.fsync(f.fileno())
    print("Đã đối chiếu khôi phục", phase, offer["snapshot"][:12], flush=True)
    if cutover:
        challenge = fetch("challenge.json", 180)
        check(
            phase == "trial"
            and re.fullmatch(HEX, challenge["nonce"])
            and challenge["nonce"] != offer["nonce"]
            and challenge == dict(offer, nonce=challenge["nonce"], purpose="cutover"),
            "Sai phiên chuyển.",
        )
        space(8 * GIB)
        reply = {"proof": proof(cfg, challenge), "nonce": challenge["nonce"]}
        ready = """import os,sys,pathlib
os.umask(0o077)
p=pathlib.Path(sys.argv[1])
if p.resolve(strict=True)!=p or p.stat().st_uid!=os.getuid():sys.exit(1)
with (p/'ready.tmp').open('xb') as f:f.write(sys.stdin.buffer.read(1024))
os.link(p/'ready.tmp',p/'ready.json')
"""
        sp.run(
            remote("python3", "-I", "-B", "-c", ready, folder),
            input=json.dumps(reply).encode(),
            timeout=15,
            check=True,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("sha")
    parser.add_argument("action", choices=["trial", "upgrade", "after"])
    parser.add_argument("--server", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--recovery", required=True, type=Path)
    args = parser.parse_args()
    check(
        re.fullmatch(r"[a-z][a-z0-9_-]*@[0-9.]+", args.server)
        and re.fullmatch(r"[a-f0-9]{32}", args.run_id)
        and re.fullmatch(r"[a-f0-9]{40}", args.source)
        and (args.action != "after" or args.source == args.sha),
        "Sai máy hoặc phiên.",
    )
    serial = check_drive(8 * GIB)
    cfg = unlock(args.recovery)
    ssh = ssh_args(args.server, args.port, args.key)
    base = (
        "/home/"
        + args.server.split("@")[0]
        + "/"
        + cfg["name"]
        + "/attended-"
        + args.run_id
    )
    dest = DEST / args.run_id
    dest.mkdir(mode=0o700)
    phases = ("trial", "final") if args.action == "upgrade" else (args.action,)
    for phase in phases:
        transfer(
            ssh,
            base + "/" + phase,
            dest,
            cfg,
            args.run_id,
            phase,
            args.sha,
            lambda required: check_drive(required, serial),
            source=args.source,
            cutover=args.action == "upgrade" and phase == "trial",
        )


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, sp.SubprocessError):
        raise SystemExit(
            "Không hoàn tất chuyển hoặc phục hồi. Kiểm tra máy chủ."
        ) from None
