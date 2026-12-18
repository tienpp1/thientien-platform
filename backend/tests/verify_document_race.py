"""Real concurrent sessions, only on the explicitly disposable demo copy."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime
from io import BytesIO
from threading import Barrier
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from httpx import Response
from openpyxl import Workbook
from sqlalchemy import Engine, make_url, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.main import create_app
from app.modules.mo_chuoi.access.policy import ZONE
from app.modules.quan_tri.ai.contracts import Tool
from app.platform.models import User, UserScope
from app.platform.permissions.policy import Scope

BASE = "/api/documents"
MANAGE = BASE + "/manage"


def snapshot(engine: Engine) -> dict[str, str]:
    tables = (
        "report_run",
        "report_snapshot",
        "report_snapshot_part",
        "plan_month",
        "classification_queue",
        "product_group_rule",
        "user_scope",
        "v1_stock",
    )
    with engine.connect() as conn:
        return {
            table: str(
                conn.scalar(
                    text(
                        "SELECT md5(string_agg(hash, '' order by hash)) FROM "
                        f"(SELECT md5(to_jsonb(t)::text) AS hash FROM {table} t) x"
                    )
                )
            )
            for table in tables
        } | {"tools": ",".join(Tool)}


def csrf(c: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": c.get("/api/auth/csrf").json()["token"]}


def post(c: TestClient, url: str, body: dict[str, Any] | None = None) -> Response:
    response: Response = c.post(url, headers=csrf(c), json=body)
    return response


def main() -> None:
    cfg = Settings()
    if cfg.app_mode != "demo" or not cfg.database_url or os.getenv("M7_DISPOSABLE") != "1":
        raise SystemExit("Cần bản sao demo M7.")
    url = make_url(cfg.database_url.get_secret_value())
    if (
        url.host != "127.0.0.1"
        or url.database not in {"thientien_restore", "thientien_test", "thientien_e2e"}
        or url.query
    ):
        raise SystemExit("Chỉ kiểm tra trên bản phục hồi hoặc DB tạm CI.")
    engine = create_db_engine(cfg)
    assert engine
    alias = "editor." + uuid4().hex[:10]
    with Session(engine) as db, db.begin():
        owner = db.scalar(select(User).where(User.username == "admin.demo"))
        assert owner
        uid = owner.id
        staff = db.scalar(select(User.id).where(User.username == "nhanvien.demo"))
        editor = User(
            username=alias,
            full_name="Biên tập viên thử",
            role="staff",
            password_hash=owner.password_hash,
        )
        db.add(editor)
        db.flush()
        scope = Scope(
            modules=["mo_chuoi"],
            branch_codes=None,
            kiot_codes=None,
            flags={"manage_documents": True},
        )
        db.add(UserScope(user_id=editor.id, **scope.model_dump()))
    before = snapshot(engine)
    with ExitStack() as stack:

        def login(name: str) -> TestClient:
            c = stack.enter_context(TestClient(create_app(cfg), base_url="https://testserver"))
            assert cfg.demo_password
            assert post(
                c,
                "/api/auth/login",
                dict(username=name, password=cfg.demo_password.get_secret_value()),
            ).is_success
            return c

        admin, second = login("admin.demo"), login(alias)
        reader, repeat = login("nhanvien.demo"), login("nhanvien.demo")
        category = admin.get(MANAGE + "/directory").json()["folders"][0]["id"]
        body = dict(
            request_key=str(uuid4()),
            branches=None,
            category_id=category,
            title="Biểu mẫu minh họa",
            description="Tài liệu minh họa",
            tags=[],
            change_note="Bản đầu",
            owner_user_id=uid,
            effective_date=datetime.now(ZONE).date().isoformat(),
            must_read=True,
            read_deadline_days=2,
            targets=[dict(user_id=staff)],
        )
        editor_url = MANAGE + "/draft"
        v = post(admin, editor_url, body).json()
        did = v["document_id"]

        def race(*calls: tuple[TestClient, str, dict[str, Any] | None]) -> list[Response]:
            start = Barrier(len(calls))

            def action(call: tuple[TestClient, str, dict[str, Any] | None]) -> Response:
                client, route, payload = call
                headers = csrf(client)
                start.wait(timeout=10)
                response: Response = client.post(route, json=payload, headers=headers)
                return response

            with ThreadPoolExecutor(len(calls)) as pool:
                return list(pool.map(action, calls))

        body.update(document_id=did, revision=v["revision"])
        results = race(
            (admin, editor_url, body), (second, editor_url, {**body, "title": "Điều chuyển thử"})
        )
        assert sorted(r.status_code for r in results) == [200, 409]
        v = next(r.json() for r in results if r.is_success)

        def prepare(draft: dict[str, Any]) -> tuple[TestClient, str, dict[str, Any]]:
            work = Workbook()
            work.worksheets[0].append(["Mã", "Tồn", "Giá vốn"])
            work.worksheets[0].append(["MINHHOA", draft["version_no"], 345])
            stream = BytesIO()
            work.save(stream)
            route = f"{MANAGE}/{did}/{draft['version_id']}"
            upload = admin.put(
                route + "/file",
                params={"revision": draft["revision"]},
                content=stream.getvalue(),
                headers={
                    **csrf(admin),
                    "X-File-Name": "inventory.xlsx",
                    "Content-Type": "application/octet-stream",
                },
            )
            assert upload.status_code == 200
            payload = {"revision": upload.json()["revision"]}
            preview = post(admin, route + "/preview", payload).json()
            assert [r["id"] for r in preview["people"]] == [staff]
            return admin, route + "/publish", {**payload, "fingerprint": preview["fingerprint"]}

        release = prepare(v)
        results = race(release, (second, *release[1:]))
        assert sorted(r.status_code for r in results) == [200, 409]
        published = next(r.json() for r in results if r.is_success)
        route = f"{BASE}/{did}/{v['version_id']}"
        assert reader.get(route + "/file").is_success
        assert reader.get(MANAGE).status_code == 403
        replies = race((reader, route + "/confirm", None), (repeat, route + "/confirm", None))
        assert replies[0].status_code == replies[1].status_code == 200
        assert replies[0].json() == replies[1].json()
        assert post(reader, route + "/confirm").json() == replies[0].json()
        body.update(revision=published["revision"], change_note="Bản kế tiếp")
        v2 = post(admin, editor_url, body).json()
        results = race(prepare(v2), (reader, route + "/confirm", None))
        assert results[0].status_code == 200 and results[1].status_code in {200, 409}
        assert post(reader, route + "/confirm").status_code == 409
        assert repeat.get(BASE + "/" + str(did)).json()["read_at"] is None
        with engine.connect() as conn:
            assert (
                conn.scalar(
                    text("select count(*) from document_read where document_id=:d"), {"d": did}
                )
                == 1
            )
            assert (
                conn.scalar(
                    text("select count(*) from document_version where document_id=:d"), {"d": did}
                )
                == 2
            )
        assert before == snapshot(engine)
        print("Đạt đồng thời, xác nhận và đổi bản. XLSX giữ nguyên", list(before))


if __name__ == "__main__":
    main()
