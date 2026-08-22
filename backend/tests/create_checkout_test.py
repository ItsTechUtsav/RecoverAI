from datetime import datetime, timedelta
from uuid import uuid4

from app.db.database import SessionLocal

from app.models.customer import Customer
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction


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
                f"checkout-test-{uuid4().hex[:8]}"
            ),
            name="Checkout Test Customer",
            email="checkout-test@example.com",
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
                f"pay_checkout_test_{uuid4().hex[:8]}"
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
        # 3. Create previous failed payment attempt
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
        # 4. Create ML risk assessment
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
                "ML model estimated a high probability "
                "of successful recovery."
            ),
            model_version="ml-v1",
        )

        db.add(risk)
        db.flush()

        # -----------------------------------------------------
        # 5. Create pending recovery decision
        # -----------------------------------------------------
        # Scheduled in the future so the background
        # recovery worker does not consume it.

        decision = RecoveryDecision(
            id=str(uuid4()),
            transaction_id=transaction.id,
            decision="RETRY_PAYMENT",
            priority=90,
            reason=(
                "Checkout integration test decision."
            ),
            status="pending",
            scheduled_at=(
                datetime.utcnow()
                + timedelta(hours=1)
            ),
            execution_attempts=0,
            policy_version="policy-v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        db.add(decision)

        db.commit()

        print()
        print("CHECKOUT TEST DATA CREATED")
        print("--------------------------------")
        print(
            f"Transaction : {transaction.id}"
        )
        print(
            f"Decision    : {decision.id}"
        )
        print(
            f"Status      : {decision.status}"
        )
        print(
            f"Scheduled   : {decision.scheduled_at}"
        )
        print(
            f"Amount      : {transaction.amount}"
        )
        print(
            f"Currency    : {transaction.currency}"
        )
        print()

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":
    main()