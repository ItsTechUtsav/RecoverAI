import hashlib
import hmac
import json
import os

from dotenv import load_dotenv

load_dotenv()


secret = os.getenv("RAZORPAY_WEBHOOK_SECRET")

if not secret:
    raise RuntimeError(
        "RAZORPAY_WEBHOOK_SECRET is not set"
    )

print("SECRET USED:", secret)


payload = {
    "id": "evt_test_signature_006",
    "event": "payment.failed",
    "created_at": 1750000000,
    "payload": {
        "payment": {
            "entity": {
                "id": "pay_test_signature_006",
                "amount": 499900,
                "currency": "INR",
                "status": "failed",
                "error_code": "BANK_TIMEOUT",
                "error_description": "Temporary bank timeout",
                "error_reason": "bank_error",
                "error_source": "bank",
                "error_step": "payment_authorization",
            }
        }
    },
}


body = json.dumps(
    payload,
    separators=(",", ":"),
).encode()


signature = hmac.new(
    secret.encode(),
    body,
    hashlib.sha256,
).hexdigest()


print("RAW BODY:")
print(body.decode())

print("\nSIGNATURE:")
print(signature)