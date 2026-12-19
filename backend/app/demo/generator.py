"""§18. Sinh bằng adapter, mỗi Ngày dữ liệu chạy một giao dịch đầy đủ."""

import argparse
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path
from time import monotonic

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.pipeline import tables as t
from app.modules.quan_tri.pipeline.build_v1 import CatalogCache
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.reports.snapshot import freeze_plans
from app.modules.quan_tri.sources.base import Source
from app.modules.quan_tri.sources.demo import END, SIZES, START, DemoSource
from app.platform.models import Kiot, User

from .accounts import seed_accounts
from .documents import generate_documents


def initialize(db: Session, config: Settings) -> None:
    seed_accounts(db, config)
    configured = {k.code: k.source_type for k in db.scalars(select(Kiot).where(Kiot.is_active))}
    if configured != {k: "demo" for k in SIZES}:
        raise ValueError("Chỉ cho phép năm Kiot giả lập.")
    admin = db.scalar(select(User.id).where(User.username == "admin.demo"))
    for kiot, kind, code, name, branch in (
        ("DN_CU", "CUSTOMER", "KH-QN", "Kho mẫu Quy Nhơn", "QN"),
        ("QN", "SUPPLIER", "NCC-DN", "Kho mẫu Đà Nẵng", "DN"),
    ):
        db.execute(
            insert(t.partners)
            .values(
                kiot_code=kiot,
                partner_type=kind,
                partner_code=code,
                partner_name=name,
                counterpart_branch=branch,
                confirmed_by=admin,
                confirmed_at=func.now(),
            )
            .on_conflict_do_nothing()
        )
    db.execute(
        insert(t.settings)
        .values(key="internal_purchase_in_thu_mua", value=False)
        .on_conflict_do_nothing()
    )


def plans(db: Session, day: date, run_id: int) -> None:
    # Tạo mục tiêu ở ba cấp từ dữ liệu đã phát hành, giữ mọi sửa đổi của admin.
    rows = db.execute(
        text("""
        SELECT 'BRANCH' AS level,branch_code AS branch,'SALE_'||cu_moi AS segment,
               '' AS key,sum(amount) AS amount
        FROM v1_sale WHERE run_id=:id AND NOT is_internal AND status='COMPLETED'
        GROUP BY 2,3
        UNION ALL SELECT 'BRANCH',branch_code,'BUY_'||cu_moi,'',sum(net_value)
        FROM v1_purchase WHERE run_id=:id AND NOT is_internal GROUP BY 2,3
        UNION ALL SELECT 'SELLER',branch_code,'SALE',seller_name,sum(amount)
        FROM v1_sale WHERE run_id=:id AND NOT is_internal AND status='COMPLETED'
        GROUP BY 2,4
        UNION ALL SELECT 'BUYER',branch_code,'BUY',buyer_name,sum(net_value)
        FROM v1_purchase WHERE run_id=:id AND NOT is_internal AND cu_moi='OLD'
        GROUP BY 2,4 ORDER BY 1,2,3,4
    """),
        {"id": run_id},
    )
    days = monthrange(day.year, day.month)[1]
    targets = [
        dict(
            month=day.replace(day=1),
            level=r.level,
            branch_code=r.branch,
            segment=r.segment,
            key_name=r.key,
            amount=max(1, int(r.amount) * days * (90, 110, 145)[i % 3] // (day.day * 100)),
        )
        for i, r in enumerate(rows)
    ]
    if targets:
        db.execute(insert(t.plans).on_conflict_do_nothing(), targets)


def generate(config: Settings, seed: int, start: date, end: date) -> None:
    if config.app_mode != "demo" or not config.demo_password or not START <= start <= end:
        raise ValueError("Cần chế độ demo, DEMO_PASSWORD và khoảng ngày hợp lệ.")
    engine = create_db_engine(config)
    if engine is None:
        raise ValueError("Thiếu DATABASE_URL.")
    timer = monotonic()
    sources: dict[str, Source] = {"demo": DemoSource(seed)}
    cache = CatalogCache()
    try:
        with Session(engine) as db:
            with db.begin():
                initialize(db, config)
            if not config.document_root.is_relative_to("/data"):
                generate_documents(Path(__file__).resolve().parents[3] / "data/demo-documents")
            day = start
            while day <= end:
                with db.begin():
                    bundles = [
                        sources[k.source_type].load(k.code, day)
                        for k in db.scalars(select(Kiot).where(Kiot.is_active).order_by(Kiot.code))
                    ]
                    result = process(db, day, bundles, cache)
                    if (
                        result.status == "PUBLISHED"
                        and day in (date(2026, 11, 30), END)
                        and not db.scalar(
                            select(t.history.c.id)
                            .where(t.history.c.month == day.replace(day=1))
                            .limit(1)
                        )
                    ):
                        plans(db, day, result.id)
                        ids = list(
                            db.scalars(
                                select(t.run.c.id).where(
                                    t.run.c.status == "PUBLISHED",
                                    t.run.c.data_date.between(day.replace(day=1), day),
                                )
                            )
                        )
                        freeze_plans(db, day, ids)
                if result.status != "PUBLISHED":
                    raise SystemExit(f"{day} BLOCKED {sorted(result.failed)}")
                print(
                    f"{day} {result.status} run={result.id} {monotonic() - timer:.2f}s", flush=True
                )
                day += timedelta(days=1)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--from", dest="start", type=date.fromisoformat, default=START)
    parser.add_argument("--to", dest="end", type=date.fromisoformat, default=END)
    parser.add_argument("--check-mode", action="store_true")
    options = parser.parse_args()
    if options.check_mode:
        settings = Settings()
        if settings.app_mode != "demo" or not settings.demo_password:
            raise SystemExit("Chỉ chạy với APP_MODE=demo và DEMO_PASSWORD.")
        raise SystemExit(0)
    generate(Settings(), options.seed, options.start, options.end)
