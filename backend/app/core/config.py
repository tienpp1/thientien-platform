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
