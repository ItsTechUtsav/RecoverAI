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

    # ---------------------------------------------------------
    # 1. Classify failure
    # ---------------------------------------------------------

    failure_classification = classify_failure(
        failure_reason
    )

    # ---------------------------------------------------------
    # 2. Customer historical payment statistics
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # 3. Build ML feature set
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # 4. Load trained model
    # ---------------------------------------------------------

    model = joblib.load(
        MODEL_PATH
    )

    # ---------------------------------------------------------
    # 5. Predict recovery probability
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # 6. Convert probability into score
    # ---------------------------------------------------------

    risk_score = round(
        recovery_probability * 100
    )

    if risk_score >= 70:
        risk_level = "HIGH"

    elif risk_score >= 40:
        risk_level = "MEDIUM"

    else:
        risk_level = "LOW"

    # ---------------------------------------------------------
    # 7. Expected recovery
    # ---------------------------------------------------------

    expected_recovery = round(
        amount * recovery_probability
    )

    # ---------------------------------------------------------
    # 8. Human-readable AI reasoning
    # ---------------------------------------------------------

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

    # IMPORTANT:
    #
    # attempt_count represents ACTUAL payment outcomes.
    #
    # checkout_created is intentionally NOT counted.
    # superseded is intentionally NOT counted.
    #
    # Therefore:
    #   1 = original failed payment
    #   2 = recovery payment attempt
    #   3 = third actual payment attempt

    if attempt_count <= 1:
        reasoning_parts.append(
            "This is the first actual payment attempt."
        )

    elif attempt_count == 2:
        reasoning_parts.append(
            "This is the second actual payment attempt."
        )

    else:
        reasoning_parts.append(
            f"This is actual payment attempt "
            f"number {attempt_count}."
        )

    # ---------------------------------------------------------
    # 9. Customer history
    # ---------------------------------------------------------

    if total_payments > 0:
        reasoning_parts.append(
            "Customer historical success rate "
            f"is {customer_success_rate:.1%}."
        )

    else:
        reasoning_parts.append(
            "No previous customer payment history "
            "is available."
        )

    reasoning = " ".join(
        reasoning_parts
    )

    # ---------------------------------------------------------
    # 10. Return risk result
    # ---------------------------------------------------------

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