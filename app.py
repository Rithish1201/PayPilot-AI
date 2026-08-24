"""PayPilot AI — Full-Stack Agentic Commerce Flask API.

Provides all customer-facing and merchant-facing endpoints:
- Natural-language AI shopping assistant with Gemini function calling
- Catalog browsing, filtering, and side-by-side comparison
- Server-side shopping cart with attribution tracking
- 14-Point deterministic Payment Guard
- Real Razorpay TEST MODE and clean Demo fallback
- Persistent order lifecycle & atomic inventory decrement
- Real database-computed merchant analytics & conversion funnel
- AI Growth Campaign Orchestrator
- Complete audit trail & CSV exports
"""

import os
import sys
import io
import asyncio
import uuid
from flask import Flask, request, jsonify, render_template, session, Response

from config import Config
from database.database import init_db, get_session as get_db_session
from database.seed import seed_database
from database.models import Product, Order
from services.cart_service import CartService
from services.recommendation_service import RecommendationService
from services.audit_service import AuditService
from services.merchant_service import MerchantService
from services.campaign_service import CampaignService
from payments.payment_guard import PaymentGuard
from payments.razorpay_client import RazorpayClient
from agent.agent import PayPilotAgent

# ─── App Setup ──────────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = Config.SECRET_KEY

# Initialize database schema & seed catalog
init_db()
seed_database()

# Initialize core services
cart_service = CartService()
recommendation_service = RecommendationService()
audit_service = AuditService()
merchant_service = MerchantService()
campaign_service = CampaignService()
payment_guard = PaymentGuard()
razorpay_client = RazorpayClient()
agent = PayPilotAgent()

# Event loop for async agent execution
loop = asyncio.new_event_loop()


def get_session_id():
    """Get or create an anonymous session ID for the current customer."""
    if "session_id" not in session:
        session["session_id"] = f"sess_{uuid.uuid4().hex[:16]}"
    return session["session_id"]


# ─── Page Routes ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the single-page responsive application."""
    return render_template("index.html")


# ─── Health & Session Management ────────────────────────────────────────────

@app.route("/api/health", methods=["GET"])
def api_health():
    """System health and environment status."""
    return jsonify({
        "status": "ok",
        "app": "PayPilot AI",
        "version": "2.0.0",
        "environment": Config.APP_ENV,
        "payment_mode": razorpay_client.payment_mode,
        "ai_configured": Config.is_gemini_configured(),
        "razorpay_configured": Config.is_razorpay_configured(),
        "agent_online": agent.is_available,
        "safety_demo_enabled": Config.ENABLE_SAFETY_DEMO,
        "max_payment_amount_inr": Config.MAX_PAYMENT_AMOUNT_INR,
        "database": "connected",
    })


@app.route("/api/session/new", methods=["POST"])
def api_new_session():
    """Start a fresh customer shopping session while preserving merchant history."""
    old_session_id = get_session_id()
    new_session_id = f"sess_{uuid.uuid4().hex[:16]}"
    session["session_id"] = new_session_id

    # Reset agent in-memory context for this session
    agent.reset_session(old_session_id)

    audit_service.log_event(
        session_id=new_session_id,
        actor="USER",
        action_type="NEW_SESSION_STARTED",
        description=f"Customer started new session: {new_session_id}",
        status="SUCCESS",
        risk_level="LOW",
    )

    return jsonify({
        "success": True,
        "previous_session_id": old_session_id,
        "new_session_id": new_session_id,
        "message": "New shopping session initialized.",
    })


# ─── Customer Chat API ──────────────────────────────────────────────────────

