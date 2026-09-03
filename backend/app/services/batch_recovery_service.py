from datetime import datetime
from uuid import uuid4

from sqlalchemy import exists
from sqlalchemy.orm import Session

from app.models.batch_transaction import BatchTransaction
from app.models.recovery_batch import RecoveryBatch
from app.models.recovery_decision import RecoveryDecision
from app.models.risk_assessment import RiskAssessment
from app.models.transaction import Transaction

from app.services.risk_assessment_service import (
    create_risk_assessment,
)

from app.services.recovery_decision_service import (
    create_recovery_decision,
)


def run_batch_recovery(
    db: Session,
    limit: int = 100,
):
    """
    Run the complete AI revenue recovery pipeline
    across a bounded batch of fresh failed transactions.

    Pipeline:

        Failed Transaction
                ↓
        AI Risk Assessment
                ↓
        Recovery Policy
                ↓
        Recovery Decision
                ↓
        Batch Action
                ↓
        Bounded Outcome Simulation
                ↓
        Revenue Metrics

    IMPORTANT:

    - Only failed transactions are eligible.
    - A transaction already evaluated in any previous
      batch is NOT selected again.
    - Existing risk assessments are reused.
    - Existing recovery decisions are reused.
    - Missing risk assessments are created.
    - Missing recovery decisions are created.
    - No live Razorpay payment is executed here.
    - Empty batches are NEVER created.
    """

    # =========================================================
    # 1. Validate batch size
    # =========================================================

    if limit < 1:
        limit = 1

    if limit > 100:
        limit = 100

    # =========================================================
    # 2. Select fresh failed transactions FIRST
    # =========================================================
    #
    # IMPORTANT:
    #
    # We intentionally select transactions BEFORE creating
    # the RecoveryBatch record.
    #
    # This prevents empty batches from being inserted when
    # there are no fresh failed transactions remaining.
    #
    # =========================================================

    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.status == "failed"
        )
        .filter(
            ~exists().where(
                BatchTransaction.transaction_id
                == Transaction.id
            )
        )
        .order_by(
            Transaction.created_at.desc(),
            Transaction.id.desc(),
        )
        .limit(limit)
        .all()
    )

    # =========================================================
    # 3. Nothing left to process
    # =========================================================
    #
    # DO NOT create an empty RecoveryBatch.
    #
    # The API layer can use this response to show:
    #
    # "No new failed transactions available."
    #
    # =========================================================

    if not transactions:
        return None

    # =========================================================
    # 4. Create batch ONLY after fresh transactions exist
    # =========================================================

    batch = RecoveryBatch(
        id=str(uuid4()),
        name=(
            "Recovery Batch "
            f"{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}"
        ),
        status="processing",
        transactions_evaluated=0,
        revenue_at_risk=0,
        auto_retry_count=0,
        customer_action_count=0,
        escalated_count=0,
        stopped_count=0,
        recovered_count=0,
        revenue_recovered=0,
        recovery_rate=0.0,
        created_at=datetime.utcnow(),
    )

    db.add(batch)
    db.flush()

    # =========================================================
    # 5. Run AI + recovery policy
    # =========================================================

    for transaction in transactions:

        # -----------------------------------------------------
        # 5.1 Find latest AI risk assessment
        # -----------------------------------------------------

        risk_assessment = (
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

        # -----------------------------------------------------
        # 5.2 Create AI assessment if missing
        # -----------------------------------------------------

        if risk_assessment is None:

            risk_assessment = create_risk_assessment(
                db=db,
                transaction=transaction,
            )

        # -----------------------------------------------------
        # 5.3 Find latest recovery decision
        # -----------------------------------------------------

        recovery_decision = (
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

        # -----------------------------------------------------
        # 5.4 Create recovery decision if missing
        # -----------------------------------------------------

        if recovery_decision is None:

            recovery_decision = (
                create_recovery_decision(
                    db=db,
                    transaction=transaction,
                    risk_assessment=risk_assessment,
                )
            )

        # -----------------------------------------------------
        # 5.5 Convert decision into batch action
        # -----------------------------------------------------

        action = map_decision_to_batch_action(
            recovery_decision
        )

        # -----------------------------------------------------
        # 5.6 Create batch transaction
        # -----------------------------------------------------

        batch_transaction = BatchTransaction(
            id=str(uuid4()),
            batch_id=batch.id,
            transaction_id=transaction.id,
            action=action,
            outcome=None,
            created_at=datetime.utcnow(),
        )

        db.add(batch_transaction)

        # -----------------------------------------------------
        # 5.7 Update batch totals
        # -----------------------------------------------------

        batch.transactions_evaluated += 1

        batch.revenue_at_risk += (
            transaction.amount or 0
        )

        # -----------------------------------------------------
        # 5.8 Update decision distribution
        # -----------------------------------------------------

        if action == "retry":

            batch.auto_retry_count += 1

        elif action == "customer_action":

            batch.customer_action_count += 1

        elif action == "escalated":

            batch.escalated_count += 1

        elif action == "stopped":

            batch.stopped_count += 1

    # =========================================================
    # 6. Flush batch transaction records
    # =========================================================

    db.flush()

    # =========================================================
    # 7. Simulate bounded recovery outcomes
    # =========================================================

    simulate_batch_outcomes(
        db=db,
        batch=batch,
    )

    # =========================================================
    # 8. Calculate recovery metrics
    # =========================================================

    calculate_batch_metrics(
        db=db,
        batch=batch,
    )

    # =========================================================
    # 9. Complete batch
    # =========================================================

    batch.status = "completed"

    batch.completed_at = datetime.utcnow()

    # =========================================================
    # 10. Commit
    # =========================================================

    db.commit()

    db.refresh(batch)

    return batch


# =============================================================
# DECISION → BATCH ACTION
# =============================================================


def map_decision_to_batch_action(
    decision: RecoveryDecision,
) -> str:
    """
    Convert internal recovery policy decisions
    into batch-level action categories.
    """

    if decision.decision == "RETRY_PAYMENT":

        return "retry"

    if decision.decision == "REQUEST_CUSTOMER_ACTION":

        return "customer_action"

    if decision.decision == "ESCALATE":

        return "escalated"

    if decision.decision in (
        "DO_NOT_RETRY",
        "STOP_RETRIES",
    ):

        return "stopped"

    # Unknown decisions are conservatively escalated.

    return "escalated"


# =============================================================
# BATCH OUTCOME SIMULATION
# =============================================================


def simulate_batch_outcomes(
    db: Session,
    batch: RecoveryBatch,
) -> None:
    """
    Simulate bounded outcomes for batch actions.

    This does NOT execute Razorpay payments.

    Only transactions with:

        action == "retry"

    are eligible for simulated recovery.

    Recovery probability comes directly from
    the AI risk assessment.

    The underlying transaction is NOT changed
    to captured by this simulation.
    """

    batch_transactions = (
        db.query(BatchTransaction)
        .filter(
            BatchTransaction.batch_id
            == batch.id
        )
        .all()
    )

    for batch_transaction in batch_transactions:

        # -----------------------------------------------------
        # Customer action
        # -----------------------------------------------------

        if (
            batch_transaction.action
            == "customer_action"
        ):

            batch_transaction.outcome = (
                "customer_action_required"
            )

            continue

        # -----------------------------------------------------
        # Escalation
        # -----------------------------------------------------

        if (
            batch_transaction.action
            == "escalated"
        ):

            batch_transaction.outcome = (
                "manual_review"
            )

            continue

        # -----------------------------------------------------
        # Stopped
        # -----------------------------------------------------

        if (
            batch_transaction.action
            == "stopped"
        ):

            batch_transaction.outcome = (
                "stopped"
            )

            continue

        # -----------------------------------------------------
        # Only retry candidates continue
        # -----------------------------------------------------

        if (
            batch_transaction.action
            != "retry"
        ):

            batch_transaction.outcome = (
                "recovery_failed"
            )

            continue

        # -----------------------------------------------------
        # Load transaction
        # -----------------------------------------------------

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id
                == batch_transaction.transaction_id
            )
            .first()
        )

        if transaction is None:

            batch_transaction.outcome = (
                "recovery_failed"
            )

            continue

        # -----------------------------------------------------
        # Load latest AI assessment
        # -----------------------------------------------------

        risk_assessment = (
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

        if risk_assessment is None:

            batch_transaction.outcome = (
                "recovery_failed"
            )

            continue

        # -----------------------------------------------------
        # Deterministic simulation
        # -----------------------------------------------------

        seed = sum(
            ord(character)
            for character in transaction.id
        )

        simulated_value = (
            seed % 100
        ) / 100.0

        if (
            simulated_value
            < risk_assessment.recovery_probability
        ):

            batch_transaction.outcome = (
                "recovered"
            )

        else:

            batch_transaction.outcome = (
                "recovery_failed"
            )


# =============================================================
# BATCH METRICS
# =============================================================


def calculate_batch_metrics(
    db: Session,
    batch: RecoveryBatch,
) -> None:
    """
    Calculate measured batch recovery metrics
    from recorded batch outcomes.

    Nothing is hardcoded.

    Revenue recovered is calculated from the amounts
    of transactions whose outcome is actually recovered.
    """

    batch_transactions = (
        db.query(BatchTransaction)
        .filter(
            BatchTransaction.batch_id
            == batch.id
        )
        .all()
    )

    recovered_count = 0

    revenue_recovered = 0

    for batch_transaction in batch_transactions:

        if (
            batch_transaction.outcome
            != "recovered"
        ):

            continue

        recovered_count += 1

        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.id
                == batch_transaction.transaction_id
            )
            .first()
        )

        if transaction is not None:

            revenue_recovered += (
                transaction.amount or 0
            )

    # ---------------------------------------------------------
    # Store recovery metrics
    # ---------------------------------------------------------

    batch.recovered_count = recovered_count

    batch.revenue_recovered = revenue_recovered

    # ---------------------------------------------------------
    # Recovery rate
    # ---------------------------------------------------------

    if batch.transactions_evaluated > 0:

        batch.recovery_rate = (
            recovered_count
            / batch.transactions_evaluated
            * 100
        )

    else:

        batch.recovery_rate = 0.0