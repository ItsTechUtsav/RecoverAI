from datetime import datetime
from uuid import uuid4

from sqlalchemy import Column, DateTime, Float, Integer, String

from app.db.database import Base


class RecoveryBatch(Base):
    __tablename__ = "recovery_batches"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    name = Column(
        String,
        nullable=False,
    )

    status = Column(
        String,
        nullable=False,
        default="pending",
    )

    # ---------------------------------------------------------
    # Evaluation metrics
    # ---------------------------------------------------------

    transactions_evaluated = Column(
        Integer,
        nullable=False,
        default=0,
    )

    revenue_at_risk = Column(
        Integer,
        nullable=False,
        default=0,
    )

    # ---------------------------------------------------------
    # Decision distribution
    # ---------------------------------------------------------

    auto_retry_count = Column(
        Integer,
        nullable=False,
        default=0,
    )

    customer_action_count = Column(
        Integer,
        nullable=False,
        default=0,
    )

    escalated_count = Column(
        Integer,
        nullable=False,
        default=0,
    )

    stopped_count = Column(
        Integer,
        nullable=False,
        default=0,
    )

    # ---------------------------------------------------------
    # Recovery outcome
    # ---------------------------------------------------------

    recovered_count = Column(
        Integer,
        nullable=False,
        default=0,
    )

    revenue_recovered = Column(
        Integer,
        nullable=False,
        default=0,
    )

    recovery_rate = Column(
        Float,
        nullable=False,
        default=0.0,
    )

    # ---------------------------------------------------------
    # Timestamps
    # ---------------------------------------------------------

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )

    completed_at = Column(
        DateTime,
        nullable=True,
    )