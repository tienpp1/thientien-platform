"""M4.1. Kiểm tra bảng tồn sau khi hai họ phụ kiện giả lập đã có quyết định R58."""

import json
from os import getenv
from pathlib import Path
from sys import argv

from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.demo.generator import initialize
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.reports.models import Report
from app.modules.quan_tri.rules.models import GROUP_NAMES
from app.modules.quan_tri.sources.demo import END, DemoSource

ROOT = Path(__file__).resolve().parents[2] / "data/m6/final/regression/exports"


def prepare(db: Session, cfg: Settings) -> None:
    if db.scalar(text("SELECT count(*) FROM report_run")):
        raise SystemExit("Chỉ chuẩn bị database kiểm thử trống.")
    initialize(db, cfg)
    # Giả định riêng của fixture: hai họ này đã được xác nhận là phụ kiện nội thất.
    db.execute(
        text("""INSERT INTO product_group_rule
        (scope,pattern,group_code,priority,active,created_by)
        SELECT 'family',name,'G1',50,true,id FROM app_user
        CROSS JOIN (VALUES ('Phụ kiện'),('Phụ kiện rời')) AS fixture(name)
        WHERE username='admin.demo'""")
    )
    run = process(db, END, DemoSource(2026).day(END))
    assert run.status == "PUBLISHED"
    checks = db.execute(
        text("""SELECT code,status FROM check_result
                     WHERE run_id=:i AND code IN ('W001','C073')"""),
        {"i": run.id},
    )
    assert dict(checks.tuples().all()) == {"W001": "PASS", "C073": "PASS"}
    print("PASS W001 C073", run.id)


def verify(db: Session, key: str) -> None:
    prefix = ROOT / key
    data = Report.model_validate_json(prefix.with_suffix(".json").read_text())
    assert data.blocked and data.data_date == END
    for table in data.tables[-3:]:
        assert "Chưa có bản phát hành trong kỳ" in table.note
        assert "Thiếu bản chụp tồn" not in table.note
    assert data.run_id == db.scalar(text("SELECT id FROM report_run WHERE status='PUBLISHED'"))
    branch_names = dict(db.execute(text("SELECT code,name FROM branch")).tuples().all())
    if key == "group-dn":
        branch_names = {"DN": branch_names["DN"]}
    assert data.branches == branch_names
    values = {
        (b, k, g): amount
        for b, k, g, amount in db.execute(
            text("""
        SELECT branch_code,cu_moi,product_group,sum(close_value)
        FROM v1_stock WHERE run_id=:id GROUP BY 1,2,3"""),
            {"id": data.run_id},
        )
        if b in branch_names
    }
    assert all(g != "PENDING" for b, k, g in values)
    rows = data.tables[-1].rows
    assert rows and rows[0].values[0] == sum(values.values()) == data.tables[-3].rows[0].values[0]
    sheet = load_workbook(prefix.with_suffix(".xlsx")).worksheets[-1]
    cells = list(sheet.values)[-len(rows) :]
    pages = PdfReader(prefix.with_suffix(".pdf")).pages
    pdf = " ".join(p.extract_text() for p in pages if data.tables[-1].title in p.extract_text())
    paper = PdfReader(ROOT / (key + "-print.pdf"))
    printed = " ".join(" ".join(p.extract_text() for p in paper.pages).split())
    assert "Báo cáo mới chưa thể phát hành" in printed and "Chưa có kế hoạch" in printed
    assert data.tables[-1].title in printed
    ui = json.loads((ROOT / (key + "-ui.json")).read_text())
    assert len(ui) == len(rows)
    seen = set()
    branch = "DN"
    kind = ""
    groups = {name: code for code, name in GROUP_NAMES.items() if code != "PENDING"}
    for i, row in enumerate(rows):
        if row.level == 1:
            branch = next(b for b, n in branch_names.items() if n == row.label)
        if row.level == 2:
            kind = {"Hàng mới": "NEW", "Hàng cũ": "OLD"}[row.label]
        if row.level == 3:
            code = groups[row.label]
            assert (branch, kind, code) not in seen
            seen.add((branch, kind, code))
            assert row.values[0] == values.get((branch, kind, code), 0)
        else:
            assert row.values[0] == sum(
                v
                for (b, k, _), v in values.items()
                if (row.level == 0 or b == branch) and (row.level < 2 or k == kind)
            )
        money = f"{row.values[0]:,}".replace(",", ".")
        assert ui[i] == [row.label, money + " đ"]
        assert cells[i][:2] == (row.label, row.values[0])
        assert money in printed and row.label in printed
        assert money in pdf and row.label in " ".join(pdf.split())
    assert len(seen) == len(branch_names) * 2 * 4
    if key == "group-dn":
        for n in ("Hà Nội", "Quy Nhơn", "Hồ Chí Minh", "Tổng công ty"):
            assert n not in pdf and n not in str(cells) and n not in printed
    print(key, "PASS", len(rows), "rows", rows[0].values[0])


if __name__ == "__main__":
    config = Settings()
    if config.app_mode != "demo" or getenv("M4_DISPOSABLE") != "1" or not config.database_url:
        raise SystemExit("Chỉ dùng cho thử nghiệm.")
    url = make_url(config.database_url.get_secret_value())
    if url.host != "127.0.0.1" or url.database != "thientien_e2e" or url.query:
        raise SystemExit("Cần database cách ly thientien_e2e trên loopback.")
    engine = create_db_engine(config)
    assert engine
    with Session(engine) as session, session.begin():
        if argv[1:] == ["prepare"]:
            prepare(session, config)
        elif argv[1:] == ["verify"]:
            for case in ("group-ready", "group-dn"):
                verify(session, case)
        else:
            raise SystemExit("Cần prepare hoặc verify.")
