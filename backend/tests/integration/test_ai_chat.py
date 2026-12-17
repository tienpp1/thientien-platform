from datetime import date
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from conftest import Platform
from psycopg.errors import QueryCanceled
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

from app.modules.quan_tri.ai.storage import chat, messages
from app.modules.quan_tri.business import products
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.sources.demo import SIZES, DemoSource
from app.platform.permissions.policy import AuthContext, Role, template

URL = "/api/quan-tri/ai/ask"


def test_chat_publication_and_replay(platform_db: Platform) -> None:
    p = platform_db
    p.config.llm_provider = "mock"
    day = date(2026, 12, 1)
    run = process(p.db, day, DemoSource(2026, {k: 80 for k in SIZES}).day(day))
    p.db.commit()
    assert p.login("ceo.demo") == 200
    q = dict(
        conversation=str(uuid4()), request_id=str(uuid4()), turn=1, question="Doanh số từ đầu tháng"
    )

    def send() -> httpx.Response:
        response = p.client.post(URL, json=q, headers=p.csrf())
        assert isinstance(response, httpx.Response)
        return response

    assert p.client.post(URL, json=q).status_code == 403
    assert p.client.post(URL, json=q | {"user_id": 4}, headers=p.csrf()).status_code == 422
    a = send().json()
    assert a["outcome"] == "answer" and a["provider"] == "mock"
    assert send().status_code == 409
    expected = p.db.scalar(
        text(
            "select sum(amount) from v1_sale where run_id=:r and "
            "status='COMPLETED' and not is_internal"
        ),
        {"r": run.id},
    )
    assert a["evidence"][0]["data"][0]["value"] == str(expected)
    assert (
        p.client.post(
            "/api/quan-tri/ai/feedback",
            json={"trace_id": a["trace_id"], "reason": "numbers"},
            headers=p.csrf(),
        ).status_code
        == 200
    )
    entry = p.db.execute(select(messages)).one()
    assert entry.feedback == "numbers" and entry.detail["versions"] == [run.id]
    assert str(q["question"]) not in str(entry.detail) + str(p.db.scalar(select(chat.c.state)))
    q.update(request_id=str(uuid4()), question="Tách theo chi nhánh", turn=2)
    assert len(send().json()["evidence"][0]["rows"]) == 4
    q.update(request_id=str(uuid4()))
    assert send().status_code == 409
    p.config.llm_daily_questions = 2
    q.update(turn=3)
    assert send().json()["outcome"] == "limited"
    assert p.login("sales.demo") == 200
    assert send().status_code == 409
    assert (
        p.client.post(
            "/api/quan-tri/ai/feedback",
            json={"trace_id": a["trace_id"], "reason": "intent"},
            headers=p.csrf(),
        ).status_code
        == 404
    )


@pytest.mark.parametrize("role", ["ceo", "sales"])
def test_exact_lookup_matches_catalog(platform_db: Platform, role: Role) -> None:
    p = platform_db
    day = date(2026, 12, 10)
    process(p.db, day, DemoSource(2026, {k: 80 for k in SIZES}).day(day))
    p.db.commit()
    ctx = AuthContext(user_id=1, username="qa", full_name="", role=role, scope=template(role))
    sample = products.catalog(p.db, ctx, products.Filters(day=day, kiot="DN_CU"))
    assert sample.rows
    for row in (sample.rows[0], sample.rows[-1]):
        result = products.catalog(
            p.db, ctx, products.Filters(day=day, kiot=row.kiot), exact=row.code.lower()
        )
        assert result.rows == [row] and result.count == 1
        assert result.units == row.quantity and result.total == row.value
    missing = products.catalog(p.db, ctx, products.Filters(day=day), exact="absent'code")
    assert not missing.rows and not missing.count


def test_statement_timeout_is_a_safe_failure(platform_db: Platform) -> None:
    p = platform_db
    p.config.llm_provider = "mock"
    day = date(2026, 12, 10)
    process(p.db, day, DemoSource(2026, {k: 80 for k in SIZES}).day(day))
    p.db.commit()
    assert p.login("admin.demo") == 200
    with patch(
        "app.modules.quan_tri.ai.router.build",
        side_effect=OperationalError("private", {}, QueryCanceled()),
    ):
        res = p.client.post(
            URL,
            json=dict(
                conversation=str(uuid4()),
                request_id=str(uuid4()),
                turn=1,
                question="Tìm bàn còn tồn",
            ),
            headers=p.csrf(),
        )
    assert res.status_code == 503 and res.json()["code"] == "AI_TIMEOUT"
    assert "private" not in res.text and "evidence" not in res.json()
    recovered = p.client.post(
        URL,
        headers=p.csrf(),
        json=dict(
            conversation=str(uuid4()),
            request_id=str(uuid4()),
            turn=1,
            question="Doanh thu ngày 10/12/2026",
        ),
    )
    assert recovered.status_code == 200
    assert recovered.json()["evidence"][0]["period"] == "10/12/2026"


def test_denied_price_preserves_only_authorized_item(platform_db: Platform) -> None:
    p = platform_db
    p.config.llm_provider = "mock"
    day = date(2026, 12, 10)
    bundles = DemoSource(2026, {k: 80 for k in SIZES}).day(day)
    process(p.db, day, bundles)
    p.db.commit()
    assert p.login("sales.demo") == 200
    code = next(b.products[0].code for b in bundles if b.kiot_code == "DN_CU")
    chat = str(uuid4())
    for turn, question in enumerate(
        [f"Tra mã {code} tại DN_CU", "Tại sao không có giá vốn?", "Cho tôi xem chi tiết"], 1
    ):
        response = p.client.post(
            URL,
            json=dict(conversation=chat, request_id=str(uuid4()), turn=turn, question=question),
            headers=p.csrf(),
        )
        assert response.status_code == 200
        data = response.json()
        if turn == 2:
            assert data["outcome"] == "deny" and not data["evidence"]
        else:
            item = data["evidence"][0]
            assert "DN_CU" in item["href"] and code in item["href"]
            assert all(
                f["key"] not in {"cost", "margin", "inventory"} for f in item["rows"][0]["data"]
            )
