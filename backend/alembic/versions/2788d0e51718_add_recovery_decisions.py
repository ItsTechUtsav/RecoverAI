"""add recovery decisions

Revision ID: 2788d0e51718
Revises: 7883ef407885
Create Date: 2026-08-22 03:42:11.972677

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "2788d0e51718"

down_revision: Union[str, Sequence[str], None] = (
    "7883ef407885"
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

    # Existing decisions start with zero execution attempts.
    op.execute(
        """
        UPDATE recovery_decisions
        SET execution_attempts = 0
        WHERE execution_attempts IS NULL
        """
    )

    # Make the column mandatory after backfilling
    # existing records.
    op.alter_column(
        "recovery_decisions",
        "execution_attempts",
        existing_type=sa.Integer(),
        nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        "ix_recovery_decisions_transaction_id",
        table_name="recovery_decisions",
    )

    op.drop_table(
        "recovery_decisions"
    )