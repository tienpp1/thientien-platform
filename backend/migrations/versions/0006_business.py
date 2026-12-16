"""§6.6, §10, §15. Phạm vi từng mã, truy vết thao tác và lịch sử từng ô."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.add_column(
        "product_group_rule", sa.Column("kiot_code", sa.String(), sa.ForeignKey("kiot.code"))
    )
    op.create_index("stock_product", "src_stock_line", ["run_id", "kiot_code", "product_code"])
    op.create_table(
        "business_change",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("actor", sa.Integer, sa.ForeignKey("app_user.id"), nullable=False),
        *(sa.Column(k, sa.String, nullable=False) for k in ("action", "request_key", "digest")),
        sa.Column("run_id", sa.Integer, sa.ForeignKey("report_run.id")),
        sa.Column("detail", JSONB, nullable=False),
        sa.UniqueConstraint("actor", "request_key"),
        *(
            sa.Column(k, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
            for k in ("created_at", "updated_at")
        ),
    )
    op.create_table(
        "plan_change_log",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("change_id", sa.Integer, sa.ForeignKey("business_change.id"), nullable=False),
        sa.Column("month", sa.Date, nullable=False),
        sa.Column("branch_code", sa.String, sa.ForeignKey("branch.code"), nullable=False),
        *(sa.Column(k, sa.String, nullable=False) for k in ("level", "segment", "key_name")),
        *(sa.Column(k, sa.BigInteger) for k in ("before_amount", "after_amount")),
        sa.CheckConstraint("before_amount IS DISTINCT FROM after_amount"),
        *(
            sa.Column(k, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
            for k in ("created_at", "updated_at")
        ),
    )
    op.create_index("plan_history_scope", "plan_change_log", ["month", "branch_code", "change_id"])
    for name in ("business_change", "plan_change_log"):
        op.execute(
            f"CREATE TRIGGER immutable_{name} BEFORE UPDATE OR DELETE ON {name} "
            "FOR EACH ROW EXECUTE FUNCTION protect_snapshot()"
        )
        op.execute(
            f"CREATE TRIGGER preserve_{name} BEFORE TRUNCATE ON {name} "
            "FOR EACH STATEMENT EXECUTE FUNCTION protect_snapshot()"
        )


def downgrade() -> None:
    op.drop_table("plan_change_log")
    op.drop_table("business_change")
    op.drop_index("stock_product", table_name="src_stock_line")
    op.drop_column("product_group_rule", "kiot_code")
