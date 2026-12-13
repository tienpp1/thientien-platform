"""rule_configuration_and_classification

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13 12:38:21.071273
"""

from collections.abc import Sequence
from importlib.resources import files

import sqlalchemy as sa
import yaml
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "product_group_rule",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(), nullable=False),
        sa.Column("pattern", sa.String(), nullable=False),
        sa.Column("group_code", sa.String(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("note", sa.String(), nullable=True),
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
        sa.CheckConstraint("group_code IN ('G1', 'G2', 'G3', 'G4')", name="ck_group_code"),
        sa.CheckConstraint("scope IN ('code', 'family', 'keyword')", name="ck_group_scope"),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["app_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    versions = op.create_table(
        "rule_config_version",
        sa.Column("version", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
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
            ["created_by"],
            ["app_user.id"],
        ),
        sa.PrimaryKeyConstraint("version"),
    )
    # V1 là bản bất biến. Thêm tệp và migration mới khi thay đổi mặc định.
    path = files("app.modules.quan_tri.rules").joinpath("config/v1.yaml")
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    op.bulk_insert(
        versions, [{"version": 1, "config": config, "note": "AGENTS.md 2.1 §6", "is_active": True}]
    )
    op.create_index(
        "uq_rule_config_active",
        "rule_config_version",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    op.create_table(
        "product_classification",
        sa.Column("kiot_code", sa.String(), nullable=False),
        sa.Column("product_code", sa.String(), nullable=False),
        sa.Column("rule_version", sa.Integer(), nullable=False),
        sa.Column("cu_moi", sa.String(), nullable=False),
        sa.Column("buyer_name", sa.String(), nullable=True),
        sa.Column("buyer_source", sa.String(), nullable=True),
        sa.Column("import_date", sa.Date(), nullable=True),
        sa.Column("import_year_label", sa.String(), nullable=False),
        sa.Column("product_group", sa.String(), nullable=False),
        sa.Column("product_group_rule_id", sa.Integer(), nullable=True),
        sa.Column("warnings", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("rule_ids", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column(
            "classified_at",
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
        sa.CheckConstraint("cu_moi IN ('OLD', 'NEW')", name="ck_product_kind"),
        sa.CheckConstraint(
            "product_group IN ('G1', 'G2', 'G3', 'G4', 'PENDING')", name="ck_product_group"
        ),
        sa.ForeignKeyConstraint(
            ["kiot_code"],
            ["kiot.code"],
        ),
        sa.ForeignKeyConstraint(
            ["product_group_rule_id"],
            ["product_group_rule.id"],
        ),
        sa.ForeignKeyConstraint(
            ["rule_version"],
            ["rule_config_version.version"],
        ),
        sa.PrimaryKeyConstraint("kiot_code", "product_code", "rule_version"),
    )


def downgrade() -> None:
    op.drop_table("product_classification")
    op.drop_index(
        "uq_rule_config_active",
        table_name="rule_config_version",
        postgresql_where=sa.text("is_active"),
    )
    op.drop_table("rule_config_version")
    op.drop_table("product_group_rule")
