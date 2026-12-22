"""One attended demo transfer. The source vault is never used for restore."""

import copy
import hmac
import json
import os
import re
import secrets
import shutil
import signal
import subprocess as sp
import tempfile
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

from archive import digest, restic, save, verify_restore
from release import ROOT, USERS, check, now, read, run, write

HEX = r"[0-9a-f]{64}"
ENTRY = re.compile(rf"config|(?:keys|index|snapshots|data/[0-9a-f]{{2}})/{HEX}")
GIB = 1 << 30
LIMIT = 12 * GIB
PHASES = ("trial", "final", "after")


@contextmanager
def deadline(seconds):
    """One non-nested, main-thread operation. Unwind into upgrade_copy on expiry."""

    def stop(*_):
        raise SystemExit("Đã hết thời gian vận hành có giám sát.")

    check(
        seconds > 0 and not signal.getitimer(signal.ITIMER_REAL)[0],
        "Đã có hạn chờ khác.",
    )
    old = signal.signal(signal.SIGALRM, stop)
    try:
        signal.alarm(seconds)
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def proof(config, offer):
    """Bind the fresh challenge to the independently unlocked recovery material."""
    fields = ("id", "key", "restic", "db", "admin")
    key = json.dumps([config[k] for k in fields], separators=(",", ":")).encode()
    message = json.dumps(offer, sort_keys=True, separators=(",", ":")).encode()
    return hmac.digest(key, message, "sha256").hex()


def pack(repo, dest):
    # A new private repository, no scheduled jobs or concurrent restic writers.
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_STORED) as z:
        for path in sorted(repo.rglob("*")):
            check(not path.is_symlink(), "Liên kết trong kho.")
            if path.is_dir():
                continue
            name = path.relative_to(repo).as_posix()
            check(path.is_file() and ENTRY.fullmatch(name), "Tệp kho không hợp lệ.")
            z.write(path, name)


def unpack(path, dest, offer):
    check(
        path.is_file()
        and not path.is_symlink()
        and path.stat().st_size == offer["size"] <= LIMIT
        and digest(path) == offer["digest"],
        "Gói gửi lại khác bản gốc.",
    )
    dest.mkdir(mode=0o700)
    with zipfile.ZipFile(path) as z:
        files = z.infolist()
        names = {i.filename for i in files}
        check(
            len(names) == len(files)
            and "config" in names
            and "snapshots/" + offer["snapshot"] in names
            and sum(i.file_size for i in files) <= offer["size"],
            "Thiếu snapshot hoặc trùng tệp.",
        )
        for item in files:
            check(
                ENTRY.fullmatch(item.filename)
                and item.compress_type == zipfile.ZIP_STORED,
                "Đường dẫn hoặc định dạng không hợp lệ.",
            )
            out = dest / item.filename
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, out.open("xb") as sink:
                shutil.copyfileobj(src, sink, 1024 * 1024)


def credentials(app):
    name = read(app.root / "issued.json")["name"]
    check(
        re.fullmatch(r"accounts-[a-f0-9]{10}\.json", name)
        or (app.local and re.fullmatch(r"[a-z0-9-]+\.json", name)),
        "Sai đợt cấp.",
    )
    result = {}
    for filename in (name, "extra-" + name):
        path = app.root / filename
        if filename != name and not path.exists():
            continue
        check(
            path.resolve() == path
            and path.is_file()
            and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode & 0o077
            and path.stat().st_size < 16384,
            "Sai tệp cấp.",
        )
        part = read(path)
        check(result.keys().isdisjoint(part), "Hai đợt cấp trùng tài khoản.")
        result.update(part)
    check(set(result) == set(USERS), "Thiếu bộ sáu tài khoản.")
    if not app.local:
        check(
            len(set(result.values())) == len(USERS)
            and all(re.fullmatch(r"[a-zA-Z0-9_-]{36}", v) for v in result.values()),
            "Không đúng bộ tài khoản đã cấp.",
        )
    return result


def verify_logins(app, other):
    # Only on disposable restores, never on volumes retained for serving.
    check(
        other.name.startswith("tt8-recovery-")
        and other.name != app.name
        and "TT_RESTORED" not in other.env,
        "Không phải bản kiểm tra.",
    )
    other.dc(
        "exec",
        "-T",
        "backend",
        "python",
        "-c",
        (ROOT / "infra/scripts/restore_login.py").read_text(),
        data=json.dumps(credentials(app)).encode(),
        output=True,
        stderr=sp.DEVNULL,
        timeout=180,
    )


def wait_for_return(folder, cfg, offer, seconds=900, *, ticket_name="received.json"):
    deadline = time.monotonic() + seconds
    ticket = folder / ticket_name
    while time.monotonic() < deadline:
        check(not (folder / "cancel").exists(), "Bên nhận dừng sao lưu.")
        if ticket.exists():
            check(
                ticket.is_file()
                and ticket.resolve() == ticket
                and ticket.stat().st_uid == os.getuid()
                and not ticket.stat().st_mode & 0o077
                and ticket.stat().st_size < 1024,
                "Biên nhận không an toàn.",
            )
            reply = read(ticket)
            check(
                reply.get("nonce") == offer["nonce"]
                and hmac.compare_digest(proof(cfg, offer), reply.get("proof", "")),
                "Sai cấu hình khôi phục hoặc biên nhận.",
            )
            check(time.monotonic() < deadline, "Biên nhận hết hạn.")
            return
        time.sleep(1)
    raise SystemExit("Hết hạn nhận lại bản sao từ máy vận hành.")


