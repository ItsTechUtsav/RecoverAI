from datetime import datetime
from uuid import uuid4

from sqlalchemy import Column, DateTime, ForeignKey, String, Text

from app.db.database import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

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

    decision_id = Column(
        String,
        ForeignKey("recovery_decisions.id"),
        nullable=True,
        index=True,
    )

    event_type = Column(
        String,
        nullable=False,
        index=True,
    )

    source = Column(
        String,
        nullable=False,
    )

    model_version = Column(
        String,
        nullable=True,
    )

    details = Column(
        Text,
        nullable=True,
    )

    created_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True,
    )