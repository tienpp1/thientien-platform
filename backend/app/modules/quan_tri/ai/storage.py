"""§12/15. Ephemeral structured state and content-free request ledger."""

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.core.db import Base

chat = Table(
    "chat_session",
    Base.metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", ForeignKey("app_user.id"), nullable=False),
    Column("binding", String, nullable=False),
    Column("turn", Integer, nullable=False),
    Column("state", JSONB, nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
)
messages = Table(
    "chat_message",
    Base.metadata,
    Column("trace", Uuid, primary_key=True),
    Column("user_id", ForeignKey("app_user.id"), nullable=False),
    Column("request_id", Uuid, nullable=False),
    Column("conversation", Uuid, nullable=False),
    Column("day", Date, nullable=False, index=True),
    Column("reserved", Integer, nullable=False),
    Column("cost", Numeric(24, 12)),
    Column("tokens_in", Integer, nullable=False),
    Column("tokens_out", Integer, nullable=False),
    Column("detail", JSONB, nullable=False),
    Column("feedback", String),
    UniqueConstraint("user_id", "request_id"),
)
