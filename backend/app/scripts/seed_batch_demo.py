from datetime import datetime, timedelta
from random import Random
from uuid import uuid4

from app.db.database import SessionLocal
from app.models.customer import Customer
from app.models.merchant import Merchant
from app.models.payment_attempt import PaymentAttempt
from app.models.transaction import Transaction
from app.services.recovery_decision_service import (
    create_recovery_decision,
)
from app.services.risk_assessment_service import (
    create_risk_assessment,
)


DEMO_MERCHANT_ID = "recoverai-batch-demo-merchant"

SEED = 20260829

FAILURE_SCENARIOS = [
    {
        "reason": "Temporary bank timeout",
        "response_code": "BANK_TIMEOUT",
    },
    {
        "reason": "Network timeout",
        "response_code": "NETWORK_TIMEOUT",
    },
    {
        "reason": "Gateway unavailable",
        "response_code": "GATEWAY_UNAVAILABLE",
    },
    {
        "reason": "Insufficient funds",
        "response_code": "INSUFFICIENT_FUNDS",
    },
    {
        "reason": "Card expired",
        "response_code": "CARD_EXPIRED",
    },
    {
        "reason": "Authentication required",
        "response_code": "AUTH_REQUIRED",
    },
    {
        "reason": "Fraud suspected",
        "response_code": "FRAUD_SUSPECTED",
    },
    {
        "reason": "Account blocked",
        "response_code": "ACCOUNT_BLOCKED",
    },
    {
        "reason": "Payment cancelled",
        "response_code": "PAYMENT_CANCELLED",
    },
    {
        "reason": "Unknown failure",
        "response_code": "UNKNOWN",
    },
]


AMOUNTS = [
    500,
    600,
    700,
    800,
    900,
    1000,
    1200,
    1500,
    1800,
    2000,
    2500,
    3000,
    3500,
    4000,
]


def get_or_create_merchant(db):
    merchant = (
        db.query(Merchant)
        .filter(
            Merchant.id == DEMO_MERCHANT_ID
        )
        .first()
    )

    if merchant:
        return merchant

    merchant = Merchant(
        id=DEMO_MERCHANT_ID,
        name="RecoverAI Batch Demo Merchant",
        email="batch-demo@recoverai.local",
        status="active",
    )

    db.add(merchant)
    db.flush()

    return merchant


def create_customer(
    db,
    merchant,
    index,
):
    customer = Customer(
        id=str(uuid4()),
        merchant_id=merchant.id,
        external_customer_id=(
            f"batch-demo-customer-{index:03d}"
        ),
        name=(
            f"Batch Demo Customer {index:03d}"
        ),
        email=(
            f"customer{index:03d}"
            "@recoverai.local"
        ),
        phone=(
            f"99999{index:05d}"
        ),
    )

    db.add(customer)
    db.flush()

    return customer


def create_customer_history(
    db,
    merchant,
    customer,
    rng,
    index,
):
    """
    Create historical transactions for a subset
    of customers so the ML model receives different
    customer success-rate signals.

    Historical transactions are captured or failed
    before the current failed transaction.
    """

    history_size = rng.randint(0, 5)

    for history_index in range(history_size):

        historical_amount = rng.choice(
            AMOUNTS
        )

        successful = rng.random() < (
            0.25
            + (
                index % 5
            ) * 0.15
        )

        historical_status = (
            "captured"
            if successful
            else "failed"
        )

        historical_payment_id = (
            f"pay_recoverai_history_"
            f"{uuid4().hex[:16]}"
        )

        historical_transaction = Transaction(
            id=str(uuid4()),
            merchant_id=merchant.id,
            customer_id=customer.id,
            external_payment_id=(
                historical_payment_id
            ),
            amount=historical_amount,
            currency="INR",
            payment_method=rng.choice(
                [
                    "card",
                    "upi",
                    "netbanking",
                ]
            ),
            status=historical_status,
            failure_reason=(
                None
                if successful
                else "Previous payment failed"
            ),
            created_at=(
                datetime.utcnow()
                - timedelta(
                    days=history_size
                    - history_index
                    + 1
                )
            ),
        )

        db.add(historical_transaction)
        db.flush()


