from uuid import uuid4
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db

from app.models.audit_event import AuditEvent
from app.models.customer import Customer
from app.models.payment_attempt import PaymentAttempt
from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction

from app.services.razorpay_adapter import RazorpayAdapter
from app.services.recovery_guard import check_recovery_guard
from app.services.batch_recovery_service import (
    run_batch_recovery,
)
from app.models.recovery_batch import RecoveryBatch
from app.models.batch_transaction import BatchTransaction


router = APIRouter(
    prefix="/api/v1/recovery",
    tags=["Recovery"],
)


@router.post("/batch/run")
def run_recovery_batch(
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    Run AI recovery evaluation across a batch
    of failed transactions.

    The batch uses the same AI risk assessment
    and recovery policy as individual recovery.
    """

    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail=(
                "Batch size must be between "
                "1 and 100."
            ),
        )

    try:

        batch = run_batch_recovery(
            db=db,
            limit=limit,
        )

        if batch is None:
            return {
        "status": "no_transactions",
        "message": (
            "No new failed transactions "
            "are available for batch recovery."
        ),
        "transactions_evaluated": 0,
        "revenue_at_risk": 0,
        "auto_retry": 0,
        "customer_action": 0,
        "escalated": 0,
        "stopped": 0,
        "recovered": 0,
        "revenue_recovered": 0,
        "recovery_rate": 0,
    }

        return {
            "id": batch.id,
            "name": batch.name,
            "status": batch.status,

            "transactions_evaluated": (
                batch.transactions_evaluated
            ),

            "revenue_at_risk": (
                batch.revenue_at_risk
            ),

            "auto_retry": (
                batch.auto_retry_count
            ),

            "customer_action": (
                batch.customer_action_count
            ),

            "escalated": (
                batch.escalated_count
            ),

            "stopped": (
                batch.stopped_count
            ),

            "recovered": (
                batch.recovered_count
            ),

            "revenue_recovered": (
                batch.revenue_recovered
            ),

            "recovery_rate": (
                batch.recovery_rate
            ),

            "created_at": batch.created_at,
            "completed_at": batch.completed_at,
        }

    except Exception as exc:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=(
                f"Batch recovery failed: {exc}"
            ),
        )


# =========================================================
# BATCH RECOVERY HISTORY
# =========================================================

@router.get("/batches")
def list_recovery_batches(
    db: Session = Depends(get_db),
):
    """
    Return recent recovery batches.

    Batches are returned newest first so the
    dashboard can display the latest recovery
    activity first.
    """

    batches = (
        db.query(RecoveryBatch)
        .order_by(
            RecoveryBatch.created_at.desc()
        )
        .limit(50)
        .all()
    )

    return [
        {
            "id": batch.id,
            "name": batch.name,
            "status": batch.status,

            "transactions_evaluated": (
                batch.transactions_evaluated
            ),

            "revenue_at_risk": (
                batch.revenue_at_risk
            ),

            "auto_retry": (
                batch.auto_retry_count
            ),

            "customer_action": (
                batch.customer_action_count
            ),

            "escalated": (
                batch.escalated_count
            ),

            "stopped": (
                batch.stopped_count
            ),

            "recovered": (
                batch.recovered_count
            ),

            "revenue_recovered": (
                batch.revenue_recovered
            ),

            "recovery_rate": (
                batch.recovery_rate
            ),

            "created_at": batch.created_at,
            "completed_at": batch.completed_at,
        }
        for batch in batches
    ]


# =========================================================
# SINGLE BATCH DETAILS
# =========================================================

@router.get("/batches/{batch_id}")
def get_recovery_batch(
    batch_id: str,
    db: Session = Depends(get_db),
):
    """
    Return complete details for one recovery batch,
    including all transactions evaluated in the batch.
    """

    batch = (
        db.query(RecoveryBatch)
        .filter(
            RecoveryBatch.id == batch_id
        )
        .first()
    )

    if not batch:
        raise HTTPException(
            status_code=404,
            detail="Recovery batch not found.",
        )

    batch_transactions = (
        db.query(BatchTransaction)
        .filter(
            BatchTransaction.batch_id == batch.id
        )
        .order_by(
            BatchTransaction.created_at.desc()
        )
        .all()
    )

    transactions = []

    for batch_transaction in batch_transactions:

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id
                == batch_transaction.transaction_id
            )
            .first()
        )

        if not transaction:
            continue

        customer = (
            db.query(Customer)
            .filter(
                Customer.id
                == transaction.customer_id
            )
            .first()
        )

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

        transactions.append(
            {
                "id": batch_transaction.id,

                "transaction_id":
                    transaction.id,

                "amount":
                    transaction.amount,

                "currency":
                    transaction.currency,

                "payment_method":
                    transaction.payment_method,

                "transaction_status":
                    transaction.status,

                "failure_reason":
                    transaction.failure_reason,

                "action":
                    batch_transaction.action,

                "outcome":
                    batch_transaction.outcome,

                "created_at":
                    batch_transaction.created_at,

                "customer": (
                    {
                        "id": customer.id,
                        "name": customer.name,
                        "email": customer.email,
                        "phone": customer.phone,
                    }
                    if customer
                    else None
                ),

                "risk": (
                    {
                        "risk_score":
                            risk.risk_score,

                        "risk_level":
                            risk.risk_level,

                        "recovery_probability":
                            risk.recovery_probability,

                        "expected_recovery":
                            risk.expected_recovery,

                        "failure_classification":
                            risk.failure_classification,

                        "reasoning":
                            risk.reasoning,

                        "model_version":
                            risk.model_version,

                        "created_at":
                            risk.created_at,
                    }
                    if risk
                    else None
                ),

                "decision": (
                    {
                        "id":
                            decision.id,

                        "decision":
                            decision.decision,

                        "priority":
                            decision.priority,

                        "reason":
                            decision.reason,

                        "status":
                            decision.status,

                        "scheduled_at":
                            decision.scheduled_at,

                        "execution_attempts":
                            decision.execution_attempts,

                        "last_error":
                            decision.last_error,

                        "executed_at":
                            decision.executed_at,

                        "policy_version":
                            decision.policy_version,

                        "created_at":
                            decision.created_at,
                    }
                    if decision
                    else None
                ),
            }
        )

    return {
        "batch": {
            "id":
                batch.id,

            "name":
                batch.name,

            "status":
                batch.status,

            "transactions_evaluated":
                batch.transactions_evaluated,

            "revenue_at_risk":
                batch.revenue_at_risk,

            "auto_retry":
                batch.auto_retry_count,

            "customer_action":
                batch.customer_action_count,

            "escalated":
                batch.escalated_count,

            "stopped":
                batch.stopped_count,

            "recovered":
                batch.recovered_count,

            "revenue_recovered":
                batch.revenue_recovered,

            "recovery_rate":
                batch.recovery_rate,

            "created_at":
                batch.created_at,

            "completed_at":
                batch.completed_at,
        },

        "transactions":
            transactions,
    }

# =========================================================
# RECOVERY DECISIONS
# =========================================================

@router.get("/decisions")
def list_recovery_decisions(
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """
    Return paginated recovery decisions.

    Decisions are returned newest first.
    """

    if page < 1:
        raise HTTPException(
            status_code=400,
            detail="Page must be greater than 0.",
        )

    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100.",
        )

    total = (
        db.query(RecoveryDecision)
        .count()
    )

    offset = (
        (page - 1) * limit
    )

    decisions = (
        db.query(RecoveryDecision)
        .order_by(
            RecoveryDecision.created_at.desc(),
            RecoveryDecision.id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "items": [
            {
                "id": decision.id,
                "transaction_id": (
                    decision.transaction_id
                ),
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
                "created_at": (
                    decision.created_at
                ),
            }
            for decision in decisions
        ],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": (
                (total + limit - 1) // limit
            ),
        },
    }


# =========================================================
# SINGLE RECOVERY DECISION
# =========================================================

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


# =========================================================
# RECOVERY TRANSACTIONS
# =========================================================

@router.get("/transactions")
def list_recovery_transactions(
    db: Session = Depends(get_db),
):
    """
    Return recent transactions with their latest
    risk assessment and recovery decision.

    IMPORTANT:

    Do NOT filter only failed transactions.

    Captured/recovered transactions must remain
    visible so the frontend can place them inside
    the Recovered section.
    """

    transactions = (
        db.query(Transaction)
        .order_by(
            Transaction.created_at.desc()
        )
        .limit(100)
        .all()
    )

    response = []

    for transaction in transactions:

        customer = (
            db.query(Customer)
            .filter(
                Customer.id
                == transaction.customer_id
            )
            .first()
        )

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
                "customer": (
                    {
                        "id": customer.id,
                        "name": customer.name,
                        "email": customer.email,
                    }
                    if customer
                    else None
                ),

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
                    "created_at": (
                        transaction.created_at
                    ),
                    "updated_at": (
                        transaction.updated_at
                    ),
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


# =========================================================
# SINGLE TRANSACTION DETAILS
# =========================================================

@router.get("/transactions/{transaction_id}")
def get_recovery_transaction(
    transaction_id: str,
    db: Session = Depends(get_db),
):
    """
    Return complete recovery information
    for one transaction.
    """

    transaction = (
        db.query(Transaction)
        .filter(
            Transaction.id == transaction_id
        )
        .first()
    )

    if not transaction:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found.",
        )

    # ---------------------------------------------------------
    # Customer
    # ---------------------------------------------------------

    customer = (
        db.query(Customer)
        .filter(
            Customer.id
            == transaction.customer_id
        )
        .first()
    )

    # ---------------------------------------------------------
    # Latest risk assessment
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # Latest recovery decision
    # ---------------------------------------------------------

    recovery = (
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

    # ---------------------------------------------------------
    # Payment attempts
    # ---------------------------------------------------------

    payment_attempts = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id
        )
        .order_by(
            PaymentAttempt.attempt_number.asc(),
            PaymentAttempt.attempted_at.asc(),
        )
        .all()
    )

    # ---------------------------------------------------------
    # Audit events
    # ---------------------------------------------------------

    audit_events = (
        db.query(AuditEvent)
        .filter(
            AuditEvent.transaction_id
            == transaction.id
        )
        .order_by(
            AuditEvent.created_at.asc()
        )
        .all()
    )

    return {
        "customer": (
            {
                "id": customer.id,
                "name": customer.name,
                "email": customer.email,
                "phone": customer.phone,
            }
            if customer
            else None
        ),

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
            "updated_at": transaction.updated_at,
        },

        "risk": (
            {
                "id": risk.id,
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
                "model_version": risk.model_version,
                "created_at": risk.created_at,
            }
            if risk
            else None
        ),

        "recovery": (
            {
                "id": recovery.id,
                "decision": recovery.decision,
                "priority": recovery.priority,
                "reason": recovery.reason,
                "status": recovery.status,
                "scheduled_at": recovery.scheduled_at,
                "execution_attempts": (
                    recovery.execution_attempts
                ),
                "last_error": recovery.last_error,
                "executed_at": recovery.executed_at,
                "policy_version": (
                    recovery.policy_version
                ),
                "created_at": recovery.created_at,
                "updated_at": recovery.updated_at,
            }
            if recovery
            else None
        ),

        "payment_attempts": [
            {
                "id": attempt.id,
                "attempt_number": (
                    attempt.attempt_number
                ),
                "provider_order_id": (
                    attempt.provider_order_id
                ),
                "provider_payment_id": (
                    attempt.provider_payment_id
                ),
                "status": attempt.status,
                "failure_reason": (
                    attempt.failure_reason
                ),
                "response_code": (
                    attempt.response_code
                ),
                "attempted_at": (
                    attempt.attempted_at
                ),
            }
            for attempt in payment_attempts
        ],

        "audit_events": [
            {
                "id": event.id,
                "decision_id": event.decision_id,
                "event_type": event.event_type,
                "source": event.source,
                "model_version": (
                    event.model_version
                ),
                "details": event.details,
                "created_at": event.created_at,
            }
            for event in audit_events
        ],
    }


# =========================================================
# RAZORPAY RECOVERY CHECKOUT
# =========================================================

@router.post(
    "/decisions/{decision_id}/checkout"
)
def create_recovery_checkout(
    decision_id: str,
    db: Session = Depends(get_db),
):
    """
    Create or reuse a Razorpay recovery checkout.

    Payment attempt lifecycle:

        Original failed payment
            -> Attempt #1 / failed

        Recovery checkout
            -> Attempt #2 / checkout_created

        Customer payment succeeds
            -> Attempt #2 / captured

        Customer payment fails
            -> Attempt #2 / failed

        Superseded checkout
            -> does NOT consume an attempt

    Creating a checkout itself is NOT an actual
    payment attempt.
    """

    # =========================================================
    # 1. Load decision
    # =========================================================

    decision = (
        db.query(RecoveryDecision)
        .filter(
            RecoveryDecision.id
            == decision_id
        )
        .first()
    )

    if not decision:
        raise HTTPException(
            status_code=404,
            detail="Recovery decision not found.",
        )

    # =========================================================
    # 2. Validate decision
    # =========================================================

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
            detail=(
                "Recovery decision is no longer pending."
            ),
        )

    # =========================================================
    # 3. Load transaction
    # =========================================================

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

    # =========================================================
    # 4. Transaction must still be failed
    # =========================================================

    if transaction.status != "failed":
        raise HTTPException(
            status_code=400,
            detail=(
                "Transaction is no longer in failed state."
            ),
        )

    # =========================================================
    # 5. Safety guard
    # =========================================================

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

    # =========================================================
    # 6. Razorpay amount
    # =========================================================

    razorpay_amount = int(
        transaction.amount * 100
    )

    # =========================================================
    # 7. Find currently active checkout
    # =========================================================
    #
    # checkout_created is not a payment outcome.
    #
    # If a valid checkout already exists, reuse it.
    # This prevents creating unnecessary orders.
    #

    existing_attempt = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id,

            PaymentAttempt.provider_order_id
            .isnot(None),

            PaymentAttempt.status
            == "checkout_created",
        )
        .order_by(
            PaymentAttempt.attempt_number.desc(),
            PaymentAttempt.attempted_at.desc(),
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

            existing_order_status = (
                existing_order_result.data.get(
                    "status"
                )
            )

            # -------------------------------------------------
            # Valid existing checkout
            # -------------------------------------------------

            if (
                existing_amount
                == razorpay_amount
                and existing_order_status
                not in (
                    "paid",
                    "cancelled",
                )
            ):

                return {
                    "decision_id": decision.id,
                    "transaction_id": transaction.id,
                    "order_id": (
                        existing_attempt
                        .provider_order_id
                    ),
                    "amount": razorpay_amount,
                    "currency": transaction.currency,
                    "key_id": (
                        settings.RAZORPAY_KEY_ID
                    ),
                    "attempt_number": (
                        existing_attempt
                        .attempt_number
                    ),
                    "status": (
                        existing_attempt.status
                    ),
                    "reused": True,
                }

        # -----------------------------------------------------
        # Existing checkout is no longer reusable.
        #
        # IMPORTANT:
        # superseded does NOT count as a payment attempt.
        # -----------------------------------------------------

        existing_attempt.status = "superseded"

        existing_attempt.failure_reason = (
            "Previous recovery checkout was "
            "superseded because the Razorpay "
            "order could not be reused."
        )

        db.flush()

    # =========================================================
    # 8. Determine NEXT ATTEMPT NUMBER
    # =========================================================
    #
    # This is the important lifecycle rule.
    #
    # We DO NOT use total PaymentAttempt rows.
    #
    # Superseded rows must not consume an attempt number.
    #
    # We determine the next number from actual lifecycle
    # attempt numbers:
    #
    # failed
    # captured
    # checkout_created
    #
    # A superseded row is ignored.
    #

    latest_attempt = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id == transaction.id,
            PaymentAttempt.status.in_(
                (
                    "failed",
                    "captured",
                )
            ),
        )
        .order_by(
            PaymentAttempt.attempt_number.desc()
        )
        .first()
    )

    if latest_attempt is not None:
        next_attempt_number = (
            latest_attempt.attempt_number + 1
        )
    else:
        next_attempt_number = 1

    attempt_number = next_attempt_number


    # ---------------------------------------------------------
    # Normal recovery flow:
    #
    # Original failed = #1
    # Recovery checkout = #2
    #
    # Therefore fresh transactions should naturally
    # create Attempt #2 here.
    # ---------------------------------------------------------

    attempt_number = next_attempt_number

    # =========================================================
    # 9. Create Razorpay order
    # =========================================================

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

    # =========================================================
    # 10. Create checkout attempt record
    # =========================================================

    attempt = PaymentAttempt(
        id=str(uuid4()),
        transaction_id=transaction.id,

        provider_order_id=order_id,
        provider_payment_id=None,

        attempt_number=attempt_number,

        status="checkout_created",

        failure_reason=None,

        attempted_at=datetime.utcnow(),
    )

    db.add(attempt)
    db.flush()

    # =========================================================
    # 11. Audit checkout creation
    # =========================================================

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
            f"status=checkout_created; "
            f"amount={transaction.amount}; "
            f"razorpay_amount={razorpay_amount}; "
            f"currency={transaction.currency}."
        ),
    )

    db.add(audit_event)

    # =========================================================
    # 12. Keep decision waiting for payment
    # =========================================================

    decision.status = "waiting_for_payment"
    decision.updated_at = datetime.utcnow()

    db.commit()

    # =========================================================
    # 13. Return checkout information
    # =========================================================

    return {
        "decision_id": decision.id,
        "transaction_id": transaction.id,

        "order_id": order_id,

        "amount": razorpay_amount,
        "currency": transaction.currency,

        "key_id": settings.RAZORPAY_KEY_ID,

        "attempt_number": attempt_number,

        "status": "checkout_created",

        "reused": False,
    }


# =========================================================
# DASHBOARD
# =========================================================

@router.get("/dashboard")
def get_dashboard_metrics(
    db: Session = Depends(get_db),
):
    """
    Return aggregated recovery metrics.

    Dashboard rules:

    - Revenue at risk:
        Currently failed transactions only.

    - Recoveries:
        Completed recovery decisions.

    - Recovery rate:
        completed / (completed + failed)

    - Pending recovery:
        pending + waiting_for_payment + processing

    - Failed recoveries:
        Recovery decisions with failed status.

    - Expected recovery:
        Latest risk assessment per transaction only.

    - Recent failed payments:
        Currently failed transactions only.
    """

    # =========================================================
    # 1. TRANSACTION METRICS
    # =========================================================

    total_transactions = (
        db.query(Transaction)
        .count()
    )

    failed_transactions = (
        db.query(Transaction)
        .filter(
            Transaction.status == "failed"
        )
        .count()
    )

    captured_transactions = (
        db.query(Transaction)
        .filter(
            Transaction.status == "captured"
        )
        .count()
    )

    # ---------------------------------------------------------
    # Revenue currently at risk
    # ---------------------------------------------------------

    failed_amounts = (
        db.query(Transaction.amount)
        .filter(
            Transaction.status == "failed"
        )
        .all()
    )

    revenue_at_risk = sum(
        amount
        for (amount,) in failed_amounts
        if amount is not None
    )

    # =========================================================
    # 2. RECOVERY DECISIONS
    # =========================================================

    recovery_decisions = (
        db.query(RecoveryDecision)
        .all()
    )

    total_decisions = len(
        recovery_decisions
    )

    completed_recoveries = sum(
        1
        for decision in recovery_decisions
        if decision.status == "completed"
    )

    failed_recoveries = sum(
        1
        for decision in recovery_decisions
        if decision.status == "failed"
    )

    pending_recoveries = sum(
        1
        for decision in recovery_decisions
        if decision.status in (
            "pending",
            "waiting_for_payment",
            "processing",
        )
    )

    # =========================================================
    # 3. RECOVERY RATE
    # =========================================================

    resolved_recoveries = (
        completed_recoveries
        + failed_recoveries
    )

    recovery_rate = (
        (
            completed_recoveries
            / resolved_recoveries
        )
        * 100
        if resolved_recoveries > 0
        else 0
    )

    # =========================================================
    # 4. EXPECTED RECOVERY
    # =========================================================
    #
    # Only latest assessment per transaction.
    #

    transaction_ids = [
        transaction_id
        for (transaction_id,) in (
            db.query(Transaction.id)
            .all()
        )
    ]

    expected_recovery = 0

    for transaction_id in transaction_ids:

        latest_assessment = (
            db.query(RiskAssessment)
            .filter(
                RiskAssessment.transaction_id
                == transaction_id
            )
            .order_by(
                RiskAssessment.created_at.desc()
            )
            .first()
        )

        if (
            latest_assessment
            and latest_assessment.expected_recovery
            is not None
        ):
            expected_recovery += (
                latest_assessment.expected_recovery
            )

    # =========================================================
    # 5. DECISION DISTRIBUTION
    # =========================================================

    decision_distribution = {
        "retry_payment": 0,
        "customer_action": 0,
        "escalated": 0,
        "stopped": 0,
    }

    for decision in recovery_decisions:

        if decision.decision == "RETRY_PAYMENT":

            decision_distribution[
                "retry_payment"
            ] += 1

        elif decision.decision in (
            "CUSTOMER_ACTION",
            "REQUEST_CUSTOMER_ACTION",
        ):

            decision_distribution[
                "customer_action"
            ] += 1

        elif decision.decision in (
            "ESCALATE",
        ):

            decision_distribution[
                "escalated"
            ] += 1

        elif decision.decision in (
            "DO_NOT_RETRY",
            "STOP",
            "STOP_RETRIES",
        ):
            decision_distribution[
                "stopped"
            ] += 1

    # =========================================================
    # 6. CHECKOUT CREATED
    # =========================================================
    # Count recovery checkouts currently waiting for payment.
    # This uses all recovery decisions, not paginated UI data.

    checkout_created = sum(
        1
        for decision in recovery_decisions
        if (
            decision.decision == "RETRY_PAYMENT"
            and decision.status == "waiting_for_payment"
        )
    )

    # =========================================================
    # 7. RECENT FAILED PAYMENTS
    # =========================================================

    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.status == "failed"
        )
        .order_by(
            Transaction.created_at.desc()
        )
        .limit(5)
        .all()
    )

    recent_failed_payments = []

    for transaction in transactions:

        customer = (
            db.query(Customer)
            .filter(
                Customer.id
                == transaction.customer_id
            )
            .first()
        )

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

        recent_failed_payments.append(
            {
                "id": transaction.id,

                "customer": (
                    {
                        "id": customer.id,
                        "name": customer.name,
                        "email": customer.email,
                    }
                    if customer
                    else None
                ),

                "payment_id": (
                    transaction.external_payment_id
                ),

                "amount": transaction.amount,

                "currency": (
                    transaction.currency
                ),

                "payment_method": (
                    transaction.payment_method
                ),

                "failure_reason": (
                    transaction.failure_reason
                ),

                "risk": (
                    {
                        "score": risk.risk_score,
                        "level": risk.risk_level,
                        "recovery_probability": (
                            risk.recovery_probability
                        ),
                    }
                    if risk
                    else None
                ),

                "recovery": (
                    {
                        "decision": (
                            decision.decision
                        ),
                        "status": (
                            decision.status
                        ),
                    }
                    if decision
                    else None
                ),

                "created_at": (
                    transaction.created_at
                ),
            }
        )

    # =========================================================
    # 8. RETURN DASHBOARD RESPONSE
    # =========================================================

    return {
        "transactions": {
            "total": total_transactions,
            "failed": failed_transactions,
            "captured": captured_transactions,
        },

        "revenue_at_risk": (
            revenue_at_risk
        ),

        "recoveries": (
            completed_recoveries
        ),

        "recovery_rate": round(
            recovery_rate,
            2,
        ),

        "pending_recovery": (
            pending_recoveries
        ),

        "checkout_created": (
            checkout_created
        ),

        "failed_recoveries": (
            failed_recoveries
        ),

        "expected_recovery": (
            expected_recovery
        ),

        "decision_distribution": (
            decision_distribution
        ),

        "total_decisions": (
            total_decisions
        ),

        "recent_failed_payments": (
            recent_failed_payments
        ),
    }