from sqlalchemy.orm import Session

from app.models.payment_attempt import PaymentAttempt
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction

from app.services.audit_service import (
    record_audit_event,
)

from app.services.ml_risk_engine import (
    calculate_ml_risk,
)

from app.services.risk_engine import (
    calculate_risk,
)


def create_risk_assessment(
    db: Session,
    transaction: Transaction,
):
    # ---------------------------------------------------------
    # 1. Count ONLY actual payment outcomes
    # ---------------------------------------------------------
    #
    # checkout_created and superseded are NOT payment attempts.
    #
    # Actual payment outcomes:
    #   failed
    #   captured
    #
    # This keeps the AI attempt context consistent with the
    # payment-attempt guard.
    # ---------------------------------------------------------

    attempt_count = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.transaction_id
            == transaction.id,
            PaymentAttempt.status.in_(
                (
                    "failed",
                    "captured",
                )
            ),
        )
        .count()
    )

    # ---------------------------------------------------------
    # 2. Get customer's PREVIOUS payment history
    # ---------------------------------------------------------
    #
    # Exclude the current transaction.
    # Only completed transactions are considered successful
    # history; failed transactions are counted separately.
    # ---------------------------------------------------------

    successful_payments = (
        db.query(Transaction)
        .filter(
            Transaction.customer_id
            == transaction.customer_id,
            Transaction.status == "captured",
            Transaction.id != transaction.id,
        )
        .count()
    )

    failed_payments = (
        db.query(Transaction)
        .filter(
            Transaction.customer_id
            == transaction.customer_id,
            Transaction.status == "failed",
            Transaction.id != transaction.id,
        )
        .count()
    )

    # ---------------------------------------------------------
    # 3. Calculate risk using ML
    # ---------------------------------------------------------

    try:

        result = calculate_ml_risk(
            amount=transaction.amount,
            failure_reason=(
                transaction.failure_reason
            ),
            attempt_count=attempt_count,
            successful_payments=(
                successful_payments
            ),
            failed_payments=(
                failed_payments
            ),
            payment_method=(
                transaction.payment_method
            ),
        )

        model_version = "ml-v1"

    # ---------------------------------------------------------
    # 4. Safe fallback to rules engine
    # ---------------------------------------------------------

    except Exception as exc:

        print(
            "[RISK ENGINE] ML model failed. "
            f"Falling back to rules-v1: {exc}"
        )

        result = calculate_risk(
            amount=transaction.amount,
            failure_reason=(
                transaction.failure_reason
            ),
            attempt_count=attempt_count,
            successful_payments=(
                successful_payments
            ),
            failed_payments=(
                failed_payments
            ),
        )

        model_version = "rules-v1"

    # ---------------------------------------------------------
    # 5. Create risk assessment
    # ---------------------------------------------------------

    assessment = RiskAssessment(
        transaction_id=transaction.id,
        risk_score=result.risk_score,
        risk_level=result.risk_level,
        recovery_probability=(
            result.recovery_probability
        ),
        expected_recovery=(
            result.expected_recovery
        ),
        failure_classification=(
            result.failure_classification
        ),
        reasoning=result.reasoning,
        model_version=model_version,
    )

    db.add(assessment)

    # Make assessment available inside
    # the current SQLAlchemy transaction.

    db.flush()

    # ---------------------------------------------------------
    # 6. Record audit event
    # ---------------------------------------------------------

    record_audit_event(
        db=db,
        transaction_id=transaction.id,
        event_type="risk_assessed",
        source=(
            "ml-risk-engine"
            if model_version == "ml-v1"
            else "rules-risk-engine"
        ),
        model_version=model_version,
        details=(
            f"Risk score={result.risk_score}; "
            f"recovery probability="
            f"{result.recovery_probability:.4f}; "
            f"expected recovery="
            f"{result.expected_recovery}; "
            f"classification="
            f"{result.failure_classification}."
        ),
    )

    # IMPORTANT:
    # Do NOT commit here.
    #
    # The caller owns the final database commit.

    return assessment