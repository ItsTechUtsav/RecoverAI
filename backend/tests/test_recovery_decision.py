from datetime import datetime
from uuid import uuid4

from app.db.database import SessionLocal
from app.models.customer import Customer
from app.models.merchant import Merchant
from app.models.payment_attempt import PaymentAttempt
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction
from app.services.recovery_decision_service import (
    create_recovery_decision,
)


def test_create_retry_recovery_decision():

    db = SessionLocal()

    try:
        # -----------------------------------------------------
        # 1. Create fresh merchant
        # -----------------------------------------------------

        merchant = Merchant(
            id=str(uuid4()),
            name="Pytest Merchant",
            email=f"pytest-{uuid4().hex[:8]}@example.com",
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
                f"pytest-{uuid4().hex[:8]}"
            ),
            name="Pytest Customer",
            email=(
                f"pytest-{uuid4().hex[:8]}@example.com"
            ),
        )

        db.add(customer)
        db.flush()

        # -----------------------------------------------------
        # 3. Create retryable failed transaction
        # -----------------------------------------------------

        transaction = Transaction(
            id=str(uuid4()),
            merchant_id=merchant.id,
            customer_id=customer.id,
            external_payment_id=(
                f"pay_pytest_{uuid4().hex[:8]}"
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
        # 4. Create previous failed payment attempt
        # -----------------------------------------------------

        attempt = PaymentAttempt(
            id=str(uuid4()),
            transaction_id=transaction.id,
            attempt_number=1,
            status="failed",
            failure_reason="Temporary bank timeout",
        )

        db.add(attempt)
        db.flush()

        # -----------------------------------------------------
        # 5. Create high-confidence risk assessment
        # -----------------------------------------------------

        risk = RiskAssessment(
            id=str(uuid4()),
            transaction_id=transaction.id,
            risk_score=85,
            risk_level="HIGH",
            recovery_probability=0.85,
            expected_recovery=85,
            failure_classification="RETRYABLE",
            reasoning=(
                "High recovery probability."
            ),
            model_version="pytest-v1",
        )

        db.add(risk)
        db.flush()

        # -----------------------------------------------------
        # 6. Create recovery decision
        # -----------------------------------------------------

        decision = create_recovery_decision(
            db,
            transaction,
            risk,
        )

        # -----------------------------------------------------
        # 7. Assertions
        # -----------------------------------------------------

        assert decision is not None

        assert decision.transaction_id == transaction.id

        assert decision.decision == "RETRY_PAYMENT"

        assert decision.priority == 90

        assert decision.status == "pending"

        assert decision.policy_version == "policy-v1"

        assert decision.scheduled_at is not None

        assert decision.scheduled_at > datetime.utcnow()

        assert (
            "high probability"
            in decision.reason.lower()
        )

    finally:
        db.rollback()
        db.close()