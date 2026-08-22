from dataclasses import dataclass


@dataclass
class RiskResult:
    risk_score: int
    risk_level: str
    recovery_probability: float
    expected_recovery: int
    failure_classification: str
    reasoning: str


def classify_failure(failure_reason: str | None) -> str:
    if not failure_reason:
        return "UNKNOWN"

    reason = failure_reason.lower()

    retryable_keywords = [
        "temporary",
        "timeout",
        "timed out",
        "network",
        "bank error",
        "bank_timeout",
        "gateway",
        "technical",
    ]

    customer_action_keywords = [
        "insufficient",
        "funds",
        "limit",
        "expired",
        "authentication",
        "otp",
    ]

    non_retryable_keywords = [
        "invalid",
        "blocked",
        "cancelled",
        "canceled",
        "fraud",
        "declined permanently",
    ]

    if any(
        keyword in reason
        for keyword in retryable_keywords
    ):
        return "RETRYABLE"

    if any(
        keyword in reason
        for keyword in customer_action_keywords
    ):
        return "CUSTOMER_ACTION_REQUIRED"

    if any(
        keyword in reason
        for keyword in non_retryable_keywords
    ):
        return "NON_RETRYABLE"

    return "UNKNOWN"


def calculate_risk(
    amount: int,
    failure_reason: str | None,
    attempt_count: int,
    successful_payments: int = 0,
    failed_payments: int = 0,
) -> RiskResult:

    score = 50

    classification = classify_failure(
        failure_reason
    )

    reasoning_parts = []

    # ---------------------------------------------------------
    # Failure classification
    # ---------------------------------------------------------

    if classification == "RETRYABLE":
        score += 25
        reasoning_parts.append(
            "Failure appears temporary or technically retryable."
        )

    elif classification == "CUSTOMER_ACTION_REQUIRED":
        score += 5
        reasoning_parts.append(
            "Customer action may be required before recovery."
        )

    elif classification == "NON_RETRYABLE":
        score -= 30
        reasoning_parts.append(
            "Failure does not appear suitable for automatic retry."
        )

    else:
        score -= 10
        reasoning_parts.append(
            "Failure reason is unknown."
        )

    # ---------------------------------------------------------
    # Attempt history
    # ---------------------------------------------------------

    if attempt_count == 1:
        score += 15
        reasoning_parts.append(
            "This is the first payment attempt."
        )

    elif attempt_count == 2:
        score += 5
        reasoning_parts.append(
            "This is the second payment attempt."
        )

    elif attempt_count >= 3:
        score -= 25
        reasoning_parts.append(
            "Multiple payment attempts have already failed."
        )

    # ---------------------------------------------------------
    # Customer payment history
    # ---------------------------------------------------------

    total_payments = (
        successful_payments
        + failed_payments
    )

    if total_payments > 0:

        success_rate = (
            successful_payments
            / total_payments
        )

        if success_rate >= 0.80:
            score += 15
            reasoning_parts.append(
                "Customer has a strong historical payment success rate."
            )

        elif success_rate < 0.40:
            score -= 15
            reasoning_parts.append(
                "Customer has a weak historical payment success rate."
            )

    # ---------------------------------------------------------
    # Clamp score
    # ---------------------------------------------------------

    score = max(
        0,
        min(score, 100),
    )

    # ---------------------------------------------------------
    # Risk level
    # ---------------------------------------------------------

    if score >= 70:
        risk_level = "HIGH"

    elif score >= 40:
        risk_level = "MEDIUM"

    else:
        risk_level = "LOW"

    # ---------------------------------------------------------
    # Recovery probability
    # ---------------------------------------------------------

    recovery_probability = (
        score / 100
    )

    # ---------------------------------------------------------
    # Expected recovery
    # ---------------------------------------------------------

    expected_recovery = round(
        amount * recovery_probability
    )

    # ---------------------------------------------------------
    # Final reasoning
    # ---------------------------------------------------------

    reasoning = " ".join(
        reasoning_parts
    )

    return RiskResult(
        risk_score=score,
        risk_level=risk_level,
        recovery_probability=recovery_probability,
        expected_recovery=expected_recovery,
        failure_classification=classification,
        reasoning=reasoning,
    )