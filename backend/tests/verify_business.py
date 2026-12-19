"""Nghiệm thu M5 bằng các tệp xuất thật và các phiên bản còn trong PostgreSQL."""

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session
from verify_exports import verify_cells

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.quan_tri.reports.models import Report

ROOT = Path(__file__).resolve().parents[2] / "data/m8/final/regression-m5/exports"


def check_plan_metrics(api: Report, content: str, suffix: str) -> None:
    completed, forecast = api.progress[0].completed, api.progress[0].forecast
    plan = completed.plan
    assert plan and forecast.plan == plan
    required = (plan * 10 / 31).quantize(Decimal(1), ROUND_HALF_UP)
    assert f"#{api.run_id}" in content
    assert f"{required:,}".replace(",", ".") in content
    for metric in (completed, forecast):
        pace = metric.actual * 31 / (plan * 10)
        assert metric.pace == pace and metric.target == plan * 10 / 31
        assert metric.variance is not None
        ahead = metric.variance.quantize(Decimal(1), ROUND_HALF_UP)
        assert ahead == metric.actual - required
        pct = (pace * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        assert f"{pct}%".replace(".", ",") in content.replace(" ", "")
        if suffix == "-print.pdf":
            assert f"{ahead:,}".replace(",", ".") in content
        print(api.run_id, suffix, metric.actual, required, pct, ahead)


def verify_files(name: str) -> Report:
    api = Report.model_validate_json((ROOT / (name + ".json")).read_text())
    book = load_workbook(ROOT / (name + ".xlsx"))
    verify_cells(api, book)
    cells = list(book.worksheets[0].values)[-len(api.progress) * 3 :]
    for i, row in enumerate(api.progress):
        for j, metric in enumerate((row.completed, row.forecast, row.purchase)):
            assert cells[i * 3 + j][1:3] == (
                metric.actual,
                "—" if metric.plan is None else metric.plan,
            )
            if name.startswith("plan-") and j < 2:
                assert metric.target is not None and metric.pace is not None
                row_cells = cells[i * 3 + j]
                assert row_cells[3] == metric.target.quantize(Decimal(1), ROUND_HALF_UP)
                assert Decimal(str(row_cells[5])).quantize(
                    Decimal("0.0001")
                ) == metric.pace.quantize(Decimal("0.0001"))
    for suffix in (".pdf", "-print.pdf"):
        pages = PdfReader(ROOT / (name + suffix)).pages
        content = " ".join(" ".join(p.extract_text() for p in pages).split())
        assert all(k not in content for k in ("Infinity", "NaN", "undefined", "#DIV/0!", "null"))
        first = api.progress[0].completed
        assert f"{first.actual:,}".replace(",", ".") in content
        if first.plan is not None:
            assert f"{first.plan:,}".replace(",", ".") in content
        if name.startswith("plan-"):
            check_plan_metrics(api, content, suffix)
        if name in ("group-ready", "blocked"):
            assert api.tables[-1].title in content
            assert "33.114.461.760" in content and "14.456.689.470" in content
        print(name, suffix, len(pages), "pages", api.run_id, first.actual, first.plan, first.pace)
    return api


def verify(db: Session) -> None:
    for i, (name, amount) in enumerate(
        [("before-plan", None), ("plan-10", 10**10), ("plan-11", 11 * 10**9)]
    ):
        api = verify_files(name)
        assert api.scope == "Đà Nẵng"
        actual = db.scalar(
            text("""SELECT sum(amount) FROM v1_sale WHERE run_id=:r AND
            status='COMPLETED' AND NOT is_internal AND branch_code='DN'"""),
            {"r": api.run_id},
        )
        kpi = api.progress[0].completed
        assert kpi.actual == actual == 5069586780 and kpi.plan == amount
        assert api.progress[0].forecast.actual == 5341750370
        assert kpi.pace == (Decimal(actual) * 31 / (amount * 10) if amount else None)
        assert db.scalar(text("SELECT status FROM report_run WHERE id=:r"), {"r": api.run_id}) == (
            "PUBLISHED" if i == 2 else "SUPERSEDED"
        )
        parts = db.scalars(
            text("""SELECT payload FROM report_snapshot_part
              WHERE run_id=:r AND section='plan' AND branch_code='DN'"""),
            {"r": api.run_id},
        ).all()
        if amount is None:
            assert not parts
        else:
            assert len(parts) == 2
            for part in parts:
                assert sorted(part) == [
                    ["BRANCH", "SALE_NEW", "", 0],
                    ["BRANCH", "SALE_OLD", "", amount],
                ]
    assert db.execute(
        text("""SELECT before_amount,after_amount FROM plan_change_log
        WHERE month='2026-10-01' AND branch_code='DN' AND segment='SALE_OLD' ORDER BY id""")
    ).tuples().all() == [(None, 10**10), (10**10, 11 * 10**9)]
    # Bao gồm cả thao tác lặp. Mỗi biên nhận phải có đúng một nhật ký thành công.
    assert not db.scalar(
        text("""
        SELECT count(*) FROM business_change b WHERE (
            SELECT count(*) FROM audit_log a WHERE a.object_type='business_change'
            AND a.object_id::text=b.id::text AND a.action=b.action AND a.user_id=b.actor
            AND a.at=b.created_at AND a.result='ok'
        ) <> 1
    """)
    )
    assert (
        db.scalar(
            text("""SELECT count(DISTINCT change_id) FROM plan_change_log
        WHERE month='2026-10-01' AND branch_code='DN'""")
        )
        == 2
    )
    stages = db.execute(
        text("""
        SELECT r.id,r.status,w.detail->>'differences',c.status,
            (SELECT sum(close_value) FROM v1_stock s WHERE s.run_id=r.id)
        FROM report_run r JOIN check_result w ON w.run_id=r.id AND w.code='W001'
        JOIN check_result c ON c.run_id=r.id AND c.code='C073'
        WHERE r.data_date='2026-12-10' AND r.published_at IS NOT NULL ORDER BY r.id
    """)
    ).all()
    assert [tuple(row)[1:] for row in stages] == [
        ("SUPERSEDED" if n else "PUBLISHED", str(n), "PASS", 33114461760) for n in (27, 26, 1, 0)
    ]
    assert db.scalars(
        text("""SELECT run_id FROM business_change
        WHERE action='group.approve' ORDER BY id""")
    ).all() == [row.id for row in stages[1:]]
    approved = verify_files("group-ready")
    if len(approved.dates) == 71:
        note = approved.tables[-1].note
        assert "Thiếu bản chụp tồn ngày 03/12." in note
        assert (
            "Chưa phát hành bảng nhóm ngày 09/12, 08/12, 07/12, 06/12, 05/12, 04/12, 02/12, 01/12."
            in note
        )
    blocked = verify_files("blocked")
    assert not approved.blocked and blocked.blocked
    assert approved.run_id == blocked.run_id and approved.tables == blocked.tables
    assert not db.scalar(text("select count(*) from classification_queue where status='PENDING'"))
    assert dict(
        db.execute(
            text("""SELECT code,status FROM check_result
        WHERE run_id=:r AND code in ('W001','C073')"""),
            {"r": approved.run_id},
        )
        .tuples()
        .all()
    ) == {"C073": "PASS", "W001": "PASS"}
    values = dict(
        db.execute(
            text("""SELECT b.name,sum(s.close_value) FROM v1_stock s
        JOIN branch b ON b.code=s.branch_code WHERE run_id=:r GROUP BY b.name"""),
            {"r": approved.run_id},
        )
        .tuples()
        .all()
    )
    assert values["Đà Nẵng"] == 14456689470
    rows = approved.tables[-1].rows
    assert rows[0].values[0] == sum(values.values()) == 33114461760
    assert {r.label: r.values[0] for r in rows if r.level == 1} == values
    assert len([r for r in rows if r.level == 3]) == 32
    for i, r in enumerate(rows):
        if r.level == 3:
            continue
        children = []
        for child in rows[i + 1 :]:
            if child.level <= r.level:
                break
            if child.level == r.level + 1:
                children.append(child.values[0])
        assert children and sum(v for v in children if v is not None) == r.values[0]
    print("PASS plans, history, V1, exports, groups, BLOCK", values)


if __name__ == "__main__":
    cfg = Settings()
    assert cfg.app_mode == "demo" and cfg.database_url
    url = make_url(cfg.database_url.get_secret_value())
    assert url.database == "thientien_m5" and url.host == "127.0.0.1" and not url.query
    with Session(create_db_engine(cfg)) as session:
        verify(session)
