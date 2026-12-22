"""§15. Dòng nguồn và V1 dùng chung khóa (lần chạy, Kiot, tham chiếu)."""

from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

from app.core.db import Base

timestamp = DateTime(timezone=True)


def table(name: str, *columns: Column[Any] | CheckConstraint | UniqueConstraint) -> Table:
    return Table(
        name,
        Base.metadata,
        *columns,
        Column("created_at", timestamp, nullable=False, server_default=func.now()),
        Column(
            "updated_at", timestamp, nullable=False, server_default=func.now(), onupdate=func.now()
        ),
    )


def strings(*names: str) -> list[Column[str]]:
    return [Column(name, String, nullable=False) for name in names]


def numbers(*names: str) -> list[Column[int]]:
    return [Column(name, BigInteger, nullable=False) for name in names]


def run_key() -> Column[int]:
    return Column("run_id", Integer, ForeignKey("report_run.id"), primary_key=True)


def reference() -> list[Column[Any]]:
    return [
        run_key(),
        Column("kiot_code", String, primary_key=True),
        Column("source_ref", String, primary_key=True),
    ]


def source() -> list[Column[Any]]:
    return [*reference(), Column("data_date", Date, nullable=False)]


def document() -> list[Column[Any]]:
    return [*strings("doc_code"), Column("doc_date", Date, nullable=False)]


def v1() -> list[Column[Any]]:
    return [
        *reference(),
        *strings("branch_code", "product_code", "product_name", "cu_moi"),
        Column("buyer_name", String),
        Column("buyer_source", String),
        Column("import_date", Date),
        *strings("import_year_label", "product_group", "family_key"),
        Column("product_group_rule_id", ForeignKey("product_group_rule.id")),
        Column("is_service", Boolean, nullable=False),
        Column("rule_version", ForeignKey("rule_config_version.version"), nullable=False),
        *(Column(key, ARRAY(String), nullable=False) for key in ("rule_ids", "warnings", "blocks")),
    ]


run = table(
    "report_run",
    Column("id", Integer, primary_key=True),
    Column("data_date", Date, nullable=False),
    Column("run_at", timestamp, server_default=func.now(), nullable=False),
    Column("source_summary", JSONB, nullable=False),
    Column("rule_version", ForeignKey("rule_config_version.version"), nullable=False),
    *strings("status"),
    Column("published_at", timestamp),
    Column("published_by", ForeignKey("app_user.id")),
    CheckConstraint("status IN ('DRAFT','BLOCKED','PUBLISHED','SUPERSEDED')"),
)
Index(
    "one_publication_per_day",
    run.c.data_date,
    unique=True,
    postgresql_where=text("status = 'PUBLISHED'"),
)
checks = table(
    "check_result",
    run_key(),
    Column("code", String, primary_key=True),
    *strings("level", "status"),
    Column("detail", JSONB, nullable=False),
)
snapshot = table("report_snapshot", run_key(), Column("payload", JSONB, nullable=False))
product = table(
    "src_product",
    *source(),
    *strings("code", "name", "category_path", "brand"),
    Column("base_price", BigInteger),
    Column("cost", BigInteger),
    *numbers("on_hand"),
    Column("images", JSONB, nullable=False),
    Column("is_active", Boolean, nullable=False),
    Column("created_at_src", timestamp),
)
Index("src_product_lookup", product.c.run_id, product.c.kiot_code, product.c.code)
purchase = table(
    "src_purchase_line",
    *source(),
    *document(),
    *strings(
        "supplier_code", "supplier_name", "product_code", "product_name", "category_path", "brand"
    ),
    *numbers("qty", "gross_value", "return_value", "net_value"),
)
sale = table(
    "src_sale_line",
    *source(),
    *strings("status"),
    *document(),
    *strings(
        "seller_raw",
        "customer_code",
        "customer_name",
        "product_code",
        "product_name",
        "category_path",
    ),
    *numbers("qty", "list_value", "amount"),
)
stock = table(
    "src_stock_line",
    *source(),
    *strings("product_code", "product_name", "category_path", "brand"),
    *numbers(
        "open_qty",
        "open_value",
        "in_qty",
        "in_value",
        "out_qty",
        "out_value",
        "close_qty",
        "close_value",
    ),
)
v_purchase = table(
    "v1_purchase",
    *v1(),
    *document(),
    *strings("supplier_code", "supplier_name"),
    *numbers("qty", "net_value"),
    Column("expected_sale_value", BigInteger),
    Column("is_internal", Boolean, nullable=False),
    Column("counterpart_branch", String),
)
v_sale = table(
    "v1_sale",
    *v1(),
    *strings("status"),
    *document(),
    *strings("seller_name"),
    *numbers("qty", "amount"),
    Column("cost_value", BigInteger),
    Column("is_internal", Boolean, nullable=False),
    Column("counterpart_branch", String),
    CheckConstraint("status IN ('COMPLETED','PENDING')"),
)
v_stock = table(
    "v1_stock",
    *v1(),
    *numbers("close_qty", "close_value", "in_qty", "out_qty"),
    Column("base_price", BigInteger),
    Column("cost", BigInteger),
    Column("has_image", Boolean, nullable=False),
)
daily = table(
    "snap_stock_daily",
    Column("snap_date", Date, primary_key=True),
    Column("kiot_code", String, primary_key=True),
    Column("product_code", String, primary_key=True),
    *numbers("on_hand"),
    Column("cost", BigInteger),
    *numbers("close_value"),
    Column("captured_at", timestamp, nullable=False, server_default=func.now()),
)
partners = table(
    "internal_partner",
    Column("id", Integer, primary_key=True),
    Column("kiot_code", ForeignKey("kiot.code"), nullable=False),
    *strings("partner_type", "partner_code", "partner_name"),
    Column("counterpart_branch", ForeignKey("branch.code"), nullable=False),
    Column("confirmed_by", ForeignKey("app_user.id")),
    Column("confirmed_at", timestamp),
    UniqueConstraint("kiot_code", "partner_type", "partner_code"),
    CheckConstraint("partner_type IN ('CUSTOMER','SUPPLIER')"),
)
queue = table(
    "classification_queue",
    Column("id", Integer, primary_key=True),
    *strings("kiot_code", "product_code", "family_key", "product_name", "reason", "status"),
    Column("decided_by", ForeignKey("app_user.id")),
    Column("decided_at", timestamp),
    UniqueConstraint("kiot_code", "product_code"),
)
plans = table(
    "plan_month",
    Column("month", Date, primary_key=True),
    *(Column(k, String, primary_key=True) for k in ("level", "branch_code", "segment", "key_name")),
    *numbers("amount"),
    Column("updated_by", ForeignKey("app_user.id")),
    CheckConstraint("level IN ('BRANCH','SELLER','BUYER')"),
    CheckConstraint("segment IN ('SALE_OLD','SALE_NEW','BUY_OLD','BUY_NEW','SALE','BUY')"),
)
settings = table(
    "setting",
    Column("key", String, primary_key=True),
    Column("value", JSONB, nullable=False),
    Column("updated_by", ForeignKey("app_user.id")),
)
discontinued = table(
    "discontinued_product",
    Column("kiot_code", String, primary_key=True),
    Column("product_code", String, primary_key=True),
    *strings("source"),
    Column("imported_at", timestamp, nullable=False, server_default=func.now()),
)

