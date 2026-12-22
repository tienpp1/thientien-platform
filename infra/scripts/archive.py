"""Kiểm chứng và phục hồi kho demo PostgreSQL + tệp. Không truy cập Docker socket từ app."""

import copy
import hashlib
import json
import os
import re
import secrets
import subprocess as sp
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from release import OPERATION_ERRORS, RESTIC, ROOT, check, now, read, run, write

ZONE = ZoneInfo("Asia/Ho_Chi_Minh")
TABLES = (
    "branch",
    "kiot",
    "app_user",
    "user_scope",
    "internal_partner",
    "rule_config_version",
    "classification_queue",
    "report_snapshot_part",
    "check_result",
    "seller_alias",
    "buyer_alias",
    "plan_month",
    "plan_change_log",
    "business_change",
    "product_group_rule",
    "discontinued_product",
    "report_run",
    "report_snapshot",
    "document",
    "doc_category",
    "document_version",
    "document_access",
    "document_delivery",
    "document_read",
)


HISTORY = ("plan_edition", "plan_confirmation", "report_confirmation")


def verify_migration(before, after):
    """0009 may add only empty history. Compare every previously protected value."""
    expected = {**before, "schema": "0009", **dict.fromkeys(HISTORY, "0|")}
    check(
        before["schema"] == "0008" and after == expected,
        "Dữ liệu thay đổi khi nâng bản sao M8.",
    )


# Only hashes and counts leave PostgreSQL. Include primary keys and whole rows.
def summary(sql, *, batch=False):
    queries = {}
    schema = sql("select version_num from alembic_version;")
    check(schema in ("0008", "0009"), "Schema chưa có bộ kiểm phục hồi.")
    for table in TABLES + (HISTORY if schema == "0009" else ()):
        queries[table] = (
            "SELECT count(*),md5(string_agg(h,'' order by h)) FROM (SELECT "
            f"md5(row_to_json(t)::text) h FROM {table} t) x;"
        )
    for table, col in (
        ("v1_sale", "amount"),
        ("v1_purchase", "net_value"),
        ("v1_stock", "close_value"),
    ):
        queries[table] = (f"SELECT count(*),sum({col}) FROM {table};")
    queries["snap_stock_daily"] = (
        "select count(*),sum(close_value) from snap_stock_daily;"
    )
    if batch:
        # Restored copies have no users. Keep each check but avoid dozens
        # of Compose invocations while customers are waiting.
        values = sql(
            "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
            + "\n".join(queries.values())
            + "\nCOMMIT;"
        ).splitlines()
        check(len(values) == len(queries), "Thiếu dòng đối soát.")
        result = dict(zip(queries, values, strict=True))
    else:
        result = {key: sql(query) for key, query in queries.items()}
    result["schema"] = schema
    return result