@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Process customer conversation through the AI agent with tool calling."""
    data = request.get_json() or {}
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({"error": "Message is required."}), 400

    session_id = get_session_id()

    try:
        response_data = loop.run_until_complete(agent.chat(session_id, user_message))
        response_data["session_id"] = session_id
        return jsonify(response_data)
    except Exception as e:
        return jsonify({
            "response": "An error occurred while processing your message. Please try again.",
            "tool_calls": [],
            "error": str(e),
            "session_id": session_id,
        }), 500


# ─── Product Catalog API ────────────────────────────────────────────────────

@app.route("/api/products", methods=["GET"])
def api_products():
    """List products with flexible filtering and sorting."""
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sort_by = request.args.get("sort", "").strip()
    in_stock_only = request.args.get("in_stock", "").lower() in ("true", "1")

    min_price = None
    if request.args.get("min_price"):
        try:
            min_price = float(request.args.get("min_price"))
        except ValueError:
            pass

    max_price = None
    if request.args.get("max_price"):
        try:
            max_price = float(request.args.get("max_price"))
        except ValueError:
            pass

    min_rating = None
    if request.args.get("min_rating"):
        try:
            min_rating = float(request.args.get("min_rating"))
        except ValueError:
            pass

    products = recommendation_service.search_products(
        query=query,
        category=category,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        in_stock_only=in_stock_only,
        sort_by=sort_by,
    )
    return jsonify({"products": products, "count": len(products)})


@app.route("/api/products/<int:product_id>", methods=["GET"])
def api_product_detail(product_id: int):
    """Get single product details."""
    product = recommendation_service.get_product(product_id)
    if not product:
        return jsonify({"error": "Product not found."}), 404
    return jsonify({"product": product})


@app.route("/api/products/compare", methods=["POST"])
def api_compare_products():
    """Side-by-side product comparison."""
    data = request.get_json() or {}
    product_ids = data.get("product_ids", [])

    if not product_ids or not isinstance(product_ids, list):
        return jsonify({"error": "Please provide a list of product_ids."}), 400

    result = recommendation_service.compare_products(product_ids)
    if "error" in result:
        return jsonify(result), 400

    session_id = get_session_id()
    audit_service.log_event(
        session_id=session_id,
        actor="USER",
        action_type="PRODUCT_COMPARISON",
        description=f"Compared {len(product_ids)} products: {product_ids}",
        risk_level="LOW",
    )
    return jsonify(result)


@app.route("/api/products/<int:product_id>/cross-sell", methods=["GET"])
def api_product_cross_sell(product_id: int):
    """Get complementary cross-sell accessories for a product."""
    limit = request.args.get("limit", 3, type=int)
    suggestions = recommendation_service.get_cross_sell_products([product_id], limit=limit)
    return jsonify({"cross_sells": suggestions, "source_product_id": product_id})


# ─── Shopping Cart API ──────────────────────────────────────────────────────

@app.route("/api/cart", methods=["GET"])
def api_get_cart():
    """Get user's shopping cart."""
    session_id = get_session_id()
    cart = cart_service.get_cart(session_id)
    return jsonify(cart)


@app.route("/api/cart/add", methods=["POST"])
def api_cart_add():
    """Add an item to the shopping cart with attribution."""
    data = request.get_json() or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity", 1)
    attribution = data.get("attribution", "MANUAL_BROWSE")

    if not product_id:
        return jsonify({"error": "product_id is required."}), 400

    try:
        quantity = int(quantity)
    except (ValueError, TypeError):
        return jsonify({"error": "quantity must be an integer."}), 400

    session_id = get_session_id()
    result = cart_service.add_to_cart(
        session_id=session_id,
        product_id=product_id,
        quantity=quantity,
        attribution=attribution,
    )

    if result.get("success"):
        audit_service.log_event(
            session_id=session_id,
            actor="USER",
            action_type="CART_UPDATED",
            description=f"Added {result.get('product_name')} (x{quantity}) to cart (attr: {attribution})",
            input_data={"product_id": product_id, "quantity": quantity, "attribution": attribution},
            output_data=result,
            status="SUCCESS",
            risk_level="LOW",
            entity_type="CART",
            entity_id=str(product_id),
        )
        return jsonify(result)
    else:
        return jsonify(result), 400


@app.route("/api/cart/remove", methods=["POST"])
def api_cart_remove():
    """Remove item from cart."""
    data = request.get_json() or {}
    product_id = data.get("product_id")

    if not product_id:
        return jsonify({"error": "product_id is required."}), 400

    session_id = get_session_id()
    result = cart_service.remove_from_cart(session_id, product_id)
    if result.get("success"):
        audit_service.log_event(
            session_id=session_id,
            actor="USER",
            action_type="CART_UPDATED",
            description=f"Removed product #{product_id} from cart",
            status="SUCCESS",
            risk_level="LOW",
            entity_type="CART",
        )
        return jsonify(result)
    else:
        return jsonify(result), 400


