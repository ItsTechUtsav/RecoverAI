from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.models.audit_event import AuditEvent
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction
from app.services.recovery_guard import check_recovery_guard
from app.services.razorpay_adapter import RazorpayAdapter


router = APIRouter(
    prefix="/api/v1/recovery",
    tags=["Recovery"],
)


@router.get("/decisions")
def list_recovery_decisions(
    db: Session = Depends(get_db),
):
    """
    Return recent recovery decisions.
    """

    decisions = (
        db.query(RecoveryDecision)
        .order_by(
            RecoveryDecision.created_at.desc()
        )
        .limit(100)
        .all()
    )

    return [
        {
            "id": decision.id,
            "transaction_id": decision.transaction_id,
            "decision": decision.decision,
            "priority": decision.priority,
            "reason": decision.reason,
            "status": decision.status,
            "scheduled_at": decision.scheduled_at,
            "execution_attempts": (
                decision.execution_attempts
            ),
            "last_error": decision.last_error,
            "executed_at": decision.executed_at,
            "policy_version": decision.policy_version,
            "created_at": decision.created_at,
        }
        for decision in decisions
    ]


@router.get("/decisions/{decision_id}")
def get_recovery_decision(
    decision_id: str,
    db: Session = Depends(get_db),
):
    """
    Return one recovery decision.
    """

    decision = (
        db.query(RecoveryDecision)
        .filter(
            RecoveryDecision.id == decision_id
        )
        .first()
    )

    if not decision:
        raise HTTPException(
            status_code=404,
            detail="Recovery decision not found.",
        )

    return {
        "id": decision.id,
        "transaction_id": decision.transaction_id,
        "decision": decision.decision,
        "priority": decision.priority,
        "reason": decision.reason,
        "status": decision.status,
        "scheduled_at": decision.scheduled_at,
        "execution_attempts": (
            decision.execution_attempts
        ),
        "last_error": decision.last_error,
        "executed_at": decision.executed_at,
        "policy_version": decision.policy_version,
        "created_at": decision.created_at,
    }


@router.get("/transactions")
def list_recovery_transactions(
    db: Session = Depends(get_db),
):
    """
    Return recent failed transactions with
    their latest risk assessment and recovery decision.
    """

    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.status == "failed"
        )
        .order_by(
            Transaction.created_at.desc()
        )
        .limit(100)
        .all()
    )

    response = []

    for transaction in transactions:

        risk = (
            db.query(RiskAssessment)
            .filter(
                RiskAssessment.transaction_id
                == transaction.id
            )
            .order_by(
                RiskAssessment.created_at.desc()
            )
            .first()
        )

        decision = (
            db.query(RecoveryDecision)
            .filter(
                RecoveryDecision.transaction_id
                == transaction.id
            )
            .order_by(
                RecoveryDecision.created_at.desc()
            )
            .first()
        )

        response.append(
            {
                "transaction": {
                    "id": transaction.id,
                    "external_payment_id": (
                        transaction.external_payment_id
                    ),
                    "amount": transaction.amount,
                    "currency": transaction.currency,
                    "payment_method": (
                        transaction.payment_method
                    ),
                    "status": transaction.status,
                    "failure_reason": (
                        transaction.failure_reason
                    ),
                    "created_at": transaction.created_at,
                },
                "risk": (
                    {
                        "risk_score": risk.risk_score,
                        "risk_level": risk.risk_level,
                        "recovery_probability": (
                            risk.recovery_probability
                        ),
                        "expected_recovery": (
                            risk.expected_recovery
                        ),
                        "failure_classification": (
                            risk.failure_classification
                        ),
                        "reasoning": risk.reasoning,
                        "model_version": (
                            risk.model_version
                        ),
                    }
                    if risk
                    else None
                ),
                "recovery": (
                    {
                        "id": decision.id,
                        "decision": decision.decision,
                        "priority": decision.priority,
                        "reason": decision.reason,
                        "status": decision.status,
                        "scheduled_at": (
                            decision.scheduled_at
                        ),
                        "execution_attempts": (
                            decision.execution_attempts
                        ),
                        "last_error": (
                            decision.last_error
                        ),
                        "executed_at": (
                            decision.executed_at
                        ),
                        "policy_version": (
                            decision.policy_version
                        ),
                    }
                    if decision
                    else None
                ),
            }
        )

    return response


