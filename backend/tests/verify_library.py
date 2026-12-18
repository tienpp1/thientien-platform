"""Read-only inventory of M7 data and files for demo/recovery checks."""

import hashlib
import json
import os
import re

from sqlalchemy import text

from app.core.config import Settings
from app.core.db import create_db_engine


def inventory() -> None:
    config = Settings()
    engine = create_db_engine(config)
    if config.app_mode != "demo" or engine is None:
        raise SystemExit("Chỉ kiểm tra trên demo")
    with engine.begin() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        for table in (
            "doc_category",
            "document",
            "document_version",
            "document_delivery",
            "document_read",
            "document_access",
        ):
            rows = db.execute(text(f"SELECT * FROM {table} ORDER BY 1,2,3")).tuples().all()
            print(
                table,
                len(rows),
                hashlib.sha256(
                    json.dumps([tuple(r) for r in rows], default=str, sort_keys=True).encode()
                ).hexdigest(),
            )
        versions = db.execute(
            text(
                "SELECT file_path,sha256,size FROM document_version WHERE file_path<>'' ORDER BY id"
            )
        ).all()
        expected = {key for key, _, _ in versions}
        actual = {p.name for p in config.document_root.iterdir()}
        if expected != actual or len(expected) != len(versions):
            raise SystemExit("Kiểm tra tệp thiếu, thừa hoặc trùng khóa trong kho")
        for key, digest, size in versions:
            if not re.fullmatch("[a-f0-9]{32}", key):
                raise SystemExit("Khóa lưu không hợp lệ")
            with open(
                config.document_root / key, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW)
            ) as f:
                data = f.read(25_000_001)
            if (
                len(data) > 25_000_000
                or len(data) != size
                or hashlib.sha256(data).hexdigest() != digest
            ):
                raise SystemExit("Tệp không khớp")
        print(
            "files",
            len(versions),
            "stored",
            sum(1 for p in config.document_root.iterdir() if p.is_file()),
        )


if __name__ == "__main__":
    inventory()
