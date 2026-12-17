"""Persistent schedule, observations and event review."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision="b8af015e5182"
down_revision="a7e73b381c91"


def base():
    return [sa.Column("id",sa.Uuid(),primary_key=True),
            sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
            sa.Column("synthetic",sa.Boolean(),nullable=False)]


def upgrade():
    op.create_table("monitor_schedule",*base(),sa.Column("name",sa.String(20),unique=True,nullable=False),
                    sa.Column("settings",JSONB(),nullable=False))
    op.create_table("monitor_run",*base(),sa.Column("details",JSONB(),nullable=False),
                    sa.Column("snapshot",JSONB(),nullable=False))
    op.create_table("monitor_event",*base(),sa.Column("fingerprint",sa.String(64),unique=True,nullable=False),
                    sa.Column("run_id",sa.Uuid(),sa.ForeignKey("monitor_run.id"),nullable=False),
                    sa.Column("details",JSONB(),nullable=False),sa.Column("status",sa.String(24),nullable=False))


def downgrade():
    for table in ("monitor_event","monitor_run","monitor_schedule"):
        op.drop_table(table)
