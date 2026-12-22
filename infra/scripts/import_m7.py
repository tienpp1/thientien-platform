"""Commission a new, isolated project from a trusted operator's demo transfer."""

import json
import re
import tempfile

from archive import digest, summary, verify_migration
from release import USERS, check, read, write


def import_copy(app, info):
    source = app.root / "transfer"
    request = read(source / "index.json")
    dump = source / "db.pg"
    check(
        request["target"] == app.cfg["id"]
        and request["mode"] == "demo"
        and not dump.is_symlink()
        and request["sha256"] == digest(dump),
        "Chưa xác nhận nguồn M7 hoặc sai hash.",
    )
    app.empty()
    try:
        with dump.open("rb") as f:
            app.dc(
                "exec",
                "-T",
                "postgres",
                "pg_restore",
                "--exit-on-error",
                "--no-owner",
                "--no-acl",
                "--role=tt",
                "-U",
                "postgres",
                "-d",
                "tt_demo",
                stdin=f,
            )
        app.target()
        check(
            app.sql("select version_num from alembic_version") == "0008",
            "Cần schema M7.",
        )
        check(
            app.sql("select count(*) from kiot where source_type='demo'") == "5"
            and app.sql("select count(*) from kiot") == "5",
            "Sai bộ nguồn demo.",
        )
        before = summary(app.sql)
        hashes = json.loads(
            app.sql(
                "select json_object_agg(file_path,sha256) from document_version"
                " where file_path is not null"
            )
        )
        check(
            hashes and all(re.fullmatch("[a-f0-9]{32}", k) for k in hashes),
            "Sai danh mục tệp.",
        )
        copy_files(app, source / "files", hashes)
        app.cli("alembic", "upgrade", "head")
        after = summary(app.sql)
        verify_migration(before, after)
        write(app.root / "m7-check.json", {"counts": before, "files": hashes})
        app.accounts(USERS if app.local else USERS[:2])
        info["schema"] = after["schema"]
        app.up()
        write(app.current, info)
    except (Exception, SystemExit):
        app.dc("stop", "caddy")
        raise


def copy_files(other, folder, hashes):
    check(not folder.is_symlink(), "Cần kho tệp trực tiếp.")
    program = """import os,sys,hashlib
from pathlib import Path
p=Path('/data/files')
assert not list(p.iterdir())
while key:=sys.stdin.buffer.read(32):
 size=int.from_bytes(sys.stdin.buffer.read(4),'big')
 dest=p/key.decode()
 with dest.open('xb') as out:out.write(sys.stdin.buffer.read(size))
 print(dest.name,hashlib.sha256(dest.read_bytes()).hexdigest())
"""
    with tempfile.TemporaryFile(dir=other.root) as source:
        for k, expected in hashes.items():
            check(re.fullmatch("[a-f0-9]{32}", k), "Sai khóa.")
            f = folder / k
            check(
                not f.is_symlink()
                and 0 < f.stat().st_size <= 25000000
                and digest(f) == expected,
                "Tệp thiếu hoặc sai nội dung.",
            )
            data = f.read_bytes()
            source.write(k.encode() + len(data).to_bytes(4, "big") + data)
        source.seek(0)
        result = other.cli("python", "-c", program, stdin=source, output=True)
    check(
        dict(x.split() for x in result.splitlines()) == hashes,
        "Lỗi trên volume phục hồi.",
    )
