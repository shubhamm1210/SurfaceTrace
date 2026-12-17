"""Separate review state from immutable advisory evidence."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision="f6d209fb115a"
down_revision="e5c6310ba524"


def upgrade():
    op.create_table("intelligence_alert",
        sa.Column("id",sa.Uuid(),primary_key=True),
        sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.Column("synthetic",sa.Boolean(),nullable=False),
        sa.Column("fingerprint",sa.String(64),nullable=False,unique=True),
        sa.Column("snapshot_id",sa.Uuid(),sa.ForeignKey("advisory_snapshot.id"),nullable=False),
        sa.Column("event",JSONB(),nullable=False),
        sa.Column("status",sa.String(24),nullable=False))


def downgrade():
    op.drop_table("intelligence_alert")
