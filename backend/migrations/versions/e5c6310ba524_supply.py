"""Immutable fictional dependency snapshots."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "e5c6310ba524"
down_revision = "d18ae87ca236"


def upgrade():
    op.create_table("supply_run",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.Column("synthetic",sa.Boolean(),nullable=False),
        sa.Column("digest",sa.String(64),unique=True,nullable=False),
        sa.Column("organisation_id",sa.Uuid(),sa.ForeignKey("organisation.id"),nullable=False),
        sa.Column("snapshot",JSONB(),nullable=False))


def downgrade():
    op.drop_table("supply_run")
