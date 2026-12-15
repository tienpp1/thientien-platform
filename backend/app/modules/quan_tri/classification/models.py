"""§15. Các bảng của bộ quy tắc. Dữ liệu V1 theo ngày nằm ở mốc M3."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.platform.models import Timestamped


class RuleConfigVersion(Timestamped, Base):
    __tablename__ = "rule_config_version"
    __table_args__ = (
        Index(
            "uq_rule_config_active", "is_active", unique=True, postgresql_where=text("is_active")
        ),
    )
    version: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB)
    note: Mapped[str]
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    is_active: Mapped[bool]


class ProductGroupRule(Timestamped, Base):
    kiot_code: Mapped[str | None] = mapped_column(ForeignKey("kiot.code"))
    __tablename__ = "product_group_rule"
    __table_args__ = (
        CheckConstraint("scope IN ('code', 'family', 'keyword')", name="ck_group_scope"),
        CheckConstraint("group_code IN ('G1', 'G2', 'G3', 'G4')", name="ck_group_code"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[str]
    pattern: Mapped[str]
    group_code: Mapped[str]
    priority: Mapped[int]
    created_by: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    active: Mapped[bool]
    note: Mapped[str | None]


class ProductClassification(Timestamped, Base):
    __tablename__ = "product_classification"
    __table_args__ = (
        CheckConstraint("cu_moi IN ('OLD', 'NEW')", name="ck_product_kind"),
        CheckConstraint(
            "product_group IN ('G1', 'G2', 'G3', 'G4', 'PENDING')", name="ck_product_group"
        ),
    )
    kiot_code: Mapped[str] = mapped_column(ForeignKey("kiot.code"), primary_key=True)
    product_code: Mapped[str] = mapped_column(primary_key=True)
    rule_version: Mapped[int] = mapped_column(
        ForeignKey("rule_config_version.version"), primary_key=True
    )
    cu_moi: Mapped[str]
    buyer_name: Mapped[str | None]
    buyer_source: Mapped[str | None]
    import_date: Mapped[date | None]
    import_year_label: Mapped[str]
    product_group: Mapped[str]
    product_group_rule_id: Mapped[int | None] = mapped_column(ForeignKey("product_group_rule.id"))
    warnings: Mapped[list[str]] = mapped_column(ARRAY(String))
    rule_ids: Mapped[list[str]] = mapped_column(ARRAY(String))
    classified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
