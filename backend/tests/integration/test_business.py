"""§6-10, 13. Giao dịch thật trong savepoint của PostgreSQL dùng riêng."""

from base64 import b64encode
from datetime import date, timedelta
from io import BytesIO
from typing import Any
from uuid import uuid4

import pytest
from conftest import Platform
from openpyxl import load_workbook
from sqlalchemy import text

from app.modules.quan_tri.business import decisions
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.reports.models import Report
from app.modules.quan_tri.sources.demo import SIZES, DemoSource

pytestmark = pytest.mark.integration
DAY = date(2026, 12, 1)
PLANS = "/api/plans"
RULES = "/api/classification"
PRODUCTS = "/api/products"
REPORT = "/api/reports/ceo"


def seed(p: Platform) -> int:
    result = process(p.db, DAY, DemoSource(2026, {k: 80 for k in SIZES}).day(DAY))
    p.db.commit()
    assert result.status == "PUBLISHED"
    return result.id


def send(p: Platform, url: str, body: dict[str, Any], status: int = 200) -> Any:
    r = p.client.post(url, headers=p.csrf(), json=body)
    assert r.status_code == status, r.text[:150]
    return r.json()


def confirmed(p: Platform, body: dict[str, Any]) -> dict[str, Any]:
    command = {**body, "note": "Đã đối chiếu bộ mẫu", "parent": "Bàn mẫu kiểm thử"}
    preview = send(p, RULES + "/preview", command)
    return {**command, "preview": preview["token"]}


def budget(p: Platform) -> dict[str, Any]:
    grid = p.client.get(PLANS).json()
    return dict(
        month=grid["month"],
        revision=grid["revision"],
        request_id=str(uuid4()),
        changes=[
            {k: v for k, v in r.items() if k not in {"previous", "restriction"}}
            for r in grid["rows"]
            if r["branch"] == "DN" and r["level"] == "BRANCH"
        ],
    )


@pytest.mark.parametrize(
    "user,read,export,plan,edit",
    [
        ("admin.demo", True, True, True, True),
        ("ceo.demo", True, True, True, False),
        ("qlcn.danang.demo", True, True, True, False),
        ("thumua.hoang.demo", True, False, False, False),
        ("sales.demo", True, False, False, False),
        ("nhanvien.demo", False, False, False, False),
    ],
)
def test_scopes(
    platform_db: Platform, user: str, read: bool, export: bool, plan: bool, edit: bool
) -> None:
    p = platform_db
    run = seed(p)
    assert p.login(user) == 200
    c = p.client
    assert c.get(PLANS).status_code == (200 if plan else 403)
    assert c.get(PLANS + "/history", params={"month": str(DAY)}).status_code == (
        200 if edit else 403
    )
    for path in ("", "/settings"):
        assert c.get(RULES + path).status_code == (200 if edit else 403)
    if not edit:
        send(
            p, RULES, dict(run=run, request_id=str(uuid4()), item=1, group="G1", scope="code"), 403
        )
        send(
            p,
            PLANS,
            dict(
                month=str(DAY),
                revision="old",
                request_id=str(uuid4()),
                changes=[dict(branch="DN", level="BRANCH", segment="BUY_NEW", name="", amount="0")],
            ),
            403,
        )
    r = c.get(PRODUCTS)
    assert r.status_code == (200 if read else 403)
    assert c.get(PRODUCTS + "/export?kiot=DN_CU").status_code == (200 if export else 403)
    if not read:
        return
    data = r.json()
    assert data["count"] > 0
    row = data["rows"][0]
    detail = c.get(
        PRODUCTS + "/detail", params=dict(run=run, day=str(DAY), kiot=row["kiot"], code=row["code"])
    )
    assert detail.status_code == 200
    if user == "sales.demo":
        assert "total" not in data and "COST_MISSING" not in r.text
        assert not {"cost", "margin", "value"}.intersection(detail.json()["item"])
        assert all("cost" not in item for item in data["rows"])
        assert c.get(PRODUCTS + "?min_cost=0").status_code == 403
        assert c.get(PRODUCTS + "/export?quality=true").status_code == 403
    if user == "thumua.hoang.demo":
        assert all(r["buyer"] == "Hoàng" for r in data["rows"])
        assert c.get(PRODUCTS + "?buyer=Sơn").json()["count"] == 0
    if user == "qlcn.danang.demo":
        assert c.get(PRODUCTS + "?branch=HN").json()["count"] == 0
        assert (
            c.get(
                PRODUCTS + "/detail",
                params=dict(run=run, day=str(DAY), kiot="HN", code=row["code"]),
            ).status_code
            == 404
        )
        assert list(c.get(PLANS).json()["branches"]) == ["DN"]


