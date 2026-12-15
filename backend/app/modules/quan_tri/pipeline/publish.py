"""§8.1, §14. Phát hành nguyên tử sau khi đối chiếu lại dữ liệu đã lưu."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import func, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from ..checks.registry import Gate
from ..classification.repository import persist_catalog
from ..reports import snapshot
from ..reports.checks import check_output
from ..rules.prices import product_key
from ..sources.base import SourceBundle
from . import tables as t
from .build_v1 import CatalogCache, Projection
from .gate import check


@dataclass(frozen=True)
class Result:
    id: int
    status: str
    failed: set[str]


@dataclass
class Draft:
    id: int
    day: date
    bundles: list[SourceBundle]
    cache: CatalogCache
    internal: bool
    summary: dict[str, Any]
    output: Projection | None = None
    error: str | None = None
    recheck: bool = False


def published(day: date) -> ColumnElement[bool]:
    return (t.run.c.data_date == day) & (t.run.c.status == "PUBLISHED")


def save_public_data(db: Session, draft: Draft) -> None:
    signature = draft.cache.signature.hex()
    last = db.scalar(select(t.settings.c.value).where(t.settings.c.key == "catalog_signature"))
    if last != signature:
        persist_catalog(db, draft.cache.catalog)
        db.execute(
            upsert(t.settings)
            .values(key="catalog_signature", value=signature)
            .on_conflict_do_update(index_elements=["key"], set_={"value": signature})
        )
    pending = {}
    for key, entry in draft.cache.catalog.items():
        if entry.result.product_group == "PENDING":
            pending[key] = (entry.product.name, entry.result)
    assert draft.output
    for f in draft.output.source:
        if f.result.product_group == "PENDING":
            pending[product_key(f.line.kiot, f.line.code)] = (f.line.name, f.result)
    # Hàng chờ phản ánh lần phát hành mới nhất theo ngày, kể cả khi vô hiệu quy tắc.
    newer = db.scalar(
        select(t.run.c.id)
        .where(t.run.c.data_date > draft.day, t.run.c.status == "PUBLISHED")
        .limit(1)
    )
    if not newer:
        resolved = [
            row.id
            for row in db.execute(select(t.queue).where(t.queue.c.status == "PENDING"))
            if (row.kiot_code, row.product_code) not in pending
        ]
        if resolved:
            db.execute(
                update(t.queue)
                .where(t.queue.c.id.in_(resolved))
                .values(status="RESOLVED", decided_at=func.now())
            )
        if pending:
            stmt = upsert(t.queue)
            db.execute(
                stmt.on_conflict_do_update(
                    index_elements=["kiot_code", "product_code"],
                    set_={
                        key: stmt.excluded[key]
                        for key in (
                            "family_key",
                            "product_name",
                            "reason",
                            "status",
                            "decided_by",
                            "decided_at",
                        )
                    },
                ),
                [
                    dict(
                        kiot_code=k,
                        product_code=code,
                        family_key=r.family_key,
                        product_name=name,
                        reason="C073" if "C073" in r.blocks else "W001",
                        status="PENDING",
                    )
                    for (k, code), (name, r) in pending.items()
                ],
            )
    capture = [b.kiot_code for b in draft.bundles if b.capture_stock]
    if capture:
        db.execute(
            text("""
            INSERT INTO snap_stock_daily(snap_date,kiot_code,product_code,on_hand,cost,close_value)
            SELECT :day,kiot_code,product_code,close_qty,cost,close_value FROM v1_stock
            WHERE run_id=:run AND kiot_code=ANY(:capture)
            ON CONFLICT (snap_date,kiot_code,product_code) DO NOTHING
        """),
            dict(day=draft.day, run=draft.id, capture=capture),
        )


def publish(db: Session, draft: Draft) -> Result:
    expected = "PUBLISHED" if draft.recheck else "DRAFT"
    if (
        db.scalar(select(t.run.c.status).where(t.run.c.id == draft.id).with_for_update())
        != expected
    ):
        raise ValueError("Chỉ phát hành bản nháp.")
    parts = {}
    if draft.error:
        gate = Gate(missing_source=draft.error == "W003")
        gate.errors[draft.error] = 1
        gate.finish()
        records = gate.records(draft.id)
        for row in records:
            if row["status"] == "PASS":
                row["status"] = "NOT_RUN"
    else:
        assert draft.output is not None
        gate = check(db, draft.id, draft.bundles, draft.output, draft.cache.catalog, draft.internal)
        if "C022" not in gate.failed:
            existing = {}
            if draft.recheck:
                existing = {
                    row.kiot_code: snapshot.Part.model_validate(row.payload)
                    for row in db.execute(
                        select(t.part).where(
                            t.part.c.run_id == draft.id, t.part.c.section == "detail"
                        )
                    )
                }
            if existing:
                snapshot.reconcile(existing, draft.output, gate)
                check_output(gate, draft.day, existing)
            else:
                parts = snapshot.prepare(db, draft.id, draft.day, draft.bundles, gate, draft.output)
                check_output(gate, draft.day, parts)
        records = gate.records(draft.id)
    if draft.recheck:
        # Đọc lại V1 để phát hiện sai lệch kể cả khi nguồn không đổi.
        if "C022" not in gate.failed:
            if parts:
                snapshot.save(db, draft.id, draft.day, parts)
            return Result(draft.id, "PUBLISHED", set())
        previous = draft.id
        draft.id = db.execute(
            insert(t.run)
            .values(
                data_date=draft.day,
                status="BLOCKED",
                source_summary=draft.summary | {"recheck_of": previous},
                rule_version=select(t.run.c.rule_version)
                .where(t.run.c.id == previous)
                .scalar_subquery(),
            )
            .returning(t.run.c.id)
        ).scalar_one()
        for row in records:
            row["run_id"] = draft.id
    db.execute(insert(t.checks), records)
    stmt = update(t.run).where(t.run.c.id == draft.id)
    if "C022" in gate.failed:
        db.execute(stmt.values(status="BLOCKED"))
        return Result(draft.id, "BLOCKED", gate.failed)
    snapshot.save(db, draft.id, draft.day, parts)
    save_public_data(db, draft)
    db.execute(update(t.run).where(published(draft.day)).values(status="SUPERSEDED"))
    db.execute(stmt.values(status="PUBLISHED", published_at=func.now()))
    db.execute(insert(t.snapshot).values(run_id=draft.id, payload=gate.payload))
    return Result(draft.id, "PUBLISHED", set())
