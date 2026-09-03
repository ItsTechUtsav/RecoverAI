from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    String,
)

from app.db.database import Base


class BatchTransaction(Base):
    __tablename__ = "batch_transactions"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    batch_id = Column(
        String,
        ForeignKey(
            "recovery_batches.id"
        ),
        nullable=False,
        index=True,
    )

    transaction_id = Column(
        String,
        ForeignKey(
            "transactions.id"
        ),
        nullable=False,
        index=True,
    )

    # ---------------------------------------------------------
    # Batch-level outcome
    # ---------------------------------------------------------
    #
    # Examples:
    #
    # retry
    # customer_action
    # escalated
    # stopped
    # recovered
    # failed
    #

    action = Column(
        String,
        nullable=False,
    )

    outcome = Column(
        String,
        nullable=True,
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )