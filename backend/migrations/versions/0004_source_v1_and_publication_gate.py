"""source V1 and publication gate

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-14 07:45:14.612362
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "discontinued_product",
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("kiot_code", "product_code"),
    )
    op.create_table(
        "snap_stock_daily",
        sa.Column("snap_date", sa.Date(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("on_hand", sa.BigInteger(), nullable=False),
        sa.Column("cost", sa.BigInteger(), nullable=True),
        sa.Column("close_value", sa.BigInteger(), nullable=False),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("snap_date", "kiot_code", "product_code"),
    )
    op.create_table(
        "classification_queue",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("family_key", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("decided_by", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["app_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kiot_code", "product_code"),
    )
    op.create_table(
        "plan_month",
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("level", sa.String(), nullable=False),
        sa.Column("branch_code", sa.String(), nullable=False),
        sa.Column("segment", sa.String(), nullable=False),
        sa.Column("key_name", sa.String(), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("level IN ('BRANCH','SELLER','BUYER')"),
        sa.CheckConstraint("segment IN ('SALE_OLD','SALE_NEW','BUY_OLD','BUY_NEW','SALE','BUY')"),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["app_user.id"],
        ),
        sa.PrimaryKeyConstraint("month", "level", "branch_code", "segment", "key_name"),
    )
    op.create_table(
        "setting",
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["app_user.id"],
        ),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_table(
        "internal_partner",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("partner_type", sa.String(), nullable=False),
        sa.Column("partner_code", sa.String(), nullable=False),
        sa.Column("partner_name", sa.String(), nullable=False),
        sa.Column("counterpart_branch", sa.String(), nullable=False),
        sa.Column("confirmed_by", sa.Integer(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("partner_type IN ('CUSTOMER','SUPPLIER')"),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["app_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["counterpart_branch"],
            ["branch.code"],
        ),
        sa.ForeignKeyConstraint(
            ["kiot_code"],
            ["kiot.code"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kiot_code", "partner_type", "partner_code"),
    )
    op.create_table(
        "report_run",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("data_date", sa.Date(), nullable=False),
        sa.Column(
            "run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("source_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rule_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('DRAFT','BLOCKED','PUBLISHED','SUPERSEDED')"),
        sa.ForeignKeyConstraint(
            ["published_by"],
            ["app_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["rule_version"],
            ["rule_config_version.version"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "one_publication_per_day",
        "report_run",
        ["data_date"],
        unique=True,
        postgresql_where=sa.text("status = 'PUBLISHED'"),
    )
    op.create_table(
        "check_result",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("level", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "code"),
    )
    op.create_table(
        "report_snapshot",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_table(
        "src_product",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("data_date", sa.Date(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("category_path", sa.String(), nullable=False),
        sa.Column("brand", sa.String(), nullable=False),
        sa.Column("base_price", sa.BigInteger(), nullable=True),
        sa.Column("cost", sa.BigInteger(), nullable=True),
        sa.Column("on_hand", sa.BigInteger(), nullable=False),
        sa.Column("images", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at_src", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )
    op.create_index(
        "src_product_lookup", "src_product", ["run_id", "kiot_code", "code"], unique=False
    )
    op.create_table(
        "src_purchase_line",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("data_date", sa.Date(), nullable=False),
        sa.Column("doc_code", sa.String(), nullable=False),
        sa.Column("doc_date", sa.Date(), nullable=False),
        sa.Column("supplier_code", sa.String(), nullable=False),
        sa.Column("supplier_name", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("category_path", sa.String(), nullable=False),
        sa.Column("brand", sa.String(), nullable=False),
        sa.Column("qty", sa.BigInteger(), nullable=False),
        sa.Column("gross_value", sa.BigInteger(), nullable=False),
        sa.Column("return_value", sa.BigInteger(), nullable=False),
        sa.Column("net_value", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )
    op.create_table(
        "src_sale_line",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("data_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("doc_code", sa.String(), nullable=False),
        sa.Column("doc_date", sa.Date(), nullable=False),
        sa.Column("seller_raw", sa.String(), nullable=False),
        sa.Column("customer_code", sa.String(), nullable=False),
        sa.Column("customer_name", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("category_path", sa.String(), nullable=False),
        sa.Column("qty", sa.BigInteger(), nullable=False),
        sa.Column("list_value", sa.BigInteger(), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )
    op.create_table(
        "src_stock_line",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("data_date", sa.Date(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("category_path", sa.String(), nullable=False),
        sa.Column("brand", sa.String(), nullable=False),
        sa.Column("open_qty", sa.BigInteger(), nullable=False),
        sa.Column("open_value", sa.BigInteger(), nullable=False),
        sa.Column("in_qty", sa.BigInteger(), nullable=False),
        sa.Column("in_value", sa.BigInteger(), nullable=False),
        sa.Column("out_qty", sa.BigInteger(), nullable=False),
        sa.Column("out_value", sa.BigInteger(), nullable=False),
        sa.Column("close_qty", sa.BigInteger(), nullable=False),
        sa.Column("close_value", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )
    op.create_table(
        "v1_purchase",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("branch_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("cu_moi", sa.String(), nullable=False),
        sa.Column("buyer_name", sa.String(), nullable=True),
        sa.Column("buyer_source", sa.String(), nullable=True),
        sa.Column("import_date", sa.Date(), nullable=True),
        sa.Column("import_year_label", sa.String(), nullable=False),
        sa.Column("product_group", sa.String(), nullable=False),
        sa.Column("family_key", sa.String(), nullable=False),
        sa.Column("product_group_rule_id", sa.Integer(), nullable=True),
        sa.Column("is_service", sa.Boolean(), nullable=False),
        sa.Column("rule_version", sa.Integer(), nullable=False),
        sa.Column("rule_ids", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("warnings", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("blocks", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("doc_code", sa.String(), nullable=False),
        sa.Column("doc_date", sa.Date(), nullable=False),
        sa.Column("supplier_code", sa.String(), nullable=False),
        sa.Column("supplier_name", sa.String(), nullable=False),
        sa.Column("qty", sa.BigInteger(), nullable=False),
        sa.Column("net_value", sa.BigInteger(), nullable=False),
        sa.Column("expected_sale_value", sa.BigInteger(), nullable=True),
        sa.Column("is_internal", sa.Boolean(), nullable=False),
        sa.Column("counterpart_branch", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["product_group_rule_id"],
            ["product_group_rule.id"],
        ),
        sa.ForeignKeyConstraint(
            ["rule_version"],
            ["rule_config_version.version"],
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )
    op.create_table(
        "v1_sale",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("branch_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("cu_moi", sa.String(), nullable=False),
        sa.Column("buyer_name", sa.String(), nullable=True),
        sa.Column("buyer_source", sa.String(), nullable=True),
        sa.Column("import_date", sa.Date(), nullable=True),
        sa.Column("import_year_label", sa.String(), nullable=False),
        sa.Column("product_group", sa.String(), nullable=False),
        sa.Column("family_key", sa.String(), nullable=False),
        sa.Column("product_group_rule_id", sa.Integer(), nullable=True),
        sa.Column("is_service", sa.Boolean(), nullable=False),
        sa.Column("rule_version", sa.Integer(), nullable=False),
        sa.Column("rule_ids", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("warnings", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("blocks", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("doc_code", sa.String(), nullable=False),
        sa.Column("doc_date", sa.Date(), nullable=False),
        sa.Column("seller_name", sa.String(), nullable=False),
        sa.Column("qty", sa.BigInteger(), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("cost_value", sa.BigInteger(), nullable=True),
        sa.Column("is_internal", sa.Boolean(), nullable=False),
        sa.Column("counterpart_branch", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('COMPLETED','PENDING')"),
        sa.ForeignKeyConstraint(
            ["product_group_rule_id"],
            ["product_group_rule.id"],
        ),
        sa.ForeignKeyConstraint(
            ["rule_version"],
            ["rule_config_version.version"],
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )
    op.create_table(
        "v1_stock",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("branch_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("product_name", sa.String(), nullable=False),
        sa.Column("cu_moi", sa.String(), nullable=False),
        sa.Column("buyer_name", sa.String(), nullable=True),
        sa.Column("buyer_source", sa.String(), nullable=True),
        sa.Column("import_date", sa.Date(), nullable=True),
        sa.Column("import_year_label", sa.String(), nullable=False),
        sa.Column("product_group", sa.String(), nullable=False),
        sa.Column("family_key", sa.String(), nullable=False),
        sa.Column("product_group_rule_id", sa.Integer(), nullable=True),
        sa.Column("is_service", sa.Boolean(), nullable=False),
        sa.Column("rule_version", sa.Integer(), nullable=False),
        sa.Column("rule_ids", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("warnings", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("blocks", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("close_qty", sa.BigInteger(), nullable=False),
        sa.Column("close_value", sa.BigInteger(), nullable=False),
        sa.Column("in_qty", sa.BigInteger(), nullable=False),
        sa.Column("out_qty", sa.BigInteger(), nullable=False),
        sa.Column("base_price", sa.BigInteger(), nullable=True),
        sa.Column("cost", sa.BigInteger(), nullable=True),
        sa.Column("has_image", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["product_group_rule_id"],
            ["product_group_rule.id"],
        ),
        sa.ForeignKeyConstraint(
            ["rule_version"],
            ["rule_config_version.version"],
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["report_run.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "kiot_code", "source_ref"),
    )

    op.execute("""
        CREATE FUNCTION protect_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Published snapshots are immutable';
        END
        $$""")
    op.execute("""
        CREATE TRIGGER immutable_snapshot BEFORE UPDATE OR DELETE ON report_snapshot
        FOR EACH ROW EXECUTE FUNCTION protect_snapshot()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER immutable_snapshot ON report_snapshot")
    op.execute("DROP FUNCTION protect_snapshot()")
    op.drop_table("v1_stock")
    op.drop_table("v1_sale")
    op.drop_table("v1_purchase")
    op.drop_table("src_stock_line")
    op.drop_table("src_sale_line")
    op.drop_table("src_purchase_line")
    op.drop_index("src_product_lookup", table_name="src_product")
    op.drop_table("src_product")
    op.drop_table("report_snapshot")
    op.drop_table("check_result")
    op.drop_index(
        "one_publication_per_day",
        table_name="report_run",
        postgresql_where=sa.text("status = 'PUBLISHED'"),
    )
    op.drop_table("report_run")
    op.drop_table("internal_partner")
    op.drop_table("setting")
    op.drop_table("plan_month")
    op.drop_table("classification_queue")
    op.drop_table("snap_stock_daily")
    op.drop_table("discontinued_product")
