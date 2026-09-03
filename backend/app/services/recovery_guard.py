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
    Final safety gate before creating/executing
    a recovery payment.

    Recovery policy:

    - Captured transaction -> NEVER retry
    - STOP decision -> NEVER retry
    - Non-recoverable failure -> NEVER retry
    - Customer action required -> NO automatic retry
    - Maximum actual payment attempts reached -> STOP
    - Retryable failures may proceed if the
      recovery decision allows them.

    IMPORTANT:

    Creating a Razorpay checkout is NOT an actual
    payment attempt.

    Only actual Razorpay payment outcomes count
    toward MAX_PAYMENT_ATTEMPTS:

        failed   -> counts
        captured -> counts

    These do NOT count:

        checkout_created
        superseded
    """

    # ---------------------------------------------------------
    # 1. Transaction safety
    # ---------------------------------------------------------
    #
    # A captured transaction has already been successfully
    # recovered/paid. It must NEVER enter another recovery flow.
    #

    if transaction.status == "captured":
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Transaction is already captured. "
                "Further recovery attempts are blocked."
            ),
        )

    # ---------------------------------------------------------
    # 2. Transaction must be failed
    # ---------------------------------------------------------
    #
    # Recovery is only allowed for failed transactions.
    #

    if transaction.status != "failed":
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Transaction is no longer in failed state."
            ),
        )

    # ---------------------------------------------------------
    # 3. Decision must still be actionable
    # ---------------------------------------------------------

    if decision.status not in (
        "pending",
        "waiting_for_payment",
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Recovery decision is no longer actionable."
            ),
        )

    # ---------------------------------------------------------
    # 4. STOP decisions can NEVER execute
    # ---------------------------------------------------------

    if decision.decision in (
        "STOP",
        "STOP_RETRIES",
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Recovery decision explicitly blocks "
                "further payment retries."
            ),
        )

    # ---------------------------------------------------------
    # 5. Non-recoverable failure
    # ---------------------------------------------------------
    #
    # Check the failure reason directly so this guard does
    # not depend only on what the decision service previously
    # calculated.
    #

    failure_reason = (
        transaction.failure_reason or ""
    ).lower()

    non_recoverable_keywords = (
        "fraud",
        "account blocked",
        "payment cancelled",
        "payment canceled",
    )

    if any(
        keyword in failure_reason
        for keyword in non_recoverable_keywords
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Failure is classified as "
                "non-recoverable. Automatic retry is blocked."
            ),
        )

    # ---------------------------------------------------------
    # 6. Customer action required
    # ---------------------------------------------------------
    #
    # These failures require the customer to fix something
    # before another payment can safely be attempted.
    #

    customer_action_keywords = (
        "insufficient funds",
        "card expired",
        "expired card",
        "invalid card",
        "authentication required",
        "otp required",
    )

    if any(
        keyword in failure_reason
        for keyword in customer_action_keywords
    ):
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Payment requires customer action "
                "before another recovery attempt."
            ),
        )

    # ---------------------------------------------------------
    # 7. Only RETRY_PAYMENT can reach checkout
    # ---------------------------------------------------------

    if decision.decision != "RETRY_PAYMENT":
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "Recovery decision does not permit "
                "automatic payment retry."
            ),
        )

    # ---------------------------------------------------------
    # 8. Scheduled time
    # ---------------------------------------------------------
    #
    # Do not execute a recovery before its scheduled time.
    #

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
    # 9. Count ONLY actual payment outcomes
    # ---------------------------------------------------------
    #
    # checkout_created -> NOT counted
    # superseded       -> NOT counted
    #
    # failed           -> counted
    # captured         -> counted
    #

    actual_attempt_count = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id,
            PaymentAttempt.status.in_(
                (
                    "failed",
                    "captured",
                )
            ),
        )
        .count()
    )

    # ---------------------------------------------------------
    # 10. Maximum payment attempts
    # ---------------------------------------------------------

    if actual_attempt_count >= MAX_PAYMENT_ATTEMPTS:
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                f"Maximum payment attempts "
                f"({MAX_PAYMENT_ATTEMPTS}) reached. "
                "Further automatic retries are blocked."
            ),
        )

    # ---------------------------------------------------------
    # 11. Original payment ID must exist
    # ---------------------------------------------------------

    if not transaction.external_payment_id:
        return RecoveryGuardResult(
            allowed=False,
            reason=(
                "External payment ID is missing."
            ),
        )

    # ---------------------------------------------------------
    # 12. All safety checks passed
    # ---------------------------------------------------------

    return RecoveryGuardResult(
        allowed=True,
        reason=(
            "Recovery checkout passed all safety "
            "guardrails."
        ),
    )