def digest(file):
    with file.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def save(app, stage):
    # Keep the session lock before opening the snapshot, otherwise a concurrent
    # file replacement could remove bytes still visible to the older snapshot.
    cmd = [
        "docker",
        "compose",
        "--env-file",
        "/dev/null",
        "-p",
        app.name,
        "-f",
        str(app.bundle / "docker-compose.prod.yml"),
        "exec",
        "-T",
        "postgres",
        "psql",
        "-XqAt",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "postgres",
        "-d",
        "tt_demo",
    ]
    with sp.Popen(cmd, env=app.env, stdin=sp.PIPE, stdout=sp.PIPE, text=True) as child:

        def query(sql):
            child.stdin.write(sql + "\n")
            child.stdin.flush()
            row = child.stdout.readline()
            check(row, "Mất phiên đối chiếu khi sao lưu.")
            return row.strip()

        check(
            query(
                "set lock_timeout='60s';select pg_advisory_lock(hashtext('mo_chuoi.assignments'));"
            )
            == "",
            "Không khóa được kho.",
        )
        snap = query(
            "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SELECT pg_export_snapshot();"
        )
        check(re.fullmatch("[A-Fa-f0-9-]+", snap), "Không mở được ảnh nhất quán.")
        items = json.loads(
            query(
                "select coalesce(json_object_agg(file_path,sha256),'{}') from "
                "document_version where file_path is not null;"
            )
        )
        check(
            all(re.fullmatch("[a-f0-9]{32}", k) for k in items),
            "Khóa tệp không hợp lệ.",
        )
        files = stage / "files"
        files.mkdir()
        # Copy only the exact files referenced in this snapshot.
        fetch = """import json,sys,os
for k in sorted(json.load(sys.stdin)):
 with open('/data/files/'+k,'rb',opener=lambda p,f:os.open(p,f|os.O_NOFOLLOW)) as src:
  value=src.read(25000001)
  sys.stdout.buffer.write(len(value).to_bytes(4,'big')+value)
"""
        with tempfile.TemporaryFile(dir=stage) as pipe:
            app.cli("python", "-c", fetch, data=json.dumps(items).encode(), stdout=pipe)
            pipe.seek(0)
            for name in sorted(items):
                size = int.from_bytes(pipe.read(4), "big")
                check(0 < size <= 25000000, "Dung lượng không hợp lệ.")
                (files / name).write_bytes(pipe.read(size))
                check(
                    digest(files / name) == items[name], "Tệp thiếu hoặc sai SHA-256."
                )
        query("select pg_advisory_unlock(hashtext('mo_chuoi.assignments'));")
        with (stage / "db.pg").open("wb") as out:
            app.dc(
                "exec",
                "-T",
                "postgres",
                "pg_dump",
                "-U",
                "postgres",
                "-Fc",
                "--snapshot=" + snap,
                "tt_demo",
                stdout=out,
            )
        record = {
            "target": app.cfg["id"],
            "release": app.release,
            "at": now(),
            "db": digest(stage / "db.pg"),
            "files": items,
            "data": summary(query),
        }
        child.stdin.close()
        check(child.wait() == 0, "Lỗi giao dịch sao lưu.")
        write(stage / "manifest.json", record)
        print(
            "Manifest",
            record["data"]["schema"],
            len(items),
            "files",
            record["data"]["v1_stock"],
        )


def restic(app, target, stage, *args, restore=False):
    local = target == "local" or (target == "rehearsal" and app.local)
    check(local or target == "offsite", "Kho không hợp lệ.")
    env = dict(os.environ, RESTIC_PASSWORD=app.cfg["restic"])
    mount = ["-v", f"{stage}:/set" + ("" if restore else ":ro")]
    if local:
        mount += [
            "--network",
            "none",
            "-v",
            str(app.root / ("repository" if target == "local" else "rehearsal"))
            + ":/vault",
        ]
        env["RESTIC_REPOSITORY"] = "/vault"
    else:
        path = app.root / "offsite.json"
        check(
            not app.local and path.stat().st_mode & 0o077 == 0,
            "Kho ngoài chưa được phép.",
        )
        s = read(path)
        check(
            s["target"] == app.cfg["id"]
            and re.fullmatch(
                "s3:https://[a-zA-Z0-9.-]+(?::[0-9]+)?/[a-zA-Z0-9._/-]+/tt-demo-"
                + app.cfg["id"],
                s["repository"],
            ),
            "Sai đích S3.",
        )
        env.update(
            RESTIC_REPOSITORY=s["repository"],
            AWS_ACCESS_KEY_ID=s["access"],
            AWS_SECRET_ACCESS_KEY=s["secret"],
        )
        mount += ["-e", "AWS_ACCESS_KEY_ID", "-e", "AWS_SECRET_ACCESS_KEY"]
    return run(
        "docker",
        "run",
        "--rm",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "-e",
        "RESTIC_PASSWORD",
        "-e",
        "RESTIC_REPOSITORY",
        *mount,
        RESTIC,
        "--no-cache",
        *args,
        env=env,
        output=True,
        stderr=sp.DEVNULL,
    )


