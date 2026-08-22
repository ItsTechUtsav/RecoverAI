import hashlib
import hmac
import json
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.database import SessionLocal
from app.main import app
from app.models.audit_event import AuditEvent
from app.models.customer import Customer
from app.models.merchant import Merchant
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction


client = TestClient(app)


def create_signature(body: bytes) -> str:
    return hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()


def test_recovery_webhook_idempotency():

    db = SessionLocal()

    # ---------------------------------------------------------
    # Generate provider IDs first
    # ---------------------------------------------------------

    event_id = (
        f"evt_pytest_{uuid4().hex[:12]}"
    )

    payment_id = (
        f"pay_recovery_{uuid4().hex[:12]}"
    )

    order_id = (
        f"order_pytest_{uuid4().hex[:12]}"
    )

    try:

        # -----------------------------------------------------
        # 1. Create fresh merchant
        # -----------------------------------------------------

        merchant = Merchant(
            id=str(uuid4()),
            name="Pytest Webhook Merchant",
            email=(
                f"webhook-{uuid4().hex[:8]}"
                "@example.com"
            ),
            status="active",
        )

        db.add(merchant)
        db.flush()

        # -----------------------------------------------------
        # 2. Create fresh customer
        # -----------------------------------------------------

        customer = Customer(
            id=str(uuid4()),
            merchant_id=merchant.id,
            external_customer_id=(
                f"webhook-{uuid4().hex[:8]}"
            ),
            name="Pytest Webhook Customer",
            email=(
                f"webhook-{uuid4().hex[:8]}"
                "@example.com"
            ),
        )

        db.add(customer)
        db.flush()

        # -----------------------------------------------------
        # 3. Create original failed transaction
        # -----------------------------------------------------

        transaction = Transaction(
            id=str(uuid4()),
            merchant_id=merchant.id,
            customer_id=customer.id,
            external_payment_id=(
                f"pay_original_{uuid4().hex[:12]}"
            ),
            amount=100,
            currency="INR",
            payment_method="card",
            status="failed",
            failure_reason="Temporary bank timeout",
        )

        db.add(transaction)
        db.flush()

        # -----------------------------------------------------
        # 4. Create original failed payment attempt
        # -----------------------------------------------------

        original_attempt = PaymentAttempt(
            id=str(uuid4()),
            transaction_id=transaction.id,
            attempt_number=1,
            status="failed",
            failure_reason="Temporary bank timeout",
        )

        db.add(original_attempt)
        db.flush()

        # -----------------------------------------------------
        # 5. Create risk assessment
        # -----------------------------------------------------

        risk = RiskAssessment(
            id=str(uuid4()),
            transaction_id=transaction.id,
            risk_score=85,
            risk_level="HIGH",
            recovery_probability=0.85,
            expected_recovery=85,
            failure_classification="RETRYABLE",
            reasoning="High recovery probability.",
            model_version="pytest-webhook-v1",
        )

        db.add(risk)
        db.flush()

        # -----------------------------------------------------
        # 6. Create recovery decision
        # -----------------------------------------------------

        decision = RecoveryDecision(
            id=str(uuid4()),
            transaction_id=transaction.id,
            decision="RETRY_PAYMENT",
            priority=90,
            reason="Pytest webhook recovery decision.",
            status="waiting_for_payment",
            execution_attempts=1,
            policy_version="policy-v1",
        )

        db.add(decision)
        db.flush()

        # -----------------------------------------------------
        # 7. Create recovery checkout attempt
        # -----------------------------------------------------
        #
        # This is important.
        #
        # The webhook processor identifies a recovery
        # payment using:
        #
        # PaymentAttempt.provider_order_id == order_id
        #

        recovery_attempt = PaymentAttempt(
            id=str(uuid4()),
            transaction_id=transaction.id,
            attempt_number=2,
            status="checkout_created",
            failure_reason=None,
            provider_order_id=order_id,
            provider_payment_id=None,
        )

        db.add(recovery_attempt)

        db.commit()

        transaction_id = transaction.id
        decision_id = decision.id

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()

    # ---------------------------------------------------------
    # 8. Build payment.captured webhook
    # ---------------------------------------------------------

    payload = {
        "entity": "event",
        "id": event_id,
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": payment_id,
                    "order_id": order_id,
                    "amount": 100,
                    "currency": "INR",
                    "status": "captured",
                    "method": "card",
                }
            }
        },
    }

    body = json.dumps(payload).encode()

    signature = create_signature(body)

    headers = {
        "X-Razorpay-Signature": signature,
        "X-Razorpay-Event-Id": event_id,
    }

    # ---------------------------------------------------------
    # 9. First webhook delivery
    # ---------------------------------------------------------

    response = client.post(
        "/api/v1/webhooks/razorpay",
        content=body,
        headers=headers,
    )

    assert response.status_code == 200

    first_result = response.json()

    assert first_result["status"] == "accepted"

    assert (
        first_result["event_id"]
        == event_id
    )

    assert (
        first_result["event_type"]
        == "payment.captured"
    )

    assert (
        first_result["transaction_id"]
        == transaction_id
    )

    # ---------------------------------------------------------
    # 10. Verify database after first webhook
    # ---------------------------------------------------------

    db = SessionLocal()

    try:

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id
                == transaction_id
            )
            .first()
        )

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.id
                == decision_id
            )
            .first()
        )

        attempts = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.transaction_id
                == transaction_id
            )
            .order_by(
                PaymentAttempt.attempt_number
            )
            .all()
        )

        webhook_event = (
            db.query(
                __import__(
                    "app.models.webhook_event",
                    fromlist=["WebhookEvent"],
                ).WebhookEvent
            )
            .filter(
                __import__(
                    "app.models.webhook_event",
                    fromlist=["WebhookEvent"],
                ).WebhookEvent.event_id
                == event_id
            )
            .first()
        )

        assert transaction is not None
        assert transaction.status == "captured"

        assert decision is not None
        assert decision.status == "completed"

        # Original failed attempt
        # +
        # Recovery checkout attempt
        assert len(attempts) == 2

        recovery_attempt = attempts[-1]

        assert (
            recovery_attempt.status
            == "captured"
        )

        assert (
            recovery_attempt.provider_order_id
            == order_id
        )

        assert (
            recovery_attempt.provider_payment_id
            == payment_id
        )

        assert webhook_event is not None
        assert webhook_event.processed is True

    finally:

        db.close()

    # ---------------------------------------------------------
    # 11. Send exact same webhook again
    # ---------------------------------------------------------

    duplicate_response = client.post(
        "/api/v1/webhooks/razorpay",
        content=body,
        headers=headers,
    )

    assert (
        duplicate_response.status_code
        == 200
    )

    duplicate_result = (
        duplicate_response.json()
    )

    assert (
        duplicate_result["status"]
        == "duplicate"
    )

    assert (
        duplicate_result["event_id"]
        == event_id
    )

    # ---------------------------------------------------------
    # 12. Verify idempotency
    # ---------------------------------------------------------

    db = SessionLocal()

    try:

        attempts = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.transaction_id
                == transaction_id
            )
            .order_by(
                PaymentAttempt.attempt_number
            )
            .all()
        )

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.id
                == decision_id
            )
            .first()
        )

        audit_events = (
            db.query(AuditEvent)
            .filter(
                AuditEvent.transaction_id
                == transaction_id
            )
            .all()
        )

        # Duplicate webhook must NOT create
        # another payment attempt.
        assert len(attempts) == 2

        assert decision is not None
        assert decision.status == "completed"

        recovery_events = [
            event
            for event in audit_events
            if event.event_type
            == "recovery_completed"
        ]

        # Only the first webhook should create
        # the recovery_completed audit event.
        assert len(recovery_events) == 1

    finally:

        db.close()