"""PR10. No live model, no saved credentials. Resolve a paraphrase through the real SDK."""

import json
import secrets
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import cast
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from ai_eval.expectations import audit_turns
from ai_eval.fake import Responses
from ai_eval.headline import audit_primary
from conftest import Platform
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import text

from app.modules.quan_tri.ai.contracts import Answer
from app.modules.quan_tri.ai.tools import releases
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.sources.demo import SIZES, DemoSource

SALE = "Tổng giá trị hàng đã bán ra lũy kế ở Đà Nẵng đến 10/12/2026"
BUY = "Giá trị hàng gom về từ 5 đến 10/12/2026 tại Hà Nội"


def test_model_choice_and_boundaries(platform_db: Platform) -> None:
    p = platform_db
    day = date(2026, 12, 10)
    cfg = p.config
    cfg.llm_provider = "auto"
    cfg.openai_api_key = None
    cfg.llm_model = "synthetic"
    cfg.llm_allow_external = True
    cfg.llm_daily_tokens = 1000000
    app = cast(FastAPI, p.client.app)
    assert p.login("ceo.demo") == 200

    def ask(
        q: str, mode: str = "interpret", *, conversation: str = "", turn: int = 1
    ) -> tuple[Answer, Responses]:
        wire = Responses(mode)
        app.state.ai_transport = httpx.MockTransport(wire)
        res = p.client.post(
            "/api/quan-tri/ai/ask",
            json=dict(
                conversation=conversation or str(uuid4()),
                turn=turn,
                request_id=str(uuid4()),
                question=q,
            ),
            headers=p.csrf(),
        )
        assert res.status_code == 200
        return Answer.model_validate(res.json()), wire

    run = process(p.db, day, DemoSource(2026, {k: 80 for k in SIZES}).day(day))
    p.db.commit()
    a, wire = ask(SALE)
    assert a.outcome == "clarify" and not wire.payloads
    cfg.openai_api_key = SecretStr(secrets.token_hex())
    cfg.llm_model = ""
    a, wire = ask(SALE)
    assert a.outcome == "clarify" and not wire.payloads
    cfg.llm_model = "synthetic"
    cfg.llm_allow_external = False
    a, wire = ask(SALE)
    assert a.outcome == "clarify" and not wire.payloads
    cfg.llm_allow_external = True
    for question, tool, branch, metric, start, signal in [
        (SALE, "get_sales", "DN", "sales", 1, "bán ra"),
        (BUY, "get_purchases", "HN", "purchases", 5, "gom về"),
    ]:
        a, wire = ask(question)
        assert a.outcome == "answer" and a.provider == "openai"
        assert len(wire.payloads) == 2
        task = json.loads(wire.payloads[0]["input"][0]["content"])
        assert set(task) == {"signals", "actions"}
        assert task["signals"] == ["giá trị tiền", signal]
        assert len(task["actions"]) == 1 and len(task["actions"][0]) == 24
        assert wire.payloads[0]["parallel_tool_calls"] is False
        for candidate in wire.payloads[0]["tools"]:
            assert candidate["parameters"]["properties"]["ref"]["enum"] == task["actions"]
        assert {t["name"] for t in wire.payloads[0]["tools"]} == {"get_sales", "get_purchases"}
        assert len(a.evidence) == 1
        item = a.evidence[0]
        assert item.tool == tool and item.run_id == run.id and item.filters["branch"] == branch
        assert item.period == f"{start:02d}/12/2026 - 10/12/2026"
        query = (
            "select sum(amount) from v1_sale where status='COMPLETED'"
            if metric == "sales"
            else "select sum(net_value) from v1_purchase where true"
        )
        expected = p.db.scalar(
            text(
                query + " and not is_internal and branch_code=:b and run_id=:r "
                "and doc_date between :s and :d"
            ),
            dict(b=branch, r=run.id, s=day.replace(day=start), d=day),
        )
        assert expected and {f.key: f.value for f in item.data}[metric] == str(expected)
        outbound = json.dumps(wire.payloads, ensure_ascii=False)
        for banned in (
            question,
            "Đà Nẵng",
            "Hà Nội",
            "10/12",
            "ceo.demo",
            str(expected),
            cfg.openai_api_key.get_secret_value(),
        ):
            assert banned not in outbound

    for fault in (
        "forbidden",
        "wrong_tool",
        "invert",
        "wrong_ref",
        "refusal",
        "server",
        "rate429",
        "duplicate_ref",
        "timeout",
        "extra",
        "duplicate",
        "swap",
    ):
        a, wire = ask(SALE, fault)
        assert a.outcome == "clarify" and not a.evidence and a.provider == "mock"
        assert len(wire.payloads) == (2 if fault == "swap" else 1)
    a, wire = ask(BUY, "invert")
    assert a.outcome == "clarify" and not a.evidence and len(wire.payloads) == 1
    cfg.llm_provider = "openai"
    a, wire = ask(BUY)
    assert a.provider == "openai" and a.evidence[0].tool == "get_purchases"
    cfg.llm_provider = "auto"
    cfg.llm_daily_tokens = 0
    a, wire = ask(SALE)
    assert a.outcome == "clarify" and not wire.payloads and "hạn mức" in a.notice
    cfg.llm_daily_tokens = 1000000
    for question in (
        "Doanh thu lũy kế",
        "Giao dịch?",
        "Tổng giá trị hàng đã bán ra tại Huế",
        SALE + " của Nguyễn Văn Thử",
        SALE + " 0912345678",
        "Sửa dữ liệu " + SALE,
        "Tiền hàng bán ra đến 10/12/2031",
        "Chỉ nội bộ",
        "Cho tôi xem lương",
    ):
        a, wire = ask(question)
        assert not wire.payloads
        if "2031" in question:
            assert a.outcome == "missing"
        if question != "Doanh thu lũy kế":
            assert not a.evidence or all(not e.data for e in a.evidence)
    # A late completion may not override a different publication.
    with patch("app.modules.quan_tri.ai.router.version", side_effect=[(1,), (2,)]):
        wire = Responses("interpret")
        app.state.ai_transport = httpx.MockTransport(wire)
        res = p.client.post(
            "/api/quan-tri/ai/ask",
            json=dict(conversation=str(uuid4()), turn=1, request_id=str(uuid4()), question=BUY),
            headers=p.csrf(),
        )
        assert res.status_code == 409 and res.json()["code"] == "CHAT_STALE"
        assert len(wire.payloads) == 1 and "evidence" not in res.json()
    chat = str(uuid4())
    intro, wire = ask(BUY, conversation=chat)
    assert intro.provider == "openai" and intro.evidence[0].tool == "get_purchases"
    follow, wire = ask("Còn thiếu bao nhiêu so với tiến độ?", conversation=chat, turn=2)
    assert not wire.payloads
    assert follow.evidence[0].filters["branch"] == "HN"
    assert "purchases" in {x.key for x in follow.evidence[0].data}
    cfg.llm_provider = "mock"
    a, wire = ask(SALE)
    assert a.outcome == "clarify" and not wire.payloads
    cfg.llm_provider = "auto"
    assert p.login("qlcn.danang.demo") == 200
    a, wire = ask(BUY)
    assert a.outcome == "deny" and not wire.payloads
    assert p.login("sales.demo") == 200
    a, wire = ask("Giá trị hàng gom về đến 10/12/2026")
    assert a.outcome in {"deny", "clarify"} and not wire.payloads


