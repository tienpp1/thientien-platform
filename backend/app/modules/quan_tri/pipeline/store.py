"""§15. COPY và đọc dữ liệu bằng cùng giao dịch SQLAlchemy."""

from collections.abc import Iterable
from typing import cast

from psycopg import Connection, sql
from psycopg.types.json import Jsonb
from sqlalchemy import Table, select
from sqlalchemy.orm import Session

from ..checks.registry import Line, Readings
from ..sources.base import SourceBundle
from . import tables as t
from .build_v1 import Projection, Row, Rows


def columns(table: Table) -> list[str]:
    return [c.name for c in table.c if c.name not in ("created_at", "updated_at")]


def copy(db: Session, table: Table, rows: Iterable[Row]) -> None:
    connection = cast(Connection[Row], db.connection().connection.driver_connection)
    command = sql.SQL("COPY {} ({}) FROM STDIN").format(
        sql.Identifier(table.name), sql.SQL(",").join(map(sql.Identifier, columns(table)))
    )
    with connection.cursor() as cursor, cursor.copy(command) as stream:
        for row in rows:
            stream.write_row(row)


def save_sources(db: Session, run_id: int, bundles: list[SourceBundle]) -> None:
    for b in bundles:
        refs = b.source_refs
        k, day = b.kiot_code, b.data_date
        copy(
            db,
            t.product,
            (
                (
                    run_id,
                    k,
                    ref,
                    day,
                    p.code,
                    p.name,
                    p.category_path,
                    p.brand,
                    p.base_price,
                    p.cost,
                    p.on_hand,
                    Jsonb(p.images),
                    p.is_active,
                    p.created_at,
                )
                for ref, p in zip(refs["products"], b.products, strict=True)
            ),
        )
        copy(
            db,
            t.purchase,
            (
                (
                    run_id,
                    k,
                    ref,
                    day,
                    a.doc_code,
                    a.doc_date,
                    a.supplier_code,
                    a.supplier_name,
                    a.product_code,
                    a.product_name,
                    a.category_path,
                    a.brand,
                    a.qty,
                    a.gross_value,
                    a.return_value,
                    a.net_value,
                )
                for ref, a in zip(refs["purchase_lines"], b.purchase_lines, strict=True)
            ),
        )
        copy(
            db,
            t.sale,
            (
                (
                    run_id,
                    k,
                    ref,
                    day,
                    s.status,
                    s.doc_code,
                    s.doc_date,
                    s.seller_raw,
                    s.customer_code,
                    s.customer_name,
                    s.product_code,
                    s.product_name,
                    s.category_path,
                    s.qty,
                    s.list_value,
                    s.amount,
                )
                for ref, s in zip(refs["sale_lines"], b.sale_lines, strict=True)
            ),
        )
        copy(
            db,
            t.stock,
            (
                (
                    run_id,
                    k,
                    ref,
                    day,
                    x.product_code,
                    x.product_name,
                    x.category_path,
                    x.brand,
                    x.open_qty,
                    x.open_value,
                    x.in_qty,
                    x.in_value,
                    x.out_qty,
                    x.out_value,
                    x.close_qty,
                    x.close_value,
                )
                for ref, x in zip(refs["stock_lines"], b.stock_lines, strict=True)
            ),
        )


def projections(output: Projection) -> tuple[tuple[Table, Rows, str], ...]:
    return (
        (t.v_purchase, output.purchase, "purchase"),
        (t.v_sale, output.sale, "sale"),
        (t.v_stock, output.stock, "stock"),
    )


def save_v1(db: Session, run_id: int, output: Projection) -> None:
    for table, rows, _ in projections(output):
        copy(db, table, ((run_id, *key, *row) for key, row in rows.items()))


def read_lines(db: Session, run_id: int, output: Projection, values: Readings) -> None:
    for table, _, name in projections(output):
        stmt = select(*(table.c[n] for n in columns(table)[1:])).where(table.c.run_id == run_id)
        values.rows[name] = {}
        values.lines[name] = []
        for row in db.execute(stmt):
            values.rows[name][row.kiot_code, row.source_ref] = tuple(row[2:])
            values.lines[name].append(
                Line(
                    row.kiot_code,
                    row.product_code,
                    row.cu_moi,
                    row.buyer_name,
                    row.import_year_label,
                    row.buyer_source,
                    row.source_ref,
                )
            )
