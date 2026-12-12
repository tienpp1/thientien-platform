import pytest
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text

from app.core.config import VERSION, Settings
from app.core.db import create_db_engine
from app.main import create_app

pytestmark = pytest.mark.integration


def test_health_and_extensions_on_local_postgres() -> None:
    dsn = Settings().test_database_url
    if not dsn:
        pytest.skip("Cần TEST_DATABASE_URL để kiểm tra PostgreSQL cục bộ.")
    url = make_url(dsn.get_secret_value())
    if url.host not in {"127.0.0.1", "::1"} or url.query or url.database != "thientien_test":
        pytest.fail("TEST_DATABASE_URL phải dùng loopback và cơ sở dữ liệu thientien_test.")

    settings = Settings(database_url=dsn)
    with TestClient(create_app(settings)) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": VERSION, "db": "ok"}

    engine = create_db_engine(settings)
    assert engine is not None
    try:
        with engine.connect() as connection:
            extensions = connection.execute(
                text("SELECT extname FROM pg_extension WHERE extname IN ('unaccent', 'pg_trgm')")
            ).scalars()
            assert set(extensions) == {"unaccent", "pg_trgm"}
            assert (
                int(connection.execute(text("SHOW server_version_num")).scalar_one()) // 10000 == 16
            )
    finally:
        engine.dispose()
