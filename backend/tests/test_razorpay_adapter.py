from app.services.razorpay_adapter import (
    RazorpayAdapter,
)


def test_razorpay_adapter_initialization():
    adapter = RazorpayAdapter()

    assert adapter.client is not None