def idle(app):
    check(
        app.sql(
            "select count(*) from session where revoked_at is null "
            "and expires_at > now()"
        )
        == "0",
        "Còn phiên đăng nhập. Hẹn lại thời điểm chuyển.",
    )


class Attended:
    def __init__(self, app, run_id):
        check(re.fullmatch(r"[a-f0-9]{32}", run_id), "Sai định danh phiên.")
        check(
            app.cfg["mode"] == "demo"
            and (not app.local or app.cfg.get("rehearsal_ports") is True),
            "Chỉ dùng demo có giám sát.",
        )
        check(
            not os.path.lexists(app.root / "offsite.json"),
            "Đích S3 phải dùng quy trình S3.",
        )
        self.sha = run("git", "-C", ROOT, "rev-parse", "HEAD", output=True)
        if not app.local:
            check(
                not run("git", "-C", ROOT, "status", "--porcelain", output=True),
                "Cần cây phát hành sạch.",
            )
        self.path = app.root / ("attended-" + run_id)
        self.path.mkdir(mode=0o700)
        self.run_id = run_id

    def confirm(self, app):
        # Fresh response only after a successful trial restore. A disconnected
        # workstation must never trigger a service interruption on its own.
        folder = self.path / "trial"
        trial = read(folder / "restored.json")
        challenge = dict(trial, nonce=secrets.token_hex(32), purpose="cutover")
        write(folder / "challenge.json", challenge)
        wait_for_return(
            folder, app.cfg, challenge, seconds=60, ticket_name="ready.json"
        )
        idle(app)

    def trial(self, app, phase="trial"):
        check(phase in ("trial", "after"), "Sai bước kiểm tra độc lập.")
        with deadline(3600):
            self.roundtrip(app, phase)

    def roundtrip(self, app, phase):
        check(
            phase in PHASES
            and app.release["schema"] == ("0009" if phase == "after" else "0008"),
            "Sai bước sao lưu.",
        )
        check(
            not os.path.lexists(app.root / "offsite.json"),
            "Đã thay đổi cấu hình sao lưu.",
        )
        app.target()
        check(
            app.sql("select count(*) from kiot where source_type='demo'") == "5"
            and app.sql("select count(*) from kiot") == "5"
            and app.sql("select count(*) from app_user") == "6",
            "Sai bộ demo.",
        )
        credentials(app)
        db = int(app.sql("select pg_database_size(current_database())"))
        files = int(app.sql("select coalesce(sum(size),0) from document_version"))
        check(
            shutil.disk_usage(app.root).free > 5 * (db + files) + 3 * GIB,
            "Không đủ dung lượng sao lưu và phục hồi.",
        )
        folder = self.path / phase
        folder.mkdir(mode=0o700)
        vault = copy.copy(app)
        vault.root = folder
        repo = folder / "repository"
        repo.mkdir(mode=0o700)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            stage = Path(tmp)
            save(app, stage)
            manifest = digest(stage / "manifest.json")
            restic(vault, "local", stage, "init")
            rid = json.loads(restic(vault, "local", stage, "cat", "config"))["id"]
            result = restic(
                vault,
                "local",
                stage,
                "backup",
                "--json",
                "--host",
                app.cfg["id"],
                "--tag",
                "tt-demo",
                "/set",
            )
            sid = json.loads(result.splitlines()[-1])["snapshot_id"]
            restic(vault, "local", stage, "check", "--read-data")
            shots = json.loads(restic(vault, "local", stage, "snapshots", "--json"))
            check(
                len(shots) == 1
                and shots[0]["hostname"] == app.cfg["id"]
                and shots[0]["paths"] == ["/set"]
                and shots[0]["id"].startswith(sid)
                and len(sid) >= 8
                and re.fullmatch(HEX, rid),
                "Sai snapshot.",
            )
            snapshot = shots[0]["id"]
            check(re.fullmatch(HEX, snapshot), "Thiếu ID đầy đủ.")
        parcel = folder / "vault.zip"
        pack(repo, parcel)
        check(0 < parcel.stat().st_size <= LIMIT, "Vượt dung lượng phiên.")
        offer = {
            "run": self.run_id,
            "phase": phase,
            "nonce": secrets.token_hex(32),
            "at": now(),
            "machine": app.cfg["machine"],
            "host": app.cfg["host"],
            "target": app.cfg["id"],
            "sha": self.sha,
            "source": app.release["sha"],
            "version": app.release["version"],
            "schema": app.release["schema"],
            "manifest": manifest,
            "repo": rid,
            "snapshot": snapshot,
            "size": parcel.stat().st_size,
            "digest": digest(parcel),
        }
        write(folder / "offer.json", offer)
        print("Chờ đọc lại từ ổ ngoài", phase, snapshot[:12], flush=True)
        wait_for_return(folder, app.cfg, offer)
        # Restore only the returned copy. No references to the outgoing vault.
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            returned = copy.copy(app)
            returned.root = Path(tmp)
            unpack(folder / "return.zip", returned.root / "repository", offer)
            restic(returned, "local", returned.root, "check", "--read-data")
            result = verify_restore(
                app, "local", retain=phase == "final", returned=(returned, offer)
            )
        write(folder / "restored.json", offer)
        return result
