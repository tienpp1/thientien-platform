"""Chi tiết bất biến của bản phát hành, tách theo Kiot (ADR-019)."""

from importlib.resources import files

import sqlalchemy as sa
import yaml
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, insert

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.create_table(
        "report_snapshot_part",
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("report_run.id"), primary_key=True),
        sa.Column("kiot_code", sa.String(), primary_key=True),
        sa.Column("section", sa.String(), primary_key=True),
        sa.Column("branch_code", sa.String(), nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        *(
            sa.Column(
                name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
            )
            for name in ("created_at", "updated_at")
        ),
    )
    op.execute("""CREATE TRIGGER immutable_report_part BEFORE UPDATE OR DELETE
        ON report_snapshot_part
        FOR EACH ROW EXECUTE FUNCTION protect_snapshot()""")
    path = files("app.modules.quan_tri.rules").joinpath("config/reports.yaml")
    settings = sa.table("setting", sa.column("key", sa.String), sa.column("value", JSONB))
    op.execute(
        insert(settings)
        .values(key="reports", value=yaml.safe_load(path.read_text()))
        .on_conflict_do_nothing()
    )


def downgrade() -> None:
    op.drop_table("report_snapshot_part")