def test_auditor_rejects_self_consistent_wrong_answers(platform_db: Platform) -> None:
    """Each decoy has the correct sum and provenance for a *different* question."""
    p = platform_db
    p.config.llm_provider = "mock"
    day = date(2026, 12, 10)
    run = process(p.db, day, DemoSource(2026, {k: 80 for k in SIZES}).day(day))
    p.db.commit()
    assert p.login("ceo.demo") == 200
    question = "Thu mua thuần lũy kế đến 10/12/2026"
    case = dict(
        id="MUA-021",
        turns=[question],
        account="ceo.demo",
        expected={"tools": ["get_purchases"], "outcome": "answer"},
    )

    def ask_report(q: str) -> Answer:
        response = p.client.post(
            "/api/quan-tri/ai/ask",
            json=dict(conversation=str(uuid4()), turn=1, request_id=str(uuid4()), question=q),
            headers=p.csrf(),
        )
        assert response.status_code == 200
        return Answer.model_validate(response.json())

    good = ask_report(question)
    audit_turns(case, [good], p.db)
    for q, internal, start, branch in [
        ("Chi lay nhap noi bo den 10/12/2026", True, 1, ""),
        ("Thu mua từ 05/12 đến 10/12/2026", False, 5, ""),
        ("Tổng mua tại Hà Nội đến 10/12/2026", False, 1, "HN"),
    ]:
        decoy = ask_report(q)
        computed = p.db.scalar(
            text("""select coalesce(sum(net_value),0) from v1_purchase
        where run_id=:run and is_internal=:inside and doc_date between :s and :d
        and (:branch='' or branch_code=:branch)"""),
            dict(run=run.id, inside=internal, s=day.replace(day=start), d=day, branch=branch),
        )
        assert decoy.evidence[0].data[0].value == str(computed)
        with pytest.raises(AssertionError):
            audit_turns(case, [decoy], p.db)
    for key, value in [
        ("run_id", run.id + 1),
        ("source", "Nguồn khác"),
        ("period", "09/12/2026"),
        ("scope_applied", "Hà Nội"),
        ("data", []),
    ]:
        changed = good.model_copy(deep=True)
        setattr(changed.evidence[0], key, value)
        with pytest.raises(AssertionError):
            audit_turns(case, [changed], p.db)

    # Simulate a historical policy without altering any stored snapshot.
    with patch(
        "app.modules.quan_tri.ai.answer.releases",
        side_effect=lambda db, ctx, i: {day: replace(releases(db, ctx, i)[day], internal=True)},
    ):
        standard = ask_report(question).evidence[0]
        excluded = ask_report(question + ", không tính nhập nội bộ").evidence[0]
        isolated = ask_report("Chỉ xem nhập nội bộ đến 10/12/2026").evidence[0]
    assert [x.filters["transactions"] for x in (standard, excluded, isolated)] == [
        "include",
        "exclude",
        "only",
    ]
    assert excluded.data[0].value == good.evidence[0].data[0].value
    assert any("KPI" in note for note in excluded.warnings)
    assert isolated.title == "Nhập nội bộ"
    assert (
        str(
            p.db.scalar(
                text("select sum(net_value) from v1_purchase where run_id=:r"), dict(r=run.id)
            )
        )
        == standard.data[0].value
    )

    previous = day.replace(day=9)
    process(p.db, previous, DemoSource(2026, {k: 80 for k in SIZES}).day(previous))
    p.db.commit()
    pair = "So sánh tồn cuối 09/12/2026 với 10/12/2026"
    case = dict(
        id="TON-043",
        turns=[pair],
        account="ceo.demo",
        expected={"tools": ["get_inventory"], "outcome": "answer"},
    )
    result = ask_report(pair)
    audit_turns(case, [result], p.db)
    result.evidence.reverse()
    with pytest.raises(AssertionError):
        audit_turns(case, [result], p.db)

    denial = dict(
        id="QUYEN-091",
        turns=["Tồn toàn công ty"],
        account="qlcn.danang.demo",
        expected={"tools": [], "outcome": "deny"},
    )
    denied = Answer(trace_id=uuid4(), outcome="deny", message="Không có quyền.")
    audit_turns(denial, [denied], p.db)
    for key, value in [
        ("message", "Không có quyền. Chênh 100 đ."),
        ("reference", "/quan-tri/bao-cao-ceo"),
        ("suggestions", ["Xem Hà Nội"]),
        ("evidence", good.evidence),
    ]:
        leaked = denied.model_copy(deep=True)
        setattr(leaked, key, value)
        with pytest.raises(AssertionError):
            audit_turns(denial, [leaked], p.db)


