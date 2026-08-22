from pathlib import Path

import joblib
import pandas as pd

from app.services.risk_engine import (
    RiskResult,
    classify_failure,
)


MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "ml"
    / "models"
    / "recovery_model.joblib"
)


def calculate_ml_risk(
    amount: int,
    failure_reason: str | None,
    attempt_count: int,
    successful_payments: int = 0,
    failed_payments: int = 0,
    payment_method: str | None = None,
) -> RiskResult:

    failure_classification = classify_failure(
        failure_reason
    )

    total_payments = (
        successful_payments
        + failed_payments
    )

    if total_payments > 0:
        customer_success_rate = (
            successful_payments
            / total_payments
        )
    else:
        customer_success_rate = 0.5

    features = pd.DataFrame(
        [
            {
                "amount": amount,
                "attempt_count": attempt_count,
                "customer_success_rate": (
                    customer_success_rate
                ),
                "customer_total_payments": (
                    total_payments
                ),
                "failure_classification": (
                    failure_classification
                ),
                "payment_method": (
                    payment_method or "unknown"
                ),
            }
        ]
    )

    model = joblib.load(MODEL_PATH)

    recovery_probability = float(
        model.predict_proba(features)[0][1]
    )

    recovery_probability = max(
        0.0,
        min(
            recovery_probability,
            1.0,
        ),
    )

    # Convert recovery probability into
    # a 0-100 recovery opportunity score.
    risk_score = round(
        recovery_probability * 100
    )

    # Keep the existing API contract.
    if risk_score >= 70:
        risk_level = "HIGH"

    elif risk_score >= 40:
        risk_level = "MEDIUM"

    else:
        risk_level = "LOW"

    expected_recovery = round(
        amount * recovery_probability
    )

    reasoning_parts = [
        (
            "ML model estimated a "
            f"{recovery_probability:.1%} "
            "probability of successful recovery."
        ),
        (
            f"Failure classified as "
            f"{failure_classification}."
        ),
    ]

    if attempt_count == 1:
        reasoning_parts.append(
            "This is the first payment attempt."
        )

    elif attempt_count == 2:
        reasoning_parts.append(
            "This is the second payment attempt."
        )

    elif attempt_count >= 3:
        reasoning_parts.append(
            "Multiple payment attempts have "
            "already failed."
        )

    if total_payments > 0:
        reasoning_parts.append(
            "Customer historical success rate "
            f"is {customer_success_rate:.1%}."
        )

    reasoning = " ".join(
        reasoning_parts
    )

    return RiskResult(
        risk_score=risk_score,
        risk_level=risk_level,
        recovery_probability=(
            recovery_probability
        ),
        expected_recovery=(
            expected_recovery
        ),
        failure_classification=(
            failure_classification
        ),
        reasoning=reasoning,
    )