"""§5. Immutable plans, revisions, recipient permissions and month bindings."""

from io import BytesIO
from typing import Any
from uuid import uuid4

import pytest
from conftest import Platform
from openpyxl import load_workbook
from pypdf import PdfReader

pytestmark = pytest.mark.integration
BASE = "/api/executive/"


def post(p: Platform, path: str, expected: int = 200, **body: Any) -> Any:
    body.setdefault("request_id", str(uuid4()))
    res = p.client.post(BASE + path, headers=p.csrf(), json=body)
    assert res.status_code == expected, res.text[:140]
    return res.json()


def test_revisions_and_month_link(platform_db: Platform) -> None:
    p = platform_db
    assert p.login("admin.demo") == 200

    def book() -> Any:
        return p.client.get(BASE + "years?year=2096").json()

    blank = book()["blank"]
    req = dict(
        year=2096,
        months=list(range(1, 13)),
        original=blank,
        edits=[dict(field="sale", value=222222222223, basis=True)],
    )
    response = p.client.post(BASE + "preview", json=req, headers=p.csrf())
    assert response.status_code == 200
    plan = response.json()
    assert sum(sum(r[:2]) for r in plan["cells"]) == 222222222223
    save: dict[str, Any] = dict(
        year=2096,
        months=req["months"],
        plan=plan,
        name="Kế hoạch",
        parent=None,
        duplicate=False,
        archive=False,
        switches=[],
    )
    token = str(uuid4())
    first = post(p, "years", request_id=token, **save)
    assert post(p, "years", request_id=token, **save) == first
    assert book()["versions"][0]["plan"] == plan
    save.update(
        parent=first,
        switches=[dict(before=plan, months=req["months"], at="2096-01-01T00:00:00Z")],
        plan={**plan, "mode": "direct"},
    )
    next_id = post(p, "years", **save)
    post(p, "years", 409, **save)
    entries = book()["versions"]
    assert [v["id"] for v in entries] == [next_id, first]
    assert entries[0]["plan"]["cells"] == entries[1]["plan"]["cells"]
    grid = p.client.get("/api/plans?month=2096-02-01").json()
    select = dict(
        month="2096-02-01", revision=grid["revision"], previous=None, edition=first, raw=""
    )
    assert post(p, "targets", **select)["id"] is None
    confirmed = post(p, "targets", **select, confirm=True)
    assert len([r for r in confirmed["rows"] if r["level"] == "BRANCH"]) == 16
    post(p, "targets", 409, **select, confirm=True)
    save.update(parent=next_id, switches=[], archive=True)
    post(p, "years", 422, **save)
    for pdf in (False, True):
        r = p.client.post(
            BASE + "export",
            headers=p.csrf(),
            json=dict(edition=first, year=2096, draft=None, pdf=pdf),
        )
        assert r.status_code == 200
        if pdf:
            pages = PdfReader(BytesIO(r.content)).pages
            assert len(pages) == 2 and "2096" in pages[0].extract_text()
        else:
            sheet = load_workbook(BytesIO(r.content))["Kế hoạch"]
            assert sheet["G67"].value == 222222222223
            assert [
                list(row[2:6]) for row in list(sheet.values)[2:54] if row[1] != "Cả năm"
            ] == plan["cells"]


@pytest.mark.parametrize(
    ("account", "read"),
    [
        ("ceo.demo", 200),
        ("qlcn.danang.demo", 403),
        ("sales.demo", 403),
        ("thumua.hoang.demo", 403),
        ("nhanvien.demo", 403),
    ],
)
def test_read_permissions(platform_db: Platform, account: str, read: int) -> None:
    p = platform_db
    assert p.login(account) == 200
    assert p.client.get(BASE + "years?year=2096").status_code == read
    post(
        p,
        "years",
        403,
        year=2096,
        months=[1],
        plan={},
        name="Từ chối",
        parent=None,
        duplicate=False,
        archive=False,
        switches=[],
    )
    post(p, "closing", 403, run=1, digest="invalid")