@app.route("/api/cart/update", methods=["POST"])
def api_cart_update():
    """Update item quantity in cart."""
    data = request.get_json() or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity")

    if not product_id or quantity is None:
        return jsonify({"error": "product_id and quantity are required."}), 400

    try:
        quantity = int(quantity)
    except (ValueError, TypeError):
        return jsonify({"error": "quantity must be an integer."}), 400

    session_id = get_session_id()
    result = cart_service.update_quantity(session_id, product_id, quantity)
    if result.get("success"):
        audit_service.log_event(
            session_id=session_id,
            actor="USER",
            action_type="CART_UPDATED",
            description=f"Updated product #{product_id} quantity to {quantity}",
            status="SUCCESS",
            risk_level="LOW",
            entity_type="CART",
        )
        return jsonify(result)
    else:
        return jsonify(result), 400


@app.route("/api/cart/clear", methods=["POST"])
def api_cart_clear():
    """Clear user cart."""
    session_id = get_session_id()
    result = cart_service.clear_cart(session_id)
    audit_service.log_event(
        session_id=session_id,
        actor="USER",
        action_type="CART_CLEARED",
        description="Cart cleared by user",
        status="SUCCESS",
        risk_level="LOW",
    )
    return jsonify(result)


# ─── Payment & Checkout API ─────────────────────────────────────────────────

@app.route("/api/checkout/prepare", methods=["POST"])
def api_checkout_prepare():
    """Summarize cart and prepare checkout for customer confirmation."""
    session_id = get_session_id()
    cart_total = cart_service.calculate_total(session_id)

    if cart_total["item_count"] == 0 or cart_total["total"] <= 0:
        return jsonify({"error": "Cart is empty."}), 400

    audit_service.log_event(
        session_id=session_id,
        actor="USER",
        action_type="CHECKOUT_STARTED",
        description=f"Checkout started: {cart_total['item_count']} item(s), total ₹{cart_total['total']}",
        output_data=cart_total,
        status="SUCCESS",
        risk_level="MEDIUM",
    )

    return jsonify({
        "success": True,
        "cart": cart_total,
        "amount": cart_total["total"],
        "currency": "INR",
        "payment_mode": razorpay_client.payment_mode,
        "message": f"Please confirm checkout for ₹{cart_total['total']}.",
    })


@app.route("/api/payment/create-order", methods=["POST"])
def api_payment_create_order():
    """Create a payment order after 14-point Payment Guard validation."""
    session_id = get_session_id()
    cart_total_info = cart_service.calculate_total(session_id)
    cart_total = cart_total_info["total"]

    if cart_total <= 0:
        return jsonify({"error": "Cart is empty. Add products before checkout."}), 400

    # Auto-confirm customer approval when explicit button clicked
    agent.confirm_payment(session_id)

    # Record CHECKOUT_STARTED audit event
    audit_service.log_event(
        session_id=session_id,
        actor="USER",
        action_type="CHECKOUT_STARTED",
        description=f"Checkout started: {cart_total_info['item_count']} item(s), total ₹{cart_total}",
        input_data={"item_count": cart_total_info["item_count"], "total": cart_total},
        status="SUCCESS",
        risk_level="MEDIUM",
        entity_type="CART",
    )

    # Validate with 14-point Payment Guard
    guard_result = payment_guard.validate_payment(
        session_id=session_id,
        requested_amount=cart_total,
        currency="INR",
        customer_confirmed=True,
    )

    audit_service.log_event(
        session_id=session_id,
        actor="PAYMENT_GUARD",
        action_type="PAYMENT_GUARD_CHECK",
        description=f"Payment Guard check for ₹{cart_total}: {'APPROVED' if guard_result['approved'] else 'BLOCKED'}",
        input_data={"amount": cart_total},
        output_data={"approved": guard_result["approved"], "failed_checks": guard_result.get("failed_checks", [])},
        status="SUCCESS" if guard_result["approved"] else "BLOCKED",
        risk_level="HIGH",
    )

    if not guard_result["approved"]:
        return jsonify({
            "success": False,
            "blocked": True,
            "reason": guard_result.get("reason"),
            "detail": guard_result.get("detail"),
            "failed_checks": guard_result.get("failed_checks", []),
            "checks": guard_result.get("checks", []),
            "message": guard_result.get("message"),
        }), 400

    # Generate internal order ID
    internal_order_id = f"PP-{uuid.uuid4().hex[:12].upper()}"

    # Create order via Razorpay client (or demo)
    order_result = razorpay_client.create_order(
        amount_inr=cart_total,
        currency="INR",
        receipt=internal_order_id,
    )

    if not order_result.get("success"):
        return jsonify({"error": order_result.get("error", "Order creation failed.")}), 500

    # Save immutable order snapshot
    cart_service.create_order_snapshot(
        session_id=session_id,
        internal_order_id=internal_order_id,
        razorpay_order_id=order_result.get("order_id", ""),
        payment_mode=order_result["mode"],
    )

    audit_action = "PAYMENT_ORDER_CREATED" if order_result["mode"] == "razorpay_test" else "DEMO_PAYMENT_STARTED"
    audit_service.log_event(
        session_id=session_id,
        actor="RAZORPAY" if order_result["mode"] == "razorpay_test" else "SYSTEM",
        action_type=audit_action,
        description=f"{'Razorpay Test' if order_result['mode'] == 'razorpay_test' else 'Demo'} order created: {order_result.get('order_id')} for ₹{cart_total}",
        input_data={"amount": cart_total},
        output_data=order_result,
        status="SUCCESS",
        risk_level="HIGH",
        entity_type="ORDER",
        entity_id=internal_order_id,
    )

    return jsonify({
        "success": True,
        "internal_order_id": internal_order_id,
        "razorpay_order_id": order_result.get("order_id"),
        "amount": cart_total,
        "amount_paise": int(round(cart_total * 100)),
        "currency": "INR",
        "mode": order_result["mode"],
        "razorpay_key_id": order_result.get("razorpay_key_id", ""),
        "checks": guard_result["checks"],
        "cart": cart_total_info,
    })


