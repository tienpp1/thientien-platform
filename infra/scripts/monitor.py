"""Invoked each minute by the operator's timer, never by the web process."""

import datetime as dt
import json
import re
import shutil
import urllib.request

from archive import ZONE, backup, restore, targets
from release import OPERATION_ERRORS, check, now, read, write


def deliver(app, message):
    path = app.root / "telegram.json"
    check(
        not app.local and path.stat().st_mode & 0o077 == 0,
        "Không gửi từ máy thử hoặc tệp không riêng tư.",
    )
    cfg = read(path)
    check(
        cfg["target"] == app.cfg["id"]
        and cfg["demo_only"] is True
        and re.fullmatch(r"[0-9]+:[a-zA-Z0-9_-]+", cfg["token"]),
        "Chưa xác minh kênh DEMO.",
    )

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    req = urllib.request.Request(
        "https://api.telegram.org/bot" + cfg["token"] + "/sendMessage",
        json.dumps({"chat_id": cfg["chat_id"], "text": message}).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect).open(
        req, timeout=8
    ) as response:
        check(json.load(response).get("ok") is True, "Kênh báo lỗi.")


def changes(before, current, at):
    new = sorted(set(current) - set(before))
    resolved = sorted(set(before) - set(current))
    parts = []
    if new:
        parts.append("Cảnh báo " + ", ".join(new))
    if resolved:
        parts.append("Đã phục hồi " + ", ".join(resolved))
    if not parts:
        return ""
    return (
        "Thiên Tiến DEMO · "
        + at.strftime("%d/%m/%Y %H:%M %Z")
        + "\n"
        + "\n".join(parts)
        + "\nXem Trạng thái hệ thống và nhật ký dịch vụ."
    )


def jobs(app, stamp):
    path = app.root / "scheduled.json"
    history = read(path) if path.exists() else {}
    today = stamp.date().isoformat()
    # Catch up once on host restart. Never loop a failed job every minute.
    for job, due in (
        ("backup", (stamp.hour, stamp.minute) >= (1, 30)),
        ("restore", stamp.weekday() == 6 and stamp.hour >= 3),
    ):
        if not due or history.get(job) == today:
            continue
        history[job] = today
        history[job + "_failed"] = True
        write(path, history)
        try:
            if job == "backup":
                backup(app)
            else:
                failed = []
                for target in targets(app):
                    try:
                        restore(app, target)
                    except OPERATION_ERRORS:
                        failed.append(target)
                check(not failed, "Lỗi phục hồi " + " ".join(failed))
            history[job + "_failed"] = False
        except OPERATION_ERRORS:
            print("Lỗi lịch", job)
        write(path, history)
    return [
        job.upper() + "_JOB"
        for job in ("backup", "restore")
        if history.get(job + "_failed")
    ]


def monitor(app, scheduled, send=deliver):
    stamp = dt.datetime.now(ZONE)
    errors = []
    disk = shutil.disk_usage(app.root)
    if disk.used * 100 > disk.total * 80:
        errors.append("DISK")
    try:
        app.health()
    except OPERATION_ERRORS:
        errors.append("HTTPS")
    connected = False
    try:
        app.target()
        connected = True
        if scheduled:
            errors += jobs(app, stamp)
        if (
            app.sql("SELECT status FROM report_run ORDER BY id DESC LIMIT 1")
            == "BLOCKED"
        ):
            errors.append("BLOCK")
        if (
            app.sql(
                "SELECT (value #>> '{}')::timestamptz BETWEEN now()-interval '100 "
                "seconds' AND now() FROM setting WHERE key='ops.heartbeat'"
            )
            != "t"
        ):
            errors.append("WORKER")
        if (
            app.sql(
                "SELECT count(*)>=5 FROM audit_log WHERE at>now()-interval '5 minutes' "
                "AND action='login' AND result='denied'"
            )
            == "t"
        ):
            errors.append("LOGIN")
        if not app.local and "offsite" not in targets(app):
            errors.append("OFFSITE_UNCONFIGURED")
        for target in targets(app):
            if (
                app.sql(
                    "SELECT NOT (value->>'failure')::boolean AND "
                    "NOT coalesce((value->>'restore_failure')::boolean,false) AND "
                    "(value->>'success')::timestamptz BETWEEN now()-interval '26 hours' AND "
                    f"now() FROM setting WHERE key='ops.{target}'"
                )
                != "t"
            ):
                errors.append("BACKUP_" + target.upper())
    except OPERATION_ERRORS:
        errors.append("DATABASE")
    path = app.root / "alerts.json"
    configured = not app.local and (app.root / "telegram.json").is_file()
    text = changes(read(path) if path.exists() else [], errors, stamp)
    if configured and text:
        try:
            send(app, text)
            write(path, errors)
        except OPERATION_ERRORS:
            errors.append("TELEGRAM")
    if connected:
        value = json.dumps(
            {
                "at": now(),
                "alerts": errors,
                "configured": configured,
                "scheduled": scheduled,
            }
        )
        app.sql(
            f"INSERT INTO setting(key,value) VALUES ('ops.monitor','{value}') ON "
            "CONFLICT(key) DO UPDATE SET value=excluded.value"
        )
    print(
        "Kiểm tra",
        stamp.isoformat(),
        ",".join(errors) or "OK",
        "Telegram cấu hình" if configured else "Telegram chưa cấu hình",
    )
    check(not errors, "Cần kiểm tra hệ thống.")
