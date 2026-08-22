"""enforce one pending recovery decision

Revision ID: 47e23ab51854
Revises: 2788d0e51718
Create Date: 2026-08-22 04:04:36.304405

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "47e23ab51854"

down_revision: Union[str, Sequence[str], None] = (
    "2788d0e51718"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_index(
        "uq_recovery_decisions_one_pending",
        "recovery_decisions",
        ["transaction_id"],
        unique=True,
        postgresql_where=sa.text(
            "status = 'pending'"
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        "uq_recovery_decisions_one_pending",
        table_name="recovery_decisions",
        postgresql_where=sa.text(
            "status = 'pending'"
        ),
    )