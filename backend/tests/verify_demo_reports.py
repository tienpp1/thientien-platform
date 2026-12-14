"""Kiểm chứng độc lập bản phát hành M4 trên DB demo sau make demo-seed."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.reports.repository import report
from app.modules.quan_tri.sources.demo import END, GAPS, START
from app.platform.auth.dependencies import load_context
from app.platform.models import Branch, User


def verify(db: Session) -> None:
    user = db.scalar(select(User).where(User.username == "ceo.demo"))
    assert user
    ctx = load_context(db, user)
    runs = db.execute(
        text("""SELECT id,data_date FROM report_run WHERE status='PUBLISHED'
     AND data_date BETWEEN :start AND :end ORDER BY data_date"""),
        dict(start=START, end=END),
    ).all()
    assert len(runs) == (END - START).days + 1
    names = {b.name: b.code for b in db.scalars(select(Branch))}
    stock: dict[date, int | None] = {}
    # §8.2. Tính riêng từ danh mục đúng Kiot và dòng mua. Không dùng số tiền V3.
    invalid = db.scalar(
        text("""
        SELECT count(*) FROM v1_purchase b
        JOIN report_run r ON r.id=b.run_id AND r.status='PUBLISHED'
        LEFT JOIN src_product p ON (p.run_id,p.kiot_code,p.code)
                                = (b.run_id,b.kiot_code,b.product_code)
        WHERE r.data_date BETWEEN :start AND :end AND NOT b.is_internal
        AND b.expected_sale_value IS DISTINCT FROM b.qty * p.base_price
    """),
        dict(start=START, end=END),
    )
    assert invalid == 0, invalid
    for run, d in runs:
        r = report(db, ctx, True, d)
        assert r.run_id == run and r.data_date == d and len(r.progress) == len(names) + 1
        tables = {t.key: t for t in r.tables}

        def rows(sql: str, current: int = run) -> list[Any]:
            return list(db.execute(text(sql), {"i": current}))

        # Kiểm riêng mỗi Kiot, gồm cả hai nguồn DN trước khi gộp.
        assert len(r.sources) == 5
        assert (
            rows("""SELECT count(*) FROM check_result WHERE run_id=:i
                   AND level='BLOCK' AND status='PASS'""")[0][0]
            == 19
        )
        for kiot, payload in rows("""SELECT kiot_code,payload FROM report_snapshot_part
                           WHERE section='detail' AND run_id=:i"""):
            source_totals = db.execute(
                text("""
                SELECT
                   (SELECT coalesce(sum(amount),0) FROM v1_sale
                      WHERE run_id=:i AND kiot_code=:k AND NOT is_internal),
                   (SELECT coalesce(sum(net_value),0) FROM v1_purchase
                      WHERE run_id=:i AND kiot_code=:k AND NOT is_internal),
                   (SELECT coalesce(sum(close_value),0) FROM v1_stock
                      WHERE run_id=:i AND kiot_code=:k)
            """),
                dict(i=run, k=kiot),
            ).one()
            assert tuple(source_totals) == (
                sum(s[4] for s in payload["sales"] if not s[3]),
                sum(b[5] for b in payload["purchases"] if not b[4]),
                sum(v[4] for v in payload["stock"]),
            )
        sales = rows("""SELECT branch_code,cu_moi,seller_name,status,amount
            FROM v1_sale WHERE run_id=:i AND NOT is_internal""")
        buys = rows("""SELECT branch_code,cu_moi,CASE WHEN cu_moi='OLD' THEN buyer_name
            ELSE supplier_name END AS person,net_value,expected_sale_value
            FROM v1_purchase WHERE run_id=:i AND NOT is_internal""")
        inventory = rows("""SELECT branch_code,cu_moi,import_year_label,
          coalesce(buyer_name,'Hàng mới') AS person,close_value FROM v1_stock WHERE run_id=:i""")
        stock[d] = None if d in GAPS else sum(v.close_value for v in inventory)
        aged = rows("""SELECT coalesce(sum(s.close_value),0) FROM v1_stock s
          JOIN report_run r ON r.id=s.run_id
          LEFT JOIN src_product p ON (p.run_id,p.kiot_code,p.code)
            = (s.run_id,s.kiot_code,s.product_code)
          WHERE s.run_id=:i AND coalesce(s.import_date,
            (p.created_at_src AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)<r.data_date-180""")[0][0]
        assert tables["year"].rows[-1].values[0] == (None if d in GAPS else aged)
        for n, p in enumerate(r.progress):
            branch = names[p.label] if n else None
            sale = [s for s in sales if not branch or s.branch_code == branch]
            purchased = [b for b in buys if not branch or b.branch_code == branch]
            for index, kind in enumerate((None, "NEW", "OLD")):
                done = sum(
                    s.amount
                    for s in sale
                    if s.status == "COMPLETED" and (kind is None or s.cu_moi == kind)
                )
                waiting = sum(
                    s.amount
                    for s in sale
                    if s.status == "PENDING" and (kind is None or s.cu_moi == kind)
                )
                net = sum(b.net_value for b in purchased if kind is None or b.cu_moi == kind)
                detail = tables["detail"].rows
                assert detail[n * 6 + index].values[2:5] == [done + waiting, waiting, done]
                assert detail[n * 6 + 3 + index].values[4] == net
                if kind is None:
                    assert p.completed.actual == done and p.purchase.actual == net
                    assert p.forecast.actual == done + waiting
                    if p.forecast.plan:
                        assert p.forecast.pace == Decimal((done + waiting) * r.days) / (
                            p.forecast.plan * d.day
                        )
        actual: dict[tuple[str, str], tuple[Any, ...]] = {}
        for row in tables["sales"].rows:
            if row.level == 1:
                branch = names[row.label]
            if row.level == 3 and branch:
                actual[branch, row.label] = tuple(row.values[2:5])
        wanted = {}
        for b, name, done, waiting in rows("""SELECT branch_code,seller_name,
          coalesce(sum(amount) FILTER(WHERE status='COMPLETED'),0),
          coalesce(sum(amount) FILTER(WHERE status='PENDING'),0)
          FROM v1_sale WHERE run_id=:i AND NOT is_internal GROUP BY 1,2"""):
            wanted[b, name] = (done + waiting, waiting, done)
        assert actual == wanted
        buying = {}
        for row in tables["purchase"].rows:
            if row.level == 1:
                branch = names[row.label]
            if row.level == 2:
                kind = "NEW" if row.label == "Hàng mới" else "OLD"
            if row.level == 3:
                buying[branch, kind, row.label] = tuple(row.values[2:4])
        assert buying == {
            (b, k, name): (net, expected)
            for b, k, name, net, expected in rows("""
          SELECT branch_code,cu_moi,CASE WHEN cu_moi='OLD' THEN buyer_name ELSE supplier_name END,
          sum(net_value),sum(expected_sale_value) FROM v1_purchase
          WHERE run_id=:i AND NOT is_internal GROUP BY 1,2,3""")
        }
        assert not tables["group"].rows and any(w.startswith("W001") for w in r.warnings)
        for axis in ("year", "buyer"):
            grid = tables[axis]
            assert grid.rows[0].values == [stock[d.replace(day=i)] for i in range(d.day, 0, -1)]
            if d in GAPS:
                assert all(row.values[0] is None for row in grid.rows)
                continue
            expected_cells: dict[tuple[str, str, str], int] = {}
            for item in inventory:
                label = item.person if axis == "buyer" else item.import_year_label
                key = (item.branch_code, item.cu_moi, label)
                expected_cells[key] = expected_cells.get(key, 0) + item.close_value
            for row in grid.rows:
                if row.level == 1 and row.label in names:
                    branch = names[row.label]
                if row.level == 2:
                    kind = "NEW" if row.label == "Hàng mới" else "OLD"
                if row.level == 3:
                    assert branch and kind
                    assert row.values[0] == expected_cells.pop((branch, kind, row.label), 0)
            assert not expected_cells
        assert (
            rows("""SELECT count(*) FROM v1_stock WHERE run_id=:i AND kiot_code='DN_CU'
           AND ((product_code='H190625' AND import_date='2026-06-20')
           OR (product_code='H310224' AND import_date='2025-06-19'))""")[0][0]
            == 2
        )
        print(d, "PASS", run, flush=True)


if __name__ == "__main__":
    cfg = Settings()
    engine = create_db_engine(cfg)
    if not engine or cfg.app_mode != "demo":
        raise SystemExit("Chỉ chạy trên dữ liệu demo.")
    with Session(engine) as db:
        verify(db)
