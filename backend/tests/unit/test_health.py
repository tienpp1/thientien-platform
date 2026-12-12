import json
from io import StringIO
from uuid import UUID

from fastapi.testclient import TestClient
from pydantic import SecretStr
from pytest import MonkeyPatch
from sqlalchemy.exc import OperationalError

from app.core.config import VERSION, Settings
from app.core.logging import handler
from app.main import create_app


def test_unconfigured_health_and_private_request_log(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(Settings, "model_config", Settings.model_config | {"env_file": None})
    stream = StringIO()
    monkeypatch.setattr(handler, "stream", stream)
    with TestClient(create_app(Settings())) as client:
        response = client.get("/health?customer=PII-TEST", headers={"X-Request-ID": "UNTRUSTED"})
        request_id = response.headers["x-request-id"]

        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"
        assert response.json() == {"status": "degraded", "version": VERSION, "db": "unconfigured"}
        assert UUID(request_id).version == 4
        assert client.get("/health").headers["x-request-id"] != request_id

    lines = stream.getvalue()
    event = json.loads(lines.splitlines()[0])
    assert event["request_id"] == request_id
    assert event["status_code"] == 503
    assert "PII-TEST" not in lines
    assert "UNTRUSTED" not in lines


def test_health_hides_database_errors(monkeypatch: MonkeyPatch) -> None:
    def fail_ping(*_args: object) -> None:
        raise OperationalError("select", {}, RuntimeError("private test detail"))

    monkeypatch.setattr("app.main.ping_db", fail_ping)
    settings = Settings(
        database_url=SecretStr("postgresql+psycopg://test@127.0.0.1/test"),
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "version": VERSION, "db": "unavailable"}
