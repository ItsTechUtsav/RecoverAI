from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.transaction import Transaction


MAX_PAYMENT_ATTEMPTS = 3


@dataclass
class RecoveryGuardResult:
    allowed: bool
    reason: str


def check_recovery_guard(
    db: Session,
    transaction: Transaction,
    decision: RecoveryDecision,
) -> RecoveryGuardResult:
    """
    Final safety gate before executing a payment recovery.

    This function does NOT execute the payment.
    It only decides whether execution is allowed.
    """

    # ---------------------------------------------------------
    # 1. Decision must still be pending
    # ---------------------------------------------------------

    if decision.status not in (
        "pending",
        "waiting_for_payment",
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Recovery decision is no longer pending."
            ),
        )

    # ---------------------------------------------------------
    # 2. Only retry decisions can reach executor
    # ---------------------------------------------------------

    if decision.decision != "RETRY_PAYMENT":
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Recovery decision is not RETRY_PAYMENT."
            ),
        )

    # ---------------------------------------------------------
    # 3. Scheduled time must have arrived
    # ---------------------------------------------------------

    if (
        decision.scheduled_at is not None
        and decision.scheduled_at > datetime.utcnow()
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Recovery is not scheduled yet."
            ),
        )

    # ---------------------------------------------------------
    # 4. Maximum payment attempts
    # ---------------------------------------------------------

    attempt_count = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id
        )
        .count()
    )

    if attempt_count >= MAX_PAYMENT_ATTEMPTS:
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                f"Maximum payment attempts "
                f"({MAX_PAYMENT_ATTEMPTS}) reached."
            ),
        )

    # ---------------------------------------------------------
    # 5. Maximum recovery executions
    # ---------------------------------------------------------

    if (
        decision.execution_attempts
        >= MAX_PAYMENT_ATTEMPTS
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                f"Maximum recovery executions "
                f"({MAX_PAYMENT_ATTEMPTS}) reached."
            ),
        )

    # ---------------------------------------------------------
    # 6. Transaction must still be failed
    # ---------------------------------------------------------

    if transaction.status != "failed":
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Transaction is no longer in failed state."
            ),
        )

    # ---------------------------------------------------------
    # 7. Payment ID must exist
    # ---------------------------------------------------------

    if not transaction.external_payment_id:
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "External payment ID is missing."
            ),
        )

    # ---------------------------------------------------------
    # 8. All checks passed
    # ---------------------------------------------------------

    return RecoveryGuardResult(
        allowed=True,
        reason=(
            "Recovery execution passed all safety checks."
        ),
    )