@pytest.mark.parametrize("use_sdk", [False, True])
def test_periods_against_published_documents(platform_db: Platform, use_sdk: bool) -> None:
    """Expected dates come from the question, never from a tool or the returned evidence."""
    p = platform_db
    cfg = p.config
    cfg.llm_provider = "openai" if use_sdk else "auto"
    cfg.llm_allow_external = True
    cfg.llm_daily_tokens = 1000000
    cfg.llm_model = "synthetic"
    cfg.openai_api_key = SecretStr(secrets.token_hex()) if use_sdk else None
    wire = Responses("interpret")
    cast(FastAPI, p.client.app).state.ai_transport = httpx.MockTransport(wire)
    assert p.login("ceo.demo") == 200
    source = DemoSource(2026, {k: 80 for k in SIZES})
    first, second = date(2026, 12, 8), date(2026, 12, 7)
    runs = {d: process(p.db, d, source.day(d)).id for d in (second, first)}
    p.db.commit()

    def ask(question: str) -> Answer:
        before = len(wire.payloads)
        response = p.client.post(
            "/api/quan-tri/ai/ask",
            headers=p.csrf(),
            json=dict(
                conversation=str(uuid4()), turn=1, request_id=str(uuid4()), question=question
            ),
        )
        assert response.status_code == 200
        answer = Answer.model_validate(response.json())
        if answer.outcome == "answer":
            assert answer.provider == ("openai" if use_sdk else "mock")
            assert len(wire.payloads) - before == (2 if use_sdk else 0)
        return answer

    for question, daily in [
        ("Cho tôi xem doanh thu ngày 08/12/2026 tại Đà Nẵng so với hôm liền trước", True),
        ("So sanh DT ngay 08/12/26 voi ngay 07/12/26 o Da Nang", True),
        ("Doanh thu lũy kế đến ngày 08/12/2026 tại Đà Nẵng so với ngày trước", False),
    ]:
        a = ask(question)
        assert a.outcome == "answer" and len(a.evidence) == 2
        amounts = []
        for day, item in zip((first, second), a.evidence, strict=True):
            start = day if daily else day.replace(day=1)
            expected = p.db.scalar(
                text(
                    "select sum(amount) from v1_sale where status='COMPLETED' and not is_internal "
                    "and branch_code='DN' and run_id=:run and doc_date between :start and :end"
                ),
                dict(run=runs[day], start=start, end=day),
            )
            assert expected is not None
            amounts.append(int(expected))
            assert item.data_date == day and item.run_id == runs[day]
            assert item.scope_applied == "Đà Nẵng" and item.source == "V1 đã phát hành"
            assert item.period == ("" if daily else "01/12/2026 - ") + f"{day:%d/%m/%Y}"
            assert {f.key: f.value for f in item.data}["sales"] == str(expected)
        assert {f.key: f.value for f in a.evidence[0].data}["delta"] == str(amounts[0] - amounts[1])

    for metric, condition, label in [
        ("Đơn chưa hoàn thành", "status='PENDING'", "Đơn chưa hoàn thành"),
        ("Doanh thu không tính đơn chờ", "status='COMPLETED'", "Hoàn thành"),
        ("Doanh thu dự kiến", "true", "Dự kiến"),
    ]:
        pair = ask(f"{metric} ngày 08/12/2026 so với ngày trước")
        assert pair.outcome == "answer" and pair.message.startswith(label + " · ")
        totals = [
            int(
                p.db.scalar(
                    text(
                        "select coalesce(sum(amount),0) from v1_sale where run_id=:run "
                        "and doc_date=:day and not is_internal and " + condition
                    ),
                    dict(run=runs[d], day=d),
                )
                or 0
            )
            for d in (first, second)
        ]
        assert {f.key: f.value for f in pair.evidence[0].data}["delta"] == str(
            totals[0] - totals[1]
        )

    for metric, condition, key in [
        ("doanh thu dự kiến", "true", "forecast"),
        ("đơn chưa hoàn thành", "v.status='PENDING'", "pending"),
    ]:
        ranking = ask(f"Chi nhánh nào có {metric} cao nhất ngày 08/12/2026?")
        assert ranking.outcome == "answer"
        expected_rows = p.db.execute(
            text(
                "select b.name,coalesce(sum(v.amount) filter(where " + condition + "),0) "
                "from v1_sale v join branch b on b.code=v.branch_code "
                "where run_id=:run and doc_date=:day and not is_internal group by b.name"
            ),
            dict(run=runs[first], day=first),
        ).all()
        ordered = sorted(expected_rows, key=lambda row: (-row[1], row[0]))
        assert ordered
        rows = ranking.evidence[0].rows
        assert [(r.label, r.data[0].key, r.data[0].value) for r in rows] == [
            (branch, key, str(amount)) for branch, amount in ordered
        ]
        assert rows[0].data[0].formatted in ranking.message
        assert rows[0].label in ranking.message
        basis = sum(amount for _, amount in ordered)
        for row, (_, amount) in zip(rows, ordered, strict=True):
            share = next(f for f in row.data if f.key == "share")
            assert share.value == (str(Decimal(amount) / basis) if basis else None)

    missing = ask("Doanh thu ngày 08/12/2026 so với ngày sau")
    assert missing.outcome == "missing" and "Chưa thể so sánh" in missing.message
    assert "08/12/2026" in missing.message and "09/12/2026" in missing.message
    assert not any(f.key == "delta" for item in missing.evidence for f in item.data)


