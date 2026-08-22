from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.db.database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(
        String,
        primary_key=True,
    )

    merchant_id = Column(
        String,
        ForeignKey("merchants.id"),
        nullable=False,
    )

    customer_id = Column(
        String,
        ForeignKey("customers.id"),
        nullable=False,
    )

    external_payment_id = Column(
        String,
        nullable=False,
        unique=True,
    )

    amount = Column(
        Integer,
        nullable=False,
    )

    currency = Column(
        String,
        nullable=False,
        default="INR",
    )

    payment_method = Column(
        String,
        nullable=True,
    )

    status = Column(
        String,
        nullable=False,
    )

    failure_reason = Column(
        String,
        nullable=True,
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

    # ---------------------------------------------------------
    # Payment attempts belonging to this transaction
    # ---------------------------------------------------------
    payment_attempts = relationship(
        "PaymentAttempt",
        back_populates="transaction",
        cascade="all, delete-orphan",
        order_by="PaymentAttempt.attempt_number",
    )