"""Centralized configuration loaded from environment variables."""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration."""

    # Environment
    APP_ENV = os.getenv("APP_ENV", "development")

    # Flask
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-production")

    # Database
    DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "paypilot.db")
    DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

    # Google Gemini AI
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Razorpay (TEST MODE only)
    RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
    RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
    RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")

    # Payment Safety
    MAX_PAYMENT_AMOUNT_INR = int(os.getenv("MAX_PAYMENT_AMOUNT_INR", "100000"))
    ENABLE_SAFETY_DEMO = os.getenv("ENABLE_SAFETY_DEMO", "true").lower() in ("true", "1", "yes")

    # Currency
    CURRENCY = "INR"

    @classmethod
    def is_gemini_configured(cls) -> bool:
        return bool(cls.GEMINI_API_KEY)

    @classmethod
    def is_razorpay_configured(cls) -> bool:
        return bool(cls.RAZORPAY_KEY_ID and cls.RAZORPAY_KEY_SECRET)

    @classmethod
    def payment_mode(cls) -> str:
        return "razorpay_test" if cls.is_razorpay_configured() else "demo"
