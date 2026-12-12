from sqlalchemy import BigInteger, create_engine, make_url, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import Settings
from app.core.money import Vnd


class Base(DeclarativeBase):
    type_annotation_map = {Vnd: BigInteger()}  # noqa: RUF012


def create_db_engine(settings: Settings) -> Engine | None:
    if settings.database_url is None:
        return None

    url = make_url(settings.database_url.get_secret_value())
    if url.drivername != "postgresql+psycopg":
        raise ValueError("DATABASE_URL must use postgresql+psycopg")

    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 2},
    )


def ping_db(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("SET LOCAL statement_timeout = 2000"))
        connection.execute(text("SELECT 1"))