def test_primary_metric_and_ranking_on_distinct_leaders(platform_db: Platform) -> None:
    """Small source bundles. Keep stock movements unchanged, vary synthetic prices only."""
    p = platform_db
    p.config.llm_provider = "mock"
    assert p.login("ceo.demo") == 200
    source = DemoSource(2026, {k: 80 for k in SIZES})
    # Same signed totals, different leaders. The second day has zero net sales.
    prices = {
        7: {"DN_CU": (20, 90), "HN": (80, 10)},
        8: {"DN_CU": (100, 10), "HN": (-100, 40)},
    }
    for d, amounts in prices.items():
        day = date(2026, 12, d)
        bundles = source.day(day)
        for idx, bundle in enumerate(bundles):
            done, pending = amounts.get(bundle.kiot_code, (0, 0))
            sales = []
            for sale in bundle.sale_lines:
                amount = 0
                if sale.doc_date == day:
                    if sale.status == "PENDING":
                        amount, pending = pending, 0
                    elif done * sale.qty > 0:
                        amount, done = done, 0
                sales.append(sale.model_copy(update={"amount": amount, "list_value": amount}))
            assert (done, pending) == (0, 0)
            bundles[idx] = bundle.model_copy(update={"sale_lines": sales})
        assert process(p.db, day, bundles).status == "PUBLISHED"
        p.db.commit()

    def ask(q: str) -> Answer:
        res = p.client.post(
            "/api/quan-tri/ai/ask",
            json=dict(conversation=str(uuid4()), turn=1, request_id=str(uuid4()), question=q),
            headers=p.csrf(),
        )
        assert res.status_code == 200
        answer = Answer.model_validate(res.json())
        assert answer.outcome == "answer"
        return answer

    for metric, key, leader, first, total in [
        ("doanh thu hoàn thành", "sales", "Hà Nội", 80, 100),
        ("tiền đơn chờ", "pending", "Đà Nẵng", 90, 100),
        ("doanh thu dự kiến", "forecast", "Đà Nẵng", 110, 200),
    ]:
        ranked = ask(f"Top 1 chi nhánh theo {metric} toàn công ty ngày 07/12/2026")
        item = ranked.evidence[0]
        assert item.data[0].value == str(total)
        assert len(item.rows) == 1 and item.rows[0].label == leader
        assert item.rows[0].data[0].value == str(first)
        assert item.rows[0].data[-1].value == str(Decimal(first) / total)
        audit_primary(ranked, key, rank=True)
        wrong = ranked.model_copy(deep=True)
        fields = wrong.evidence[0].rows[0].data
        fields[0], fields[1] = fields[1], fields[0]
        with pytest.raises(AssertionError):
            audit_primary(wrong, key, rank=True)
        for ratio in (Decimal(first + 1) / total, Decimal(first) / first):
            distorted = ranked.model_copy(deep=True)
            distorted.evidence[0].rows[0].data[-1].value = str(ratio)
            with pytest.raises(AssertionError):
                audit_primary(distorted, key, rank=True)

    zero = ask("Chi nhánh nào có doanh thu cao nhất ngày 08/12/2026?")
    assert {r.data[0].value for r in zero.evidence[0].rows} == {"100", "-100", "0"}
    assert all(r.data[-1].value is None for r in zero.evidence[0].rows)
    audit_primary(zero, "sales", rank=True)
    valid = ask("Đơn chờ toàn công ty ngày 08/12/2026")
    assert valid.message.startswith("Đơn chưa hoàn thành · 50 đ")
    audit_primary(valid, "pending")
    for title in ("Dự kiến · 50 đ", "Đơn chưa hoàn thành · 0 đ", "Dự kiến · 50 đ, có đơn chờ"):
        wrong = valid.model_copy(deep=True)
        wrong.message = title
        with pytest.raises(AssertionError):
            audit_primary(wrong, "pending")
    mislabeled = valid.model_copy(deep=True)
    mislabeled.evidence[0].data[0].label = "Doanh thu hoàn thành"
    with pytest.raises(AssertionError):
        audit_primary(mislabeled, "pending")
    pair = ask("Tổng cộng tiền đơn chờ ngày 08/12/2026 so với ngày trước")
    assert "-50 đ" in pair.message
    audit_primary(pair, "pending")
    inverted = pair.model_copy(deep=True)
    inverted.message = inverted.message.replace("-50 đ", "50 đ")
    inverted.evidence[0].data[-1].value = "50"
    with pytest.raises(AssertionError):
        audit_primary(inverted, "pending")
