"""§23. Đo riêng thời gian của các câu SQL trong một lần mở báo cáo."""

import json
from statistics import mean
from time import perf_counter_ns
from typing import Any

from sqlalchemy import event, make_url, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.reports.repository import report
from app.platform.auth.dependencies import load_context
from app.platform.models import User


def measure() -> None:
    cfg = Settings()
    if cfg.app_mode != "demo" or not cfg.database_url:
        raise SystemExit("Chỉ chạy trên demo.")
    if make_url(cfg.database_url.get_secret_value()).host not in ("127.0.0.1", "localhost"):
        raise SystemExit("Chỉ dùng PostgreSQL cục bộ.")
    engine = create_db_engine(cfg)
    assert engine
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.username == "ceo.demo"))
        assert user
        ctx = load_context(db, user)
        samples: list[int] = []
        durations: list[int] = []
        started = 0

        @event.listens_for(engine, "before_cursor_execute")
        def start(*args: Any) -> None:
            nonlocal started
            started = perf_counter_ns()

        @event.listens_for(engine, "after_cursor_execute")
        def end(*args: Any) -> None:
            durations.append(perf_counter_ns() - started)

        counts = set()
        for _ in range(30):
            durations.clear()
            result = report(db, ctx, True)
            assert len(result.dates) == 71
            counts.add(len(durations))
            samples.append(sum(durations))
        ordered = sorted(samples)
        print(
            json.dumps(
                dict(
                    day=str(result.data_date),
                    queries=sorted(counts),
                    n=len(samples),
                    first=samples[0],
                    mean=round(mean(samples)),
                    p50=ordered[14],
                    p90=ordered[26],
                    p95=ordered[28],
                    maximum=ordered[-1],
                    unit="ns",
                    samples=samples,
                )
            )
        )


if __name__ == "__main__":
    measure()
