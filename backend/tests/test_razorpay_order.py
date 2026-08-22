from app.services.razorpay_adapter import (
    RazorpayAdapter,
)


def test_razorpay_order_creation():

    adapter = RazorpayAdapter()

    result = adapter.create_order(
        amount=100,
        currency="INR",
        receipt="recoverai_pytest_order",
    )

    assert result.success is True
    assert result.data is not None

    assert result.data.get("id")
    assert result.data.get("amount") == 100
    assert result.data.get("currency") == "INR"
    assert result.data.get("status") == "created"