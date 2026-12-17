import json
import secrets
from datetime import date
from decimal import Decimal
from time import monotonic
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from ai_eval.fake import Responses
from pydantic import SecretStr

from app.core.config import Settings
from app.modules.quan_tri.ai.contracts import Answer, Evidence, Intent, Tool, fact
from app.modules.quan_tri.ai.providers.client import FAILURES, OpenAIProvider, configuration, cost


def config() -> Settings:
    return Settings(
        llm_provider="auto",
        llm_model="synthetic",
        openai_api_key=SecretStr(secrets.token_hex()),
        app_mode="demo",
        llm_allow_external=None,
    )


def test_cost_policy() -> None:
    c = config()
    assert configuration(c) == "openai"
    c.app_mode = "production"
    assert configuration(c) == "internal_only"
    c.llm_allow_external = True
    assert configuration(c) == "openai"
    c.llm_model = ""
    assert configuration(c) == "missing_model"
    c.llm_provider = "mock"
    assert configuration(c) == "mock"
    c.llm_price_date = None
    assert cost(c, 50, 10) is None
    c.llm_input_per_million = Decimal("0.1")
    c.llm_output_per_million = Decimal("1.2")
    c.llm_price_date = date(2026, 1, 1)
    assert cost(c, 50, 10) == Decimal("0.000017")


@pytest.mark.parametrize(
    "mode",
    [
        "ok",
        "model",
        "offline",
        "quota",
        "number",
        "unknown_tool",
        "duplicate",
        "extra",
        "key",
        "rate429",
        "server",
        "timeout",
        "incomplete",
        "refusal",
        "swap",
    ],
)
def test_http(mode: str) -> None:
    c = config()
    wire = Responses(mode)
    provider = OpenAIProvider(c, monotonic() + 29, httpx.MockTransport(wire))
    plan = Intent(tools=[Tool.SEARCH], q="private name", sku="TEST234", kiot="B2")
    if mode not in ("ok", "swap", "number"):
        with pytest.raises(FAILURES):
            provider.select(plan, {Tool.SEARCH})
        assert len(wire.payloads) == 1
        return
    assert provider.select(plan, {Tool.SEARCH}) == plan.tools
    evidence = Evidence(
        tool=Tool.SEARCH,
        title="private name",
        scope_applied="B2",
        period="2026",
        data_date=date(2026, 11, 1),
        run_id=456789,
        source="demo",
        data=[fact("a", "test", 987654321)],
    )
    result = Answer(
        trace_id=uuid4(), outcome="answer", message="TEST234", evidence=[evidence, evidence]
    )
    assert provider.verify(result) == (mode == "ok")
    assert provider.usage.incoming == 60 and provider.usage.outgoing == 20
    assert [f["name"] for f in wire.payloads[0]["tools"]] == ["search_products"]
    assert wire.payloads[0]["instructions"] == wire.payloads[1]["instructions"]
    body = json.dumps(wire.payloads)
    assert c.openai_api_key
    for secret in [
        "private name",
        "987654321",
        "TEST234",
        "456789",
        "B2",
        c.openai_api_key.get_secret_value(),
    ]:
        assert secret not in body
    with pytest.raises(ValueError):
        provider.call()


def test_explicit_opt_out_in_demo() -> None:
    c = config()
    c.llm_allow_external = False
    assert configuration(c) == "internal_only"


def test_late_completion_does_not_get_a_second_call() -> None:
    wire = Responses("ok")
    provider = OpenAIProvider(config(), 100.0, httpx.MockTransport(wire))
    with (
        patch("app.modules.quan_tri.ai.providers.client.monotonic", side_effect=[90, 90, 99]),
        pytest.raises(ValueError),
    ):
        provider.select(Intent(tools=[Tool.SALE]), {Tool.SALE})
    assert len(wire.payloads) == 1 and not provider.selected