part = table(
    "report_snapshot_part",
    run_key(),
    Column("kiot_code", String, primary_key=True),
    Column("section", String, primary_key=True),
    *strings("branch_code"),
    Column("payload", JSONB, nullable=False),
)

operation = table(
    "business_change",
    Column("id", Integer, primary_key=True),
    Column("actor", ForeignKey("app_user.id"), nullable=False),
    *strings("action", "request_key", "digest"),
    Column("run_id", ForeignKey("report_run.id")),
    Column("detail", JSONB, nullable=False),
    UniqueConstraint("actor", "request_key"),
)
history = table(
    "plan_change_log",
    Column("id", Integer, primary_key=True),
    Column("change_id", ForeignKey("business_change.id"), nullable=False),
    Column("month", Date, nullable=False),
    Column("branch_code", ForeignKey("branch.code"), nullable=False),
    *strings("level", "segment", "key_name"),
    Column("before_amount", BigInteger),
    Column("after_amount", BigInteger),
    CheckConstraint("before_amount IS DISTINCT FROM after_amount"),
)
Index("plan_history_scope", history.c.month, history.c.branch_code, history.c.change_id)
Index("stock_product", stock.c.run_id, stock.c.kiot_code, stock.c.product_code)

# ADR-022. Lưu từng lần sửa theo khóa giao dịch M5.
edition = table(
    "plan_edition",
    Column("id", ForeignKey("business_change.id"), primary_key=True),
    Column("year", Integer, nullable=False),
    Column("number", Integer, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("sync_key", String, nullable=False),
    Column("name", String, nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("archived", Boolean, nullable=False),
    UniqueConstraint("year", "number", "revision"),
    UniqueConstraint("sync_key", "revision"),
)
binding = table(
    "plan_confirmation",
    Column("id", ForeignKey("business_change.id"), primary_key=True),
    Column("month", Date, nullable=False),
    Column("edition_id", ForeignKey("plan_edition.id"), nullable=False),
    Column("payload", JSONB, nullable=False),
)
Index("target_period", binding.c.month, binding.c.id)
verified = table(
    "report_confirmation",
    run_key(),
    Column("binding_id", ForeignKey("plan_confirmation.id"), nullable=False),
    Column("change_id", ForeignKey("business_change.id"), nullable=False),
    Column("digest", String, nullable=False),
)
