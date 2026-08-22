from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, String, Text

from app.db.database import Base


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id = Column(String, primary_key=True)

    provider = Column(String, nullable=False)

    event_id = Column(
        String,
        nullable=False,
        unique=True,
        index=True,
    )

    event_type = Column(
        String,
        nullable=False,
    )

    payload = Column(
        Text,
        nullable=False,
    )

    processed = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    received_at = Column(
        DateTime,
        default=datetime.utcnow,
    )

    processed_at = Column(
        DateTime,
        nullable=True,
    )