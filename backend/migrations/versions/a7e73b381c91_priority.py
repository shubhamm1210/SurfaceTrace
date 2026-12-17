"""Fictional remediation queue."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision="a7e73b381c91"
down_revision="f6d209fb115a"


def upgrade():
    op.create_table("priority_finding",
        sa.Column("id",sa.Uuid(),primary_key=True),
        sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.Column("synthetic",sa.Boolean(),nullable=False),
        sa.Column("identity",sa.String(64),nullable=False,unique=True),
        sa.Column("status",sa.String(24),nullable=False),
        sa.Column("active",sa.Boolean(),nullable=False),
        sa.Column("history",JSONB(),nullable=False))


def downgrade():
    op.drop_table("priority_finding")
