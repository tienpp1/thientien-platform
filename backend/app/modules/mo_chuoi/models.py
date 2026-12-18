"""§11, §15. Content and search live on the version, never on a future title."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.platform.models import Timestamped


class Category(Timestamped, Base):
    __tablename__ = "doc_category"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("doc_category.id"))
    sort_order: Mapped[int]
    revision: Mapped[int] = mapped_column(default=1)
    seed_key: Mapped[str | None] = mapped_column(unique=True)


class Document(Timestamped, Base):
    __tablename__ = "document"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_key: Mapped[UUID] = mapped_column(unique=True)
    branches: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    revision: Mapped[int] = mapped_column(default=1)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Version(Timestamped, Base):
    __tablename__ = "document_version"
    __table_args__ = (
        UniqueConstraint("document_id", "version_no"),
        UniqueConstraint("document_id", "id"),
        Index(
            "ix_doc_one_draft",
            "document_id",
            unique=True,
            postgresql_where=text("published_at IS NULL"),
        ),
        Index("ix_doc_search", "search_vector", postgresql_using="gin"),
        CheckConstraint("read_deadline_days IS NULL OR read_deadline_days >= 1"),
        CheckConstraint(
            "published_at IS NULL OR (file_path IS NOT NULL AND starts_at IS NOT NULL "
            "AND (NOT must_read OR read_deadline_days IS NOT NULL))"
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"))
    version_no: Mapped[int]
    title: Mapped[str]
    description: Mapped[str]
    tags: Mapped[list[str]] = mapped_column(ARRAY(String))
    category_id: Mapped[int] = mapped_column(ForeignKey("doc_category.id"))
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    change_note: Mapped[str]
    effective_date: Mapped[date]
    must_read: Mapped[bool]
    read_deadline_days: Mapped[int | None]
    file_path: Mapped[str | None] = mapped_column(unique=True)
    filename: Mapped[str] = mapped_column(default="")
    mime: Mapped[str] = mapped_column(default="")
    size: Mapped[int] = mapped_column(default=0)
    sha256: Mapped[str] = mapped_column(default="")
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extracted_text: Mapped[str] = mapped_column(default="")
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Grant(Timestamped, Base):
    __tablename__ = "document_access"
    __table_args__ = (
        CheckConstraint("company OR branch IS NOT NULL OR role IS NOT NULL OR user_id IS NOT NULL"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("document_version.id"), index=True)
    branch: Mapped[str | None] = mapped_column(ForeignKey("branch.code"))
    role: Mapped[str | None]
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    company: Mapped[bool]


class Delivery(Timestamped, Base):
    __tablename__ = "document_delivery"
    __table_args__ = (
        Index(
            "ix_doc_live",
            "user_id",
            "version_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("document_version.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    branch: Mapped[str] = mapped_column(ForeignKey("branch.code"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn: Mapped[bool] = mapped_column(default=False)


class Read(Timestamped, Base):
    __tablename__ = "document_read"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "version_id"], ["document_version.document_id", "document_version.id"]
        ),
    )
    document_id: Mapped[int]
    version_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), primary_key=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    late: Mapped[bool]
