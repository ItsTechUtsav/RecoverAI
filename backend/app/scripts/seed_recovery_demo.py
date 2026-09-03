from datetime import datetime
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


DEMO_MERCHANT_ID = "recoverai-demo-merchant"
DEMO_CUSTOMER_ID = "recoverai-demo-customer"


# =========================================================
# DEMO FAILURE SCENARIOS
# =========================================================
#
# The ML model will generate the probability.
# We only provide different real-world failure reasons.
#

DEMO_SCENARIOS = [
    {
        "amount": 500,
        "failure_reason": "Temporary bank timeout",
    },
    {
        "amount": 600,
        "failure_reason": "Network timeout",
    },
    {
        "amount": 700,
        "failure_reason": "Gateway unavailable",
    },
    {
        "amount": 800,
        "failure_reason": "Insufficient funds",
    },
    {
        "amount": 900,
        "failure_reason": "Card expired",
    },
    {
        "amount": 1000,
        "failure_reason": "Authentication required",
    },
    {
        "amount": 1100,
        "failure_reason": "Fraud suspected",
    },
    {
        "amount": 1200,
        "failure_reason": "Account blocked",
    },
    {
        "amount": 1300,
        "failure_reason": "Payment cancelled",
    },
    {
        "amount": 1400,
        "failure_reason": "Unknown failure",
    },
]


# =========================================================
# MERCHANT
# =========================================================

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

    merchant = (
        db.query(Merchant)
        .filter(
            Merchant.email
            == "demo@recoverai.local"
        )
        .first()
    )

    if merchant:
        return merchant

    merchant = Merchant(
        id=DEMO_MERCHANT_ID,
        name="RecoverAI Demo Merchant",
        email="demo@recoverai.local",
        status="active",
    )

    db.add(merchant)
    db.flush()

    return merchant


# =========================================================
# CUSTOMER
# =========================================================

def get_or_create_customer(
    db,
    merchant,
):

    customer = (
        db.query(Customer)
        .filter(
            Customer.id
            == DEMO_CUSTOMER_ID
        )
        .first()
    )

    if customer:
        return customer

    customer = Customer(
        id=DEMO_CUSTOMER_ID,
        merchant_id=merchant.id,
        external_customer_id=(
            "demo-customer-001"
        ),
        name="RecoverAI Demo Customer",
        email="customer@recoverai.local",
        phone="9999999999",
    )

    db.add(customer)
    db.flush()

    return customer


# =========================================================
# CREATE DEMO TRANSACTION
# =========================================================

def create_demo_transaction(
    db,
    merchant,
    customer,
    amount,
    failure_reason,
    index,
):

    transaction_id = str(uuid4())

    payment_id = (
        "pay_recoverai_demo_"
        f"{uuid4().hex[:16]}"
    )

    # -----------------------------------------------------
    # Transaction
    # -----------------------------------------------------

    transaction = Transaction(
        id=transaction_id,
        merchant_id=merchant.id,
        customer_id=customer.id,
        external_payment_id=payment_id,
        amount=amount,
        currency="INR",
        payment_method="card",
        status="failed",
        failure_reason=failure_reason,
    )

    db.add(transaction)
    db.flush()

    # -----------------------------------------------------
    # Original payment attempt
    # -----------------------------------------------------
    #
    # This is the actual failed payment.
    # Therefore it is Attempt #1.
    #

    payment_attempt = PaymentAttempt(
        id=str(uuid4()),
        transaction_id=transaction.id,
        provider_order_id=None,
        provider_payment_id=payment_id,
        attempt_number=1,
        status="failed",
        failure_reason=failure_reason,
        response_code=None,
        attempted_at=datetime.utcnow(),
    )

    db.add(payment_attempt)

    db.flush()

    # -----------------------------------------------------
    # AI risk assessment
    # -----------------------------------------------------

    assessment = create_risk_assessment(
        db=db,
        transaction=transaction,
    )

    # -----------------------------------------------------
    # Recovery decision
    # -----------------------------------------------------

    decision = create_recovery_decision(
        db=db,
        transaction=transaction,
        risk_assessment=assessment,
    )

    # -----------------------------------------------------
    # Make eligible decisions immediately available
    # for demo/testing.
    #
    # IMPORTANT:
    #
    # We do NOT change decisions such as:
    #
    # DO_NOT_RETRY
    # STOP_RETRIES
    # REQUEST_CUSTOMER_ACTION
    # ESCALATE
    #
    # Only actual RETRY_PAYMENT decisions are made
    # immediately executable for the demo.
    # -----------------------------------------------------

    if decision.decision == "RETRY_PAYMENT":

        decision.scheduled_at = (
            datetime.utcnow()
        )

        decision.status = (
            "waiting_for_payment"
        )

        decision.updated_at = (
            datetime.utcnow()
        )

    db.commit()

    # -----------------------------------------------------
    # Console output
    # -----------------------------------------------------

    print(
        f"\n[{index}] Demo transaction created"
    )

    print(
        f"  Transaction ID : "
        f"{transaction.id}"
    )

    print(
        f"  Payment ID     : "
        f"{transaction.external_payment_id}"
    )

    print(
        f"  Amount         : "
        f"₹{transaction.amount}"
    )

    print(
        f"  Failure        : "
        f"{failure_reason}"
    )

    print(
        f"  Classification : "
        f"{assessment.failure_classification}"
    )

    print(
        f"  AI Risk        : "
        f"{assessment.risk_level} "
        f"({assessment.risk_score}/100)"
    )

    print(
        f"  Probability    : "
        f"{assessment.recovery_probability:.1%}"
    )

    print(
        f"  Expected       : "
        f"₹{assessment.expected_recovery}"
    )

    print(
        f"  Decision       : "
        f"{decision.decision}"
    )

    print(
        f"  Priority       : "
        f"{decision.priority}"
    )

    print(
        f"  Status         : "
        f"{decision.status}"
    )

    print(
        f"  Decision ID    : "
        f"{decision.id}"
    )

    return transaction


# =========================================================
# MAIN
# =========================================================

def main():

    db = SessionLocal()

    try:

        merchant = (
            get_or_create_merchant(db)
        )

        customer = (
            get_or_create_customer(
                db,
                merchant,
            )
        )

        print(
            "\n=========================================="
        )

        print(
            "      RecoverAI AI Scenario Seeder"
        )

        print(
            "=========================================="
        )

        print(
            "\nCreating 10 different failure scenarios..."
        )

        # -------------------------------------------------
        # Create all scenarios
        # -------------------------------------------------

        for index, scenario in enumerate(
            DEMO_SCENARIOS,
            start=1,
        ):

            create_demo_transaction(
                db=db,
                merchant=merchant,
                customer=customer,
                amount=scenario["amount"],
                failure_reason=(
                    scenario["failure_reason"]
                ),
                index=index,
            )

        print(
            "\n=========================================="
        )

        print(
            "Demo scenario creation completed."
        )

        print(
            "==========================================\n"
        )

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()


if __name__ == "__main__":
    main()