@router.post(
    "/decisions/{decision_id}/checkout"
)
def create_recovery_checkout(
    decision_id: str,
    db: Session = Depends(get_db),
):
    """
    Create a Razorpay checkout order for an
    eligible customer-authorized recovery attempt.
    """

    # ---------------------------------------------------------
    # 1. Load recovery decision
    # ---------------------------------------------------------

    decision = (
        db.query(RecoveryDecision)
        .filter(
            RecoveryDecision.id == decision_id
        )
        .first()
    )

    if not decision:
        raise HTTPException(
            status_code=404,
            detail="Recovery decision not found.",
        )

    # ---------------------------------------------------------
    # 2. Validate decision
    # ---------------------------------------------------------

    if decision.decision != "RETRY_PAYMENT":
        raise HTTPException(
            status_code=400,
            detail=(
                "This recovery decision is not "
                "eligible for payment recovery."
            ),
        )

    if decision.status not in (
        "pending",
        "waiting_for_payment",
    ):
        raise HTTPException(
            status_code=400,
            detail="Recovery decision is no longer pending.",
        )

    # ---------------------------------------------------------
    # 3. Load transaction
    # ---------------------------------------------------------

    transaction = (
        db.query(Transaction)
        .filter(
            Transaction.id
            == decision.transaction_id
        )
        .first()
    )

    if not transaction:
        raise HTTPException(
            status_code=404,
            detail="Recovery transaction not found.",
        )

    if transaction.status != "failed":
        raise HTTPException(
            status_code=400,
            detail=(
                "Transaction is no longer in failed state."
            ),
        )

    # ---------------------------------------------------------
    # 4. Safety guard
    # ---------------------------------------------------------

    guard = check_recovery_guard(
        db=db,
        transaction=transaction,
        decision=decision,
    )

    if not guard.allowed:
        raise HTTPException(
            status_code=400,
            detail=guard.reason,
        )

    # ---------------------------------------------------------
    # 5. Determine Razorpay amount
    # ---------------------------------------------------------

    razorpay_amount = int(
        transaction.amount * 100
    )

    # ---------------------------------------------------------
    # 6. Prevent duplicate active checkout attempts
    # ---------------------------------------------------------

    existing_attempt = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id,
            PaymentAttempt.provider_order_id
            != None,
            PaymentAttempt.status
            == "checkout_created",
        )
        .order_by(
            PaymentAttempt.attempt_number.desc()
        )
        .first()
    )

    if existing_attempt:

        adapter = RazorpayAdapter()

        existing_order_result = (
            adapter.fetch_order(
                existing_attempt.provider_order_id
            )
        )

        if (
            existing_order_result.success
            and existing_order_result.data
        ):

            existing_amount = int(
                existing_order_result.data.get(
                    "amount",
                    0,
                )
            )

            # Existing order matches the required amount.
            if existing_amount == razorpay_amount:

                return {
                    "decision_id": decision.id,
                    "transaction_id": transaction.id,
                    "order_id": (
                        existing_attempt.provider_order_id
                    ),
                    "amount": razorpay_amount,
                    "currency": transaction.currency,
                    "key_id": settings.RAZORPAY_KEY_ID,
                    "attempt_number": (
                        existing_attempt.attempt_number
                    ),
                }

        # Existing order is invalid/stale
        # or has the wrong amount.
        existing_attempt.status = "superseded"

        existing_attempt.failure_reason = (
            "Previous recovery checkout was "
            "superseded because the Razorpay "
            "order amount did not match the "
            "current transaction amount."
        )

        db.flush()

    # ---------------------------------------------------------
    # 7. Determine attempt number
    # ---------------------------------------------------------

    attempt_count = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id
        )
        .count()
    )

    attempt_number = attempt_count + 1

    # ---------------------------------------------------------
    # 8. Create Razorpay order
    # ---------------------------------------------------------

    adapter = RazorpayAdapter()

    result = adapter.create_order(
        amount=razorpay_amount,
        currency=transaction.currency,
        receipt=(
            f"recoverai_{transaction.id}"
        ),
    )

    if not result.success or not result.data:
        raise HTTPException(
            status_code=502,
            detail=result.message,
        )

    order_id = result.data.get("id")

    if not order_id:
        raise HTTPException(
            status_code=502,
            detail=(
                "Razorpay did not return an order ID."
            ),
        )

    # ---------------------------------------------------------
    # 9. Create payment attempt
    # ---------------------------------------------------------

    attempt = PaymentAttempt(
        id=str(uuid4()),
        transaction_id=transaction.id,
        provider_order_id=order_id,
        provider_payment_id=None,
        attempt_number=attempt_number,
        status="checkout_created",
        failure_reason=None,
    )

    db.add(attempt)

    # ---------------------------------------------------------
    # 10. Create audit event
    # ---------------------------------------------------------

    audit_event = AuditEvent(
        id=str(uuid4()),
        transaction_id=transaction.id,
        decision_id=decision.id,
        event_type="recovery_checkout_created",
        source="recovery-api",
        model_version=None,
        details=(
            f"Razorpay order={order_id}; "
            f"attempt={attempt_number}; "
            f"amount={transaction.amount}; "
            f"razorpay_amount={razorpay_amount}; "
            f"currency={transaction.currency}."
        ),
    )

    db.add(audit_event)

    # ---------------------------------------------------------
    # 11. Commit
    # ---------------------------------------------------------

    db.commit()

    return {
        "decision_id": decision.id,
        "transaction_id": transaction.id,
        "order_id": order_id,
        "amount": razorpay_amount,
        "currency": transaction.currency,
        "key_id": settings.RAZORPAY_KEY_ID,
        "attempt_number": attempt_number,
    }