@app.route("/api/payment/verify", methods=["POST"])
def api_payment_verify():
    """Verify payment signature server-side, mark order PAID, and atomically reduce inventory."""
    data = request.get_json() or {}
    razorpay_order_id = data.get("razorpay_order_id", "")
    razorpay_payment_id = data.get("razorpay_payment_id", "")
    razorpay_signature = data.get("razorpay_signature", "")
    internal_order_id = data.get("internal_order_id", "")
    is_demo = data.get("is_demo", False)

    session_id = get_session_id()

    # Signature verification
    verification = razorpay_client.verify_payment(
        razorpay_order_id=razorpay_order_id,
        razorpay_payment_id=razorpay_payment_id,
        razorpay_signature=razorpay_signature,
    )

    if not verification.get("verified"):
        audit_service.log_event(
            session_id=session_id,
            actor="RAZORPAY" if not is_demo else "SYSTEM",
            action_type="PAYMENT_VERIFICATION_FAILED",
            description=f"Signature verification failed for order {internal_order_id}",
            status="FAILED",
            risk_level="HIGH",
            entity_type="ORDER",
            entity_id=internal_order_id,
        )
        return jsonify({
            "verified": False,
            "error": verification.get("error", "Payment could not be verified. Your order has not been marked as paid."),
        }), 400

    # Update database order status to PAID
    db = get_db_session()
    order_dict = None
    try:
        order = db.query(Order).filter(Order.internal_order_id == internal_order_id).first()
        if order:
            order.status = "PAID"
            order.razorpay_payment_id = razorpay_payment_id
            order.razorpay_signature = razorpay_signature
            db.commit()
            order_dict = order.to_dict()
    finally:
        db.close()

    # Atomically reduce inventory for paid items
    stock_update = cart_service.decrement_inventory_for_order(internal_order_id)

    # Clear customer cart
    cart_service.clear_cart(session_id)

    audit_action = "RAZORPAY_TEST_PAYMENT_VERIFIED" if verification.get("mode") == "razorpay_test" else "DEMO_PAYMENT_COMPLETED"
    audit_service.log_event(
        session_id=session_id,
        actor="RAZORPAY" if verification.get("mode") == "razorpay_test" else "SYSTEM",
        action_type=audit_action,
        description=f"{'Razorpay Test' if verification.get('mode') == 'razorpay_test' else 'Demo'} payment verified for order {internal_order_id}",
        output_data={"payment_id": razorpay_payment_id, "mode": verification.get("mode")},
        status="SUCCESS",
        risk_level="HIGH",
        entity_type="ORDER",
        entity_id=internal_order_id,
    )

    return jsonify({
        "verified": True,
        "mode": verification.get("mode"),
        "order_id": internal_order_id,
        "razorpay_order_id": razorpay_order_id,
        "razorpay_payment_id": razorpay_payment_id,
        "order": order_dict,
        "inventory_updated": stock_update.get("success", False),
        "message": "Payment verified successfully. Order confirmed!",
    })


