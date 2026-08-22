import hashlib
import hmac
import json
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.models.webhook_event import WebhookEvent
from app.services.payment_event_processor import (
    process_payment_event,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/v1/webhooks",
    tags=["Webhooks"],
)


def verify_webhook_signature(
    body: bytes,
    signature: str,
    secret: str,
) -> bool:
    expected_signature = hmac.new(
        secret.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        signature,
    )


@router.post("/razorpay")
async def receive_razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    # ---------------------------------------------------------
    # 1. Read raw request body
    # ---------------------------------------------------------
    body = await request.body()

    # ---------------------------------------------------------
    # 2. Get Razorpay signature
    # ---------------------------------------------------------
    signature = request.headers.get(
        "X-Razorpay-Signature"
    )

    if not signature:
        raise HTTPException(
            status_code=400,
            detail="Missing Razorpay signature",
        )

    # ---------------------------------------------------------
    # 3. Verify Razorpay webhook signature
    # ---------------------------------------------------------
    if not verify_webhook_signature(
        body,
        signature,
        settings.RAZORPAY_WEBHOOK_SECRET,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature",
        )

    # ---------------------------------------------------------
    # 4. Parse JSON after signature verification
    # ---------------------------------------------------------
    try:
        payload = json.loads(body)

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload",
        )

    # ---------------------------------------------------------
    # 5. Extract event information
    # ---------------------------------------------------------
    event_id = (
        request.headers.get(
            "X-Razorpay-Event-Id"
        )
        or payload.get("id")
    )

    event_type = payload.get("event")

    if not event_id:
        raise HTTPException(
            status_code=400,
            detail="Missing event ID",
        )

    if not event_type:
        raise HTTPException(
            status_code=400,
            detail="Missing event type",
        )

    # ---------------------------------------------------------
    # 6. Find existing webhook event
    # ---------------------------------------------------------
    existing_event = (
        db.query(WebhookEvent)
        .filter(
            WebhookEvent.event_id == event_id
        )
        .first()
    )

    # ---------------------------------------------------------
    # 7. Already successfully processed
    # ---------------------------------------------------------
    if (
        existing_event
        and existing_event.processed
    ):
        return {
            "status": "duplicate",
            "event_id": event_id,
            "message": (
                "Event already processed."
            ),
        }

    # ---------------------------------------------------------
    # 8. Existing event that previously failed
    # ---------------------------------------------------------
    if (
        existing_event
        and not existing_event.processed
    ):
        webhook_event = existing_event

    # ---------------------------------------------------------
    # 9. New webhook event
    # ---------------------------------------------------------
    else:
        webhook_event = WebhookEvent(
            id=str(uuid4()),
            provider="razorpay",
            event_id=event_id,
            event_type=event_type,
            payload=json.dumps(payload),
            processed=False,
        )

        db.add(webhook_event)

        try:
            db.commit()
            db.refresh(webhook_event)

        except IntegrityError:
            db.rollback()

            webhook_event = (
                db.query(WebhookEvent)
                .filter(
                    WebhookEvent.event_id
                    == event_id
                )
                .first()
            )

            if not webhook_event:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Unable to store webhook event"
                    ),
                )

    # ---------------------------------------------------------
    # 10. Process payment event
    # ---------------------------------------------------------
    try:
        transaction = process_payment_event(
            db,
            webhook_event,
        )

    except Exception as exc:
        db.rollback()

        # Log the complete traceback.
        # This helps us debug processing failures
        # without exposing internal details to the API client.
        logger.exception(
            "Payment event processing failed "
            "for event_id=%s: %s",
            event_id,
            exc,
        )

        raise HTTPException(
            status_code=500,
            detail="Payment event processing failed",
        )

    # ---------------------------------------------------------
    # 11. Successful response
    # ---------------------------------------------------------
    return {
        "status": "accepted",
        "event_id": event_id,
        "event_type": event_type,
        "transaction_id": transaction.id,
    }