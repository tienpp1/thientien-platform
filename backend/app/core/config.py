from datetime import date
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

VERSION = version("thientien-backend")
ENV_FILE = Path(__file__).resolve().parents[3] / "infra" / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8-sig",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_mode: Literal["demo", "production"] = "demo"
    database_url: SecretStr | None = None
    test_database_url: SecretStr | None = None
    demo_password: SecretStr | None = None
    app_encryption_key: SecretStr | None = None
    demo_require_totp: bool = False
    login_ip_limit: int = 30
    demo_simulation: bool = False
    release: str = VERSION
    backup_enabled: bool = False
    document_root: Path = ENV_FILE.parents[1] / "data" / "files"
    llm_provider: Literal["mock", "auto", "openai"] = "auto"
    openai_api_key: SecretStr | None = None
    llm_model: str = ""
    llm_allow_external: bool | None = (
        None  # Unset uses the demo policy. Explicit False always wins.
    )
    llm_daily_questions: int = 200
    llm_daily_tokens: int = 100000
    llm_daily_usd: Decimal | None = None
    llm_price_date: date | None = None
    llm_input_per_million: Decimal | None = None
    llm_output_per_million: Decimal | None = None
    llm_trace_days: int = 180
