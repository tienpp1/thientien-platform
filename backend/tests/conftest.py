import secrets
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi import Response
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import make_url
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.demo.accounts import seed_accounts
from app.main import create_app
from app.platform.auth.dependencies import database


@dataclass
class Platform:
    client: TestClient
    db: Session
    config: Settings

    def csrf(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.client.get("/api/auth/csrf").json()["token"]}

    def login(self, name: str, password: str | None = None, otp: str = "") -> int:
        assert self.config.demo_password
        return int(
            self.client.post(
                "/api/auth/login",
                headers=self.csrf(),
                json={
                    "username": name,
                    "password": password or self.config.demo_password.get_secret_value(),
                    "otp": otp,
                },
            ).status_code
        )


@pytest.fixture
def platform_db() -> Iterator[Platform]:
    dsn = Settings().test_database_url
    if not dsn:
        pytest.fail("Cần TEST_DATABASE_URL cho ma trận phân quyền.")
    url = make_url(dsn.get_secret_value())
    if url.host not in {"127.0.0.1", "::1"} or url.query or url.database != "thientien_test":
        pytest.fail("Chỉ dùng thientien_test qua loopback.")
    config = Settings(
        database_url=dsn,
        app_mode="demo",
        demo_password=SecretStr(secrets.token_urlsafe()),
        app_encryption_key=SecretStr(secrets.token_urlsafe(32)),
        demo_require_totp=False,
    )
    engine = create_db_engine(config)
    assert engine
    app = create_app(config)
    try:
        with engine.connect() as conn, conn.begin() as transaction:

            def isolated(response: Response) -> Iterator[Session]:
                with Session(conn, join_transaction_mode="create_savepoint") as session:
                    yield session
                    session.commit()

            app.dependency_overrides[database] = isolated
            with Session(conn, join_transaction_mode="create_savepoint") as db:
                seed_accounts(db, config)
                db.commit()
                with TestClient(app, base_url="https://testserver") as client:
                    yield Platform(client, db, config)
            transaction.rollback()
    finally:
        engine.dispose()