def test_catalog_sql_totals(platform_db: Platform) -> None:
    p = platform_db
    run = seed(p)
    assert p.login("ceo.demo") == 200
    data = p.client.get(PRODUCTS + "?size=30").json()
    assert len(data["rows"]) == 30
    product = p.client.get(PRODUCTS + "?kiot=DN_CU&q=a16018xv0").json()["rows"][0]
    assert product["code"] == "A16018xv0"
    view = p.client.get(
        PRODUCTS + "/detail", params=dict(day=str(DAY), run=run, kiot="DN_CU", code=product["code"])
    ).json()
    assert view["history"][0]["quantity"] == product["quantity"]
    assert view["history"][0]["amount"] == product["value"]
    assert int(data["total"]) == p.db.scalar(
        text("select sum(close_value) from v1_stock where run_id=:r"), {"r": run}
    )
    # Kiểm cả chi nhánh một Kiot và chi nhánh gộp hai Kiot sau khi ghép nguồn.
    for branch in ("HN", "DN"):
        filtered = p.client.get(PRODUCTS, params={"branch": branch}).json()
        assert filtered["rows"] and all(r["branch"] == branch for r in filtered["rows"])
        assert int(filtered["total"]) == p.db.scalar(
            text("select sum(close_value) from v1_stock where run_id=:r and branch_code=:b"),
            {"r": run, "b": branch},
        )
    q = p.client.get(PRODUCTS + "?quality=true&photo=false").json()
    assert q["counts"]["NO_IMAGE"] == q["count"] > 0
    assert all(not r["image"] for r in q["rows"])
    assert p.client.get(PRODUCTS + "?start=2026-12-10&end=2026-12-09").status_code == 422
    assert p.client.get(PRODUCTS + "?q=Ghe").json() == p.client.get(PRODUCTS + "?q=ghế").json()
    assert p.client.get(PRODUCTS + "?q=Ghe").json()["count"] > 0
    page = p.client.get(PRODUCTS + "?kiot=DN_CU&stocked=true&max_price=9000000").json()
    file = p.client.get(PRODUCTS + "/export?kiot=DN_CU&stocked=true&max_price=9000000")
    export = load_workbook(BytesIO(file.content), read_only=True)
    assert "DỮ LIỆU GIẢ LẬP" in export.sheetnames[0]
    values = list(export.worksheets[0].values)
    assert len(values) - 1 == page["count"] > 0
    assert all(r[-1] == run for r in values[1:])
    negative = p.client.get(PRODUCTS + "?negative=true").json()
    assert all(int(row["quantity"]) < 0 for row in negative["rows"])
    assert negative["count"] == p.db.scalar(
        text(
            "select count(*) from (select kiot_code,product_code from src_stock_line "
            "where run_id=:r group by 1,2 having sum(close_qty)<0) n"
        ),
        {"r": run},
    )
    assert sum(int(str(r[14])) for r in values[1:]) == int(page["total"])
    assert p.client.get(PRODUCTS + "?run=0").status_code == 409


