import random

import pandas as pd


random.seed(42)


FAILURE_TYPES = [
    "RETRYABLE",
    "CUSTOMER_ACTION_REQUIRED",
    "NON_RETRYABLE",
    "UNKNOWN",
]

PAYMENT_METHODS = [
    "card",
    "upi",
    "netbanking",
]


def generate_row():
    amount = random.randint(
        5000,
        500000,
    )

    attempt_count = random.choice(
        [1, 1, 1, 2, 2, 3]
    )

    successful_payments = random.randint(
        0,
        10,
    )

    failed_payments = random.randint(
        0,
        6,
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

    failure_classification = random.choices(
        FAILURE_TYPES,
        weights=[
            50,
            20,
            15,
            15,
        ],
    )[0]

    payment_method = random.choice(
        PAYMENT_METHODS
    )

    # ---------------------------------------------------------
    # Simulated recovery outcome
    # ---------------------------------------------------------

    probability = 0.50

    if failure_classification == "RETRYABLE":
        probability += 0.25

    elif (
        failure_classification
        == "CUSTOMER_ACTION_REQUIRED"
    ):
        probability -= 0.10

    elif failure_classification == "NON_RETRYABLE":
        probability -= 0.35

    else:
        probability -= 0.15

    if attempt_count == 1:
        probability += 0.10

    elif attempt_count == 2:
        probability += 0.02

    else:
        probability -= 0.20

    if customer_success_rate >= 0.80:
        probability += 0.10

    elif customer_success_rate < 0.40:
        probability -= 0.15

    # Small randomness so the model
    # doesn't learn a perfect deterministic rule.
    probability += random.uniform(
        -0.10,
        0.10,
    )

    probability = max(
        0.02,
        min(probability, 0.98),
    )

    recovery_success = int(
        random.random() < probability
    )

    return {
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
        "payment_method": payment_method,
        "recovery_success": recovery_success,
    }


def main():

    rows = [
        generate_row()
        for _ in range(5000)
    ]

    df = pd.DataFrame(rows)

    output_path = (
        "backend/ml/training_data.csv"
    )

    df.to_csv(
        output_path,
        index=False,
    )

    print(
        f"Generated {len(df)} training examples."
    )

    print()
    print(df.head())

    print()
    print(
        "Recovery success rate:",
        round(
            df["recovery_success"].mean(),
            3,
        ),
    )


if __name__ == "__main__":
    main()