from app.db.database import SessionLocal

from app.models.transaction import Transaction

from app.services.risk_assessment_service import (
    create_risk_assessment,
)


def main():

    db = SessionLocal()

    try:

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.external_payment_id
                == "pay_worker_test_f46a56ce"
            )
            .first()
        )

        if not transaction:
            print(
                "Transaction not found."
            )
            return

        assessment = create_risk_assessment(
            db=db,
            transaction=transaction,
        )

        print()
        print("ML PIPELINE TEST")
        print("--------------------------------")
        print(
            "Transaction :",
            transaction.id,
        )
        print(
            "Risk Score  :",
            assessment.risk_score,
        )
        print(
            "Risk Level  :",
            assessment.risk_level,
        )
        print(
            "Recovery %  :",
            assessment.recovery_probability,
        )
        print(
            "Expected ₹  :",
            assessment.expected_recovery,
        )
        print(
            "Classification:",
            assessment.failure_classification,
        )
        print(
            "Model       :",
            assessment.model_version,
        )
        print(
            "Reasoning   :",
            assessment.reasoning,
        )

    finally:

        db.close()


if __name__ == "__main__":
    main()