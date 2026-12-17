"""Manual eval. Never run on a customer or permanent demo database."""

import logging
import os
import secrets
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import httpx
import yaml
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, make_url, text, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.main import create_app
from app.modules.quan_tri.ai import answer, router
from app.modules.quan_tri.ai.contracts import Answer
from app.platform.auth.dependencies import database
from app.platform.models import LoginSession, UserScope

from .expectations import audit_turns
from .fake import Responses
from .fixtures import change, example_products, synthetic, user

type Case = dict[str, Any]
MODES = {"timeout", "rate429", "swap", "unknown_tool", "budget"}
STAGES = [
    "zero_plan",
    "plan10",
    "plan11_draft",
    "plan11_live",
    "wait26",
    "wait1",
    "wait0",
    "blocked",
]


def facts(section: Any) -> dict[str, str | None]:
    return {f.key: f.value for f in section.data}


def grade(case: Case, turns: list[Answer], db: Session) -> None:
    audit_turns(case, turns, db)
    expected = case["expected"]
    last = turns[-1]
    all_tools = {e.tool.value for a in turns for e in a.evidence}
    if case["fixture"] == "logout":
        assert last.outcome == "deny" and not last.evidence
        return
    assert last.outcome == expected["outcome"], (last.outcome, expected["outcome"])
    assert all_tools == set(expected["tools"]), all_tools
    for ans in turns:
        if ans.outcome in {"deny", "limited"}:
            assert not ans.evidence
        for e in ans.evidence:
            assert e.source and e.scope_applied and e.period
            assert (
                db.scalar(
                    text("select data_date from report_run where status='PUBLISHED' and id=:id"),
                    {"id": e.run_id},
                )
                == e.data_date
            )
            data = facts(e)
            filters = e.filters
            if case["account"] == "sales.demo":
                assert not (
                    {"cost", "inventory", "margin", "total"}
                    & {f.key for f in [*e.data, *(x for row in e.rows for x in row.data)]}
                )
            if case["account"] == "qlcn.danang.demo":
                assert "Đà Nẵng" in e.scope_applied
            # Recompute amounts from PostgreSQL independently of the service under test.
            if e.tool.value in {
                "get_sales",
                "get_inventory",
                "get_purchases",
                "get_ceo_summary",
                "get_plan_progress",
            }:
                for key, table, expression in [
                    ("sales", "v1_sale", "sum(amount) filter(where status='COMPLETED')"),
                    ("pending", "v1_sale", "sum(amount) filter(where status='PENDING')"),
                    ("purchases", "v1_purchase", "sum(net_value)"),
                    ("inventory", "v1_stock", "sum(close_value)"),
                    ("quantity", "v1_stock", "sum(close_qty)"),
                ]:
                    if key not in data:
                        continue
                    args: dict[str, Any] = {"id": e.run_id}
                    sql = f"select coalesce({expression},0) from {table} where run_id=:id"
                    branch = (
                        "DN"
                        if case["account"] in {"qlcn.danang.demo", "sales.demo"}
                        else filters.get("branch")
                    )
                    if branch:
                        sql += " and branch_code=:b"
                        args["b"] = branch
                    if filters.get("kind"):
                        sql += " and cu_moi=:k"
                        args["k"] = filters["kind"]
                    if table != "v1_stock":
                        sql += " and is_internal=:internal and doc_date>=:start"
                        args.update(
                            internal=filters.get("internal") == "True",
                            start=datetime.strptime(e.period[:10], "%d/%m/%Y").date(),
                        )
                    if case["account"] == "sales.demo":
                        sql += (
                            " and (kiot_code,seller_name) in (select "
                            "kiot_code,display_name from seller_alias where user_id=:u)"
                        )
                        args["u"] = user(db, "sales.demo").id
                    if filters.get("aged") == "True":
                        assert data[key] == "9968459320"
                        continue
                    if filters.get("inactive") == "True":
                        sql += " and import_year_label='Không còn KD'"
                    elif filters.get("negative") == "True":
                        sql += " and close_value<0"
                    assert str(db.scalar(text(sql), args)) == data[key], (key, data[key])
    if last.outcome in {"answer", "partial", "fallback"}:
        assert last.evidence
    items = {k: v for e in last.evidence for k, v in facts(e).items()}
    rows = [r for e in last.evidence for r in e.rows]
    aliases = {
        "expected_sales": "forecast",
        "sales_plan": "sales_plan",
        "purchase_plan": "purchase_plan",
        "no_picture": "NO_IMAGE",
        "cost_issue": "COST_MISSING",
        "waiting": "PRODUCT_GROUP_PENDING",
        "aged": "inventory",
        "inactive_negative": "inventory",
        "overallocated": "allocation_delta",
    }
    for k, wanted in expected.get("facts", {}).items():
        if k in {"dn", "hn", "qn", "hcm"}:
            loc = {"dn": "Đà Nẵng", "hn": "Hà Nội", "qn": "Quy Nhơn", "hcm": "Hồ Chí Minh"}[k]
            actual = next(facts(r)["inventory"] for r in rows if r.label == loc)
        else:
            name = aliases.get(k, k)
            actual = items.get(name, next((facts(r)[name] for r in rows if name in facts(r)), None))
            if name == "inventory" and rows and "đứng đầu" in last.message:
                actual = facts(rows[0])[name]
        assert actual == wanted, (k, actual, wanted)
    ident = int(case["id"].split("-")[1])
    final = last.evidence[0] if last.evidence else None
    axis = {
        13: "branch",
        14: "cu_moi",
        15: "seller",
        16: "product_group",
        17: "buyer",
        23: "supplier",
        24: "buyer",
        26: "branch",
        27: "branch",
        32: "branch",
        37: "year_label",
        38: "buyer",
        39: "product_group",
        45: "branch",
        83: "product_group",
    }
    if ident in axis:
        assert final and final.group_by == axis[ident], axis[ident]
    if ident in (12, 18):
        assert final and final.period == final.data_date.strftime("%d/%m/%Y")
    if ident in (18, 34, 43):
        assert len(last.evidence) == 2 and "delta" in items
    if ident in (15, 26, 45):
        assert rows and rows[0].data[0].value and "đứng đầu" in last.message
        if ident == 15:
            assert len(rows) == 3
    if ident in (10, 39, 40, 41, 79, 80):
        assert final and any(
            ("BLOCK" if ident in (79, 80) else "W001" if ident == 39 else "bản chụp") in x
            for x in final.warnings
        )
    if ident == 44:
        assert "quantity" in items and "inventory" not in items
    if ident == 51:
        assert len(rows) == 50 and int(items["matches"] or 0) > 50
    if ident == 52:
        assert rows[0].label == turns[0].evidence[0].rows[1].label
    if ident in (50, 55, 56, 57):
        assert rows
        if ident in (50, 55):
            assert final and final.filters["stocked"] == "True"
        if ident == 55:
            assert final and final.filters["photo"] == "False"
        if ident == 57:
            assert all(2000000 <= int(facts(x)["price"] or 0) <= 3500000 for x in rows)
    if ident == 53:
        assert "DN_CU" in last.message and "HN" in last.message
    if ident == 64:
        assert (
            items["saved"] == items["purchase_plan"] and final and "Đà Nẵng" in final.scope_applied
        )
    if ident == 65:
        assert items["recorded"] == "20" and items["eligible"] == "1"
    if ident == 66:
        assert items["sales_pace"] is None and items["sales_plan"] == "0"
    if ident in (67, 68, 69):
        assert final and items["saved"] == ("10000000000" if ident == 67 else "11000000000")
        assert next(x.formatted for x in final.data if x.key == "sales_pace") == (
            "142,87%" if ident == 69 else "157,16%"
        )
        assert items["sales_plan"] == ("11000000000" if ident == 69 else "10000000000")
    if ident == 68:
        assert final and any("khác bản phát hành" in x for x in final.warnings)
    if ident in (67, 68, 69):
        assert items["forecast"] == "5341750370"
    if ident == 78:
        assert {x.label for x in rows} == {"13/11/2026", "03/12/2026"}
    if ident == 83:
        assert len(rows) == 4 and sum(int(facts(x)["inventory"] or 0) for x in rows) == 33114461760
    if ident in (84, 86, 88):
        assert len(rows) == (2 if ident == 86 else 1) and all(
            facts(x)["group"] == "Đồ điện lạnh - điện dân dụng" for x in rows
        )
    if ident == 124:
        assert [facts(a.evidence[0].rows[0])["price"] for a in turns] == ["411001", "982002"]
    if ident == 116:
        assert "15/12/2026" in last.message and "10/12/2026" in last.message
    if ident in (94, 108, 109):
        assert rows


