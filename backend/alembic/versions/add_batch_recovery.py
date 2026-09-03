"""add batch recovery

Revision ID: add_batch_recovery
Revises: 47e23ab51854
Create Date: 2026-08-29
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "add_batch_recovery"

down_revision = "7ef993a53243"

branch_labels = None

depends_on = None


def upgrade():

    # ---------------------------------------------------------
    # Recovery batches
    # ---------------------------------------------------------

    op.create_table(
        "recovery_batches",

        sa.Column(
            "id",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "name",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "transactions_evaluated",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "revenue_at_risk",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "auto_retry_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "customer_action_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "escalated_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "stopped_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "recovered_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "revenue_recovered",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "recovery_rate",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=True,
        ),

        sa.Column(
            "completed_at",
            sa.DateTime(),
            nullable=True,
        ),

        sa.PrimaryKeyConstraint(
            "id"
        ),
    )

    # ---------------------------------------------------------
    # Batch transactions
    # ---------------------------------------------------------

    op.create_table(
        "batch_transactions",

        sa.Column(
            "id",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "batch_id",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "transaction_id",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "action",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "outcome",
            sa.String(),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=True,
        ),

        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["recovery_batches.id"],
        ),

        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
        ),

        sa.PrimaryKeyConstraint(
            "id"
        ),
    )

    op.create_index(
        "ix_batch_transactions_batch_id",
        "batch_transactions",
        ["batch_id"],
    )

    op.create_index(
        "ix_batch_transactions_transaction_id",
        "batch_transactions",
        ["transaction_id"],
    )


def downgrade():

    op.drop_index(
        "ix_batch_transactions_transaction_id",
        table_name="batch_transactions",
    )

    op.drop_index(
        "ix_batch_transactions_batch_id",
        table_name="batch_transactions",
    )

    op.drop_table(
        "batch_transactions"
    )

    op.drop_table(
        "recovery_batches"
    )