def test_plan_versions_and_import(platform_db: Platform) -> None:
    p = platform_db
    run = seed(p)
    c = p.client
    assert p.login("admin.demo") == 200
    body = budget(p)
    locked = next(r for r in c.get(PLANS).json()["rows"] if r["restriction"])
    forbidden = {k: v for k, v in locked.items() if k not in ("restriction", "previous")}
    send(p, PLANS, {**body, "changes": [{**forbidden, "amount": "1"}]}, 422)
    stale = budget(p)
    for i, row in enumerate(body["changes"]):
        row["amount"] = str(i * 10**12)
    assert c.post(PLANS, json=body).status_code == 403
    receipt = send(p, PLANS, body)
    assert send(p, PLANS + "/receipt", body) == {**receipt, "repeated": True}
    assert send(p, PLANS, body) == {**receipt, "repeated": True}
    send(p, PLANS, stale, 409)
    send(p, PLANS, {**body, "changes": body["changes"][:1]}, 409)
    history = c.get(PLANS + "/history?month=2026-12-01").json()
    assert len(history) == 4 and all(r["before"] is None for r in history)
    assert {r["amount"] for r in history} == {
        "0",
        "1000000000000",
        "2000000000000",
        "3000000000000",
    }

    def report() -> Report:
        return Report.model_validate(c.get(REPORT + "?branch=DN").json())

    assert report().progress[0].completed.plan is None
    result = send(p, REPORT, dict(action="rerun", day=str(DAY), run_id=run))
    assert result["status"] == "PUBLISHED"
    assert report().progress[0].completed.plan == 5000000000000
    assert (
        p.db.scalar(
            text("select count(*) from report_snapshot_part where section='plan' and run_id=:id"),
            {"id": run},
        )
        == 0
    )
    entries = c.get(PLANS + "?month=2027-01-01").json()["rows"]
    assert sum(r["previous"] is not None for r in entries) == 4
    assert c.get(PLANS + "?month=2026-11-02").status_code == 422
    sample = c.get(PLANS + "/template?month=2026-12-01")
    book = load_workbook(BytesIO(sample.content))
    assert "DỮ LIỆU GIẢ LẬP" in book.sheetnames[0]
    sheet = book.worksheets[0]
    samples: list[tuple[str | int | float, int]] = [
        ("999.999.999.999.999.999", 200),
        ("=2+3", 422),
        (999999999999999, 200),
        (1000000000000000, 422),
        ("9007199254740993", 200),
        ("12345678901234567", 200),
        (-1, 422),
        ("1.1", 422),
        (1.234, 422),
        (True, 422),
    ]
    for raw, status in samples:
        sheet["E3"] = raw
        stream = BytesIO()
        book.save(stream)
        response = send(
            p,
            PLANS + "/preview",
            dict(
                month=str(DAY),
                revision=budget(p)["revision"],
                content=b64encode(stream.getvalue()).decode(),
            ),
            status,
        )
        if status == 200:
            assert response[0]["amount"] == str(raw).replace(".", "")
    clear = budget(p)
    clear["changes"][0]["amount"] = None
    send(p, PLANS, clear)
    assert budget(p)["changes"][0]["amount"] is None
    assert len(c.get(PLANS + "/history?month=2026-12-01").json()) == 5
    published = report()
    sources = DemoSource(2026, {k: 80 for k in SIZES}).day(DAY)
    incomplete = [b for b in sources if b.kiot_code != "DN_CU"]
    assert process(p.db, DAY, incomplete).status == "BLOCKED"
    p.db.commit()
    fallback = report()
    assert fallback.blocked and fallback.run_id == published.run_id
    assert fallback.progress == published.progress and fallback.tables == published.tables


def test_invalid_plans_atomic(platform_db: Platform) -> None:
    p = platform_db
    seed(p)
    assert p.login("admin.demo") == 200
    body = budget(p)
    for amount in [1, 1.3, "1e3", "1,2", "-5", "9999999999999999999", "\uff11\uff12", ""]:
        body["changes"][-1]["amount"] = amount
        send(p, PLANS, body, 422)
    body["changes"][-1]["amount"] = "100"
    send(p, PLANS, {**body, "changes": body["changes"] * 2}, 422)
    body["changes"][-1]["name"] = "Không tồn tại"
    send(p, PLANS, body, 422)
    assert not p.db.scalar(text("select count(*) from plan_change_log"))
    assert not p.db.scalar(text("select count(*) from plan_month"))


