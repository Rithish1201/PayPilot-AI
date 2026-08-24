"""Tests for Order Lifecycle, Atomic Inventory Decrement, and Signature Verification."""

import sys
import os
import pytest
from database.database import init_db, get_session, engine
from database.models import Base, Product, Order, OrderItem
from database.seed import seed_database
from services.cart_service import CartService
from payments.razorpay_client import RazorpayClient

TEST_SESSION = "test_session_orders"


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def cart_svc():
    return CartService()


@pytest.fixture
def rzp():
    return RazorpayClient()


class TestOrderLifecycleAndInventory:
    """Test order state transitions and stock reduction."""

    def test_create_order_snapshot(self, cart_svc):
        cart_svc.add_to_cart(TEST_SESSION, product_id=1, quantity=2, attribution="AI_RECOMMENDED")
        cart_svc.add_to_cart(TEST_SESSION, product_id=5, quantity=1, attribution="AI_CROSS_SELL")

        internal_id = "PP-TEST-SNAP-01"
        res = cart_svc.create_order_snapshot(TEST_SESSION, internal_id, "demo_order_123", "demo")
        assert res["success"] is True
        order = res["order"]
        assert order["internal_order_id"] == internal_id
        assert order["status"] == "PAYMENT_ORDER_CREATED"
        assert len(order["items"]) == 2
        assert order["amount"] == (2799.0 * 2 + 499.0)

    def test_atomic_inventory_reduction_on_paid(self, cart_svc):
        db = get_session()
        p1_initial_stock = db.get(Product, 1).stock
        db.close()

        cart_svc.add_to_cart(TEST_SESSION, product_id=1, quantity=1)
        internal_id = "PP-TEST-PAID-01"
        cart_svc.create_order_snapshot(TEST_SESSION, internal_id, "demo_order_123", "demo")

        # Mark order as PAID
        db = get_session()
        order = db.query(Order).filter(Order.internal_order_id == internal_id).first()
        order.status = "PAID"
        db.commit()
        db.close()

        # Decrement inventory
        res = cart_svc.decrement_inventory_for_order(internal_id)
        assert res["success"] is True

        db = get_session()
        p1_after_stock = db.get(Product, 1).stock
        db.close()
        assert p1_after_stock == p1_initial_stock - 1

    def test_no_inventory_reduction_for_unpaid_order(self, cart_svc):
        db = get_session()
        p1_initial_stock = db.get(Product, 1).stock
        db.close()

        cart_svc.add_to_cart(TEST_SESSION, product_id=1, quantity=1)
        internal_id = "PP-TEST-UNPAID-01"
        cart_svc.create_order_snapshot(TEST_SESSION, internal_id, "demo_order_123", "demo")

        # Attempt inventory decrement on CHECKOUT_PENDING / PAYMENT_ORDER_CREATED
        res = cart_svc.decrement_inventory_for_order(internal_id)
        assert res["success"] is False

        db = get_session()
        p1_after_stock = db.get(Product, 1).stock
        db.close()
        # Stock must remain unchanged
        assert p1_after_stock == p1_initial_stock

    def test_demo_payment_verification_semantics(self, rzp):
        ver = rzp.verify_payment(
            razorpay_order_id="demo_order_123",
            razorpay_payment_id="demo_pay_123",
            razorpay_signature="demo_sig",
        )
        assert ver["verified"] is True
        assert ver["mode"] == "demo"
        assert ver["audit_event"] == "DEMO_PAYMENT_COMPLETED"

    def test_webhook_signature_verification(self, rzp):
        import hmac
        import hashlib
        secret = "test_webhook_secret_xyz"
        body = '{"event": "payment.captured", "payload": {}}'
        sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()

        # Valid signature
        is_valid = rzp.verify_webhook_signature(body, sig, webhook_secret=secret)
        assert is_valid is True

        # Invalid signature
        is_invalid = rzp.verify_webhook_signature(body, "bad_signature_123", webhook_secret=secret)
        assert is_invalid is False

    def test_double_inventory_decrement_protection(self, cart_svc):
        cart_svc.add_to_cart(TEST_SESSION, product_id=1, quantity=1)
        internal_id = "PP-TEST-IDEMP-01"
        cart_svc.create_order_snapshot(TEST_SESSION, internal_id, "demo_order_123", "demo")

        db = get_session()
        order = db.query(Order).filter(Order.internal_order_id == internal_id).first()
        order.status = "PAID"
        db.commit()
        db.close()

        # First decrement
        res1 = cart_svc.decrement_inventory_for_order(internal_id)
        assert res1["success"] is True

        # Duplicate decrement attempt
        res2 = cart_svc.decrement_inventory_for_order(internal_id)
        assert res2["success"] is True
        assert res2.get("updated_items") == []

    def test_handle_payment_failure_formatting(self, rzp):
        fail_res = rzp.handle_payment_failure(
            razorpay_order_id="order_test_123",
            error_code="BAD_REQUEST_ERROR",
            error_description="Payment declined by bank",
            error_source="bank",
            error_step="payment_authorization",
            error_reason="payment_failed",
            payment_id="pay_fail_123",
        )
        assert fail_res["success"] is False
        assert fail_res["verified"] is False
        assert fail_res["status"] == "PAYMENT_FAILED"
        assert fail_res["audit_event"] == "RAZORPAY_PAYMENT_FAILED"
        assert fail_res["error_code"] == "BAD_REQUEST_ERROR"
        assert fail_res["error_description"] == "Payment declined by bank"

    def test_failed_payment_does_not_affect_inventory_or_revenue(self, cart_svc):
        from services.merchant_service import MerchantService
        from services.audit_service import AuditService
        merchant_svc = MerchantService()
        audit_svc = AuditService()

        db = get_session()
        p1_stock_initial = db.get(Product, 1).stock
        db.close()

        cart_svc.add_to_cart(TEST_SESSION, product_id=1, quantity=1, attribution="AI_RECOMMENDED")
        internal_id = "PP-TEST-FAIL-01"
        cart_svc.create_order_snapshot(TEST_SESSION, internal_id, "order_rzp_fail_99", "razorpay_test")

        # Simulate Payment Failure transition
        db = get_session()
        order = db.query(Order).filter(Order.internal_order_id == internal_id).first()
        order.status = "PAYMENT_FAILED"
        order.razorpay_payment_id = "pay_failed_test"
        db.commit()
        db.close()

        # Audit log failure
        audit_svc.log_event(
            session_id=TEST_SESSION,
            actor="RAZORPAY",
            action_type="RAZORPAY_PAYMENT_FAILED",
            description=f"Razorpay Test payment failed for order {internal_id}: Bank declined",
            status="FAILED",
            risk_level="HIGH",
            entity_type="ORDER",
            entity_id=internal_id,
        )

        # 1. Ensure inventory is NOT decremented
        dec_res = cart_svc.decrement_inventory_for_order(internal_id)
        assert dec_res["success"] is False

        db = get_session()
        p1_stock_after = db.get(Product, 1).stock
        db.close()
        assert p1_stock_after == p1_stock_initial

        # 2. Ensure verified revenue remains ₹0
        metrics = merchant_svc.get_metrics()
        assert metrics["verified_test_orders"] == 0
        assert metrics["total_test_revenue"] == 0.0
