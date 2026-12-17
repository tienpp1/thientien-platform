"""Test-only backend for Playwright. All SDK requests terminate in MockTransport."""

import os
import secrets
from contextvars import ContextVar

import httpx
from pydantic import SecretStr
from sqlalchemy import make_url
from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import Settings
from app.main import create_app

from .fake import Responses

settings = Settings(
    openai_api_key=SecretStr(secrets.token_hex()),
    llm_model="synthetic",
    llm_daily_tokens=1000000,
    llm_daily_usd=None,
)
url = make_url(settings.database_url.get_secret_value()) if settings.database_url else None
if (
    os.getenv("M6_HTTP_FIXTURE") != "1"
    or os.getenv("M4_DISPOSABLE") != "1"
    or settings.app_mode != "demo"
    or not url
    or url.host != "127.0.0.1"
    or url.database != "thientien_m4"
    or url.query
):
    raise RuntimeError("Chỉ dùng với bản sao demo thientien_m4 trên loopback.")

app = create_app(settings)
calls: ContextVar[list[str]] = ContextVar("calls")


def respond(request: httpx.Request) -> httpx.Response:
    response = Responses("interpret")(request)
    calls.get().append(request.url.path)
    return response


@app.middleware("http")
async def count_calls(request: Request, call_next: RequestResponseEndpoint) -> Response:
    # The list is private to this request, including work in the sync endpoint.
    observed: list[str] = []
    token = calls.set(observed)
    try:
        response = await call_next(request)
        response.headers["X-Test-SDK-Calls"] = str(len(observed))
        return response
    finally:
        calls.reset(token)


app.state.ai_transport = httpx.MockTransport(respond)
