import json
from datetime import datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent
from app.models.customer import Customer
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.transaction import Transaction
from app.models.webhook_event import WebhookEvent
from app.models.risk_assessment import RiskAssessment


# =========================================================
# PAYMENT EVENT PROCESSOR
# =========================================================
#
# Important design rules:
#
# 1. The original AI risk assessment is created before
#    recovery and should NOT be replaced after payment.
#
# 2. Razorpay can send both:
#
#       payment.captured
#       order.paid
#
#    These represent the same successful recovery payment.
#
# 3. Only the first meaningful payment outcome should
#    modify the recovery attempt / decision.
#
# 4. A successful recovery must preserve the original
#    AI assessment.
#
# =========================================================


def process_payment_event(
    db: Session,
    webhook_event: WebhookEvent,
):
    # ---------------------------------------------------------
    # 1. Load stored webhook payload
    # ---------------------------------------------------------

    payload = json.loads(
        webhook_event.payload
    )

    event_type = webhook_event.event_type

    # ---------------------------------------------------------
    # 2. Extract Razorpay payment entity
    # ---------------------------------------------------------

    payment_entity = (
        payload
        .get("payload", {})
        .get("payment", {})
        .get("entity", {})
    )

    payment_id = payment_entity.get("id")

    if not payment_id:
        raise ValueError(
            "Payment ID not found in webhook payload"
        )

    # ---------------------------------------------------------
    # 3. Extract payment information
    # ---------------------------------------------------------

    amount = payment_entity.get(
        "amount",
        0,
    )

    currency = payment_entity.get(
        "currency",
        "INR",
    )

    status = payment_entity.get(
        "status",
        "unknown",
    )

    # ---------------------------------------------------------
    # 4. Extract failure information
    # ---------------------------------------------------------

    error_code = payment_entity.get(
        "error_code"
    )

    error_description = payment_entity.get(
        "error_description"
    )

    error_reason = payment_entity.get(
        "error_reason"
    )

    failure_reason = (
        error_description
        or error_reason
        or error_code
    )

    # ---------------------------------------------------------
    # 5. Extract provider information
    # ---------------------------------------------------------

    payment_method = payment_entity.get(
        "method"
    )

    customer_id = payment_entity.get(
        "customer_id"
    )

    order_id = payment_entity.get(
        "order_id"
    )

    # ---------------------------------------------------------
    # 6. Find transaction by provider payment ID
    # ---------------------------------------------------------

    transaction = (
        db.query(Transaction)
        .filter(
            Transaction.external_payment_id
            == payment_id
        )
        .first()
    )

    # ---------------------------------------------------------
    # 7. Find recovery attempt by Razorpay order ID
    # ---------------------------------------------------------

    recovery_attempt = None

    if order_id:

        recovery_attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.provider_order_id
                == order_id
            )
            .first()
        )

        if recovery_attempt:

            transaction = (
                db.query(Transaction)
                .filter(
                    Transaction.id
                    == recovery_attempt.transaction_id
                )
                .first()
            )

    # ---------------------------------------------------------
    # 8. Create transaction if it does not exist
    # ---------------------------------------------------------

    if not transaction:

        customer = Customer(
            id=str(uuid4()),
            merchant_id="demo-merchant",
            external_customer_id=(
                customer_id
                or "demo-customer"
            ),
            name="Demo Customer",
            email="demo@example.com",
        )

        db.add(customer)
        db.flush()

        transaction = Transaction(
            id=str(uuid4()),
            merchant_id="demo-merchant",
            customer_id=customer.id,
            external_payment_id=payment_id,
            amount=amount,
            currency=currency,
            payment_method=payment_method,
            status=status,
            failure_reason=failure_reason,
        )

        db.add(transaction)
        db.flush()

    # ---------------------------------------------------------
    # 9. Detect duplicate successful webhook
    # ---------------------------------------------------------
    #
    # Razorpay may send:
    #
    #   payment.captured
    #   order.paid
    #
    # for the same recovery payment.
    #
    # If the transaction is already captured AND the current
    # event is another successful event for the same payment,
    # do not:
    #
    #   - create another risk assessment
    #   - create another recovery completion
    #   - modify the recovery decision again
    #
    # We still mark the webhook as processed and record a
    # lightweight audit entry.
    # ---------------------------------------------------------

    already_captured = (
        transaction.status == "captured"
    )

    duplicate_success_event = (
        already_captured
        and status == "captured"
    )

    # ---------------------------------------------------------
    # 10. Update transaction
    # ---------------------------------------------------------
    #
    # Do not overwrite a captured transaction with a duplicate
    # webhook event.
    # ---------------------------------------------------------

    if not duplicate_success_event:

        transaction.status = status

        transaction.failure_reason = (
            failure_reason
        )

        if payment_method:
            transaction.payment_method = (
                payment_method
            )

        transaction.updated_at = (
            datetime.utcnow()
        )

    # ---------------------------------------------------------
    # 11. Update recovery checkout attempt
    # ---------------------------------------------------------

    if recovery_attempt:

        attempt = recovery_attempt

        # -----------------------------------------------------
        # Only update an unresolved checkout attempt.
        #
        # If it was already captured, this is a duplicate
        # Razorpay event.
        # -----------------------------------------------------

        attempt_was_unresolved = (
            attempt.status
            not in (
                "captured",
                "failed",
            )
        )

        if attempt_was_unresolved:

            attempt.status = status

            attempt.failure_reason = (
                failure_reason
            )

            attempt.provider_payment_id = (
                payment_id
            )

    # ---------------------------------------------------------
    # 12. Normal payment attempt
    # ---------------------------------------------------------

    else:

        existing_attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.transaction_id
                == transaction.id,
                PaymentAttempt.provider_payment_id
                == payment_id,
            )
            .first()
        )

        if existing_attempt:

            attempt = existing_attempt

        else:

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

            attempt = PaymentAttempt(
                id=str(uuid4()),
                transaction_id=transaction.id,
                attempt_number=(
                    actual_attempt_count + 1
                ),
                status=status,
                failure_reason=failure_reason,
                provider_order_id=order_id,
                provider_payment_id=payment_id,
            )

            db.add(attempt)

    db.flush()

    # ---------------------------------------------------------
    # 13. Find recovery decision
    # ---------------------------------------------------------

    decision = (
        db.query(RecoveryDecision)
        .filter(
            RecoveryDecision.transaction_id
            == transaction.id
        )
        .order_by(
            RecoveryDecision.created_at.desc()
        )
        .first()
    )

    # ---------------------------------------------------------
    # 14. Handle recovery state
    # ---------------------------------------------------------

    recovery_completed_now = False
    recovery_failed_now = False

    if (
        recovery_attempt
        and decision
    ):

        # -----------------------------------------------------
        # Successful recovery
        # -----------------------------------------------------

        if (
            status == "captured"
            and decision.status
            != "completed"
        ):

            decision.status = "completed"

            decision.last_error = None

            decision.executed_at = (
                datetime.utcnow()
            )

            decision.updated_at = (
                datetime.utcnow()
            )

            recovery_completed_now = True

        # -----------------------------------------------------
        # Failed recovery
        # -----------------------------------------------------

        elif (
            status == "failed"
            and decision.status
            not in (
                "failed",
                "completed",
            )
        ):

            decision.status = "failed"

            decision.last_error = (
                failure_reason
                or "Recovery payment failed."
            )

            decision.executed_at = (
                datetime.utcnow()
            )

            decision.updated_at = (
                datetime.utcnow()
            )

            recovery_failed_now = True

    # ---------------------------------------------------------
    # 15. DO NOT recreate AI assessment after recovery
    # ---------------------------------------------------------
    #
    # This is the key fix.
    #
    # Before:
    #
    #   webhook
    #       ↓
    #   create_risk_assessment()
    #       ↓
    #   original 73% becomes 21%
    #
    # Now:
    #
    #   original assessment
    #       ↓
    #   remains unchanged
    #
    # The AI assessment represents the decision made BEFORE
    # the recovery attempt.
    # ---------------------------------------------------------

    risk_assessment = None

    if not duplicate_success_event:

        risk_assessment = (
            db.query(
                # SQLAlchemy model query
                # kept dynamic below through existing
                # transaction relationship if available
            )
            if False
            else None
        )