@app.route("/api/payment/failed", methods=["POST"])
def api_payment_failed():
    """Record Razorpay Test payment failure/declination in Audit Trail and transition order state."""
    data = request.get_json() or {}
    internal_order_id = data.get("internal_order_id", "")
    razorpay_order_id = data.get("razorpay_order_id", "")
    error_code = data.get("error_code", "PAYMENT_FAILED")
    error_description = data.get("error_description", "Payment could not be completed.")
    error_source = data.get("error_source", "bank")
    error_step = data.get("error_step", "payment_authorization")
    error_reason = data.get("error_reason", "payment_failed")
    payment_id = data.get("payment_id", "")

    session_id = get_session_id()

    db = get_db_session()
    try:
        order = db.query(Order).filter(Order.internal_order_id == internal_order_id).first()
        if order:
            # Security: Never modify an order if already PAID
            if order.status != "PAID":
                order.status = "PAYMENT_FAILED"
                if payment_id and not order.razorpay_payment_id:
                    order.razorpay_payment_id = payment_id
                db.commit()

        # Record immutable audit event
        audit_service.log_event(
            session_id=session_id,
            actor="RAZORPAY",
            action_type="RAZORPAY_PAYMENT_FAILED",
            description=f"Razorpay Test payment failed for order {internal_order_id}: {error_description}",
            input_data={
                "error_code": error_code,
                "error_description": error_description,
                "error_source": error_source,
                "error_step": error_step,
                "error_reason": error_reason,
                "payment_id": payment_id,
                "razorpay_order_id": razorpay_order_id,
            },
            output_data={"status": "PAYMENT_FAILED", "order_id": internal_order_id},
            status="FAILED",
            risk_level="HIGH",
            entity_type="ORDER",
            entity_id=internal_order_id,
        )

        return jsonify({
            "success": True,
            "recorded": True,
            "status": "PAYMENT_FAILED",
            "message": f"Payment failure recorded: {error_description}",
        })
    finally:
        db.close()


@app.route("/api/payment/status/<order_id>", methods=["GET"])
def api_payment_status(order_id: str):
    """Fetch order status by internal order ID."""
    db = get_db_session()
    try:
        order = db.query(Order).filter(Order.internal_order_id == order_id).first()
        if not order:
            return jsonify({"error": "Order not found."}), 404
        return jsonify({"order": order.to_dict()})
    finally:
        db.close()


@app.route("/api/webhooks/razorpay", methods=["POST"])
def api_razorpay_webhook():
    """Razorpay Webhook Handler with HMAC-SHA256 signature verification and idempotency."""
    signature = request.headers.get("X-Razorpay-Signature", "")
    raw_payload = request.get_data(as_text=True)

    # Signature verification
    if not razorpay_client.verify_webhook_signature(raw_payload, signature):
        audit_service.log_event(
            session_id="system_webhook",
            actor="RAZORPAY",
            action_type="PAYMENT_BLOCKED",
            description="Razorpay webhook signature verification failed or missing",
            status="BLOCKED",
            risk_level="HIGH",
        )
        return jsonify({"error": "Invalid webhook signature"}), 400

    data = request.get_json(silent=True) or {}
    event = data.get("event", "")
    payload = data.get("payload", {})

    if event in ("order.paid", "payment.captured"):
        payment_entity = payload.get("payment", {}).get("entity", {})
        order_entity = payload.get("order", {}).get("entity", {})
        razorpay_order_id = payment_entity.get("order_id") or order_entity.get("id", "")
        razorpay_payment_id = payment_entity.get("id", "")

        db = get_db_session()
        try:
            order = db.query(Order).filter(Order.razorpay_order_id == razorpay_order_id).first()
            if order:
                if order.status != "PAID":
                    order.status = "PAID"
                    order.razorpay_payment_id = razorpay_payment_id
                    db.commit()

                    # Atomic inventory reduction
                    cart_service.decrement_inventory_for_order(order.internal_order_id)

                    audit_service.log_event(
                        session_id=order.session_id,
                        actor="RAZORPAY",
                        action_type="RAZORPAY_TEST_PAYMENT_VERIFIED",
                        description=f"Razorpay webhook verified payment for order {order.internal_order_id}",
                        input_data={"event": event, "payment_id": razorpay_payment_id},
                        output_data={"status": "PAID"},
                        status="SUCCESS",
                        risk_level="HIGH",
                        entity_type="ORDER",
                        entity_id=order.internal_order_id,
                    )
        finally:
            db.close()

    elif event == "payment.failed":
        payment_entity = payload.get("payment", {}).get("entity", {})
        razorpay_order_id = payment_entity.get("order_id", "")
        db = get_db_session()
        try:
            order = db.query(Order).filter(Order.razorpay_order_id == razorpay_order_id).first()
            if order and order.status != "PAID":
                order.status = "PAYMENT_FAILED"
                db.commit()

                audit_service.log_event(
                    session_id=order.session_id,
                    actor="RAZORPAY",
                    action_type="PAYMENT_FAILED",
                    description=f"Razorpay webhook reported payment failure for order {order.internal_order_id}",
                    status="FAILED",
                    risk_level="HIGH",
                    entity_type="ORDER",
                    entity_id=order.internal_order_id,
                )
        finally:
            db.close()

    return jsonify({"status": "received", "event": event}), 200


