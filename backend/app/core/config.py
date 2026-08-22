import os


class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    RAZORPAY_KEY_ID: str = os.getenv(
        "RAZORPAY_KEY_ID",
        "",
    )
    RAZORPAY_KEY_SECRET: str = os.getenv(
        "RAZORPAY_KEY_SECRET",
        "",
    )
    RAZORPAY_WEBHOOK_SECRET: str = os.getenv(
        "RAZORPAY_WEBHOOK_SECRET",
        "",
    )


settings = Settings()