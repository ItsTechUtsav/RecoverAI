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
from app.services.risk_assessment_service import (
    create_risk_assessment,
)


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
    # 6. Find transaction
    # ---------------------------------------------------------
    #
    # First try provider payment ID.
    #

    transaction = (
        db.query(Transaction)
        .filter(
            Transaction.external_payment_id
            == payment_id
        )
        .first()
    )

    # ---------------------------------------------------------
    # 7. If this is a recovery checkout, find the
    #    transaction using the Razorpay order ID.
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
    # 9. Update transaction
    # ---------------------------------------------------------

    transaction.status = status

    transaction.failure_reason = (
        failure_reason
    )

    transaction.payment_method = (
        payment_method
    )

    transaction.updated_at = (
        datetime.utcnow()
    )

    # ---------------------------------------------------------
    # 10. Update existing recovery checkout attempt
    # ---------------------------------------------------------

    if recovery_attempt:

        attempt = recovery_attempt

        attempt.status = status

        attempt.failure_reason = (
            failure_reason
        )

        attempt.provider_payment_id = (
            payment_id
        )

    # ---------------------------------------------------------
    # 11. Otherwise create normal payment attempt
    # ---------------------------------------------------------

    else:

        attempt_count = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.transaction_id
                == transaction.id
            )
            .count()
        )

        attempt = PaymentAttempt(
            id=str(uuid4()),
            transaction_id=transaction.id,
            attempt_number=(
                attempt_count + 1
            ),
            status=status,
            failure_reason=failure_reason,
            provider_order_id=order_id,
            provider_payment_id=payment_id,
        )

        db.add(attempt)

    db.flush()

    # ---------------------------------------------------------
    # 12. Create risk assessment
    # ---------------------------------------------------------

    risk_assessment = create_risk_assessment(
        db,
        transaction,
    )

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
    # 14. Audit payment event
    # ---------------------------------------------------------

    audit_event_type = (
        "recovery_completed"
        if status == "captured"
        and recovery_attempt
        else (
            "recovery_failed"
            if recovery_attempt
            else "webhook_received"
        )
    )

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
        details=(
            f"event={event_type}; "
            f"payment_id={payment_id}; "
            f"order_id={order_id}; "
            f"status={status}."
        ),
    )

    db.add(audit_event)

    # ---------------------------------------------------------
    # 15. Update recovery decision
    # ---------------------------------------------------------

    if (
        recovery_attempt
        and decision
        and status == "captured"
    ):

        decision.status = "completed"

        decision.last_error = None

        decision.executed_at = (
            datetime.utcnow()
        )

        decision.updated_at = (
            datetime.utcnow()
        )

    elif (
        recovery_attempt
        and decision
        and status == "failed"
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

    # ---------------------------------------------------------
    # 16. Mark webhook processed
    # ---------------------------------------------------------

    webhook_event.processed = True

    webhook_event.processed_at = (
        datetime.utcnow()
    )

    # ---------------------------------------------------------
    # 17. Commit atomically
    # ---------------------------------------------------------

    db.commit()

    db.refresh(transaction)

    return transaction