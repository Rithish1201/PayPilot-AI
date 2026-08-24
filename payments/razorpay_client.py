"""Razorpay client wrapper with strict test vs demo semantics."""

import uuid
import hmac
import hashlib
from config import Config


class RazorpayClient:
    """Wraps Razorpay SDK for authentic TEST MODE operations with clear demo fallback."""

    def __init__(self):
        self.is_configured = Config.is_razorpay_configured()
        self.client = None

        if self.is_configured:
            try:
                import razorpay
                self.client = razorpay.Client(
                    auth=(Config.RAZORPAY_KEY_ID, Config.RAZORPAY_KEY_SECRET)
                )
                print(f"[PayPilot] Razorpay TEST MODE initialized (Key ID: {Config.RAZORPAY_KEY_ID[:8]}...).")
            except Exception as e:
                print(f"[PayPilot] Razorpay init failed: {e}. Falling back to DEMO MODE.")
                self.is_configured = False
        else:
            print("[PayPilot] Razorpay credentials not configured. Running in DEMO PAYMENT MODE.")

    @property
    def payment_mode(self) -> str:
        """Returns 'razorpay_test' or 'demo'."""
        return "razorpay_test" if self.is_configured else "demo"

    @property
    def public_key_id(self) -> str:
        """Return only the public key ID (safe for frontend checkout)."""
        return Config.RAZORPAY_KEY_ID if self.is_configured else ""

    def create_order(self, amount_inr: float, currency: str = "INR", receipt: str = "") -> dict:
        """Create a Razorpay Test Order or simulated Demo Order.

        Args:
            amount_inr: Authoritative amount in INR from server calculation.
            currency: Currency code (must be INR).
            receipt: Order receipt identifier.
        """
        amount_paise = int(round(amount_inr * 100))

        if self.is_configured and self.client:
            try:
                order_data = {
                    "amount": amount_paise,
                    "currency": currency,
                    "receipt": receipt or f"rcpt_{uuid.uuid4().hex[:12]}",
                    "payment_capture": 1,
                }
                order = self.client.order.create(data=order_data)
                return {
                    "success": True,
                    "mode": "razorpay_test",
                    "order_id": order["id"],
                    "amount": amount_inr,
                    "amount_paise": amount_paise,
                    "currency": currency,
                    "status": order.get("status", "created"),
                    "razorpay_key_id": self.public_key_id,
                    "description": "Razorpay Test Mode Order",
                }
            except Exception as e:
                return {
                    "success": False,
                    "mode": "razorpay_test",
                    "error": f"Razorpay Test order creation failed: {str(e)}",
                }
        else:
            # Demo mode — simulated payment order
            demo_order_id = f"demo_order_{uuid.uuid4().hex[:16]}"
            return {
                "success": True,
                "mode": "demo",
                "order_id": demo_order_id,
                "amount": amount_inr,
                "amount_paise": amount_paise,
                "currency": currency,
                "status": "created",
                "razorpay_key_id": "",
                "demo_note": "Simulated payment — no real transaction occurred.",
            }

    def verify_payment(
        self,
        razorpay_order_id: str,
        razorpay_payment_id: str,
        razorpay_signature: str,
    ) -> dict:
        """Verify Razorpay payment signature server-side using HMAC-SHA256."""
        if razorpay_order_id.startswith("demo_"):
            return {
                "success": True,
                "verified": True,
                "mode": "demo",
                "audit_event": "DEMO_PAYMENT_COMPLETED",
                "demo_note": "Simulated payment — no real transaction occurred.",
            }

        if self.is_configured and self.client:
            try:
                params = {
                    "razorpay_order_id": razorpay_order_id,
                    "razorpay_payment_id": razorpay_payment_id,
                    "razorpay_signature": razorpay_signature,
                }
                # Use razorpay utility for HMAC-SHA256 signature verification
                self.client.utility.verify_payment_signature(params)
                return {
                    "success": True,
                    "verified": True,
                    "mode": "razorpay_test",
                    "audit_event": "RAZORPAY_TEST_PAYMENT_VERIFIED",
                    "message": "Razorpay Test payment signature verified successfully.",
                }
            except Exception as e:
                return {
                    "success": False,
                    "verified": False,
                    "mode": "razorpay_test",
                    "audit_event": "PAYMENT_VERIFICATION_FAILED",
                    "error": f"Signature verification failed: {str(e)}",
                }
        else:
            return {
                "success": True,
                "verified": True,
                "mode": "demo",
                "audit_event": "DEMO_PAYMENT_COMPLETED",
                "demo_note": "Simulated payment — no real transaction occurred.",
            }

    def handle_payment_failure(
        self,
        razorpay_order_id: str,
        error_code: str = "",
        error_description: str = "",
        error_source: str = "",
        error_step: str = "",
        error_reason: str = "",
        payment_id: str = "",
    ) -> dict:
        """Process and format a reported Razorpay payment failure."""
        return {
            "success": False,
            "verified": False,
            "status": "PAYMENT_FAILED",
            "mode": self.payment_mode,
            "audit_event": "RAZORPAY_PAYMENT_FAILED",
            "razorpay_order_id": razorpay_order_id,
            "payment_id": payment_id,
            "error_code": error_code,
            "error_description": error_description or "Payment failed or declined by bank.",
            "error_source": error_source,
            "error_step": error_step,
            "error_reason": error_reason,
        }

    def get_order_status(self, razorpay_order_id: str) -> dict:
        """Fetch order status from Razorpay Test API or demo store."""
        if self.is_configured and self.client and not razorpay_order_id.startswith("demo_"):
            try:
                order = self.client.order.fetch(razorpay_order_id)
                return {
                    "success": True,
                    "mode": "razorpay_test",
                    "order_id": order["id"],
                    "status": order.get("status", "unknown"),
                    "amount": order.get("amount", 0) / 100,
                }
            except Exception as e:
                return {"success": False, "mode": "razorpay_test", "error": str(e)}
        else:
            return {
                "success": True,
                "mode": "demo",
                "order_id": razorpay_order_id,
                "status": "demo_created",
                "demo_note": "Simulated payment — no real transaction occurred.",
            }

    def verify_webhook_signature(
        self, payload_body: str, signature: str, webhook_secret: str = None
    ) -> bool:
        """Verify Razorpay webhook signature using HMAC-SHA256."""
        secret = webhook_secret or Config.RAZORPAY_WEBHOOK_SECRET or Config.RAZORPAY_KEY_SECRET
        if not secret or not signature:
            return False
        try:
            if self.is_configured and self.client:
                self.client.utility.verify_webhook_signature(payload_body, signature, secret)
                return True
            else:
                expected = hmac.new(secret.encode(), payload_body.encode(), hashlib.sha256).hexdigest()
                return hmac.compare_digest(expected, signature)
        except Exception:
            return False
