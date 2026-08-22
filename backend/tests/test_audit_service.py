from app.db.database import SessionLocal
from app.models.transaction import Transaction
from app.services.audit_service import record_audit_event


def main():
    db = SessionLocal()

    try:
        transaction = (
            db.query(Transaction)
            .order_by(Transaction.created_at.desc())
            .first()
        )

        if not transaction:
            raise ValueError(
                "No transaction found."
            )

        event = record_audit_event(
            db=db,
            transaction_id=transaction.id,
            event_type="risk_assessed",
            source="ml-risk-engine",
            model_version="ml-v1",
            details=(
                "ML risk assessment completed."
            ),
        )

        db.commit()

        print()
        print("AUDIT EVENT CREATED")
        print("--------------------------------")
        print(
            "Event ID      :",
            event.id,
        )
        print(
            "Transaction   :",
            event.transaction_id,
        )
        print(
            "Event Type    :",
            event.event_type,
        )
        print(
            "Source        :",
            event.source,
        )
        print(
            "Model Version :",
            event.model_version,
        )
        print(
            "Details       :",
            event.details,
        )

    finally:
        db.close()


if __name__ == "__main__":
    main()