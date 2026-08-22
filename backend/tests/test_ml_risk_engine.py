from app.services.ml_risk_engine import (
    calculate_ml_risk,
)


def main():

    result = calculate_ml_risk(
        amount=499900,
        failure_reason="Temporary bank timeout",
        attempt_count=1,
        successful_payments=8,
        failed_payments=2,
        payment_method="card",
    )

    print()
    print("ML RISK ENGINE TEST")
    print("--------------------------------")
    print(
        "Risk Score           :",
        result.risk_score,
    )
    print(
        "Risk Level           :",
        result.risk_level,
    )
    print(
        "Recovery Probability :",
        result.recovery_probability,
    )
    print(
        "Expected Recovery    :",
        result.expected_recovery,
    )
    print(
        "Failure Classification:",
        result.failure_classification,
    )
    print(
        "Reasoning            :",
        result.reasoning,
    )


if __name__ == "__main__":
    main()