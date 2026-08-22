from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction

from app.services.audit_service import (
    record_audit_event,
)


MAX_PAYMENT_ATTEMPTS = 3


def classify_failure(
    failure_reason: Optional[str],
) -> str:
    """
    Normalize provider-specific failure messages
    into internal recovery categories.
    """

    if not failure_reason:
        return "UNKNOWN"

    reason = failure_reason.lower()

    retryable_keywords = (
        "timeout",
        "timed out",
        "network",
        "temporary bank",
        "gateway",
        "temporarily unavailable",
        "connection",
    )

    if any(
        keyword in reason
        for keyword in retryable_keywords
    ):
        return "RETRYABLE"

    customer_action_keywords = (
        "insufficient funds",
        "card expired",
        "expired card",
        "invalid card",
        "authentication required",
        "otp required",
    )

    if any(
        keyword in reason
        for keyword in customer_action_keywords
    ):
        return "CUSTOMER_ACTION"

    non_recoverable_keywords = (
        "fraud",
        "account blocked",
        "payment cancelled",
        "payment canceled",
    )

    if any(
        keyword in reason
        for keyword in non_recoverable_keywords
    ):
        return "NON_RECOVERABLE"

    return "UNKNOWN"


def create_recovery_decision(
    db: Session,
    transaction: Transaction,
    risk_assessment: RiskAssessment,
) -> RecoveryDecision:

    # ---------------------------------------------------------
    # 1. Idempotency — existing pending decision
    # ---------------------------------------------------------

    existing_decision = (
        db.query(RecoveryDecision)
        .filter(
            RecoveryDecision.transaction_id
            == transaction.id,
            RecoveryDecision.status
            == "pending",
        )
        .order_by(
            RecoveryDecision.created_at.desc()
        )
        .first()
    )

    if existing_decision:
        return existing_decision

    # ---------------------------------------------------------
    # 2. Count payment attempts
    # ---------------------------------------------------------

    attempt_count = len(
        transaction.payment_attempts
    )

    # ---------------------------------------------------------
    # 3. Classify failure
    # ---------------------------------------------------------

    failure_classification = classify_failure(
        transaction.failure_reason
    )

    # ---------------------------------------------------------
    # 4. Default decision
    # ---------------------------------------------------------

    decision = "ESCALATE"
    priority = 50

    reason = (
        "Failure condition requires manual review."
    )

    scheduled_at: Optional[datetime] = None

    # ---------------------------------------------------------
    # 5. Maximum attempt guardrail
    # ---------------------------------------------------------

    if attempt_count >= MAX_PAYMENT_ATTEMPTS:

        decision = "STOP_RETRIES"
        priority = 100

        reason = (
            f"Maximum recovery attempts "
            f"({MAX_PAYMENT_ATTEMPTS}) reached. "
            "Further automatic retries are blocked."
        )

    # ---------------------------------------------------------
    # 6. Non-recoverable failure
    # ---------------------------------------------------------

    elif failure_classification == "NON_RECOVERABLE":

        decision = "DO_NOT_RETRY"
        priority = 100

        reason = (
            "Failure indicates a condition where "
            "automatic retry is unsafe."
        )

    # ---------------------------------------------------------
    # 7. Customer action required
    # ---------------------------------------------------------

    elif failure_classification == "CUSTOMER_ACTION":

        decision = "REQUEST_CUSTOMER_ACTION"
        priority = 80

        reason = (
            "Payment requires customer intervention "
            "before another recovery attempt."
        )

    # ---------------------------------------------------------
    # 8. Retryable technical failure
    # ---------------------------------------------------------

    elif failure_classification == "RETRYABLE":

        if risk_assessment.recovery_probability >= 0.70:

            decision = "RETRY_PAYMENT"
            priority = 90

            reason = (
                "Failure appears temporary or technical "
                "and the payment has a high probability "
                "of successful recovery."
            )

            scheduled_at = (
                datetime.utcnow()
                + timedelta(minutes=15)
            )

        elif risk_assessment.recovery_probability >= 0.40:

            decision = "RETRY_PAYMENT"
            priority = 60

            reason = (
                "Failure appears technically retryable, "
                "but recovery confidence is moderate."
            )

            scheduled_at = (
                datetime.utcnow()
                + timedelta(hours=1)
            )

        else:

            decision = "ESCALATE"
            priority = 70

            reason = (
                "Failure may be retryable, but recovery "
                "confidence is too low for automatic retry."
            )

    # ---------------------------------------------------------
    # 9. Unknown failure
    # ---------------------------------------------------------

    else:

        decision = "ESCALATE"
        priority = 70

        reason = (
            "Failure reason is not recognized by the "
            "current recovery policy. Manual review "
            "is required."
        )

    # ---------------------------------------------------------
    # 10. Store recovery decision
    # ---------------------------------------------------------

    recovery_decision = RecoveryDecision(
        transaction_id=transaction.id,
        decision=decision,
        priority=priority,
        reason=reason,
        status="pending",
        scheduled_at=scheduled_at,
        policy_version="policy-v1",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.add(recovery_decision)
    db.flush()

    # ---------------------------------------------------------
    # 11. Audit recovery decision
    # ---------------------------------------------------------

    record_audit_event(
        db=db,
        transaction_id=transaction.id,
        decision_id=recovery_decision.id,
        event_type="recovery_decision_created",
        source="recovery-decision-service",
        model_version=risk_assessment.model_version,
        details=(
            f"Decision={decision}; "
            f"priority={priority}; "
            f"status=pending; "
            f"recovery_probability="
            f"{risk_assessment.recovery_probability:.4f}; "
            f"policy=policy-v1."
        ),
    )

    return recovery_decision