def test_complete_v3_and_source_values(
    platform_db: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date, datetime
    from unittest.mock import Mock

    from sqlalchemy import text

    from app.modules.quan_tri.executive import router
    from app.modules.quan_tri.pipeline.run import process
    from app.modules.quan_tri.sources.demo import SIZES, DemoSource

    p = platform_db
    assert p.login("admin.demo") == 200
    day = date(2026, 12, 10)
    source = DemoSource(2026, {key: 80 for key in SIZES})
    earlier = process(p.db, day, source.day(day))
    p.db.commit()
    assert earlier.status == "PUBLISHED"
    old = p.client.get(BASE + f"closing?run={earlier.id}").json()
    assert old["barriers"] and not old["verified"]
    post(p, "closing", 422, run=earlier.id, digest=old["digest"])
    clock = Mock()
    clock.now.return_value = datetime(2026, 12, 20)
    monkeypatch.setattr(router, "datetime", clock)
    plan = p.client.get(BASE + "years?year=2026").json()["blank"]
    for cell in plan["cells"][11::12]:
        cell[:] = [12000001, 20000002, 30000003, 40000004]
    ed = post(
        p,
        "years",
        year=2026,
        months=[12],
        plan=plan,
        name="Tháng 12",
        parent=None,
        duplicate=False,
        archive=False,
        switches=[],
    )
    grid = p.client.get("/api/plans?month=2026-12-01").json()
    post(
        p,
        "targets",
        month="2026-12-01",
        revision=grid["revision"],
        previous=None,
        edition=ed,
        raw="",
        confirm=True,
    )
    p.db.execute(
        text("""INSERT INTO product_group_rule
        (scope,pattern,group_code,priority,active,created_by)
        SELECT 'family',name,'G1',50,true,id FROM app_user
        CROSS JOIN (VALUES ('Phụ kiện'),('Phụ kiện rời')) AS fixture(name)
        WHERE username='admin.demo'""")
    )
    result = process(p.db, day, source.day(day))
    assert result.status == "PUBLISHED"
    p.db.commit()
    dashboard = p.client.get(BASE + "overview").json()
    assert dashboard["rows"][0]["run"] == result.id
    assert int(dashboard["rows"][0]["progress"]["completed"]["plan"]) == 4 * 32000003
    item = p.client.get(BASE + f"closing?run={result.id}").json()
    assert not item["barriers"]
    tables = item["tables"]
    assert len(tables) == 4
    assert len({tuple(table["rows"][0]["values"]) for table in tables[1:]}) == 1
    assert int(tables[1]["rows"][0]["values"][0]) == p.db.scalar(
        text("SELECT sum(close_value) FROM v1_stock WHERE run_id=:id"), {"id": result.id}
    )
    assert int(tables[0]["rows"][0]["values"][2]) == p.db.scalar(
        text(
            """SELECT coalesce(sum(amount),0) FROM v1_sale WHERE run_id=:id AND NOT is_internal
        AND import_year_label ~ '^[0-9]{4}$' AND import_year_label BETWEEN '1900' AND '2025'"""
        ),
        {"id": result.id},
    )
    change = post(p, "closing", run=result.id, digest=item["digest"])
    assert post(p, "closing", run=result.id, digest=item["digest"]) == change
    for profile in ("CEO", "DN", "HN_LONG", "HN_NGHIA", "QN_TUYEN"):
        pdf = p.client.get(BASE + f"profile?run={result.id}&profile={profile}")
        assert pdf.status_code == 200
        content = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
        assert "Giá bán" in content
        assert ("LNG" in content) == (profile in ("CEO", "DN", "HN_LONG"))
        if profile == "DN":
            assert "Chỉ mua mới" in content


def test_draft_coverage_and_old_cells(platform_db: Platform) -> None:
    p = platform_db
    assert p.login("admin.demo") == 200
    blank = p.client.get(BASE + "years?year=2096").json()["blank"]
    blank["cells"][0][0] = 7
    parent = post(
        p,
        "years",
        name="Một tháng",
        year=2096,
        parent=None,
        months=[1],
        plan=blank,
        archive=False,
        duplicate=False,
        switches=[],
    )
    blank["cells"][1][0] = 11
    dto = dict(year=2096, edition=parent, draft=blank, pdf=False, months=[2])
    path = BASE + "export"
    resp = p.client.post(path, json=dto, headers=p.csrf())
    assert resp.status_code == 200
    sheet = load_workbook(BytesIO(resp.content)).active
    assert sheet
    assert [sheet.cell(m + 2, 3).value for m in range(1, 4)] == [7, 11, None]
    assert sheet["G67"].value == 18
    blank["cells"][0][0] = 8
    assert p.client.post(path, json=dto, headers=p.csrf()).status_code == 422
