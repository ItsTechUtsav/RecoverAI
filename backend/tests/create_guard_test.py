from datetime import datetime, timedelta
from uuid import uuid4

from app.db.database import SessionLocal
from app.models.recovery_decision import RecoveryDecision
from app.models.transaction import Transaction
from app.models.payment_attempt import PaymentAttempt


def main():
    db = SessionLocal()

    try:
        transaction = Transaction(
            id=str(uuid4()),
            merchant_id="demo-merchant",
            customer_id="17ad344d-ae0f-4b21-800e-8584771cb270",
            external_payment_id=f"pay_guard_test_{uuid4().hex[:8]}",
            amount=499900,
            currency="INR",
            payment_method="card",
            status="failed",
            failure_reason="Temporary bank timeout",
        )

        db.add(transaction)
        db.flush()

        attempt = PaymentAttempt(
            id=str(uuid4()),
            transaction_id=transaction.id,
            attempt_number=1,
            status="failed",
            failure_reason="Temporary bank timeout",
        )

        db.add(attempt)
        db.flush()

        decision = RecoveryDecision(
            id=str(uuid4()),
            transaction_id=transaction.id,
            decision="RETRY_PAYMENT",
            priority=90,
            reason="Guard positive test.",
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
        print("GUARD TEST DATA CREATED")
        print("--------------------------------")
        print(f"Transaction : {transaction.id}")
        print(f"Decision    : {decision.id}")
        print(f"Status      : {decision.status}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()