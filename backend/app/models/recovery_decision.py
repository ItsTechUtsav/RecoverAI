from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
)

from app.db.database import Base


class RecoveryDecision(Base):
    __tablename__ = "recovery_decisions"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    transaction_id = Column(
        String,
        ForeignKey("transactions.id"),
        nullable=False,
        index=True,
    )

    decision = Column(
        String,
        nullable=False,
    )

    priority = Column(
        Integer,
        nullable=False,
        default=0,
    )

    reason = Column(
        String,
        nullable=False,
    )

    # pending → processing → completed / failed
    status = Column(
        String,
        nullable=False,
        default="pending",
    )

    scheduled_at = Column(
        DateTime,
        nullable=True,
    )

    # ---------------------------------------------------------
    # Execution tracking
    # ---------------------------------------------------------

    execution_attempts = Column(
        Integer,
        nullable=False,
        default=0,
    )

    last_error = Column(
        String,
        nullable=True,
    )

    executed_at = Column(
        DateTime,
        nullable=True,
    )

    policy_version = Column(
        String,
        nullable=False,
        default="policy-v1",
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )

    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    __table_args__ = (
        Index(
            "uq_recovery_decisions_one_pending",
            "transaction_id",
            unique=True,
            postgresql_where=(
                status == "pending"
            ),
        ),
    )