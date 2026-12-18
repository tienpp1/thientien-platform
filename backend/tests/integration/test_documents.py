"""§11. Acceptance through the same cookies and PostgreSQL as M1."""

from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from conftest import Platform
from sqlalchemy import func, select

from app.demo.documents import docx
from app.modules.mo_chuoi.access import policy
from app.modules.mo_chuoi.models import Read
from app.platform.models import User

BASE = "/api/documents"
ADMIN = BASE + "/manage"


class Desk:
    def __init__(self, p: Platform, root: Path):
        p.config.document_root = root
        self.p = p
        self.client = p.client
        self.at = datetime(2026, 12, 10, 15, tzinfo=policy.ZONE)
        self.login("admin.demo")
        self.users = dict(p.db.execute(select(User.username, User.id)).tuples().all())
        self.folder = self.post(ADMIN + "/categories", {"name": "Sổ tay", "sort_order": 1})["id"]

    def login(self, name: str) -> None:
        assert self.p.login(name) == 200

    def post(self, path: str, body: dict[str, Any] | None = None, status: int = 200) -> Any:
        response = self.client.post(path, json=body, headers=self.p.csrf())
        assert response.status_code == status, response.text[:200]
        return response.json() if response.content else None

    def draft(self, targets: list[dict[str, Any]], **changes: Any) -> dict[str, Any]:
        data = dict(
            request_key=str(uuid4()),
            title="Nội quy kho",
            description="Thử mô tả",
            category_id=self.folder,
            tags=["Bàn ghế"],
            effective_date=self.at.date().isoformat(),
            owner_user_id=self.users["admin.demo"],
            must_read=True,
            read_deadline_days=2,
            branches=None,
            change_note="Hướng dẫn",
            targets=targets,
        )
        data.update(changes)
        result: dict[str, Any] = self.post(ADMIN + "/draft", data)
        return result

    def attach(
        self, v: dict[str, Any], data: bytes, name: str = "so-tay.docx", status: int = 200
    ) -> Any:
        url = path(v, True) + "/file"
        response = self.client.put(
            url,
            params={"revision": v["revision"]},
            content=data,
            headers={
                **self.p.csrf(),
                "X-File-Name": name,
                "Content-Type": "application/octet-stream",
            },
        )
        assert response.status_code == status, response.text[:150]
        return response.json()

    def publish(self, v: dict[str, Any], **changes: Any) -> Any:
        body = {"revision": v["revision"], **changes}
        preview = self.post(path(v, True) + "/preview", body)
        return self.post(
            path(v, True) + "/publish", {**body, "fingerprint": preview["fingerprint"]}
        )


def path(v: dict[str, Any], manage: bool = False) -> str:
    return f"{ADMIN if manage else BASE}/{v['document_id']}/{v['version_id']}"


