from datetime import date, timedelta
from io import BytesIO

import pytest
from conftest import Platform
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import text

from app.modules.quan_tri.checks.registry import Gate
from app.modules.quan_tri.pipeline.publish import publish
from app.modules.quan_tri.pipeline.run import process, stage
from app.modules.quan_tri.reports.export_excel import excel
from app.modules.quan_tri.reports.jobs import rerun
from app.modules.quan_tri.reports.models import Report
from app.modules.quan_tri.reports.snapshot import Part, reconcile
from app.modules.quan_tri.sources.demo import SIZES, DemoSource

pytestmark = pytest.mark.integration
DAY = date(2026, 12, 1)
URL = "/api/reports/ceo"


def source() -> DemoSource:
    return DemoSource(2026, {k: 80 for k in SIZES})


def test_not_double_count_and_history(platform_db: Platform) -> None:
    p = platform_db
    db = p.db
    assert p.login("ceo.demo") == 200
    assert p.client.get(URL).status_code == 404
    adapter = source()
    for n in range(3):
        d = DAY + timedelta(days=n)
        run = process(db, d, adapter.day(d))
        assert run.status == "PUBLISHED"
    db.commit()
    r = Report.model_validate(p.client.get(URL).json())
    assert r.data_date == d and r.run_id == run.id
    assert r.tables[5].rows[0].values[0] is None
    total = db.scalar(
        text("SELECT sum(amount) FROM v1_sale WHERE run_id=:run AND NOT is_internal"),
        {"run": run.id},
    )
    assert total == r.progress[0].forecast.actual
    assert db.scalar(text("SELECT sum(amount) FROM v1_sale WHERE NOT is_internal")) != total
    first = p.client.get(URL, params={"day": DAY.isoformat()}).json()
    assert first["data_date"] == DAY.isoformat()
    assert (
        first["tables"][5]["rows"][0]["values"][0]
        == r.model_dump(mode="json")["tables"][5]["rows"][0]["values"][2]
    )
    assert r.tables[-1].rows == []
    assert "W001" in r.warnings[0]
    assert "C073" not in r.tables[-1].note and "W001" in r.tables[-1].note
    for table, caption in zip(
        r.tables[5:7], ("Nhãn năm · Hàng mới", "Không tách người thu mua"), strict=True
    ):
        assert any(
            row.label == "Hàng mới" and row.level == 2 and not row.caption for row in table.rows
        )
        assert any(
            row.label == "Hàng mới" and row.level == 3 and row.caption == caption
            for row in table.rows
        )
    assert "Đồ gia dụng" in {row.label for row in r.tables[1].rows}
    assert "Không xác định" in {row.label for row in r.tables[5].rows}
    assert p.client.get(URL, params={"day": "2025-12-01"}).status_code == 404


@pytest.mark.parametrize("delta", [1, -1])
def test_one_dong_preserves_views_and_exports(platform_db: Platform, delta: int) -> None:
    p = platform_db
    db = p.db
    bundles = source().day(DAY)
    good = process(db, DAY, bundles)
    db.commit()
    assert p.login("admin.demo") == 200
    before = p.client.get(URL).json()
    draft = stage(db, DAY, bundles)
    db.execute(
        text("""UPDATE v1_sale SET amount=amount+:delta WHERE ctid=(
        SELECT ctid FROM v1_sale WHERE run_id=:id AND NOT is_internal LIMIT 1)"""),
        {"id": draft.id, "delta": delta},
    )
    failed = publish(db, draft)
    db.commit()
    assert failed.status == "BLOCKED"
    after = p.client.get(URL).json()
    assert after["run_id"] == good.id
    assert after["tables"] == before["tables"] and "C015" in after["blocked"][0]
    assert "C022" in p.client.get("/api/reports/notice").json()["failures"][0]
    for suffix in ("", "/xlsx", "/pdf", "/print"):
        assert (
            p.client.get(URL + suffix, params={"day": str(DAY), "run_id": failed.id}).status_code
            == 404
        )
    command = {"day": str(DAY), "run_id": good.id, "action": "rerun"}
    rejected = p.client.post(URL, json=command | {"action": "accept"}, headers=p.csrf())
    assert rejected.status_code == 409
    assert p.client.post(URL, json=command).status_code == 403
    result = p.client.post(URL, json=command, headers=p.csrf()).json()
    assert result["status"] == "PUBLISHED"
    assert result["run_id"] != good.id and not p.client.get(URL).json()["blocked"]
    assert p.client.get(URL, params={"run_id": good.id}).status_code == 404
    command.update(run_id=result["run_id"], action="accept")
    assert p.client.post(URL, json=command, headers=p.csrf()).json()["status"] == "PUBLISHED"


