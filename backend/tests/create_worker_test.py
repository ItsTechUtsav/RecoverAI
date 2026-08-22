from datetime import datetime, timedelta
from uuid import uuid4

from app.db.database import SessionLocal

from app.models.customer import Customer
from app.models.payment_attempt import PaymentAttempt
from app.models.transaction import Transaction
from app.models.risk_assessment import RiskAssessment
from app.models.recovery_decision import RecoveryDecision


def main():

    db = SessionLocal()

    try:
        # -----------------------------------------------------
        # 1. Create fresh customer
        # -----------------------------------------------------

        customer = Customer(
            id=str(uuid4()),
            merchant_id="demo-merchant",
            external_customer_id=(
                f"worker-test-{uuid4().hex[:8]}"
            ),
            name="Worker Test Customer",
            email="worker-test@example.com",
        )

        db.add(customer)
        db.flush()

        # -----------------------------------------------------
        # 2. Create fresh failed transaction
        # -----------------------------------------------------

        transaction = Transaction(
            id=str(uuid4()),
            merchant_id="demo-merchant",
            customer_id=customer.id,
            external_payment_id=(
                f"pay_worker_test_{uuid4().hex[:8]}"
            ),
            amount=499900,
            currency="INR",
            payment_method="card",
            status="failed",
            failure_reason="Temporary bank timeout",
        )

        db.add(transaction)
        db.flush()

        # -----------------------------------------------------
        # 3. Create payment attempt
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
        # 4. Create risk assessment
        # -----------------------------------------------------

        risk = RiskAssessment(
            id=str(uuid4()),
            transaction_id=transaction.id,
            risk_score=10,
            risk_level="LOW",
            recovery_probability=0.90,
            expected_recovery=449910,
            failure_classification="RETRYABLE",
            reasoning=(
                "Temporary technical failure with "
                "high recovery probability."
            ),
            model_version="rules-v1",
        )

        db.add(risk)
        db.flush()

        # -----------------------------------------------------
        # 5. Create pending recovery decision
        # -----------------------------------------------------

        decision = RecoveryDecision(
            id=str(uuid4()),
            transaction_id=transaction.id,
            decision="RETRY_PAYMENT",
            priority=90,
            reason=(
                "Worker concurrency test decision."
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

        print()
        print("WORKER TEST DATA CREATED")
        print("--------------------------------")
        print(
            f"Transaction : {transaction.id}"
        )
        print(
            f"Payment     : "
            f"{transaction.external_payment_id}"
        )
        print(
            f"Decision    : {decision.id}"
        )
        print(
            f"Status      : {decision.status}"
        )
        print()

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":
    main()