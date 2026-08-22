"""add recovery execution tracking

Revision ID: 507b990413f7
Revises: 47e23ab51854
Create Date: 2026-08-22 04:10:40.116657

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "507b990413f7"

down_revision: Union[str, Sequence[str], None] = (
    "47e23ab51854"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.add_column(
        "recovery_decisions",
        sa.Column(
            "execution_attempts",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "recovery_decisions",
        sa.Column(
            "last_error",
            sa.String(),
            nullable=True,
        ),
    )

    op.add_column(
        "recovery_decisions",
        sa.Column(
            "executed_at",
            sa.DateTime(),
            nullable=True,
        ),
    )

    op.execute(
        """
        UPDATE recovery_decisions
        SET execution_attempts = 0
        WHERE execution_attempts IS NULL
        """
    )

    op.alter_column(
        "recovery_decisions",
        "execution_attempts",
        existing_type=sa.Integer(),
        nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_column(
        "recovery_decisions",
        "executed_at",
    )

    op.drop_column(
        "recovery_decisions",
        "last_error",
    )

    op.drop_column(
        "recovery_decisions",
        "execution_attempts",
    )