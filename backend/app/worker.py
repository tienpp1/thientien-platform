"""§8.5. Worker riêng, khóa giao dịch PostgreSQL cùng pipeline V1."""

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from importlib import import_module

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.pipeline.publish import Result
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.reports.repository import ZONE
from app.modules.quan_tri.sources.base import Source
from app.modules.quan_tri.sources.demo import END, START, DemoSource
from app.platform.models import Kiot


def publish_yesterday(db: Session, today: date, sources: Mapping[str, Source]) -> Result | None:
    """§8.5. Dùng adapter cấu hình cho từng Kiot. W003 nếu thiếu nguồn."""
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtext('ceo.daily'))")):
        return None
    day = today - timedelta(days=1)
    locations = db.scalars(select(Kiot).where(Kiot.is_active).order_by(Kiot.code))
    bundles = [
        sources[k.source_type].load(k.code, day) for k in locations if k.source_type in sources
    ]
    return process(db, day, bundles)


def daily() -> None:
    settings = Settings()
    engine = create_db_engine(settings)
    if engine is None:
        raise RuntimeError("Chưa cấu hình database.")
    try:
        with Session(engine) as db, db.begin():
            today = datetime.now(ZONE).date()
            sources: dict[str, Source] = {}
            if settings.app_mode == "demo" and START <= today - timedelta(days=1) <= END:
                sources["demo"] = DemoSource()
            publish_yesterday(db, today, sources)
    finally:
        engine.dispose()


if __name__ == "__main__":
    scheduler = import_module("apscheduler.schedulers.blocking").BlockingScheduler(timezone=ZONE)
    scheduler.add_job(daily, "cron", hour=6, minute=0, coalesce=True, max_instances=1)
    scheduler.start()
