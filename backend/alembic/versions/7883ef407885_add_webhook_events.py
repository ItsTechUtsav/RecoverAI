"""add webhook events

Revision ID: 7883ef407885
Revises: bb240a0cd111
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7883ef407885"
down_revision: Union[str, Sequence[str], None] = "bb240a0cd111"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "webhook_events",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("event_id", sa.String(), nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("processed", sa.Boolean(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=True),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )

    op.create_index(
        "ix_webhook_events_event_id",
        "webhook_events",
        ["event_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_webhook_events_event_id",
        table_name="webhook_events",
    )

    op.drop_table("webhook_events")