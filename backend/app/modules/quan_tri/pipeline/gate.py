"""§14. So sánh nguồn đã phân loại bằng M2 với các ô tổng hợp trực tiếp từ V1."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..checks.registry import Gate, Readings, evaluate
from ..rules.engine import Catalog
from ..rules.reconciliation import Cells
from ..sources.base import SourceBundle
from .build_v1 import Projection
from .store import read_lines


def cells(db: Session, run_id: int, sql: str) -> Cells:
    return {tuple(row[:-1]): int(row[-1]) for row in db.execute(text(sql), {"run": run_id})}


def counts(db: Session, run_id: int, source: bool) -> Cells:
    name = "src_" if source else "v1_"
    suffix = "_line" if source else ""
    parts = []
    for table, kind, value in (
        ("purchase", "'PURCHASE'", "net_value"),
        ("stock", "'STOCK'", "close_value"),
        ("sale", "status", "amount"),
    ):
        where = "AND close_value<>0" if table == "stock" else ""
        parts.append(f"""SELECT kiot_code,{kind},count(*)::text,sum({value})
            FROM {name}{table}{suffix} WHERE run_id=:run {where} GROUP BY 1,2""")
    return cells(db, run_id, " UNION ALL ".join(parts))


def check(
    db: Session,
    run_id: int,
    bundles: list[SourceBundle],
    projection: Projection,
    catalog: Catalog,
    include_internal: bool,
) -> Gate:
    bought = cells(
        db,
        run_id,
        """
        SELECT branch_code,cu_moi,coalesce(buyer_name,''),import_year_label,
               trim(regexp_replace(supplier_name,'[[:space:]]+',' ','g')),sum(net_value)
        FROM v1_purchase WHERE run_id=:run """
        + ("" if include_internal else " AND NOT is_internal")
        + " GROUP BY 1,2,3,4,5",
    )
    stored = cells(
        db,
        run_id,
        """
        SELECT branch_code,cu_moi,import_year_label,coalesce(buyer_name,''),sum(close_value)
        FROM v1_stock WHERE run_id=:run GROUP BY 1,2,3,4""",
    )
    sold = cells(
        db,
        run_id,
        """
        SELECT branch_code,seller_name,status,cu_moi,sum(amount)
        FROM v1_sale WHERE run_id=:run AND NOT is_internal GROUP BY 1,2,3,4""",
    )

    values = Readings(counts(db, run_id, True), counts(db, run_id, False), bought, stored, sold)
    read_lines(db, run_id, projection, values)
    return evaluate(bundles, projection, catalog, include_internal, values)
