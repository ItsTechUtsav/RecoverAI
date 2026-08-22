from datetime import datetime, timedelta
from uuid import uuid4

from app.db.database import SessionLocal
from app.models.customer import Customer
from app.models.merchant import Merchant
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction
from app.services.recovery_worker import (
    process_pending_recovery_decisions,
)


def test_recovery_worker_processes_pending_decision():

    db = SessionLocal()

    try:
        # -----------------------------------------------------
        # 1. Create fresh merchant
        # -----------------------------------------------------

        merchant = Merchant(
            id=str(uuid4()),
            name="Pytest Worker Merchant",
            email=(
                f"worker-{uuid4().hex[:8]}"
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
                f"worker-{uuid4().hex[:8]}"
            ),
            name="Pytest Worker Customer",
            email=(
                f"worker-{uuid4().hex[:8]}"
                "@example.com"
            ),
        )

        db.add(customer)
        db.flush()

        # -----------------------------------------------------
        # 3. Create failed transaction
        # -----------------------------------------------------

        transaction = Transaction(
            id=str(uuid4()),
            merchant_id=merchant.id,
            customer_id=customer.id,
            external_payment_id=(
                f"pay_worker_{uuid4().hex[:8]}"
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
        # 5. Create risk assessment
        # -----------------------------------------------------

        risk = RiskAssessment(
            id=str(uuid4()),
            transaction_id=transaction.id,
            risk_score=10,
            risk_level="LOW",
            recovery_probability=0.90,
            expected_recovery=90,
            failure_classification="RETRYABLE",
            reasoning=(
                "Temporary technical failure with "
                "high recovery probability."
            ),
            model_version="pytest-worker-v1",
        )

        db.add(risk)
        db.flush()

        # -----------------------------------------------------
        # 6. Create scheduled recovery decision
        # -----------------------------------------------------

        decision = RecoveryDecision(
            id=str(uuid4()),
            transaction_id=transaction.id,
            decision="RETRY_PAYMENT",
            priority=90,
            reason=(
                "Pytest recovery worker decision."
            ),
            status="pending",
            scheduled_at=(
                datetime.utcnow()
                - timedelta(minutes=1)
            ),
            execution_attempts=0,
            policy_version="policy-v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        db.add(decision)
        db.commit()

        # -----------------------------------------------------
        # 7. Run recovery worker
        # -----------------------------------------------------

        processed = (
            process_pending_recovery_decisions(
                db
            )
        )

        # -----------------------------------------------------
        # 8. Reload decision
        # -----------------------------------------------------

        db.expire_all()

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.id
                == decision.id
            )
            .first()
        )

        # -----------------------------------------------------
        # 9. Assertions
        # -----------------------------------------------------

        assert processed == 1

        assert decision is not None

        assert decision.execution_attempts == 1

        assert decision.status in {
            "waiting_for_payment",
            "completed",
            "failed",
        }

    finally:
        db.rollback()
        db.close()