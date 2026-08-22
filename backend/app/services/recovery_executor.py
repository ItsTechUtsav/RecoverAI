from dataclasses import dataclass

from app.services.razorpay_adapter import (
    RazorpayAdapter,
)


@dataclass
class RecoveryResult:
    success: bool
    message: str


def execute_recovery(
    transaction_id: str,
    payment_id: str,
) -> RecoveryResult:
    """
    Verify the original Razorpay payment before
    attempting a recovery action.

    This version intentionally does not create
    a new charge automatically.
    """

    print(
        f"[RECOVERY] Verifying Razorpay payment "
        f"for transaction={transaction_id} "
        f"payment={payment_id}"
    )

    try:
        adapter = RazorpayAdapter()

    except Exception as exc:

        return RecoveryResult(
            success=False,
            message=(
                f"Razorpay adapter initialization "
                f"failed: {exc}"
            ),
        )

    result = adapter.fetch_payment(
        payment_id=payment_id,
    )

    if not result.success:

        return RecoveryResult(
            success=False,
            message=result.message,
        )

    payment = result.data or {}

    payment_status = payment.get(
        "status"
    )

    print(
        f"[RECOVERY] Razorpay payment status="
        f"{payment_status}"
    )

    # ---------------------------------------------------------
    # Payment already successful
    # ---------------------------------------------------------

    if payment_status == "captured":

        return RecoveryResult(
            success=True,
            message=(
                "Payment is already captured. "
                "No additional recovery action required."
            ),
        )

    # ---------------------------------------------------------
    # Payment still requires customer/provider action
    # ---------------------------------------------------------

    if payment_status in {
        "created",
        "authorized",
    }:

        return RecoveryResult(
            success=False,
            message=(
                f"Payment is currently "
                f"'{payment_status}'. "
                "Additional recovery action "
                "requires a valid payment flow."
            ),
        )

    # ---------------------------------------------------------
    # Failed payment
    # ---------------------------------------------------------

    if payment_status == "failed":

        return RecoveryResult(
            success=False,
            message=(
                "Original Razorpay payment failed. "
                "A new customer-authorized payment "
                "attempt is required; the failed payment "
                "must not be blindly recharged."
            ),
        )

    # ---------------------------------------------------------
    # Unknown provider state
    # ---------------------------------------------------------

    return RecoveryResult(
        success=False,
        message=(
            f"Unsupported Razorpay payment "
            f"status: {payment_status}"
        ),
    )