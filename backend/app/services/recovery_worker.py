from datetime import datetime

from sqlalchemy.orm import Session

from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.transaction import Transaction
from uuid import uuid4

from app.services.audit_service import (
    record_audit_event,
)

from app.services.recovery_guard import (
    check_recovery_guard,
)

from app.services.razorpay_adapter import (
    RazorpayAdapter,
)


def process_pending_recovery_decisions(
    db: Session,
) -> int:
    """
    Process scheduled recovery decisions safely.

    For RETRY_PAYMENT decisions, the worker creates a
    customer-authorized Razorpay Order instead of trying
    to recharge or reuse the original failed payment.

    The actual payment outcome is completed through the
    Razorpay webhook flow.
    """

    now = datetime.utcnow()

    processed_count = 0

    while True:

        # -----------------------------------------------------
        # 1. Find one eligible decision and lock the row
        # -----------------------------------------------------

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.status == "pending",
                RecoveryDecision.decision == "RETRY_PAYMENT",
                RecoveryDecision.scheduled_at <= now,
            )
            .order_by(
                RecoveryDecision.priority.desc(),
                RecoveryDecision.created_at.asc(),
            )
            .with_for_update(
                skip_locked=True
            )
            .first()
        )

        if not decision:
            break

        # -----------------------------------------------------
        # 2. Load transaction
        # -----------------------------------------------------

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id
                == decision.transaction_id
            )
            .first()
        )

        if not transaction:

            decision.status = "failed"

            decision.last_error = (
                "Transaction not found."
            )

            decision.executed_at = (
                datetime.utcnow()
            )

            decision.updated_at = (
                datetime.utcnow()
            )

            db.commit()

            processed_count += 1

            continue

        # -----------------------------------------------------
        # 3. Recovery safety gate
        # -----------------------------------------------------

        guard = check_recovery_guard(
            db=db,
            transaction=transaction,
            decision=decision,
        )

        if not guard.allowed:

            decision.status = "failed"

            decision.last_error = guard.reason

            decision.executed_at = (
                datetime.utcnow()
            )

            decision.updated_at = (
                datetime.utcnow()
            )

            record_audit_event(
                db=db,
                transaction_id=transaction.id,
                decision_id=decision.id,
                event_type="recovery_blocked",
                source="recovery-guard",
                details=guard.reason,
            )

            db.commit()

            processed_count += 1

            continue

        # -----------------------------------------------------
        # 4. Claim decision
        # -----------------------------------------------------

        decision.status = "processing"

        decision.execution_attempts += 1

        decision.updated_at = (
            datetime.utcnow()
        )

        record_audit_event(
            db=db,
            transaction_id=transaction.id,
            decision_id=decision.id,
            event_type="recovery_started",
            source="recovery-worker",
            details=(
                "Recovery workflow started. "
                f"Attempt={decision.execution_attempts}."
            ),
        )

        # Commit claim before external Razorpay call.
        db.commit()

        # -----------------------------------------------------
        # 5. Create customer-authorized Razorpay Order
        # -----------------------------------------------------

        try:

            adapter = RazorpayAdapter()

            result = adapter.create_order(
                amount=transaction.amount,
                currency=transaction.currency,
                receipt=(
                    f"recoverai_{transaction.id}"
                ),
            )

            if not result.success or not result.data:

                decision.status = "failed"

                decision.last_error = (
                    result.message
                )

                decision.executed_at = (
                    datetime.utcnow()
                )

                decision.updated_at = (
                    datetime.utcnow()
                )

                record_audit_event(
                    db=db,
                    transaction_id=transaction.id,
                    decision_id=decision.id,
                    event_type="recovery_failed",
                    source="recovery-worker",
                    details=(
                        "Unable to create Razorpay "
                        f"recovery order. {result.message}"
                    ),
                )

                db.commit()

                processed_count += 1

                continue

            # -------------------------------------------------
            # 6. Extract Razorpay order ID
            # -------------------------------------------------

            order_id = result.data.get("id")

            if not order_id:

                decision.status = "failed"

                decision.last_error = (
                    "Razorpay order ID was not returned."
                )

                decision.executed_at = (
                    datetime.utcnow()
                )

                decision.updated_at = (
                    datetime.utcnow()
                )

                record_audit_event(
                    db=db,
                    transaction_id=transaction.id,
                    decision_id=decision.id,
                    event_type="recovery_failed",
                    source="recovery-worker",
                    details=(
                        "Razorpay order creation succeeded "
                        "but no order ID was returned."
                    ),
                )

                db.commit()

                processed_count += 1

                continue

            # -------------------------------------------------
            # 7. Determine attempt number
            # -------------------------------------------------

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

            # -------------------------------------------------
            # 8. Store recovery payment attempt
            # -------------------------------------------------

            attempt = PaymentAttempt(
                id=str(uuid4()),
                transaction_id=transaction.id,
                provider_order_id=order_id,
                provider_payment_id=None,
                attempt_number=(
                    actual_attempt_count + 1
                ),
                status="checkout_created",
                failure_reason=None,
            )

            db.add(attempt)

            db.flush()

            # -------------------------------------------------
            # 9. Mark decision waiting for customer payment
            # -------------------------------------------------

            decision.status = (
                "waiting_for_payment"
            )

            decision.last_error = None

            decision.executed_at = None

            decision.updated_at = (
                datetime.utcnow()
            )

            # -------------------------------------------------
            # 10. Audit checkout creation
            # -------------------------------------------------

            record_audit_event(
                db=db,
                transaction_id=transaction.id,
                decision_id=decision.id,
                event_type=(
                    "recovery_checkout_created"
                ),
                source="recovery-worker",
                details=(
                    f"Razorpay recovery order created. "
                    f"Order={order_id}; "
                    f"Attempt={attempt.attempt_number}."
                ),
            )

            # -------------------------------------------------
            # 11. Commit workflow state
            # -------------------------------------------------

            db.commit()

            processed_count += 1

        except Exception as exc:

            db.rollback()

            decision = (
                db.query(RecoveryDecision)
                .filter(
                    RecoveryDecision.id
                    == decision.id
                )
                .first()
            )

            if decision:

                decision.status = "failed"

                decision.last_error = str(exc)

                decision.executed_at = (
                    datetime.utcnow()
                )

                decision.updated_at = (
                    datetime.utcnow()
                )

                record_audit_event(
                    db=db,
                    transaction_id=decision.transaction_id,
                    decision_id=decision.id,
                    event_type="recovery_failed",
                    source="recovery-worker",
                    details=(
                        "Unexpected recovery workflow error: "
                        f"{exc}"
                    ),
                )

                db.commit()

            processed_count += 1

    return processed_count