def test_missing_buyer_blocks_even_when_other_branches_are_complete(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = source().day(DAY)
    good = process(db, DAY, bundles)
    draft = stage(db, DAY, bundles)
    lost = db.execute(
        text("""DELETE FROM v1_purchase WHERE run_id=:i AND kiot_code='DN_CU'
        AND buyer_name='Hoàng' RETURNING net_value"""),
        {"i": draft.id},
    ).all()
    assert lost
    bad = publish(db, draft)
    db.commit()
    assert bad.status == "BLOCKED" and {"C003", "C016", "C017", "C022"} <= bad.failed
    assert platform_db.login("ceo.demo") == 200
    assert platform_db.client.get(URL).json()["run_id"] == good.id


def test_historical_rerun_does_not_replace_latest_notice(platform_db: Platform) -> None:
    db = platform_db.db
    adapter = source()
    first = process(db, DAY, adapter.day(DAY))
    tomorrow = DAY + timedelta(days=1)
    latest = process(db, tomorrow, adapter.day(tomorrow))
    assert rerun(db, DAY, first.id).status == "PUBLISHED"
    db.commit()
    assert platform_db.login("ceo.demo") == 200
    notice = platform_db.client.get("/api/reports/notice")
    assert notice.json()["date"] == str(tomorrow)
    assert "no-store" in notice.headers["cache-control"]
    assert platform_db.client.get(URL).json()["run_id"] == latest.id


@pytest.mark.parametrize(
    ("account", "allowed"),
    [
        ("ceo.demo", True),
        ("admin.demo", True),
        ("qlcn.danang.demo", True),
        ("nhanvien.demo", False),
        ("sales.demo", False),
        ("thumua.hoang.demo", False),
    ],
)
def test_scope_and_files(platform_db: Platform, account: str, allowed: bool) -> None:
    p = platform_db
    run = process(p.db, DAY, source().day(DAY))
    p.db.commit()
    assert p.login(account) == 200
    params = {"day": str(DAY), "run_id": str(run.id)}
    for suffix in ("", "/print", "/xlsx", "/pdf"):
        resp = p.client.get(URL + suffix, params=params)
        assert resp.status_code == (200 if allowed else 403)
        if not allowed:
            continue
        assert "no-store" in resp.headers["cache-control"]
        if suffix == "/pdf":
            content = " ".join(
                page.extract_text() for page in PdfReader(BytesIO(resp.content)).pages
            )
            assert "DỮ LIỆU GIẢ LẬP" in content
        elif suffix == "/xlsx":
            book = load_workbook(BytesIO(resp.content), read_only=True)
            content = str([tuple(sheet.values) for sheet in book])
            assert len(book.sheetnames) == 9
        else:
            content = resp.text
        if account == "qlcn.danang.demo":
            assert (
                "Đà Nẵng" in content and "Hà Nội" not in content and "Tổng công ty" not in content
            )
            assert p.client.get(URL + suffix, params=params | {"branch": "HN"}).status_code == 403
    if account != "admin.demo":
        assert (
            p.client.post(URL, json=params | {"action": "accept"}, headers=p.csrf()).status_code
            == 403
        )


def test_custom_flags_and_excel_text(platform_db: Platform) -> None:
    db = platform_db.db
    process(db, DAY, source().day(DAY))
    db.execute(
        text("""UPDATE user_scope SET flags=flags-'see_plan'-'see_margin'-'export_data',
        kiot_codes=ARRAY['DN_CU']
        WHERE user_id=(SELECT id FROM app_user WHERE username='ceo.demo')""")
    )
    db.commit()
    assert platform_db.login("ceo.demo") == 200
    r = Report.model_validate(platform_db.client.get(URL).json())
    assert r.sources == ["DN_CU · demo"]
    assert all(p.completed.plan is None for p in r.progress)
    assert not r.allocations and not any(i.code == "§10" for i in r.issues)
    assert all(c.title != "LNG" for c in r.tables[1].columns)
    assert not r.can_export
    for kind in ("print", "xlsx", "pdf"):
        assert (
            platform_db.client.get(
                URL + "/" + kind, params={"run_id": r.run_id, "day": str(DAY)}
            ).status_code
            == 403
        )
    r.tables[0].rows[0].label = "=1+1"
    sheet = load_workbook(BytesIO(excel(r)))["I. Mua bán"]
    assert sheet["A6"].value == "=1+1" and sheet["A6"].data_type == "s"


def test_gate_checks_actual_multivariate_cells(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = source().day(DAY)
    draft = stage(db, DAY, bundles)
    publish(db, draft)
    parts = {
        row[0]: Part.model_validate(row[1])
        for row in db.execute(
            text("SELECT kiot_code,payload FROM report_snapshot_part WHERE section='detail'")
        )
    }
    gate = Gate(payload={"internal_purchase_in_thu_mua": False})
    assert draft.output
    reconcile(parts, draft.output, gate)
    assert not gate.failed
    buys = parts["DN_CU"].purchases
    for buyer, year, delta in (
        ("Hoàng", "2025", 1),
        ("Hùng", "2025", -1),
        ("Hoàng", "2026", -1),
        ("Hùng", "2026", 1),
    ):
        i = next(i for i, r in enumerate(buys) if r.buyer == buyer and r.year == year)
        buys[i] = buys[i]._replace(net=buys[i].net + delta)
    reconcile(parts, draft.output, gate)
    assert gate.errors["C016"] == 4 and gate.errors["C022"] > 0
    assert not gate.errors["C017"]


def test_missing_source_worker(platform_db: Platform) -> None:
    assert "W003" in rerun(platform_db.db, DAY).failed


def test_group_block_and_warnings(platform_db: Platform) -> None:
    p = platform_db
    bundles = source().day(DAY)
    p.db.execute(
        text("""INSERT INTO product_group_rule
        (scope,pattern,group_code,priority,active,created_by)
        SELECT 'code','H190625','G2',50,true,id FROM app_user WHERE username='admin.demo'""")
    )
    bundles[0] = bundles[0].model_copy(update={"returns_complete": False, "stale": True})
    result = process(p.db, DAY, bundles)
    p.db.commit()
    assert result.status == "PUBLISHED"
    assert p.login("ceo.demo") == 200
    r = Report.model_validate(p.client.get(URL).json())
    assert all(
        any(code in warning for warning in r.warnings) for code in ["C073", "W001", "W002", "W003"]
    )
    assert not r.tables[-1].rows and r.tables[-2].rows[0].values[0] is not None
    assert {"W001", "W002", "W003", "C073"} <= {i.code for i in r.issues}
    assert "C073" in r.tables[-1].note and "W001" in r.tables[-1].note
    assert "Xung đột" in r.tables[-1].note


def test_published_plan_and_rule_history(platform_db: Platform) -> None:
    db = platform_db.db
    db.execute(
        text("""INSERT INTO plan_month(month,level,branch_code,segment,key_name,amount)
        VALUES ('2026-12-01','BRANCH','DN','SALE_NEW','',100),
               ('2026-12-01','BRANCH','DN','SALE_OLD','',200)""")
    )
    first = process(db, DAY, source().day(DAY))
    db.execute(text("UPDATE plan_month SET amount=500"))
    db.commit()
    assert platform_db.login("qlcn.danang.demo") == 200
    r = Report.model_validate(platform_db.client.get(URL).json())
    assert r.progress[0].completed.plan == 300
    assert rerun(db, DAY, first.id).status == "PUBLISHED"
    db.commit()
    latest = Report.model_validate(platform_db.client.get(URL).json())
    assert latest.progress[0].completed.plan == 1000
    assert latest.progress[0].completed.actual == r.progress[0].completed.actual


def test_daily_source_and_alert(platform_db: Platform) -> None:
    from app.worker import publish_yesterday

    db = platform_db.db
    adapter = source()
    result = publish_yesterday(db, DAY + timedelta(days=1), {"demo": adapter})
    assert result and result.status == "PUBLISHED"
    db.commit()
    assert platform_db.login("admin.demo") == 200
    assert platform_db.client.get("/api/reports/notice").json()["date"] == str(DAY)
    failed = publish_yesterday(db, DAY + timedelta(days=2), {})
    assert failed and failed.status == "BLOCKED"
    db.commit()
    assert "W003" in platform_db.client.get("/api/reports/notice").json()["failures"][0]
    assert platform_db.client.get(URL).json()["run_id"] == result.id
