"""add audit events

Revision ID: 7ef993a53243
Revises: 507b990413f7
Create Date: 2026-08-22 13:23:22.987386

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7ef993a53243"

down_revision: Union[str, Sequence[str], None] = (
    "507b990413f7"
)

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table(
        "audit_events",
        sa.Column(
            "id",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "transaction_id",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "decision_id",
            sa.String(),
            nullable=True,
        ),
        sa.Column(
            "event_type",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "model_version",
            sa.String(),
            nullable=True,
        ),
        sa.Column(
            "details",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["decision_id"],
            ["recovery_decisions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_audit_events_created_at",
        "audit_events",
        ["created_at"],
        unique=False,
    )

    op.create_index(
        "ix_audit_events_decision_id",
        "audit_events",
        ["decision_id"],
        unique=False,
    )

    op.create_index(
        "ix_audit_events_event_type",
        "audit_events",
        ["event_type"],
        unique=False,
    )

    op.create_index(
        "ix_audit_events_transaction_id",
        "audit_events",
        ["transaction_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        "ix_audit_events_transaction_id",
        table_name="audit_events",
    )

    op.drop_index(
        "ix_audit_events_event_type",
        table_name="audit_events",
    )

    op.drop_index(
        "ix_audit_events_decision_id",
        table_name="audit_events",
    )

    op.drop_index(
        "ix_audit_events_created_at",
        table_name="audit_events",
    )

    op.drop_table("audit_events")