from dataclasses import dataclass

import razorpay

from app.core.config import settings


@dataclass
class RazorpayResult:
    success: bool
    message: str
    data: dict | None = None


class RazorpayAdapter:
    """
    Provider-specific Razorpay integration layer.

    Keeps Razorpay SDK calls outside the recovery
    worker and executor.
    """

    def __init__(self):
        if not settings.RAZORPAY_KEY_ID:
            raise RuntimeError(
                "RAZORPAY_KEY_ID is not configured."
            )

        if not settings.RAZORPAY_KEY_SECRET:
            raise RuntimeError(
                "RAZORPAY_KEY_SECRET is not configured."
            )

        self.client = razorpay.Client(
            auth=(
                settings.RAZORPAY_KEY_ID,
                settings.RAZORPAY_KEY_SECRET,
            )
        )

    def fetch_payment(
        self,
        payment_id: str,
    ) -> RazorpayResult:
        """
        Fetch an existing Razorpay payment.

        This does NOT retry or charge the payment.
        """

        try:
            payment = self.client.payment.fetch(
                payment_id
            )

            return RazorpayResult(
                success=True,
                message="Payment fetched successfully.",
                data=payment,
            )

        except Exception as exc:
            return RazorpayResult(
                success=False,
                message=(
                    f"Unable to fetch Razorpay "
                    f"payment: {exc}"
                ),
            )

    def fetch_order(
        self,
        order_id: str,
    ) -> RazorpayResult:
        """
        Fetch an existing Razorpay order.
        """

        try:
            order = self.client.order.fetch(
                order_id
            )

            return RazorpayResult(
                success=True,
                message="Order fetched successfully.",
                data=order,
            )

        except Exception as exc:
            return RazorpayResult(
                success=False,
                message=(
                    f"Unable to fetch Razorpay "
                    f"order: {exc}"
                ),
            )

    def create_order(
        self,
        amount: int,
        currency: str = "INR",
        receipt: str | None = None,
    ) -> RazorpayResult:
        """
        Create a Razorpay Order for a new,
        customer-authorized recovery payment attempt.

        Amount is expected in the smallest currency unit.
        """

        try:
            order_data = {
                "amount": amount,
                "currency": currency,
                "payment_capture": 1,
            }

            if receipt:
                order_data["receipt"] = receipt

            order = self.client.order.create(
                data=order_data
            )

            return RazorpayResult(
                success=True,
                message="Razorpay order created successfully.",
                data=order,
            )

        except Exception as exc:
            return RazorpayResult(
                success=False,
                message=(
                    f"Unable to create Razorpay "
                    f"order: {exc}"
                ),
            )