@pytest.fixture
def desk(platform_db: Platform, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Desk:
    d = Desk(platform_db, tmp_path)
    monkeypatch.setattr(policy, "now", lambda: d.at)
    return d


def test_one_document(desk: Desk) -> None:
    d = desk
    staff = d.users["nhanvien.demo"]
    targets = [{"user_id": staff}]
    data = docx(["Tài liệu minh họa", "Đệm góc bàn"])
    v = d.publish(d.attach(d.draft(targets), data))
    assert v["version_no"] == 1 and v["sha256"] == sha256(data).hexdigest()
    d.login("ceo.demo")
    assert d.client.get(BASE).json()["assigned"] == 0
    assert d.client.get(path(v) + "/file").status_code == 404
    d.login("nhanvien.demo")
    found = d.client.get(BASE, params={"q": "dem goc ban"}).json()
    assert found["total"] == found["required"] == 1
    assert found["items"][0]["version_id"] == v["version_id"]
    d.post(path(v) + "/confirm", status=409)
    assert d.client.get(path(v) + "/file").content == data
    assert d.client.get(BASE).json()["required"] == 1
    read = d.post(path(v) + "/confirm")
    assert d.post(path(v) + "/confirm") == read
    assert d.p.db.scalar(select(func.count()).select_from(Read)) == 1
    d.login("admin.demo")
    v2 = d.draft(targets, document_id=v["document_id"], revision=v["revision"])
    v2 = d.publish(d.attach(v2, docx(["Bản hai"])))
    assert v2["version_no"] == 2
    assert d.client.get(path(v, True) + "/progress").json()["read"] == 1
    assert d.client.get(path(v2, True) + "/progress").json()["unread"] == 1
    d.login("nhanvien.demo")
    d.post(path(v) + "/confirm", status=409)
    assert d.client.get(BASE).json()["todo"][0]["version_id"] == v2["version_id"]


def add_member(d: Desk, name: str, role: str, branches: list[str], manage: bool = False) -> int:
    from app.platform.models import UserScope
    from app.platform.permissions.policy import Scope

    db = d.p.db
    original = db.get(User, d.users["nhanvien.demo"])
    assert original
    person = User(
        username=name, full_name=name.upper(), role=role, password_hash=original.password_hash
    )
    db.add(person)
    db.flush()
    scope = Scope(
        modules=["mo_chuoi"],
        branch_codes=branches,
        kiot_codes=None,
        flags={"manage_documents": manage},
    )
    db.add(UserScope(user_id=person.id, **scope.model_dump()))
    db.commit()
    return person.id


def people(report: dict[str, Any], expected: set[int]) -> None:
    assert sorted(row["id"] for row in report["people"]) == sorted(expected)


def report(d: Desk, v: dict[str, Any], **filters: str) -> dict[str, Any]:
    response = d.client.get(path(v, True) + "/progress", params=filters)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_crossed_audience_search_and_rollover(desk: Desk) -> None:
    from datetime import timedelta
    from unicodedata import normalize

    from app.demo.library import pdf

    d = desk
    a = add_member(d, "alpha", "sales", ["DN"])
    b = add_member(d, "bravo", "buyer", ["HN"])
    add_member(d, "charlie", "buyer", ["DN"])
    add_member(d, "delta", "sales", ["HN"])
    pairs = [dict(branch="DN", role="sales"), dict(branch="HN", role="buyer")]
    audience: list[dict[str, Any]] = [*pairs, {"user_id": a}]
    data = pdf(["Tài liệu minh họa", "Đóng gói kính"])
    v = d.publish(d.attach(d.draft(audience), data, "a.pdf"))
    people(report(d, v), {a, b})
    v = d.publish(v, targets=pairs)
    people(report(d, v), {a, b})
    assert report(d, v)["total"] == 2
    for name in ("charlie", "delta"):
        d.login(name)
        for q in ("dong goi kinh", "", "Nội quy"):
            result = d.client.get(BASE, params={"q": q}).json()
            assert result == dict(
                assigned=0, required=0, total=0, todo=[], items=[], tags=[], folders=[]
            )
        for url in (
            BASE + "/" + str(v["document_id"]),
            path(v) + "/file?inline=true",
            path(v) + "/file?manage=true",
            path(v, True) + "/progress",
        ):
            r = d.client.get(url, headers={"Range": "bytes=1-9"})
            assert r.status_code in (403, 404)
            assert "a.pdf" not in r.text and "no-store" in r.headers["cache-control"]
        d.post(path(v) + "/confirm", status=404)

    def find(q: str) -> list[int]:
        return [r["version_id"] for r in d.client.get(BASE, params={"q": q}).json()["items"]]

    d.login("alpha")
    for query in (
        "dong goi kinh",
        " ĐÓNG   gói KÍNH ",
        normalize("NFD", "đóng gói kính"),
        "noi quy",
        "mo ta",
        "ban ghe",
        "",
    ):
        assert find(query) == [v["version_id"]]
    assert d.client.get(BASE, params={"tag": "Bàn ghế", "size": 1, "page": 2}).json()["items"] == []
    assert d.client.get(BASE, params={"tag": "Vật tư"}).json()["total"] == 0
    for mode in ("true", "false"):
        res = d.client.get(path(v) + "/file?inline=" + mode)
        assert res.content == data
        assert res.headers["x-content-type-options"] == "nosniff"
    assert d.client.get(BASE).json()["required"] == 1
    first = d.post(path(v) + "/confirm")
    assert d.post(path(v) + "/confirm") == first
    d.login("admin.demo")
    next_day = d.at.date() + timedelta(days=1)
    draft = d.attach(
        d.draft(
            pairs,
            document_id=v["document_id"],
            revision=v["revision"],
            title="Hướng dẫn mới",
            effective_date=next_day.isoformat(),
        ),
        docx(["Đệm góc bàn"]),
    )
    d.login("bravo")
    assert find("dong goi kinh") == [v["version_id"]] and not find("dem goc ban")
    assert d.client.get(path(v) + "/file").content == data
    d.login("admin.demo")
    second = d.publish(draft)
    assert second["status"] == "scheduled"
    d.login("bravo")
    assert find("dong goi kinh") == [v["version_id"]] and not find("huong dan moi")
    assert d.client.get(path(second) + "/file").status_code == 404
    assert d.client.get(path(second) + "/file?manage=true").status_code == 403
    d.at = datetime(2026, 12, 11, tzinfo=policy.ZONE)
    d.post(path(v) + "/confirm", status=409)
    assert d.client.get(path(v) + "/file").status_code == 409
    assert find("dem goc ban") == [second["version_id"]] and not find("dong goi kinh")
    d.login("admin.demo")
    people(report(d, second, show="unread"), {a, b})
    d.login("alpha")
    assert d.client.get(BASE).json()["required"] == 1
    assert d.client.get(path(second) + "/file").content == docx(["Đệm góc bàn"])
    assert d.post(path(second) + "/confirm") != first
    d.login("admin.demo")
    people(report(d, second, show="unread"), {b})
    old = report(d, v, show="read")
    people(old, {a})
    assert datetime.fromisoformat(old["people"][0]["read_at"]) == datetime.fromisoformat(
        first["read_at"]
    )
    assert report(d, second)["read"] == 1


def test_deadlines_history_and_reassignment(desk: Desk) -> None:
    from app.platform.models import UserScope

    d = desk
    a = add_member(d, "ontime", "sales", ["DN", "HN"])
    b = add_member(d, "waiting", "buyer", ["DN"])
    c = add_member(d, "later", "staff", ["DN"])
    h = add_member(d, "latehn", "staff", ["HN"])
    targets = [{"user_id": i} for i in (a, b, h)]
    v = d.publish(d.attach(d.draft(targets), docx(["Danh sách"])))
    d.login("ontime")
    d.client.get(path(v) + "/file")
    d.at = datetime(2026, 12, 11, 23, 59, 59, tzinfo=policy.ZONE)
    assert not d.post(path(v) + "/confirm")["late"]
    d.login("latehn")
    d.client.get(path(v) + "/file")
    assert not d.client.get(BASE).json()["items"][0]["overdue"]
    d.at = datetime(2026, 12, 12, tzinfo=policy.ZONE)
    assert d.client.get(BASE).json()["items"][0]["overdue"]
    assert d.post(path(v) + "/confirm")["late"]
    d.login("admin.demo")
    v = d.publish(v, targets=[*targets, {"user_id": c}])
    for branch, expected, read, unread, overdue, late in (
        ("", {a, b, c, h}, {a, h}, {b, c}, {b}, {h}),
        ("DN", {a, b, c}, {a}, {b, c}, {b}, set()),
        ("HN", {h}, {h}, set(), set(), {h}),
    ):
        options = {"branch": branch} if branch else {}
        all_people = report(d, v, **options)
        people(all_people, expected)
        assert all_people["total"] == len(expected) == all_people["read"] + all_people["unread"]
        for key, group in (
            ("read", read),
            ("unread", unread),
            ("overdue", overdue),
            ("late", late),
        ):
            assert all_people[key] == len(group)
            people(report(d, v, show=key, **options), group)
    new = next(p for p in report(d, v)["people"] if p["id"] == c)
    assert datetime.fromisoformat(new["due_at"]) == datetime(2026, 12, 14, tzinfo=policy.ZONE)
    grant = d.p.db.get(UserScope, a)
    assert grant
    grant.branch_codes = ["HN"]
    d.p.db.commit()
    people(report(d, v, branch="HN", show="read"), {a, h})
    people(report(d, v, branch="DN", show="withdrawn"), set())
    user = d.p.db.get(User, b)
    assert user
    user.status = "locked"
    d.p.db.commit()
    people(report(d, v, show="withdrawn"), {b})
    assert report(d, v)["total"] == 3
    v = d.publish(v, targets=[])
    assert report(d, v)["total"] == 0
    v = d.publish(v, targets=[{"user_id": h}])
    d.login("latehn")
    assert d.client.get(BASE + "/" + str(v["document_id"])).json()["late"] is True
    d.login("admin.demo")
    v = d.publish(v, targets=[{"user_id": a}])
    people(report(d, v, show="read"), {a})
    v2 = d.publish(
        d.attach(
            d.draft(
                [{"user_id": c}],
                must_read=False,
                read_deadline_days=None,
                document_id=v["document_id"],
                revision=v["revision"],
            ),
            docx(["Tài liệu tham khảo"]),
        )
    )
    assert report(d, v2)["total"] == 0
    grant = d.p.db.get(UserScope, a)
    assert grant
    grant.modules = []
    d.p.db.commit()
    people(report(d, v, show="read"), {a})
    d.post(
        ADMIN + "/" + str(v2["document_id"]) + "/archive?revision=" + str(v2["revision"]),
        status=204,
    )
    d.login("later")
    assert d.client.get(BASE).json()["assigned"] == 0
    assert d.client.get(path(v2) + "/file").status_code == 404


def test_scope_revocation_and_conflicts(desk: Desk) -> None:
    from app.platform.models import AuditLog, UserScope
    from app.platform.permissions.policy import template

    d = desk
    tech = add_member(d, "technician", "tech_admin", ["DN"])
    manager = add_member(d, "localadmin", "branch_manager", ["DN"], True)
    outsider = add_member(d, "hanoi", "staff", ["HN"])
    grant = d.p.db.get(UserScope, tech)
    assert grant
    grant.modules = list(template("tech_admin").modules)
    d.p.db.commit()
    file = docx(["Tài liệu bí mật"])
    company = d.publish(d.attach(d.draft([dict(role="staff")]), file))
    for name in ("technician", "sales.demo", "thumua.hoang.demo"):
        d.login(name)
        assert d.client.get(BASE).status_code == 403
        assert d.client.get(path(company) + "/file").status_code == 403
    d.login("qlcn.danang.demo")
    assert d.client.get(ADMIN).status_code == 403
    d.login("localadmin")
    directory = d.client.get(ADMIN + "/directory").json()
    assert str(outsider) not in directory["users"]
    assert list(directory["branches"]) == ["DN"]
    assert d.client.get(ADMIN).json() == []
    assert d.client.get(path(company, True) + "/progress").status_code == 404
    original = d.draft([], branches=["DN"], owner_user_id=manager)
    url = path(original, True)
    d.post(url + "/preview", {"revision": original["revision"]}, 422)
    attached = d.attach(original, file)
    d.attach(original, docx(["Cập nhật đồng thời"]), status=409)
    d.post(url + "/preview", {"revision": attached["revision"]}, 422)
    staff = d.users["nhanvien.demo"]
    body = dict(
        document_id=attached["document_id"],
        revision=attached["revision"],
        branches=["DN"],
        owner_user_id=manager,
    )
    updated = d.draft([{"user_id": staff}], **body)
    preview = d.post(url + "/preview", dict(revision=updated["revision"]))
    proposed = {"revision": updated["revision"], "fingerprint": preview["fingerprint"]}
    user = d.p.db.get(UserScope, staff)
    assert user
    user.branch_codes = ["HN"]
    d.p.db.commit()
    d.post(url + "/publish", proposed, 422)
    user.branch_codes = ["DN"]
    d.p.db.commit()
    local = d.post(url + "/publish", proposed)
    d.post(url + "/publish", proposed, 409)
    for bad in ({"company": True}, {"user_id": outsider}, {"branch": "HN"}):
        d.post(url + "/preview", dict(revision=local["revision"], targets=[bad]), 422)
    for denied_branch in ("HN", "HCM"):
        assert d.client.get(url + "/progress", params={"branch": denied_branch}).status_code == 404
    assert d.client.get(path(local) + "/file").status_code == 404
    assert d.client.get(path(local) + "/file?manage=true").content == file
    d.login("nhanvien.demo")
    link = path(local) + "/file"
    wrong = f"{BASE}/{company['document_id']}/{local['version_id']}/file"
    assert d.client.get(wrong).status_code == 404
    assert d.client.head(link).status_code == 405
    assert d.client.get(link).content == file
    assert d.client.post(path(local) + "/confirm").status_code == 403
    assert d.client.get(ADMIN).status_code == 403
    user.branch_codes = ["HN"]
    d.p.db.commit()
    assert d.client.get(link).status_code == 404
    d.post(path(local) + "/confirm", status=404)
    user.modules = []
    d.p.db.commit()
    assert d.client.get(BASE).status_code == 403
    assert d.client.get(link).status_code == 403
    events = list(d.p.db.scalars(select(AuditLog).where(AuditLog.action.like("document.%"))))
    assert {"document.draft", "document.upload", "document.publish", "document.download"} <= {
        e.action for e in events
    }
    assert any(e.result == "denied" for e in events)
    assert all(e.detail["request_id"] and "bí mật" not in str(e.detail) for e in events)


def test_folder_cycle_and_stale_tabs(desk: Desk) -> None:
    d = desk
    route = ADMIN + "/categories"
    child = d.post(route, dict(parent_id=d.folder, name="Giao nhận", sort_order=10))
    d.post(
        route, dict(id=d.folder, name="Gốc", parent_id=child["id"], sort_order=1, revision=1), 422
    )
    d.post(route, dict(**{**child, "name": "Cập nhật"}))
    d.post(route, child, 409)
    d.post(route, dict(parent_id=999999, name="Không tồn tại", sort_order=1), 422)
    assert d.client.delete(route + "/" + str(child["id"]), headers=d.p.csrf()).status_code in (
        404,
        405,
    )


def test_comparators_reject_plausible_errors() -> None:
    def verify(rows: list[dict[str, int]], actual: bytes) -> None:
        people({"people": rows}, {1, 2})
        assert all(row["version"] == 2 for row in rows)
        assert sha256(actual).digest() == sha256(b"v2").digest()

    first = dict(id=1, version=2)
    second = dict(id=2, version=2)
    verify([first, second], b"v2")
    for rows, body in (
        ([first, dict(id=3, version=2)], b"v2"),
        ([dict(id=1, version=1), second], b"v2"),
        ([first, second], b"v1"),
    ):
        with pytest.raises(AssertionError):
            verify(rows, body)


def presentation() -> bytes:
    from io import BytesIO
    from zipfile import ZipFile

    stream = BytesIO()
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    mime = "application/vnd.openxmlformats-officedocument.presentationml."
    with ZipFile(stream, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            f"""<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
        <Default Extension="rels"
          ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Override PartName="/ppt/presentation.xml" ContentType="{mime}presentation.main+xml"/>
        <Override PartName="/ppt/slides/slide1.xml" ContentType="{mime}slide+xml"/></Types>""",
        )
        for p, kind, target in (
            ("_rels/.rels", "officeDocument", "ppt/presentation.xml"),
            ("ppt/_rels/presentation.xml.rels", "slide", "slides/slide1.xml"),
        ):
            z.writestr(
                p,
                f"""<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
            <Relationship Id="rId1" Type="{rel}/{kind}" Target="{target}"/></Relationships>""",
            )
        z.writestr(
            "ppt/presentation.xml",
            f"""<p:presentation xmlns:p="{ns}" xmlns:r="{rel}">
        <p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst>
        <p:notesSz cx="6858000" cy="9144000"/></p:presentation>""",
        )
        z.writestr(
            "ppt/slides/slide1.xml",
            f"""<p:sld xmlns:p="{ns}">
        <p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name="Trang"/>
        <p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld></p:sld>""",
        )
    return stream.getvalue()


def workbook() -> bytes:
    from io import BytesIO

    from openpyxl import Workbook

    buf = BytesIO()
    book = Workbook()
    book.worksheets[0].append(["Mã", "Tồn", "Giá vốn"])
    book.worksheets[0].append(["MINHHOA", 10, 345])
    book.save(buf)
    return buf.getvalue()


def test_formats_hash_and_failure(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    import os
    from io import BytesIO
    from zipfile import ZipFile

    from PIL import Image
    from pypdf import PdfWriter

    from app.core.errors import ApiError
    from app.modules.mo_chuoi import files, service
    from app.modules.mo_chuoi.models import Version

    d = desk
    targets = [dict(company=True)]
    v = d.draft(targets)
    root = d.p.config.document_root
    data = docx(["Nội dung cũ"])
    with monkeypatch.context() as m:
        m.setattr(files, "MAX_SIZE", len(data) - 1)
        d.attach(v, data, status=413)
        m.setattr(files, "MAX_SIZE", len(data) + 1)
        v = d.attach(v, data)
        m.setattr(files, "MAX_SIZE", len(data))
        v = d.attach(v, data)
    assert len(list(root.iterdir())) == 1
    other = docx(["Nội dung mới"])
    v = d.publish(d.attach(v, other))
    assert d.client.get(path(v) + "/file").content == other
    draft = d.draft(targets, document_id=v["document_id"], revision=v["revision"])
    writer = PdfWriter()
    writer.add_blank_page(width=150, height=100)
    scan = BytesIO()
    writer.write(scan)
    samples = {"pdf": scan.getvalue(), "xlsx": workbook(), "pptx": presentation()}
    for fmt, ext in (("PNG", "png"), ("JPEG", "jpg")):
        buf = BytesIO()
        Image.new("RGB", (15, 10)).save(buf, fmt)
        samples[ext] = buf.getvalue()
    for ext, body in samples.items():
        draft = d.attach(draft, body, "test." + ext)
        assert draft["indexing"] == ("no_text" if ext == "pdf" else "metadata")
        assert draft["sha256"] == sha256(body).hexdigest()
        assert d.client.get(path(draft) + "/file?manage=true").content == body
        assert len(list(root.iterdir())) == 2
    infected = BytesIO(other)
    with ZipFile(infected, "a") as z:
        z.writestr("word/vbaProject.bin", b"blocked")
    from pypdf.generic import DictionaryObject, NameObject

    writer.root_object[NameObject("/OpenAction")] = DictionaryObject(
        {NameObject("/S"): NameObject("/JavaScript")}
    )
    unsafe = BytesIO()
    writer.write(unsafe)
    writer.encrypt(str(uuid4()))
    locked = BytesIO()
    writer.write(locked)
    for name, body in (
        ("a.pdf", b""),
        ("fake.jpg", other),
        ("a.docx", b"PK"),
        ("a.xlsx", other),
        ("../a.docx", other),
        ("a.docx", infected.getvalue()),
        ("active.pdf", unsafe.getvalue()),
        ("locked.pdf", locked.getvalue()),
    ):
        d.attach(draft, body, name, 422)

    def broken(*args: object, **kwargs: object) -> None:
        raise OSError("write failed")

    with monkeypatch.context() as m:
        m.setattr(os, "link", broken)
        d.attach(draft, other, status=503)

    def interrupted(*args: object, **kwargs: object) -> None:
        raise ApiError(409, "INTERRUPT", "Thử lỗi DB")

    with monkeypatch.context() as m:
        m.setattr(service, "index", interrupted)
        d.attach(draft, data, status=409)
    assert len(list(root.iterdir())) == 2
    assert d.client.get(path(draft) + "/file?manage=true").content == samples["jpg"]
    row = d.p.db.get(Version, draft["version_id"])
    assert row and row.file_path
    (root / row.file_path).unlink()
    d.post(path(draft, True) + "/preview", dict(revision=draft["revision"]), 503)
    assert d.client.get(path(v) + "/file").content == other
    row = d.p.db.get(Version, v["version_id"])
    assert row and row.file_path
    (root / row.file_path).write_bytes(bytes(len(other)))
    assert d.client.get(path(v) + "/file").status_code == 503
    d.post(path(v) + "/confirm", status=503)
    hidden = root / "hidden"
    hidden.write_bytes(other)
    (root / row.file_path).unlink()
    (root / row.file_path).symlink_to(hidden)
    assert d.client.get(path(v) + "/file").status_code == 503
    (root / row.file_path).unlink()
    (root / row.file_path).write_bytes(other)
    assert d.client.get(path(v) + "/file").content == other


def test_physical_limit_mime_and_pdf_destination(desk: Desk) -> None:
    from io import BytesIO
    from struct import pack
    from zlib import crc32

    from PIL import Image
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, NameObject, NumberObject

    d = desk
    v = d.draft([{"role": "staff"}])

    def png(length: int) -> bytes:
        buf = BytesIO()
        Image.new("RGB", (2, 2)).save(buf, "PNG")
        original = buf.getvalue()
        # Legal ancillary data before the IEND chunk, including its CRC.
        size = length - len(original) - 12
        chunk = b"ttAn" + bytes(size)
        return original[:-12] + pack(">I", size) + chunk + pack(">I", crc32(chunk)) + original[-12:]

    for n in (24_999_999, 25_000_000):
        raw = png(n)
        assert len(raw) == n
        v = d.attach(v, raw, "photo.png")
        assert v["size"] == n and v["sha256"] == sha256(raw).hexdigest()
    d.attach(v, png(25_000_001), "photo.png", 413)
    response = d.client.put(
        path(v, True) + "/file",
        params={"revision": v["revision"]},
        headers={**d.p.csrf(), "X-File-Name": "photo.png", "Content-Type": "application/pdf"},
        content=png(1000),
    )
    assert response.status_code == 415
    writer = PdfWriter()
    writer.add_blank_page(width=120, height=120)
    writer.root_object[NameObject("/OpenAction")] = ArrayObject(
        [NumberObject(150), NameObject("/Fit")]
    )
    invalid = BytesIO()
    writer.write(invalid)
    d.attach(v, invalid.getvalue(), "page.pdf", 422)


def test_live_role_and_file_revocation(desk: Desk) -> None:
    from app.platform.models import AuditLog

    d = desk
    body = docx(["Usage réservé"])
    target = [dict(role="staff", branch="DN")]
    v = d.publish(d.attach(d.draft(target), body))
    link = path(v) + "/file"
    d.login("qlcn.danang.demo")
    resp = d.client.get(link)
    assert resp.status_code == 404 and "so-tay.docx" not in resp.text
    assert d.client.get(BASE, params={"q": "reserve"}).json()["total"] == 0
    d.login("nhanvien.demo")
    uid = d.users["nhanvien.demo"]
    u = d.p.db.get(User, uid)
    assert u
    assert d.client.get(link).content == body
    u.role = "buyer"
    d.p.db.commit()
    assert d.client.get(link).status_code == 404
    d.post(path(v) + "/confirm", status=404)
    u.role = "staff"
    d.p.db.commit()
    assert d.client.get(link).content == body
    d.post(path(v) + "/confirm", {"user_id": d.users["ceo.demo"]}, 422)
    assert not d.p.db.scalar(select(Read))
    d.post(path(v) + "/confirm")
    u.status = "locked"
    d.p.db.commit()
    assert d.client.get(link).status_code == 401
    assert d.p.db.scalar(select(Read.user_id)) == uid
    events = d.p.db.scalars(
        select(AuditLog).where(AuditLog.result == "denied", AuditLog.user_id == uid)
    )
    assert any(
        e.object_id == str(v["version_id"]) and e.detail.get("document_id") == str(v["document_id"])
        for e in events
    )


def test_invalid_metadata_keeps_valid_folder(desk: Desk) -> None:
    desk.post(ADMIN + "/categories", {"name": "Sai\x00tên", "sort_order": 1}, 422)
    result = desk.client.get(ADMIN + "/directory")
    assert result.status_code == 200
    assert [c["id"] for c in result.json()["folders"]] == [desk.folder]
    desk.draft([{"role": "staff"}])
