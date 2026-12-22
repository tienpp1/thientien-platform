"""M8 → CEO. Migrate a verified restore, never the previous data volumes."""

import os
import time
from contextlib import nullcontext
from pathlib import Path

from archive import backup, summary, targets, verify_migration, verify_restore
from release import check, read, run, write


def authorize(app, release, seconds=900):
    """Require the operator's HTTPS verification of this exact held generation."""
    if app.local:
        return
    ticket = app.root / ("verified-" + release["storage"])
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if ticket.is_file():
            check(
                not ticket.is_symlink()
                and ticket.stat().st_uid == os.getuid()
                and not ticket.stat().st_mode & 0o077
                and read(ticket) == {"sha": release["sha"], "storage": release["storage"]},
                "Sai xác nhận bản đang kiểm tra.",
            )
            return
        time.sleep(2)
    raise SystemExit("Chưa xác minh HTTPS. Quay lại M8.")


def pause(app):
    app.dc("stop", "-t", "60", "caddy")
    app.dc("stop", "-t", "60", "worker", "frontend", "backend")
    check(
        app.sql(
            "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
            "AND pid<>pg_backend_pid() AND backend_type='client backend'"
        ) == "0",
        "Còn phiên sử dụng cơ sở dữ liệu.",
    )


def attach(app, release):
    app.select(release)
    app.dc("up", "-d", "--no-deps", "--force-recreate", "--wait", "postgres")
    app.target()
    check(
        app.sql("select version_num from alembic_version") == release["schema"],
        "Sai schema đích.",
    )


def upgrade_copy(app, old, info, inject, *, transfer=None):
    """Caller owns the release lock. Keep both generations after any cutover."""
    check(not inject or app.local, "Chỉ diễn tập lỗi cục bộ.")
    check("storage" not in info and not old.get("storage"), "Sai thế hệ nâng cấp.")
    target = "local" if app.local else "offsite"
    if not app.local:
        check(transfer is not None or target in targets(app), "Thiếu kho ngoài máy.")
        check(
            app.cfg.get("approved_sha") == info["sha"]
            and info["sha"] == run("git", "-C", Path(__file__).resolve().parents[2],
                                    "rev-parse", "HEAD", output=True)
            and info["version"].endswith("-" + info["sha"][:12]),
            "Sai SHA phát hành.",
        )
        # Do a complete trial before interrupting writes.
        if transfer is None:
            backup(app)
            verify_restore(app, target)
    if transfer is not None:
        transfer.trial(app)
    app.health()
    check(
        app.sql("select version_num from alembic_version") == "0008"
        and app.sql("select count(*) from app_user") == "6",
        "Không đúng bộ M8.",
    )
    check(read(app.current) == old, "Bản đang chạy đã thay đổi.")
    if transfer is not None:
        from attended import deadline, idle

        transfer.confirm(app)
    switched = False
    try:
        # The limit expires inside the rollback boundary. Never time out
        # between committing the selected generation and opening it for writes.
        with deadline(3600) if transfer is not None else nullcontext():
            pause(app)
            if transfer is None:
                backup(app)
                other, before = verify_restore(app, target, retain=True)
            else:
                idle(app)
                other, before = transfer.roundtrip(app, "final")
            try:
                other.select(info)
                other.target()
                other.cli("alembic", "upgrade", "head")
                other.cli("alembic", "check")
                other.cli("alembic", "current")
                verify_migration(before, summary(other.sql, batch=transfer is not None))
                print("0008 → 0009. Dữ liệu M8 khớp, ba bảng mới trống.", flush=True)
            finally:
                # Do not pass --volumes. The restored data must outlive its project.
                other.dc("down")
            info.update(schema="0009", storage=other.name)
            check(read(app.current) == old, "Bản đang chạy đã thay đổi.")
            write(app.root / "previous.json", old)
            write(app.root / "candidate.json", info)
            switched = True
            attach(app, info)
            app.env["TT_REVIEW"] = "on"
            app.up()
            ca = ["--cacert", str(app.root / "local.crt")] if app.local else []
            check(
                run("curl", "-sS", "--noproxy", "*", "--max-time", "10",
                    *ca, "-o", "/dev/null", "-w", "%{http_code}", "-X", "POST",
                    app.url + "/api/release-hold", output=True) == "503",
                "Chưa xác minh khóa ghi.",
            )
            print("Đang kiểm tra HTTPS trước mở ghi", info["storage"], flush=True)
            if inject:
                raise RuntimeError("Diễn tập lỗi sau migration")
            authorize(app, info)
        write(app.current, info)
    except (Exception, SystemExit, KeyboardInterrupt):
        if switched:
            app.dc("stop", "caddy", "worker", "backend", "frontend")
            app.env.pop("TT_REVIEW", None)
            attach(app, old)
        app.rollback(old)
        raise
    # From here on writes may have arrived. Never auto-restore over them.
    app.env.pop("TT_REVIEW")
    app.up()
