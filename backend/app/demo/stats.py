"""Đọc bằng chứng M3 từ PostgreSQL, không cộng lặp các ngày lũy kế."""

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.checks.registry import BLOCK
from app.modules.quan_tri.sources.demo import END, GAPS, SIZES, START


def audit(db: Session) -> dict[str, Any]:
    days = (END - START).days + 1
    cond = "status='PUBLISHED' AND data_date BETWEEN :start AND :end"
    args = {"start": START, "end": END}
    scope = f"WITH published AS (SELECT * FROM report_run WHERE {cond}) "

    def query(sql: str) -> list[dict[str, Any]]:
        return [dict(row) for row in db.execute(text(scope + sql), args).mappings()]

    def one(sql: str) -> dict[str, Any]:
        return query(sql)[0]

    period = one("""SELECT count(*) AS days,min(data_date) AS start,max(data_date) AS end_day,
        (SELECT count(*) FROM report_run WHERE data_date BETWEEN :start AND :end) AS runs,
        (SELECT count(*) FROM report_snapshot s JOIN published p ON p.id=s.run_id) AS snapshots,
        (SELECT count(*) FROM branch) AS branches,(SELECT count(*) FROM kiot) AS kiots
        FROM published""")
    if any(period[k] != days for k in ("days", "runs", "snapshots")):
        raise ValueError("Số ngày, lần chạy hoặc bản chụp không khớp trên DB nghiệm thu.")
    checks = query("""SELECT code,level,c.status,count(*) AS days FROM check_result c
          JOIN published p ON p.id=c.run_id GROUP BY 1,2,3 ORDER BY 1""")
    passed = {r["code"] for r in checks if r["status"] == "PASS" and r["days"] == days}
    if not {*BLOCK, "C073"} <= passed or any(
        r["level"] == "BLOCK" and r["status"] != "PASS" for r in checks
    ):
        raise ValueError("Thiếu kết quả hoặc có kiểm tra BLOCK không đạt.")
    gaps = query("""SELECT data_date FROM published p WHERE NOT EXISTS
           (SELECT FROM snap_stock_daily s WHERE s.snap_date=p.data_date) ORDER BY 1""")
    if {r["data_date"] for r in gaps} != GAPS:
        raise ValueError("Thiếu ảnh chụp tồn ngoài dự kiến.")
    products = query("""SELECT kiot_code,count(*) AS skus,count(*) FILTER (WHERE cost IS NULL)
           AS missing_cost,count(*) FILTER (WHERE images='[]') AS no_image
           FROM src_product JOIN published p ON p.id=run_id WHERE p.data_date=:end
           GROUP BY 1 ORDER BY 1""")
    if {r["kiot_code"]: r["skus"] for r in products} != SIZES:
        raise ValueError("Không đúng quy mô danh mục.")
    rows = {
        table: one(f"""SELECT count(*) AS n FROM v1_{table}
                    JOIN published p ON p.id=run_id""")["n"]
        for table in ("purchase", "sale", "stock")
    }
    sales = one("""SELECT count(*) AS lines,count(*) FILTER (WHERE s.status='COMPLETED'
            AND amount>=0) AS invoices,count(*) FILTER (WHERE amount<0) AS returns,
            count(*) FILTER (WHERE s.status='PENDING') AS pending,
            count(*) FILTER (WHERE source_ref LIKE 'DH%' AND NOT is_internal) AS orders,
            count(*) FILTER (WHERE is_internal AND s.status='COMPLETED') AS transfers,
            count(DISTINCT seller_name) AS sellers,
            sum(amount) FILTER (WHERE s.status='COMPLETED' AND NOT is_internal) AS revenue
            FROM v1_sale s JOIN published p ON p.id=s.run_id AND p.data_date=s.doc_date""")
    purchases = one("""SELECT count(*) AS purchases,count(*) FILTER (WHERE is_internal) AS receipts,
            count(DISTINCT supplier_code) AS suppliers,
            count(DISTINCT (branch_code,buyer_name)) FILTER (WHERE buyer_name IS NOT NULL
                AND buyer_name NOT IN ('Chưa xác định','Đồ gia dụng')) AS buyers,
            count(DISTINCT buyer_name) FILTER (WHERE buyer_name NOT IN
                ('Chưa xác định','Đồ gia dụng')) AS buyer_names,
            sum(net_value) FILTER (WHERE NOT is_internal) AS purchase_net
            FROM v1_purchase v JOIN published p ON p.id=v.run_id AND p.data_date=v.doc_date""")
    if sales["transfers"] != purchases["receipts"] or not 2 <= sales["transfers"] <= 3:
        raise ValueError("Không khớp số điều chuyển, phiếu nhập.")
    stock = one("""SELECT count(*) AS stock_rows,sum(close_value) AS closing,
           sum(close_value) FILTER (WHERE :end-coalesce(import_date,
             (s.created_at_src AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)>180) AS older_180
           FROM v1_stock v JOIN published p ON p.id=v.run_id
           LEFT JOIN src_product s ON s.run_id=v.run_id AND s.kiot_code=v.kiot_code
             AND s.code=v.product_code WHERE p.data_date=:end""")
    sample = one("""SELECT sum(amount) FILTER (WHERE v.status='COMPLETED') AS completed,
           sum(amount) FILTER (WHERE v.status='PENDING') AS pending,
           (SELECT sum(net_value) FROM v1_purchase b JOIN published r ON r.id=b.run_id
            WHERE r.data_date=:end AND NOT b.is_internal) AS purchase_net
           FROM v1_sale v JOIN published p ON p.id=v.run_id
           WHERE p.data_date=:end AND NOT v.is_internal""")
    groups = query("""SELECT product_group,count(*) AS skus FROM product_classification
        WHERE rule_version=(SELECT rule_version FROM published WHERE data_date=:end)
        GROUP BY 1 ORDER BY 1""")
    warnings = query("""SELECT code,count(*) AS occurrences FROM (
           SELECT run_id,unnest(warnings) code FROM v1_purchase
           UNION ALL SELECT run_id,unnest(warnings) FROM v1_sale
           UNION ALL SELECT run_id,unnest(warnings) FROM v1_stock
           ) w JOIN published p ON p.id=w.run_id GROUP BY 1 ORDER BY 1""")
    plans = query("SELECT month,level,count(*) n FROM plan_month GROUP BY 1,2 ORDER BY 1,2")
    if len(plans) != 6:
        raise ValueError("Thiếu cấp kế hoạch.")
    return dict(
        period=period,
        checks=checks,
        gaps=gaps,
        products=products,
        rows=rows,
        total=sum(rows.values()),
        sales=sales,
        purchases=purchases,
        stock=stock,
        december=sample,
        groups=groups,
        warnings=warnings,
        plans=plans,
    )


if __name__ == "__main__":
    config = Settings()
    engine = create_db_engine(config)
    if engine is None or config.app_mode != "demo":
        raise SystemExit("Cần PostgreSQL và chế độ demo.")
    with Session(engine) as db:
        print(json.dumps(audit(db), default=str, ensure_ascii=False))