def test_learn_revise_disable_rollback(
    platform_db: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = platform_db
    start = seed(p)
    assert p.login("admin.demo") == 200

    def state() -> Any:
        return p.client.get(RULES).json()

    a = state()
    item = max(a["pending"], key=lambda x: x["size"])
    assert item["size"] > 1
    cmd = dict(run=start, request_id=str(uuid4()), scope="family", group="G1", item=item["id"])
    send(p, RULES, {**cmd, "group": "G5"}, 422)
    send(p, RULES, {**cmd, "group": "G4"}, 422)
    send(p, RULES, {**cmd, "scope": "keyword", "keyword": "không có"}, 422)
    send(p, RULES, cmd, 422)
    send(p, RULES + "/preview", {**cmd, "scope": "keyword", "keyword": "không có"}, 422)
    raw = send(p, RULES + "/preview", cmd)
    keyword = send(p, RULES + "/preview", {**cmd, "scope": "keyword", "keyword": "phụ kiện"})
    assert keyword["matched"] >= raw["matched"]
    assert keyword["scope"]["pattern"] == "phu kien"
    assert raw["resolved"] == item["size"] and raw["matched"] >= raw["resolved"]
    assert raw["accessories"] and raw["locations"] and raw["examples"]
    send(p, RULES, {**cmd, "preview": raw["token"]}, 422)
    reason = {**cmd, "note": "Thử nghiệm"}
    send(p, RULES, {**reason, "preview": send(p, RULES + "/preview", reason)["token"]}, 422)
    cmd = confirmed(p, cmd)
    send(p, RULES, {**cmd, "group": "G2"}, 409)
    assert send(p, RULES + "/receipt", cmd) is None
    from app.modules.quan_tri.pipeline.publish import Result

    with monkeypatch.context() as patch:
        patch.setattr(decisions, "rerun", lambda *_: Result(0, "BLOCKED", {"C022"}))
        send(p, RULES, cmd, 409)
    assert state() == a

    # Mô phỏng mất phạm vi ngay sau bước phát hành, trước biên nhận.
    from app.modules.quan_tri.reports.jobs import rerun as original

    def revoked(*args: Any) -> Result:
        result = original(*args)
        args[0].execute(text("update app_user set status='locked' where username='admin.demo'"))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(decisions, "rerun", revoked)
        send(p, RULES, cmd, 403)
    assert state() == a

    # Phát hành đã chạy, nhưng chưa ghi được biên nhận. Hoàn tác cả lô.
    def interrupt(*args: Any) -> None:
        raise RuntimeError("Ngắt trước khi ghi biên nhận")

    with monkeypatch.context() as patch:
        patch.setattr(decisions, "record", interrupt)
        send(p, RULES, cmd, 500)
    assert state() == a
    assert not p.db.scalar(text("SELECT count(*) FROM business_change"))
    assert p.db.scalar(text("SELECT count(*) FROM report_run")) == 1
    assert not p.db.scalar(text("SELECT count(*) FROM product_group_rule"))
    assert not p.db.scalar(
        text("SELECT count(*) FROM product_classification WHERE rule_version > 1")
    )
    receipt = send(p, RULES, cmd)
    assert send(p, RULES + "/receipt", cmd) == {**receipt, "repeated": True}
    assert send(p, RULES, cmd)["repeated"]
    send(p, RULES, {**cmd, "request_id": str(uuid4())}, 409)
    b = state()
    assert b["total"] == a["total"] - item["size"]
    assert b["version"] > a["version"] and b["run"] == receipt["run"]
    assert (
        p.db.scalar(
            text(
                "select count(*) from classification_queue where status='RESOLVED' "
                "and decided_by is not null"
            )
        )
        == item["size"]
    )
    adapter = DemoSource(2026, {k: 80 for k in SIZES})
    later = DAY + timedelta(days=1)
    assert process(p.db, later, adapter.day(later)).status == "PUBLISHED"
    p.db.commit()
    assert state()["total"] == b["total"]
    rule = b["rules"][0]["id"]
    send(
        p,
        RULES,
        confirmed(p, dict(run=state()["run"], rule=rule, group="G2", request_id=str(uuid4()))),
    )
    revised = state()
    assert revised["rules"][0]["group_code"] == "G2" and not revised["rules"][1]["active"]
    send(
        p,
        RULES,
        confirmed(
            p,
            dict(
                run=revised["run"],
                rule=revised["rules"][0]["id"],
                group=None,
                request_id=str(uuid4()),
            ),
        ),
    )
    assert state()["total"] == a["total"]
    assert (
        p.db.scalar(text("select status from report_run where id=:i"), {"i": start}) == "SUPERSEDED"
    )


def test_settings(platform_db: Platform) -> None:
    p = platform_db
    adapter = DemoSource(2026, {k: 80 for k in SIZES})
    day = date(2026, 12, 10)
    result = process(p.db, day, adapter.day(day))
    assert result.status == "PUBLISHED"
    run = result.id
    p.db.commit()
    assert p.login("admin.demo") == 200
    reply = send(
        p, RULES, dict(run=run, branch="DN", prefix="ZZ", name="Người mẫu", request_id=str(uuid4()))
    )
    opts = p.client.get(RULES + "/settings").json()
    assert opts["prefixes"]["DN"]["ZZ"] == "Người mẫu"
    partner = next(r for r in opts["partners"] if r["kiot"] == "DN_CU" and r["kind"] == "CUSTOMER")
    body = dict(
        run=reply["run"],
        kiot=partner["kiot"],
        kind=partner["kind"],
        code=partner["code"],
        request_id=str(uuid4()),
    )
    send(p, RULES, {**body, "branch": "DN"}, 422)
    send(p, RULES, {**body, "branch": "QN"})
    assert (
        p.db.scalar(text("select count(*) from internal_partner where confirmed_at is not null"))
        == 1
    )


def test_semantic_conflict_recovery(platform_db: Platform) -> None:
    p = platform_db
    rule = p.db.scalar(
        text("""INSERT INTO product_group_rule
        (scope,pattern,group_code,priority,active,created_by)
        SELECT 'code','H190625','G2',50,true,id FROM app_user
        WHERE username='admin.demo' RETURNING id""")
    )
    run = seed(p)
    assert p.login("admin.demo") == 200
    queue = p.client.get(RULES + "?reason=C073").json()
    assert queue["matches"] and queue["pending"][0]["reason"] == "C073"
    before = p.client.get(REPORT).json()
    assert {"W001", "C073"} <= {i["code"] for i in before["issues"]}
    result = send(
        p, RULES, confirmed(p, dict(run=run, request_id=str(uuid4()), rule=rule, group="G1"))
    )
    after = p.client.get(REPORT).json()
    assert after["run_id"] == result["run"]
    assert "W001" in {i["code"] for i in after["issues"]}
    assert "C073" not in {i["code"] for i in after["issues"]}
    assert after["progress"] == before["progress"]
    assert p.client.get(RULES + "?reason=C073").json()["matches"] == 0


def test_write_interrupted(platform_db: Platform) -> None:
    from sqlalchemy import event

    p = platform_db
    seed(p)
    assert p.login("admin.demo") == 200
    body = budget(p)
    body["changes"][0]["amount"] = "999999999999999999"
    connection = p.db.connection()

    def fail(_conn: Any, _cursor: Any, sql: str, *_: Any) -> None:
        if "INSERT INTO plan_month" in sql:
            raise RuntimeError("Ngắt sau khi ghi lịch sử")

    event.listen(connection, "before_cursor_execute", fail)
    try:
        send(p, PLANS, body, 500)
    finally:
        event.remove(connection, "before_cursor_execute", fail)
    assert not p.db.scalar(text("select count(*) from business_change"))
    assert not p.db.scalar(text("select count(*) from plan_change_log"))
    assert not p.db.scalar(text("select count(*) from plan_month"))
    assert not send(p, PLANS, body)["repeated"]
    assert budget(p)["changes"][0]["amount"] == "999999999999999999"


def test_cross_batch_catalog_and_kiot_boundary(platform_db: Platform) -> None:
    from app.modules.quan_tri.classification.repository import load_engine, save_catalog
    from app.modules.quan_tri.rules.models import RuleLine

    db = platform_db.db
    rule = db.scalar(
        text("""INSERT INTO product_group_rule
        (scope,kiot_code,pattern,group_code,priority,active,created_by)
        SELECT 'code','DN_CU','NK2','G1',0,true,id FROM app_user
        WHERE username='admin.demo' RETURNING id""")
    )
    engine = load_engine(db, DAY)
    items = [
        RuleLine(kiot="DN_CU", code=f"H190625TT{i}", name="Ghế", source="PRODUCT")
        for i in range(999)
    ]
    for k in ["DN_CU", "HN"]:
        items.append(RuleLine(kiot=k, code="NK2", name="Phụ kiện", source="PRODUCT"))
    for _ in range(2):
        catalog = save_catalog(db, engine, items)
        records = db.scalars(
            text("""SELECT to_jsonb(p) - 'updated_at' - 'created_at' - 'classified_at'
            FROM product_classification p""")
        ).all()
        expected = {
            (k, code): entry.result.model_dump(
                mode="json",
                exclude={
                    "branch_code",
                    "seller_name",
                    "status",
                    "blocks",
                    "is_service",
                    "family_key",
                },
            )
            for (k, code), entry in catalog.items()
        }
        assert {(r.pop("kiot_code"), r.pop("product_code")): r for r in records} == expected
    assert db.scalar(text("SELECT count(*) FROM product_classification")) == 1001
    rows = db.execute(
        text("""SELECT kiot_code,product_group,product_group_rule_id,warnings
        FROM product_classification WHERE product_code='NK2' ORDER BY kiot_code""")
    ).all()
    assert rows[0][:3] == ("DN_CU", "G1", rule)
    assert rows[1][:3] == ("HN", "PENDING", None)
    assert "PRODUCT_GROUP_PENDING" in rows[1].warnings
    assert (
        db.scalar(
            text("""SELECT count(*) FROM product_classification WHERE
        import_date='2025-06-19' AND buyer_name='Hoàng' AND product_group='G1'""")
        )
        == 999
    )
