"""Tạo một bản nháp bị chặn để Playwright kiểm tra trên PostgreSQL dùng một lần."""

from os import getenv

from sqlalchemy import make_url, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.pipeline import tables as t
from app.modules.quan_tri.pipeline.publish import publish
from app.modules.quan_tri.pipeline.run import stage
from app.modules.quan_tri.reports.jobs import restore
from app.modules.quan_tri.sources.demo import END


def simulate() -> None:
    cfg = Settings()
    if cfg.app_mode != "demo" or getenv("M4_DISPOSABLE") != "1" or not cfg.database_url:
        raise SystemExit("Chỉ dùng trên bản sao demo tạm.")
    url = make_url(cfg.database_url.get_secret_value())
    if (
        url.host != "127.0.0.1"
        or url.database not in ("thientien_e2e", "thientien_test", "thientien_m5", "thientien_m4")
        or url.query
    ):
        raise SystemExit("Cần database thử nghiệm trên loopback.")
    engine = create_db_engine(cfg)
    assert engine
    with Session(engine) as db, db.begin():
        good = db.scalar(
            select(t.run.c.id).where(t.run.c.data_date == END, t.run.c.status == "PUBLISHED")
        )
        assert good
        draft = stage(db, END, restore(db, good, END))
        db.execute(
            text("""UPDATE v1_sale SET amount=amount+1 WHERE ctid=(
             SELECT ctid FROM v1_sale WHERE run_id=:id AND NOT is_internal LIMIT 1)"""),
            {"id": draft.id},
        )
        result = publish(db, draft)
        assert result.status == "BLOCKED" and {"C015", "C022"} <= result.failed
        print("PUBLISHED", good, "BLOCKED", result.id, sorted(result.failed))


if __name__ == "__main__":
    simulate()