def create_failed_transaction(
    db,
    merchant,
    customer,
    scenario,
    amount,
    attempt_count,
    created_at,
):
    transaction_id = str(uuid4())

    payment_id = (
        f"pay_recoverai_batch_"
        f"{uuid4().hex[:16]}"
    )

    transaction = Transaction(
        id=transaction_id,
        merchant_id=merchant.id,
        customer_id=customer.id,
        external_payment_id=payment_id,
        amount=amount,
        currency="INR",
        payment_method="card",
        status="failed",
        failure_reason=scenario["reason"],
        created_at=created_at,
    )

    db.add(transaction)
    db.flush()

    # ---------------------------------------------------------
    # Original failed payment = attempt #1
    # ---------------------------------------------------------

    original_attempt = PaymentAttempt(
        id=str(uuid4()),
        transaction_id=transaction.id,
        provider_order_id=None,
        provider_payment_id=payment_id,
        attempt_number=1,
        status="failed",
        failure_reason=scenario["reason"],
        response_code=scenario["response_code"],
        attempted_at=created_at,
    )

    db.add(original_attempt)
    db.flush()

    # ---------------------------------------------------------
    # Optional previous real failures
    #
    # These are actual failed payment outcomes and therefore
    # legitimately increase the attempt count.
    #
    # We never create checkout_created rows here.
    # ---------------------------------------------------------

    for previous_attempt in range(
        2,
        attempt_count + 1,
    ):

        previous_payment_id = (
            f"pay_recoverai_previous_"
            f"{uuid4().hex[:16]}"
        )

        previous_attempt_record = PaymentAttempt(
            id=str(uuid4()),
            transaction_id=transaction.id,
            provider_order_id=None,
            provider_payment_id=(
                previous_payment_id
            ),
            attempt_number=previous_attempt,
            status="failed",
            failure_reason=scenario["reason"],
            response_code=scenario["response_code"],
            attempted_at=(
                created_at
                + timedelta(
                    seconds=previous_attempt
                    * 10
                )
            ),
        )

        db.add(
            previous_attempt_record
        )

    db.flush()

    return transaction


def main():
    db = SessionLocal()

    rng = Random(SEED)

    try:

        merchant = get_or_create_merchant(
            db
        )

        print()
        print(
            "========================================"
        )
        print(
            "   RecoverAI Batch Demo Data Seeder"
        )
        print(
            "========================================"
        )

        created_transactions = []

        # -----------------------------------------------------
        # Create exactly 100 failed transactions
        # -----------------------------------------------------

        for index in range(1, 101):

            scenario = FAILURE_SCENARIOS[
                (index - 1)
                % len(FAILURE_SCENARIOS)
            ]

            customer = create_customer(
                db=db,
                merchant=merchant,
                index=index,
            )

            create_customer_history(
                db=db,
                merchant=merchant,
                customer=customer,
                rng=rng,
                index=index,
            )

            # Mostly first-attempt failures, with some
            # transactions already having previous failures.
            attempt_count = rng.choices(
                population=[1, 2, 3],
                weights=[65, 25, 10],
                k=1,
            )[0]

            amount = rng.choice(
                AMOUNTS
            )

            created_at = (
                datetime.utcnow()
                - timedelta(
                    minutes=100 - index
                )
            )

            transaction = (
                create_failed_transaction(
                    db=db,
                    merchant=merchant,
                    customer=customer,
                    scenario=scenario,
                    amount=amount,
                    attempt_count=attempt_count,
                    created_at=created_at,
                )
            )

            # -------------------------------------------------
            # AI assessment
            # -------------------------------------------------

            assessment = (
                create_risk_assessment(
                    db=db,
                    transaction=transaction,
                )
            )

            # -------------------------------------------------
            # Recovery policy
            # -------------------------------------------------

            decision = (
                create_recovery_decision(
                    db=db,
                    transaction=transaction,
                    risk_assessment=assessment,
                )
            )

            # For seeded demo data we make the decision
            # immediately actionable.
            #
            # This does NOT execute Razorpay.
            if decision.decision == "RETRY_PAYMENT":
                decision.scheduled_at = (
                    datetime.utcnow()
                )

            db.flush()

            created_transactions.append(
                {
                    "transaction": transaction,
                    "scenario": scenario,
                    "assessment": assessment,
                    "decision": decision,
                }
            )

        db.commit()

        # -----------------------------------------------------
        # Print summary
        # -----------------------------------------------------

        print()
        print(
            "100 failed transactions created."
        )
        print()

        scenario_counts = {}

        decision_counts = {}

        total_revenue = 0

        for item in created_transactions:

            scenario_name = (
                item["scenario"]["reason"]
            )

            scenario_counts[
                scenario_name
            ] = (
                scenario_counts.get(
                    scenario_name,
                    0,
                )
                + 1
            )

            decision_name = (
                item["decision"].decision
            )

            decision_counts[
                decision_name
            ] = (
                decision_counts.get(
                    decision_name,
                    0,
                )
                + 1
            )

            total_revenue += (
                item["transaction"].amount
                or 0
            )

        print(
            f"Revenue at risk : ₹{total_revenue}"
        )

        print()
        print(
            "Failure scenarios:"
        )

        for name, count in (
            scenario_counts.items()
        ):
            print(
                f"  {name:<25} {count}"
            )

        print()
        print(
            "Recovery decisions:"
        )

        for name, count in (
            decision_counts.items()
        ):
            print(
                f"  {name:<30} {count}"
            )

        print()
        print(
            "========================================"
        )
        print(
            "Batch demo data creation completed."
        )
        print(
            "========================================"
        )
        print()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()