# ─── Safety Demo Endpoint ───────────────────────────────────────────────────

@app.route("/api/demo/payment-mismatch", methods=["POST"])
def api_demo_payment_mismatch():
    """Controlled safety test demonstrating Payment Guard blocking an amount mismatch."""
    if not Config.ENABLE_SAFETY_DEMO:
        return jsonify({"error": "Safety demo endpoint is disabled in this environment."}), 403

    session_id = get_session_id()
    cart_total_info = cart_service.calculate_total(session_id)
    cart_total = cart_total_info["total"]

    if cart_total <= 0:
        return jsonify({"error": "Cart is empty. Add products first to test this safety demonstration."}), 400

    # Intentionally manipulate requested amount to simulate a tampering attack
    tampered_amount = round(cart_total + 2000.0, 2)

    guard_result = payment_guard.validate_payment(
        session_id=session_id,
        requested_amount=tampered_amount,
        currency="INR",
        customer_confirmed=True,
    )

    audit_service.log_event(
        session_id=session_id,
        actor="PAYMENT_GUARD",
        action_type="PAYMENT_BLOCKED",
        description=f"SAFETY TEST: Amount mismatch intercepted! Expected ₹{cart_total}, Attempted ₹{tampered_amount}",
        input_data={"cart_total": cart_total, "attempted_amount": tampered_amount},
        output_data={"blocked": not guard_result["approved"], "failed_checks": guard_result.get("failed_checks", [])},
        status="BLOCKED",
        risk_level="HIGH",
    )

    return jsonify({
        "blocked": True,
        "title": "PAYMENT BLOCKED — AMOUNT MISMATCH",
        "expected_amount": cart_total,
        "attempted_amount": tampered_amount,
        "difference": round(tampered_amount - cart_total, 2),
        "reason": f"Requested amount ₹{tampered_amount} does not match authoritative cart total ₹{cart_total}.",
        "failed_checks": guard_result.get("failed_checks", []),
        "checks": guard_result.get("checks", []),
        "message": "Payment Guard safely intercepted and blocked the tampered payment attempt.",
    })


