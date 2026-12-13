"""Nền tảng dùng chung, AGENTS.md §15."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Branch(Timestamped, Base):
    __tablename__ = "branch"

    code: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    sort_order: Mapped[int]


class Kiot(Timestamped, Base):
    __tablename__ = "kiot"

    code: Mapped[str] = mapped_column(primary_key=True)
    branch_code: Mapped[str] = mapped_column(ForeignKey("branch.code"))
    name: Mapped[str]
    cu_moi_mode: Mapped[str]
    source_type: Mapped[str]
    retailer: Mapped[str | None]
    is_active: Mapped[bool] = mapped_column(default=True)


class User(Timestamped, Base):
    __tablename__ = "app_user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    full_name: Mapped[str]
    password_hash: Mapped[str]
    totp_secret_enc: Mapped[bytes | None]
    last_totp_step: Mapped[int | None]
    status: Mapped[str] = mapped_column(default="active")
    role: Mapped[str]
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_attempts: Mapped[int] = mapped_column(default=0)
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserScope(Timestamped, Base):
    __tablename__ = "user_scope"

    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), primary_key=True)
    modules: Mapped[list[str]] = mapped_column(ARRAY(String))
    branch_codes: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    kiot_codes: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    buyer_scope: Mapped[str | list[str]] = mapped_column(JSONB)
    seller_scope: Mapped[str | list[str]] = mapped_column(JSONB)
    flags: Mapped[dict[str, bool]] = mapped_column(JSONB)


class BuyerAlias(Timestamped, Base):
    __tablename__ = "buyer_alias"

    branch_code: Mapped[str] = mapped_column(ForeignKey("branch.code"), primary_key=True)
    buyer_name: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), index=True)


class SellerAlias(Timestamped, Base):
    __tablename__ = "seller_alias"

    kiot_code: Mapped[str] = mapped_column(ForeignKey("kiot.code"), primary_key=True)
    raw_name: Mapped[str] = mapped_column(primary_key=True)
    display_name: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), index=True)


class LoginSession(Timestamped, Base):
    __tablename__ = "session"

    id_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip: Mapped[str]
    user_agent: Mapped[str]


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_action_ip_at", "action", "ip", "at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    action: Mapped[str]
    object_type: Mapped[str]
    object_id: Mapped[str | None]
    detail: Mapped[dict[str, str]] = mapped_column(JSONB)
    ip: Mapped[str]
    result: Mapped[str]
