"""Comprehensive End-to-End QA Integration Test for PayPilot AI.
Verifies full customer shopping flow, cross-sell attribution, payment verification,
atomic inventory reduction, 14-point safety mismatch rejection, and merchant metrics consistency.
"""

import os
import pytest
from database.database import get_session, engine
from database.models import Base, Product, Order, OrderItem, AuditLog
from database.seed import seed_database
from services.cart_service import CartService
from services.recommendation_service import RecommendationService
from services.merchant_service import MerchantService
from payments.payment_guard import PaymentGuard
from payments.razorpay_client import RazorpayClient
from agent.agent import PayPilotAgent

QA_SESSION = "qa_e2e_session_99"


@pytest.fixture(autouse=True)
def setup_qa_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


def test_complete_realistic_customer_and_safety_flow():
    """Execute complete 15-step realistic customer journey and safety checks."""
    cart_svc = CartService()
    rec_svc = RecommendationService()
    merchant_svc = MerchantService()
    guard = PaymentGuard()
    rzp = RazorpayClient()
    agent = PayPilotAgent()

    # Step 1: Initial state — Merchant dashboard should have zero orders and zero revenue
    initial_metrics = merchant_svc.get_metrics()
    assert initial_metrics["verified_test_orders"] == 0
    assert initial_metrics["total_test_revenue"] == 0.0
    assert initial_metrics["cross_sell_revenue"] == 0.0
    assert initial_metrics["cross_sell_acceptance_rate"] == 0.0

    # Step 2: User asks for running shoes under ₹3000 -> AI searches and recommends
    search_results = rec_svc.search_products(category="Running Shoes", max_price=3000)
    assert len(search_results) >= 2
    recommendations = rec_svc.recommend_products([p["id"] for p in search_results], "running shoes under 3000")
    assert len(recommendations) > 0
    top_shoe = recommendations[0]  # Sprint Pro Running Shoes (₹2799)
    assert top_shoe["id"] == 1
    assert top_shoe["price"] == 2799.0

    # Step 3: User selects Sprint Pro -> Added to cart with AI_RECOMMENDED attribution
    add_shoe_res = cart_svc.add_to_cart(QA_SESSION, product_id=1, quantity=1, attribution="AI_RECOMMENDED")
    assert add_shoe_res["success"] is True

    # Step 4: AI suggests Performance Running Socks (₹499) -> Cross-sell pairing
    cross_sells = rec_svc.get_cross_sell_products([1], limit=2)
    assert len(cross_sells) > 0
    socks_item = [p for p in cross_sells if p["id"] == 5][0]
    assert socks_item["price"] == 499.0

    # Step 5: User accepts cross-sell suggestion -> Added with AI_CROSS_SELL attribution
    add_socks_res = cart_svc.add_to_cart(QA_SESSION, product_id=5, quantity=1, attribution="AI_CROSS_SELL")
    assert add_socks_res["success"] is True

    # Step 6: Cart verification -> Exactly 2 items, total ₹3298
    cart_state = cart_svc.calculate_total(QA_SESSION)
    assert cart_state["item_count"] == 2
    assert cart_state["total"] == 3298.0

    # Step 7: Record initial stock before checkout
    db = get_session()
    shoe_stock_before = db.get(Product, 1).stock
    socks_stock_before = db.get(Product, 5).stock
    db.close()

    # Step 8: Checkout prepared and 14-Point Payment Guard validation
    guard_res = guard.validate_payment(
        session_id=QA_SESSION,
        requested_amount=3298.0,
        currency="INR",
        customer_confirmed=True,
    )
    assert guard_res["approved"] is True
    assert len(guard_res["checks"]) == 14

    # Step 9: Order creation & snapshot
    internal_id = "PP-QA-ORDER-100"
    rzp_order = rzp.create_order(amount_inr=3298.0, currency="INR", receipt=internal_id)
    assert rzp_order["success"] is True

    snap_res = cart_svc.create_order_snapshot(
        session_id=QA_SESSION,
        internal_order_id=internal_id,
        razorpay_order_id=rzp_order.get("order_id", ""),
        payment_mode=rzp_order["mode"],
    )
    assert snap_res["success"] is True

    # Step 10: Payment verification (authentic HMAC-SHA256 signature)
    pay_id = "pay_qa_999"
    order_id = rzp_order.get("order_id", "demo_order_123")
    if rzp.is_configured and not order_id.startswith("demo_"):
        import hmac
        import hashlib
        from config import Config
        msg = f"{order_id}|{pay_id}"
        sig = hmac.new(Config.RAZORPAY_KEY_SECRET.encode(), msg.encode(), hashlib.sha256).hexdigest()
    else:
        sig = "sig_qa_999"

    verify_res = rzp.verify_payment(
        razorpay_order_id=order_id,
        razorpay_payment_id=pay_id,
        razorpay_signature=sig,
    )
    assert verify_res["verified"] is True

    # Step 11: Mark Order as PAID and atomically reduce stock
    db = get_session()
    order = db.query(Order).filter(Order.internal_order_id == internal_id).first()
    order.status = "PAID"
    db.commit()
    db.close()

    stock_update = cart_svc.decrement_inventory_for_order(internal_id)
    assert stock_update["success"] is True

    # Step 12: Verify inventory decreased by exactly 1 for each item
    db = get_session()
    shoe_stock_after = db.get(Product, 1).stock
    socks_stock_after = db.get(Product, 5).stock
    db.close()
    assert shoe_stock_after == shoe_stock_before - 1
    assert socks_stock_after == socks_stock_before - 1

    # Step 13: Verify double-decrement protection
    stock_update_duplicate = cart_svc.decrement_inventory_for_order(internal_id)
    assert stock_update_duplicate["success"] is True
    assert stock_update_duplicate.get("updated_items") == []

    # Step 14: Verify Merchant Analytics correctness
    post_metrics = merchant_svc.get_metrics()
    assert post_metrics["verified_test_orders"] == 1
    assert post_metrics["total_test_revenue"] == 3298.0
    assert post_metrics["ai_attributed_revenue"] == 3298.0  # 2799 + 499
    assert post_metrics["cross_sell_revenue"] == 499.0
    assert post_metrics["direct_revenue"] == 0.0
    assert post_metrics["average_order_value"] == 3298.0
    assert post_metrics["cross_sell_acceptance_rate"] == 100.0
    assert post_metrics["checkouts_started"] >= 1

    # Verify Funnel logic consistency: Checkout Started >= Payment Verified
    funnel = merchant_svc.get_funnel()
    stages = {s["stage"]: s["count"] for s in funnel["stages"]}
    assert stages["Checkout Started"] >= stages["Payment Verified"]
    assert stages["Payment Verified"] == 1

    # Step 15: Controlled Safety Test -> Attempt ₹5298 instead of ₹3298
    safety_test_res = guard.validate_payment(
        session_id=QA_SESSION,
        requested_amount=5298.0,
        currency="INR",
        customer_confirmed=True,
    )
    assert safety_test_res["approved"] is False
    assert "Amount Match" in safety_test_res["failed_checks"] or "AMOUNT_MATCH" in safety_test_res["reason"]