def mark(app, target, key, failed=False):
    stamp = now()
    state = {
        "attempted": stamp,
        "failure" if key == "success" else "restore_failure": failed,
    }
    if not failed:
        state[key] = stamp
    app.sql(
        "insert into setting(key,value) values "
        f"('ops.{target}','{json.dumps(state)}') on conflict(key) do update set "
        "value=setting.value||excluded.value, updated_at=now()"
    )


def targets(app):
    if app.local and (app.root / "rehearsal").is_dir():
        check(
            not (app.root / "rehearsal").is_symlink(),
            "Không cho phép chuyển hướng kho.",
        )
        return ["local", "rehearsal"]
    return ["local", "offsite"] if (app.root / "offsite.json").is_file() else ["local"]


def backup(app):
    app.target()
    failed = [] if app.local or "offsite" in targets(app) else ["offsite"]
    with tempfile.TemporaryDirectory(dir=app.root) as dirname:
        stage = Path(dirname)
        try:
            save(app, stage)
        except OPERATION_ERRORS:
            for target in targets(app):
                mark(app, target, "success", True)
            raise
        for target in targets(app):
            try:
                folder = app.root / ("repository" if target == "local" else target)
                if (
                    target != "offsite"
                    and not any(folder.iterdir())
                    and not (app.root / ("id-" + target)).exists()
                ):
                    restic(app, target, stage, "init")
                marker = app.root / ("id-" + target)
                repo_id = json.loads(restic(app, target, stage, "cat", "config"))["id"]
                if not marker.exists() and target != "offsite":
                    marker.write_text(repo_id)
                check(marker.read_text().strip() == repo_id, "Sai kho.")
                report = restic(
                    app,
                    target,
                    stage,
                    "backup",
                    "--json",
                    "--host",
                    app.cfg["id"],
                    "--tag",
                    "tt-demo",
                    "/set",
                )
                sid = json.loads(report.splitlines()[-1])["snapshot_id"]
                restic(app, target, stage, "check", "--read-data")
                arguments = [
                    "forget",
                    "--host",
                    app.cfg["id"],
                    "--tag",
                    "tt-demo",
                    "--keep-daily",
                    "14",
                    "--keep-weekly",
                    "8",
                    "--keep-monthly",
                    "12",
                ]
                if app.cfg.get("retention_approved") is not True:
                    arguments.append("--dry-run")
                restic(app, target, stage, *arguments)
                write(
                    app.root / ("latest-" + target),
                    {"snapshot": sid, "at": now(), "repo": repo_id},
                )
                mark(app, target, "success")
                print(target, sid[:12], "verified")
            except OPERATION_ERRORS:
                mark(app, target, "success", True)
                failed.append(target)
    check(not failed, "Lỗi kho " + " ".join(failed))


def restore(app, target):
    check(target in targets(app), "Kho chưa cấu hình.")
    app.target()
    try:
        verify_restore(app, target)
    except OPERATION_ERRORS:
        mark(app, target, "restored", True)
        raise