@app.route("/api/dev/reset", methods=["POST"])
def api_dev_reset():
    """Development-only database reset and clean reseed. Disabled in production."""
    if Config.APP_ENV == "production":
        return jsonify({"error": "Reset is disabled in production environment."}), 403

    try:
        from database.models import Base
        from database.seed import seed_database
        from database.database import engine, SessionLocal

        SessionLocal.remove()
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        seed_database()

        # Clear in-memory agent sessions
        agent.clear_all_sessions()

        return jsonify({
            "success": True,
            "message": "Database cleanly reset and re-seeded. Merchant dashboard is now at 0 activity.",
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ─── Merchant Growth & Analytics API ────────────────────────────────────────

@app.route("/api/merchant/metrics", methods=["GET"])
def api_merchant_metrics():
    """Get real-time merchant KPIs calculated directly from SQLite."""
    metrics = merchant_service.get_metrics()
    return jsonify({"metrics": metrics})


@app.route("/api/merchant/funnel", methods=["GET"])
def api_merchant_funnel():
    """Get the full commerce conversion funnel with stage conversion rates."""
    funnel = merchant_service.get_funnel()
    return jsonify(funnel)


@app.route("/api/merchant/opportunities", methods=["GET"])
def api_merchant_opportunities():
    """Get automated data-driven growth opportunities."""
    opps = merchant_service.get_opportunities()
    return jsonify({"opportunities": opps, "count": len(opps)})


@app.route("/api/merchant/insights", methods=["POST"])
def api_merchant_insights():
    """Merchant AI Insights grounded strictly in database statistics."""
    data = request.get_json() or {}
    question = data.get("question", "").strip()
    insights = merchant_service.generate_merchant_insights(question)
    return jsonify(insights)


@app.route("/api/merchant/campaigns", methods=["GET", "POST"])
def api_merchant_campaigns():
    """List or create AI growth campaigns."""
    if request.method == "GET":
        campaigns = campaign_service.get_campaigns()
        return jsonify({"campaigns": campaigns, "count": len(campaigns)})

    data = request.get_json() or {}
    result = campaign_service.create_campaign(
        name=data.get("name", ""),
        goal=data.get("goal", ""),
        target_category=data.get("target_category", "Running Shoes"),
        offer_type=data.get("offer_type", "CROSS_SELL_BUNDLE"),
        discount_pct=data.get("discount_pct", 10.0),
        suggested_product_id=data.get("suggested_product_id"),
        reasoning=data.get("reasoning", ""),
        max_allowed_discount=data.get("max_allowed_discount", 15.0),
        session_id=get_session_id(),
    )
    if result.get("success"):
        return jsonify(result), 201
    return jsonify(result), 400


@app.route("/api/merchant/campaigns/<int:campaign_id>/status", methods=["POST"])
def api_merchant_campaign_status(campaign_id: int):
    """Update campaign status (DRAFT -> APPROVED -> ACTIVE -> PAUSED)."""
    data = request.get_json() or {}
    new_status = data.get("status", "")
    result = campaign_service.update_campaign_status(
        campaign_id=campaign_id,
        new_status=new_status,
        session_id=get_session_id(),
    )
    if result.get("success"):
        return jsonify(result)
    return jsonify(result), 400


@app.route("/api/merchant/orders", methods=["GET"])
def api_merchant_orders():
    """List recent persistent orders."""
    db = get_db_session()
    try:
        orders = db.query(Order).order_by(Order.created_at.desc()).limit(50).all()
        return jsonify({"orders": [o.to_dict() for o in orders]})
    finally:
        db.close()


@app.route("/api/merchant/export/orders", methods=["GET"])
def api_merchant_export_orders():
    """Download orders ledger as CSV."""
    csv_data = merchant_service.export_orders_csv()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=paypilot_orders_export.csv"},
    )


@app.route("/api/merchant/export/audit", methods=["GET"])
def api_merchant_export_audit():
    """Download audit trail as CSV."""
    csv_data = merchant_service.export_audit_csv()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=paypilot_audit_export.csv"},
    )


# ─── Audit Trail API ────────────────────────────────────────────────────────

@app.route("/api/audit", methods=["GET"])
def api_audit():
    """Get audit trail events and statistics with optional category filtering."""
    session_id = request.args.get("session_id")
    category = request.args.get("category", "all")
    limit = request.args.get("limit", 50, type=int)

    events = audit_service.get_events(session_id=session_id, limit=limit, category=category)
    stats = audit_service.get_stats(session_id=session_id)
    return jsonify({"events": events, "stats": stats})


# ─── Application Startup ───────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  PayPilot AI - Agentic Commerce & Revenue Growth Agent")
    print("=" * 60)

    agent_status = "[OK] Online" if agent.is_available else "[--] Offline (Gemini API key not set)"
    print(f"  AI Agent:      {agent_status}")
    print(f"  Payment Mode:  {razorpay_client.payment_mode.upper()}")
    print(f"  Gemini Model:  {Config.GEMINI_MODEL}")
    print(f"  Max Payment:   INR {Config.MAX_PAYMENT_AMOUNT_INR}")
    print(f"  Safety Demo:   {'Enabled' if Config.ENABLE_SAFETY_DEMO else 'Disabled'}")
    print("=" * 60)
    print("  Starting server at http://localhost:5000")
    print("=" * 60)

    app.run(debug=True, port=5000, use_reloader=False)
