from datetime import datetime
from uuid import uuid4

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String

from app.db.database import Base


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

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

    risk_score = Column(
        Integer,
        nullable=False,
    )

    risk_level = Column(
        String,
        nullable=False,
    )

    recovery_probability = Column(
        Float,
        nullable=False,
    )

    expected_recovery = Column(
        Integer,
        nullable=False,
    )

    failure_classification = Column(
        String,
        nullable=False,
    )

    reasoning = Column(
        String,
        nullable=True,
    )

    model_version = Column(
        String,
        nullable=False,
        default="rules-v1",
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )