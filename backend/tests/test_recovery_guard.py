from datetime import datetime, timedelta

from app.db.database import SessionLocal
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.transaction import Transaction
from app.services.recovery_guard import check_recovery_guard


def test_guard():
    db = SessionLocal()

    try:
        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id
                == "10806a62-2949-4f15-81bb-24fa5d01affc"
            )
            .first()
        )

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.id
                == "af78f2f7-ae72-4cdf-b267-4e53320f6661"
            )
            .first()
        )

        if not transaction:
            raise ValueError(
                "Test transaction not found."
            )

        if not decision:
            raise ValueError(
                "Test recovery decision not found."
            )

        result = check_recovery_guard(
            db=db,
            transaction=transaction,
            decision=decision,
        )

        print()
        print("RECOVERY GUARD TEST")
        print("--------------------------------")
        print(
            f"Allowed : {result.allowed}"
        )
        print(
            f"Reason  : {result.reason}"
        )

    finally:
        db.close()


if __name__ == "__main__":
    test_guard()