# ---------------------------------------------------------
# 16. Get existing risk assessment
# ---------------------------------------------------------
#
# Do NOT create a new risk assessment for every webhook.
#
# The original risk assessment was already created when
# the failed transaction entered the recovery workflow.
# We only retrieve that existing assessment here.
# ---------------------------------------------------------

    risk_assessment = (
    db.query(RiskAssessment)
    .filter(
        RiskAssessment.transaction_id
        == transaction.id
    )
    .order_by(
        RiskAssessment.created_at.asc()
    )
    .first()
)

    # ---------------------------------------------------------
    # 17. Audit event
    # ---------------------------------------------------------

    if duplicate_success_event:

        audit_event_type = (
            "webhook_duplicate"
        )

        audit_details = (
            f"Duplicate Razorpay success event; "
            f"event={event_type}; "
            f"payment_id={payment_id}; "
            f"order_id={order_id}; "
            f"status={status}."
        )

    elif recovery_completed_now:

        audit_event_type = (
            "recovery_completed"
        )

        audit_details = (
            f"event={event_type}; "
            f"payment_id={payment_id}; "
            f"order_id={order_id}; "
            f"status={status}."
        )

    elif recovery_failed_now:

        audit_event_type = (
            "recovery_failed"
        )

        audit_details = (
            f"event={event_type}; "
            f"payment_id={payment_id}; "
            f"order_id={order_id}; "
            f"status={status}; "
            f"failure={failure_reason}."
        )

    else:

        audit_event_type = (
            "webhook_received"
        )

        audit_details = (
            f"event={event_type}; "
            f"payment_id={payment_id}; "
            f"order_id={order_id}; "
            f"status={status}."
        )

    # ---------------------------------------------------------
    # 18. Prevent duplicate completion audit entries
    # ---------------------------------------------------------

    existing_completion_audit = None

    if (
        recovery_attempt
        and status == "captured"
    ):

        existing_completion_audit = (
            db.query(AuditEvent)
            .filter(
                AuditEvent.transaction_id
                == transaction.id,
                AuditEvent.event_type
                == "recovery_completed",
            )
            .first()
        )

    if not (
        status == "captured"
        and recovery_attempt
        and existing_completion_audit
        and not duplicate_success_event
    ):

        audit_event = AuditEvent(
            id=str(uuid4()),
            transaction_id=transaction.id,
            decision_id=(
                decision.id
                if decision
                else None
            ),
            event_type=audit_event_type,
            source="razorpay-webhook",
            model_version=(
                risk_assessment.model_version
                if risk_assessment
                else None
            ),
            details=audit_details,
        )

        db.add(audit_event)

    # ---------------------------------------------------------
    # 19. Mark webhook processed
    # ---------------------------------------------------------

    webhook_event.processed = True

    webhook_event.processed_at = (
        datetime.utcnow()
    )

    # ---------------------------------------------------------
    # 20. Commit atomically
    # ---------------------------------------------------------

    db.commit()

    db.refresh(transaction)

    return transaction