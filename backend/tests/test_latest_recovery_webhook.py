import json
from datetime import datetime
from uuid import uuid4

from app.db.database import SessionLocal
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.transaction import Transaction
from app.models.webhook_event import WebhookEvent
from app.services.payment_event_processor import (
    process_payment_event,
)


TRANSACTION_ID = (
    "320058d8-5d8c-4d10-b12f-f093c0e73f0b"
)

DECISION_ID = (
    "b6782bcd-0136-4c6b-bced-f10d171d55fe"
)

ORDER_ID = "order_TSsypH0K21I8zc"

PAYMENT_ID = (
    "pay_recovery_e2e_"
    + uuid4().hex[:12]
)

EVENT_ID = (
    "evt_recovery_e2e_"
    + uuid4().hex[:12]
)


def build_payload():
    return {
        "entity": "event",
        "id": EVENT_ID,
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": PAYMENT_ID,
                    "order_id": ORDER_ID,
                    "amount": 100,
                    "currency": "INR",
                    "status": "captured",
                    "method": "card",
                }
            }
        },
        "created_at": int(
            datetime.utcnow().timestamp()
        ),
    }


def main():

    db = SessionLocal()

    try:

        # -----------------------------------------------------
        # 1. Load transaction
        # -----------------------------------------------------

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id == TRANSACTION_ID
            )
            .first()
        )

        if not transaction:
            raise ValueError(
                "Transaction not found."
            )

        # -----------------------------------------------------
        # 2. Load recovery decision
        # -----------------------------------------------------

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.id == DECISION_ID
            )
            .first()
        )

        if not decision:
            raise ValueError(
                "Recovery decision not found."
            )

        # -----------------------------------------------------
        # 3. Load checkout attempt
        # -----------------------------------------------------

        attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.transaction_id
                == TRANSACTION_ID,
                PaymentAttempt.provider_order_id
                == ORDER_ID,
            )
            .first()
        )

        if not attempt:
            raise ValueError(
                "Recovery checkout attempt not found."
            )

        print()
        print("LATEST RECOVERY WEBHOOK TEST")
        print("--------------------------------")
        print(
            f"Transaction : {TRANSACTION_ID}"
        )
        print(
            f"Decision    : {DECISION_ID}"
        )
        print(
            f"Order       : {ORDER_ID}"
        )
        print(
            f"Payment     : {PAYMENT_ID}"
        )
        print(
            f"Event ID    : {EVENT_ID}"
        )

        # -----------------------------------------------------
        # 4. Create captured webhook
        # -----------------------------------------------------

        payload = build_payload()

        webhook_event = WebhookEvent(
            id=str(uuid4()),
            provider="razorpay",
            event_id=EVENT_ID,
            event_type="payment.captured",
            payload=json.dumps(payload),
            processed=False,
        )

        db.add(webhook_event)
        db.commit()
        db.refresh(webhook_event)

        # -----------------------------------------------------
        # 5. Process captured payment webhook
        # -----------------------------------------------------

        process_payment_event(
            db,
            webhook_event,
        )

        # -----------------------------------------------------
        # 6. Reload everything
        # -----------------------------------------------------

        db.expire_all()

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id == TRANSACTION_ID
            )
            .first()
        )

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.id == DECISION_ID
            )
            .first()
        )

        attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.id
                == attempt.id
            )
            .first()
        )

        webhook_event = (
            db.query(WebhookEvent)
            .filter(
                WebhookEvent.event_id == EVENT_ID
            )
            .first()
        )

        # -----------------------------------------------------
        # 7. Results
        # -----------------------------------------------------

        print()
        print("WEBHOOK PROCESSING RESULT")
        print("--------------------------------")
        print(
            f"Transaction Status : "
            f"{transaction.status}"
        )
        print(
            f"Decision Status    : "
            f"{decision.status}"
        )
        print(
            f"Attempt Status     : "
            f"{attempt.status}"
        )
        print(
            f"Provider Order ID  : "
            f"{attempt.provider_order_id}"
        )
        print(
            f"Provider Payment ID: "
            f"{attempt.provider_payment_id}"
        )
        print(
            f"Webhook Processed  : "
            f"{webhook_event.processed}"
        )

        # -----------------------------------------------------
        # 8. Assertions
        # -----------------------------------------------------

        assert transaction.status == "captured"

        assert decision.status == "completed"

        assert attempt.status == "captured"

        assert (
            attempt.provider_order_id
            == ORDER_ID
        )

        assert (
            attempt.provider_payment_id
            == PAYMENT_ID
        )

        assert webhook_event.processed is True

        print()
        print("E2E RECOVERY WEBHOOK TEST: PASSED")

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":
    main()