def verify_restore(app, target, *, retain=False, returned=None):
    start = time.monotonic()
    check(target in targets(app), "Chưa cấu hình kho.")
    app.target()
    if returned is None:
        vault = app
        receipt = read(app.root / ("latest-" + target))
        check((app.root / ("id-" + target)).read_text().strip() == receipt["repo"],
              "Sai định danh kho.")
    else:
        vault, receipt = returned
        check(target == "local" and vault.root != app.root
              and receipt["target"] == app.cfg["id"]
              and receipt["source"] == app.release["sha"], "Sai bản nhận lại.")
    with tempfile.TemporaryDirectory(dir=app.root) as dirname:
        base = Path(dirname)
        check(
            receipt["repo"]
            == json.loads(restic(vault, target, base, "cat", "config"))["id"],
            "Sai kho khôi phục.",
        )
        restic(
            vault,
            target,
            base,
            "restore",
            receipt["snapshot"],
            "--verify",
            "--target",
            "/set",
            restore=True,
        )
        stage = base / "set" if (base / "set").is_dir() else base
        manifest = read(stage / "manifest.json")
        if returned is not None:
            check(digest(stage / "manifest.json") == receipt["manifest"]
                  and manifest["release"] == app.release
                  and manifest["data"]["schema"] == receipt["schema"], "Sai manifest nhận lại.")
        check(
            manifest["target"] == app.cfg["id"]
            and manifest["db"] == digest(stage / "db.pg"),
            "Sai bản sao.",
        )
        check(
            manifest["files"]
            == {
                f.name: digest(f)
                for f in (stage / "files").iterdir()
                if f.is_file() and not f.is_symlink()
            },
            "Sai tập tệp.",
        )
        other = copy.copy(app)
        other.env = app.env.copy()
        other.name = "tt8-recovery-" + secrets.token_hex(8)
        # Never point a recovery project at the live external volumes.
        release = manifest["release"].copy()
        release.pop("storage", None)
        if retain:
            check(manifest["release"] == app.release, "Sai bản gốc khi nâng cấp.")
        other.select(release)
        check(
            other.name != app.name and other.name.startswith("tt8-recovery-"),
            "Cần đích khác.",
        )
        other.current = base / "unused"
        other.empty()
        kept = False
        try:
            check(
                other.sql("select count(*) from pg_tables where schemaname='public'")
                == "0",
                "Đích không trống.",
            )
            with (stage / "db.pg").open("rb") as dump:
                other.dc(
                    "exec",
                    "-T",
                    "postgres",
                    "pg_restore",
                    "--exit-on-error",
                    "-U",
                    "postgres",
                    "--role=tt",
                    "--no-owner",
                    "--no-acl",
                    "-d",
                    "tt_demo",
                    stdin=dump,
                )
            check(
                summary(other.sql, batch=returned is not None) == manifest["data"],
                "Khác dữ liệu sau phục hồi.",
            )
            from import_m7 import copy_files

            copy_files(other, stage / "files", manifest["files"])
            other.dc("up", "-d", "--wait", "backend")
            other.dc(
                "exec",
                "-T",
                "backend",
                "python",
                "-c",
                "import urllib.request;assert "
                "urllib.request.urlopen('http://127.0.0.1:8000/health').status==200",
            )
            if returned is not None and not retain:
                from attended import verify_logins

                verify_logins(app, other)
            elif not retain and app.local and (app.root / "issued.json").is_file():
                creds = read(app.root / read(app.root / "issued.json")["name"])
                if "nhanvien.demo" in creds and "ceo.demo" in creds:
                    other.dc(
                        "exec",
                        "-T",
                        "backend",
                        "python",
                        "-c",
                        (ROOT / "infra/scripts/recovered.py").read_text(),
                        data=json.dumps(creds).encode(),
                    )
            if returned is None:
                mark(app, target, "restored")
            print(
                "Restored",
                "attended" if returned else target,
                receipt["snapshot"][:12],
                len(manifest["files"]),
                "files",
                round(time.monotonic() - start, 2),
                "seconds",
            )
            if retain:
                # Keep the original DB and documents on their own volumes.
                other.dc("stop", "backend")
                kept = True
                return other, manifest["data"]
        finally:
            if not kept:
                if returned is not None and not app.local:
                    # Preserve all volumes during an attended VPS operation.
                    other.dc("down")
                else:
                    # Only the random project just created above can be removed.
                    other.dc("down", "--volumes")


def manage(app, action, arg):
    if action == "backup":
        backup(app)
    elif action == "restore":
        restore(app, arg or "local")
    else:
        from monitor import monitor

        monitor(app, action == "schedule")
