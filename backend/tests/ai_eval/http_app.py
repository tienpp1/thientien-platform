"""Test-only backend for Playwright. All SDK requests terminate in MockTransport."""

import os
import secrets

import httpx
from pydantic import SecretStr
from sqlalchemy import make_url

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
app.state.ai_transport = httpx.MockTransport(Responses("interpret"))
