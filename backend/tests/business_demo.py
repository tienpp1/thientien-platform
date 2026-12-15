"""Chuẩn bị hai ngày nguồn demo thật của ứng dụng trên PostgreSQL tạm của CI."""

from datetime import date
from os import getenv

from sqlalchemy import func, make_url, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.demo.generator import initialize, plans
from app.modules.quan_tri.pipeline import tables as t
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.reports.snapshot import freeze_plans
from app.modules.quan_tri.sources.demo import END, DemoSource


def prepare() -> None:
    cfg = Settings()
    if not cfg.database_url or cfg.app_mode != "demo" or getenv("M5_DISPOSABLE") != "1":
        raise SystemExit("Cần database demo tạm.")
    url = make_url(cfg.database_url.get_secret_value())
    if url.host != "127.0.0.1" or url.query or url.database != "thientien_m5":
        raise SystemExit("Cần thientien_m5 riêng trên loopback.")
    engine = create_db_engine(cfg)
    assert engine
    with Session(engine) as db, db.begin():
        if db.scalar(select(func.count()).select_from(t.run)):
            raise SystemExit("Chỉ tạo trên database trống.")
        initialize(db, cfg)
        source = DemoSource(2026)
        for day in [date(2026, 10, 10), END]:
            result = process(db, day, source.day(day))
            assert result.status == "PUBLISHED"
        plans(db, END, result.id)
        freeze_plans(db, END, [result.id])
        assert db.scalar(select(func.count()).select_from(t.queue)) == 27


if __name__ == "__main__":
    prepare()