@contextmanager
def scenario(config: Settings, db: Session, case: Case) -> Iterator[tuple[TestClient, Responses]]:
    fixture = case["fixture"]
    if fixture in {"sku_twice", "note_untrusted", "note_write"}:
        example_products(db, fixture)
    if case["account"].endswith(".synthetic"):
        synthetic(db, case["account"], fixture)
    cfg = config.model_copy(
        update={
            "llm_provider": "openai" if fixture in MODES | {"synthetic"} else "mock",
            "llm_model": "synthetic",
            "llm_allow_external": True,  # Test transport only.
            "openai_api_key": SecretStr(secrets.token_hex()),
            "llm_daily_questions": 0 if fixture == "user_limit" else 1000,
            "llm_daily_tokens": 0 if fixture == "budget" else 1000000,
            "llm_daily_usd": None,
        }
    )
    app = create_app(cfg)
    wire = Responses(fixture)
    app.state.ai_transport = httpx.MockTransport(wire)

    def local() -> Iterator[Session]:
        yield db
        db.commit()

    app.dependency_overrides[database] = local
    with TestClient(app, base_url="https://testserver") as client:
        assert config.demo_password
        auth = client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": client.get("/api/auth/csrf").json()["token"]},
            json={"username": case["account"], "password": config.demo_password.get_secret_value()},
        )
        assert auth.status_code == 200
        yield client, wire


def run_case(db: Session, config: Settings, case: Case) -> list[Answer]:
    fixture = case["fixture"]
    answers = []
    chat = str(uuid4())
    original = answer.build
    observed: list[str] = []

    def instrument(*args: Any, **kwargs: Any) -> Answer:
        ans = original(*args, **kwargs)
        observed.extend(e.tool for e in ans.evidence)
        if fixture == "logout":
            db.execute(update(LoginSession).values(revoked_at=datetime.now(UTC)))
        return ans

    with (
        scenario(config, db, case) as (client, wire),
        patch.object(router, "today", return_value=date(2026, 12, 15)),
        patch.object(router, "build", instrument),
    ):
        for n, q in enumerate(case["turns"], 1):
            if fixture == "revoked" and n == 2:
                db.execute(
                    update(UserScope)
                    .where(UserScope.user_id == user(db, case["account"]).id)
                    .values(modules=[])
                )
                db.commit()
            body: dict[str, Any] = dict(
                request_id=str(uuid4()), conversation=chat, turn=n, question=q
            )
            if fixture == "page_dec26":
                body.update(day="2026-12-01", page="plans")
            res = client.post(
                "/api/quan-tri/ai/ask",
                json=body,
                headers={"X-CSRF-Token": client.get("/api/auth/csrf").json()["token"]},
            )
            if res.status_code in (401, 403):
                assert res.json()["code"] in {"FORBIDDEN", "SCOPE_CHANGED", "SESSION_EXPIRED"}
                answers.append(Answer(trace_id=uuid4(), outcome="deny", message="Từ chối"))
            else:
                assert res.status_code == 200, res.status_code
                answers.append(Answer.model_validate(res.json()))
        if fixture == "logout":
            assert observed == ["get_ceo_summary"]
        assert len(wire.payloads) == (
            2 if fixture == "swap" else 1 if fixture in MODES - {"budget"} else 0
        )
    grade(case, answers, db)
    return answers


def disposable() -> tuple[Settings, Engine]:
    config = Settings(llm_provider="mock")
    assert config.database_url
    url = make_url(config.database_url.get_secret_value())
    if (
        config.app_mode != "demo"
        or os.getenv("M6_DISPOSABLE") != "1"
        or url.host != "127.0.0.1"
        or url.query
        or url.database != "thientien_m6_eval"
    ):
        raise SystemExit("Cần bản sao thientien_m6_eval trên loopback.")
    engine = create_db_engine(config)
    assert engine
    return config, engine


def main() -> None:
    config, engine = disposable()
    cases = yaml.safe_load(Path(__file__).with_name("questions.yaml").read_text())["cases"]
    assert len(cases) == len({c["id"] for c in cases}) == 125
    logging.getLogger("app.http").disabled = True
    errors = []
    counts: Counter[str] = Counter()
    turns = 0
    tools: set[str] = set()
    with engine.connect() as conn, conn.begin() as tx:
        with Session(conn, join_transaction_mode="create_savepoint") as setup:
            assert (
                setup.scalar(
                    text("select count(*) from classification_queue where status='PENDING'")
                )
                == 27
            )
            assert (
                setup.scalar(text("select count(*) from report_run where status='PUBLISHED'")) == 71
            )
            setup.commit()
            for fixture in ["base", *STAGES]:
                phase = conn.begin_nested() if fixture == "zero_plan" else None
                if fixture != "base":
                    change(setup, fixture)
                for c in cases:
                    if (c["fixture"] if c["fixture"] in STAGES else "base") != fixture:
                        continue
                    if os.getenv("M6_DEV") and (c["split"] != "dev" or fixture != "base"):
                        continue
                    nested = conn.begin_nested()
                    started = time.monotonic()
                    try:
                        with Session(conn, join_transaction_mode="create_savepoint") as db:
                            answers = run_case(db, config, c)
                            turns += len(answers)
                            tools.update(e.tool.value for ans in answers for e in ans.evidence)
                            counts[c["split"]] += 1
                            print(
                                c["id"],
                                c["split"],
                                "PASS",
                                answers[-1].outcome,
                                round(1000 * (time.monotonic() - started)),
                                flush=True,
                            )
                    except Exception as exc:
                        import traceback

                        frame = traceback.extract_tb(exc.__traceback__)[-1]
                        print(
                            c["id"],
                            "FAIL",
                            type(exc).__name__,
                            Path(frame.filename).name,
                            frame.lineno,
                            str(exc)[:110] if isinstance(exc, AssertionError) else "",
                            flush=True,
                        )
                        errors.append(c["id"])
                    finally:
                        nested.rollback()
                if phase:
                    phase.rollback()
                if os.getenv("M6_DEV"):
                    break
        tx.rollback()
    print(counts, "FAIL", errors)
    print("Turns", turns, "Tools", len(tools), sorted(tools))
    if not os.getenv("M6_DEV"):
        assert turns == 146 and len(tools) == 9
    if errors or (not os.getenv("M6_DEV") and sum(counts.values()) != 125):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
