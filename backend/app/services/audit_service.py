from typing import Optional

from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent


def record_audit_event(
    db: Session,
    transaction_id: str,
    event_type: str,
    source: str,
    decision_id: Optional[str] = None,
    model_version: Optional[str] = None,
    details: Optional[str] = None,
) -> AuditEvent:
    """
    Record an auditable recovery workflow event.

    The caller owns the database transaction.
    This function does not commit.
    """

    event = AuditEvent(
        transaction_id=transaction_id,
        decision_id=decision_id,
        event_type=event_type,
        source=source,
        model_version=model_version,
        details=details,
    )

    db.add(event)
    db.flush()

    return event