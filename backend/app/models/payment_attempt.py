from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.db.database import Base


class PaymentAttempt(Base):
    __tablename__ = "payment_attempts"

    id = Column(
        String,
        primary_key=True,
    )

    transaction_id = Column(
        String,
        ForeignKey("transactions.id"),
        nullable=False,
    )

    provider_order_id = Column(
        String,
        nullable=True,
        index=True,
    )

    provider_payment_id = Column(
        String,
        nullable=True,
        index=True,
    )

    attempt_number = Column(
        Integer,
        nullable=False,
    )

    status = Column(
        String,
        nullable=False,
    )

    failure_reason = Column(
        String,
        nullable=True,
    )

    response_code = Column(
        String,
        nullable=True,
    )

    attempted_at = Column(
        DateTime,
        default=datetime.utcnow,
    )

    # ---------------------------------------------------------
    # Parent transaction
    # ---------------------------------------------------------
    transaction = relationship(
        "Transaction",
        back_populates="payment_attempts",
    )