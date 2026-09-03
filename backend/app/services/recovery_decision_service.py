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


# =========================================================
# AI CONFIDENCE THRESHOLDS
# =========================================================

HIGH_CONFIDENCE = 0.70
MEDIUM_CONFIDENCE = 0.40
LOW_CONFIDENCE = 0.20


# =========================================================
# FAILURE CLASSIFICATION
# =========================================================

def classify_failure(
    failure_reason: Optional[str],
) -> str:
    """
    Normalize provider-specific failure messages
    into internal recovery categories.

    These classifications act as safety gates
    before ML probability is considered.
    """

    if not failure_reason:
        return "UNKNOWN"

    reason = failure_reason.lower()

    # -----------------------------------------------------
    # Retryable technical failures
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # Customer action required
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # Hard non-recoverable failures
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # Unknown
    # -----------------------------------------------------

    return "UNKNOWN"


# =========================================================
# RECOVERY DECISION
# =========================================================

def create_recovery_decision(
    db: Session,
    transaction: Transaction,
    risk_assessment: RiskAssessment,
) -> RecoveryDecision:

    # -----------------------------------------------------
    # 1. Idempotency
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # 2. Count actual payment attempts
    # -----------------------------------------------------
    #
    # IMPORTANT:
    #
    # checkout_created and superseded are NOT payment
    # outcomes and therefore do not consume the limit.
    #

    actual_attempt_count = (
        db.query(
            # We only count real payment outcomes.
            RecoveryDecision
        )
    )

    payment_attempts = (
        transaction.payment_attempts
    )

    actual_attempt_count = sum(
        1
        for attempt in payment_attempts
        if attempt.status in (
            "failed",
            "captured",
        )
    )

    # -----------------------------------------------------
    # 3. Classify failure
    # -----------------------------------------------------

    failure_classification = classify_failure(
        transaction.failure_reason
    )

    # -----------------------------------------------------
    # 4. Read ML probability
    # -----------------------------------------------------

    recovery_probability = (
        risk_assessment.recovery_probability
    )

    # Keep probability safely inside [0, 1].
    recovery_probability = max(
        0.0,
        min(
            recovery_probability,
            1.0,
        ),
    )

    # -----------------------------------------------------
    # 5. Default decision
    # -----------------------------------------------------

    decision = "ESCALATE"

    priority = 50

    reason = (
        "Failure condition requires manual review."
    )

    scheduled_at: Optional[datetime] = None

    # =====================================================
    # HARD SAFETY GATES
    # =====================================================
    #
    # These rules ALWAYS override ML probability.
    #
    # Safety policy > ML prediction
    # =====================================================

    # -----------------------------------------------------
    # 6. Maximum attempts reached
    # -----------------------------------------------------

    if actual_attempt_count >= MAX_PAYMENT_ATTEMPTS:

        decision = "STOP_RETRIES"

        priority = 100

        reason = (
            f"Maximum recovery attempts "
            f"({MAX_PAYMENT_ATTEMPTS}) reached. "
            "Further automatic retries are blocked."
        )

    # -----------------------------------------------------
    # 7. Transaction already captured
    # -----------------------------------------------------

    elif transaction.status == "captured":

        decision = "STOP_RETRIES"

        priority = 100

        reason = (
            "Transaction has already been captured. "
            "Further recovery attempts are prohibited."
        )

    # -----------------------------------------------------
    # 8. Non-recoverable failure
    # -----------------------------------------------------

    elif (
        failure_classification
        == "NON_RECOVERABLE"
    ):

        decision = "DO_NOT_RETRY"

        priority = 100

        reason = (
            "Failure is classified as "
            "non-recoverable. Automatic retry "
            "is prohibited regardless of ML confidence."
        )

    # -----------------------------------------------------
    # 9. Customer action required
    # -----------------------------------------------------

    elif (
        failure_classification
        == "CUSTOMER_ACTION"
    ):

        decision = "REQUEST_CUSTOMER_ACTION"

        priority = 80

        reason = (
            "Payment requires customer intervention "
            "before another recovery attempt."
        )

    # =====================================================
    # ML-DRIVEN POLICY
    # =====================================================

    # -----------------------------------------------------
    # 10. Retryable failure + HIGH confidence
    # -----------------------------------------------------
    #
    # >= 70%
    # -> RETRY_PAYMENT
    #

    elif (
        failure_classification == "RETRYABLE"
        and recovery_probability
        >= HIGH_CONFIDENCE
    ):

        decision = "RETRY_PAYMENT"

        priority = 90

        reason = (
            "Failure is technically retryable and "
            "the ML model predicts high recovery "
            "confidence. Automatic payment recovery "
            "is permitted."
        )

        scheduled_at = (
            datetime.utcnow()
            + timedelta(minutes=15)
        )

    # -----------------------------------------------------
    # 11. Medium confidence
    # -----------------------------------------------------
    #
    # 40% - 69%
    # -> REQUEST_CUSTOMER_ACTION
    #

    elif (
        recovery_probability
        >= MEDIUM_CONFIDENCE
    ):

        decision = "REQUEST_CUSTOMER_ACTION"

        priority = 70

        reason = (
            "ML recovery confidence is moderate. "
            "Automatic retry is not justified; "
            "customer action is requested before "
            "another payment attempt."
        )

    # -----------------------------------------------------
    # 12. Low confidence
    # -----------------------------------------------------
    #
    # 20% - 39%
    # -> ESCALATE
    #

    elif (
        recovery_probability
        >= LOW_CONFIDENCE
    ):

        decision = "ESCALATE"

        priority = 70

        reason = (
            "ML recovery confidence is low. "
            "Automatic payment retry is blocked "
            "and the case is escalated for review."
        )

    # -----------------------------------------------------
    # 13. Very low confidence
    # -----------------------------------------------------
    #
    # < 20%
    # -> DO_NOT_RETRY
    #

    else:

        decision = "DO_NOT_RETRY"

        priority = 100

        reason = (
            "ML recovery confidence is very low. "
            "Further automatic recovery is blocked."
        )

    # -----------------------------------------------------
    # 14. Store recovery decision
    # -----------------------------------------------------

    recovery_decision = RecoveryDecision(
        transaction_id=transaction.id,
        decision=decision,
        priority=priority,
        reason=reason,
        status="pending",
        scheduled_at=scheduled_at,
        policy_version="policy-v2",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.add(recovery_decision)

    db.flush()

    # -----------------------------------------------------
    # 15. Audit decision
    # -----------------------------------------------------

    record_audit_event(
        db=db,
        transaction_id=transaction.id,
        decision_id=recovery_decision.id,
        event_type="recovery_decision_created",
        source="recovery-decision-service",
        model_version=(
            risk_assessment.model_version
        ),
        details=(
            f"Decision={decision}; "
            f"priority={priority}; "
            f"status=pending; "
            f"recovery_probability="
            f"{recovery_probability:.4f}; "
            f"failure_classification="
            f"{failure_classification}; "
            f"actual_attempts="
            f"{actual_attempt_count}; "
            f"policy=policy-v2."
        ),
    )

    return recovery_decision