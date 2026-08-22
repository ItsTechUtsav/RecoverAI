from app.services.risk_engine import calculate_risk


def test_retryable_payment():

    result = calculate_risk(
        amount=499900,
        failure_reason="temporary_bank_error",
        attempt_count=1,
        successful_payments=8,
        failed_payments=1,
    )

    assert result.risk_score >= 70

    assert (
        result.failure_classification
        == "RETRYABLE"
    )

    assert (
        result.recovery_probability > 0.70
    )

    assert (
        result.expected_recovery > 0
    )