"""§8.5. Cùng cổng cho chạy lịch, chạy lại hoặc xác nhận cảnh báo."""

from datetime import date
from typing import Any

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError

from ..pipeline import tables as t
from ..pipeline.publish import Result, publish
from ..pipeline.run import stage
from ..sources.base import SourceBundle
from .repository import blocked


def restore(db: Session, run: int, day: date) -> list[SourceBundle]:
    """§5.2. Dựng lại nguồn chuẩn hóa của lần phát hành, không lấy dữ liệu từ V1."""
    bundles: dict[str, dict[str, Any]] = {}
    for row in db.execute(
        select(t.part).where(t.part.c.run_id == run, t.part.c.section == "detail")
    ):
        bundles[row.kiot_code] = dict(
            kiot_code=row.kiot_code,
            data_date=day,
            source_type=row.payload["source"],
            capture_stock=row.payload["capture"],
            stale=row.payload.get("stale", False),
            returns_complete=row.payload.get("returns_complete", True),
            source_refs={},
        )
    for name, table in (
        ("products", t.product),
        ("purchase_lines", t.purchase),
        ("sale_lines", t.sale),
        ("stock_lines", t.stock),
    ):
        for data in bundles.values():
            data[name] = []
            data["source_refs"][name] = []
        for source in db.execute(
            select(table).where(table.c.run_id == run).order_by(table.c.source_ref)
        ).mappings():
            item = dict(source)
            data = bundles[item.pop("kiot_code")]
            data["source_refs"][name].append(item.pop("source_ref"))
            for key in ("run_id", "created_at", "updated_at", "data_date"):
                item.pop(key)
            if name == "products":
                item["created_at"] = item.pop("created_at_src")
            data[name].append(item)
    return [SourceBundle.model_validate(data) for data in bundles.values()]


def rerun(
    db: Session, day: date, run: int | None = None, actor: int | None = None, accept: bool = False
) -> Result:
    """§8.5. Không nhận dữ liệu hoặc mức chặn do trình duyệt cung cấp."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('quan_tri.publish'))"))
    prior = db.scalar(
        select(t.run.c.id).where(t.run.c.data_date == day, t.run.c.status == "PUBLISHED")
    )
    if run is not None and prior != run:
        raise ApiError(409, "STALE", "Bản phát hành đã thay đổi. Hãy tải lại.")
    if accept and blocked(db, day):
        raise ApiError(409, "BLOCKED", "Lần xử lý mới bị chặn. Hãy kiểm tra nguồn và chạy lại.")
    if accept and (
        not prior
        or not db.scalar(
            select(t.checks.c.code).where(
                t.checks.c.run_id == prior, t.checks.c.level == "WARN", t.checks.c.status == "WARN"
            )
        )
    ):
        raise ApiError(409, "NO_WARNING", "Không có cảnh báo cần xác nhận.")
    bundles = restore(db, prior, day) if prior else []
    result = publish(db, stage(db, day, bundles))
    if result.status == "PUBLISHED" and actor:
        db.execute(update(t.run).where(t.run.c.id == result.id).values(published_by=actor))
    return result
