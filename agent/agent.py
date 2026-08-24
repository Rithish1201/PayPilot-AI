"""PayPilot AI Agent — Gemini-powered agentic commerce assistant with function calling, retry resilience, and memory."""

import json
import uuid
import traceback
from google import genai
from google.genai import types

from config import Config
from agent.prompts import SYSTEM_PROMPT
from agent.tools import TOOL_DECLARATIONS
from services.cart_service import CartService
from services.recommendation_service import RecommendationService
from services.audit_service import AuditService
from payments.payment_guard import PaymentGuard
from payments.razorpay_client import RazorpayClient
from database.database import get_session
from database.models import Order, Product


class PayPilotAgent:
    """AI agent that orchestrates customer shopping, recommendations, and checkout via tools."""

    def __init__(self):
        self.cart_service = CartService()
        self.recommendation_service = RecommendationService()
        self.audit_service = AuditService()
        self.payment_guard = PaymentGuard()
        self.razorpay_client = RazorpayClient()

        # Session state: conversation history & recently discussed product IDs
        self.conversations: dict[str, list] = {}
        self.session_context: dict[str, dict] = {}
        self.payment_confirmed: dict[str, bool] = {}

        # Initialize Gemini client
        self.client = None
        self.model_name = Config.GEMINI_MODEL
        if Config.is_gemini_configured():
            try:
                self.client = genai.Client(api_key=Config.GEMINI_API_KEY)
                print(f"[PayPilot] Gemini AI initialized with model: {self.model_name}")
            except Exception as e:
                print(f"[PayPilot] Gemini init failed: {e}")

    @property
    def is_available(self) -> bool:
        return self.client is not None

    def reset_session(self, session_id: str):
        """Reset conversation context for a session."""
        self.conversations.pop(session_id, None)
        self.session_context.pop(session_id, None)
        self.payment_confirmed.pop(session_id, None)

    def clear_all_sessions(self):
        """Clear all session memory."""
        self.conversations.clear()
        self.session_context.clear()
        self.payment_confirmed.clear()

    def _get_tools_config(self):
        """Build Gemini tools configuration from TOOL_DECLARATIONS."""
        function_declarations = []
        for tool_def in TOOL_DECLARATIONS:
            params_schema = tool_def.get("parameters", {})
            properties = {}
            for prop_name, prop_def in params_schema.get("properties", {}).items():
                prop_type = prop_def.get("type", "string").upper()
                if prop_type not in ("STRING", "INTEGER", "NUMBER", "BOOLEAN", "ARRAY", "OBJECT"):
                    prop_type = "STRING"

                schema_kwargs = {
                    "type": prop_type,
                    "description": prop_def.get("description", ""),
                }

                if prop_type == "ARRAY" and "items" in prop_def:
                    item_type = prop_def["items"].get("type", "string").upper()
                    schema_kwargs["items"] = types.Schema(type=item_type)

                properties[prop_name] = types.Schema(**schema_kwargs)

            func_decl = types.FunctionDeclaration(
                name=tool_def["name"],
                description=tool_def["description"],
                parameters=types.Schema(
                    type="OBJECT",
                    properties=properties,
                    required=params_schema.get("required", []),
                ) if properties else None,
            )
            function_declarations.append(func_decl)

        return types.Tool(function_declarations=function_declarations)

    def _execute_tool(self, tool_name: str, args: dict, session_id: str) -> dict:
        """Execute a tool call deterministically and update audit & session context."""
        ctx = self.session_context.setdefault(session_id, {"recent_products": [], "last_cross_sell": []})

        try:
            if tool_name == "search_products":
                result = self.recommendation_service.search_products(
                    query=args.get("query", ""),
                    category=args.get("category", ""),
                    min_price=args.get("min_price"),
                    max_price=args.get("max_price"),
                    min_rating=args.get("min_rating"),
                    in_stock_only=args.get("in_stock_only", False),
                )
                # Cache product IDs in session memory for pronoun/reference resolution
                ctx["recent_products"] = [p["id"] for p in result]

                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="PRODUCT_SEARCH",
                    tool_name=tool_name,
                    description=f"Searched catalog: query='{args.get('query', '')}', cat='{args.get('category', '')}', max_price={args.get('max_price', 'none')}",
                    input_data=args,
                    output_data={"found_count": len(result)},
                    risk_level="LOW",
                )
                return {"products": result, "count": len(result)}

            elif tool_name == "get_product":
                result = self.recommendation_service.get_product(args["product_id"])
                if result:
                    ctx["recent_products"] = [result["id"]]
                    return {"product": result}
                return {"error": "Product not found."}

            elif tool_name == "compare_products":
                p_ids = args.get("product_ids") or ctx.get("recent_products", [])[:3]
                result = self.recommendation_service.compare_products(p_ids)
                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="PRODUCT_COMPARISON",
                    tool_name=tool_name,
                    description=f"Compared {len(p_ids)} products: {p_ids}",
                    input_data={"product_ids": p_ids},
                    output_data={"count": result.get("count", 0)},
                    risk_level="LOW",
                )
                return result

            elif tool_name == "recommend_products":
                p_ids = args.get("product_ids") or ctx.get("recent_products", [])
                result = self.recommendation_service.recommend_products(
                    product_ids=p_ids,
                    customer_request=args.get("customer_request", ""),
                )
                ctx["recent_products"] = [p["id"] for p in result]

                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="PRODUCT_RECOMMENDATION",
                    tool_name=tool_name,
                    description=f"Generated explainable recommendation for {len(result)} items",
                    input_data=args,
                    output_data={"count": len(result), "top_recommendation": result[0]["name"] if result else None},
                    risk_level="LOW",
                )
                return {"recommendations": result}

            elif tool_name in ("get_cross_sell_recommendations", "get_cross_sell_products"):
                p_ids = args.get("product_ids") or ctx.get("recent_products", [])[:2]
                result = self.recommendation_service.get_cross_sell_products(
                    product_ids=p_ids,
                    limit=args.get("limit", 3),
                )
                ctx["last_cross_sell"] = [p["id"] for p in result]

                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="UPSELL_SUGGESTION",
                    tool_name=tool_name,
                    description=f"Cross-sell engine suggested {len(result)} complementary accessories",
                    input_data={"product_ids": p_ids},
                    output_data={"suggestions": [p["name"] for p in result]},
                    risk_level="LOW",
                )
                return {"cross_sell_products": result}

            elif tool_name == "get_cart":
                return self.cart_service.get_cart(session_id)

            elif tool_name == "add_to_cart":
                # Handle relative pronoun / index references if string passed
                p_id = args.get("product_id")
                if not p_id and ctx.get("recent_products"):
                    p_id = ctx["recent_products"][0]

                attribution = args.get("attribution", "AI_RECOMMENDED")
                if p_id in ctx.get("last_cross_sell", []):
                    attribution = "AI_CROSS_SELL"

                result = self.cart_service.add_to_cart(
                    session_id=session_id,
                    product_id=p_id,
                    quantity=args.get("quantity", 1),
                    attribution=attribution,
                )

                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="CART_UPDATED",
                    tool_name=tool_name,
                    description=f"Added item #{p_id} to cart (attribution: {attribution})",
                    input_data={"product_id": p_id, "quantity": args.get("quantity", 1), "attribution": attribution},
                    output_data=result,
                    status="SUCCESS" if result.get("success") else "FAILED",
                    risk_level="LOW",
                    entity_type="CART",
                    entity_id=str(p_id),
                )
                return result

            elif tool_name == "remove_from_cart":
                result = self.cart_service.remove_from_cart(
                    session_id=session_id,
                    product_id=args["product_id"],
                )
                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="CART_UPDATED",
                    tool_name=tool_name,
                    description=f"Removed product #{args['product_id']} from cart",
                    input_data=args,
                    output_data=result,
                    status="SUCCESS" if result.get("success") else "FAILED",
                    risk_level="LOW",
                    entity_type="CART",
                )
                return result

            elif tool_name == "update_cart_quantity":
                result = self.cart_service.update_quantity(
                    session_id=session_id,
                    product_id=args["product_id"],
                    quantity=args["quantity"],
                )
                return result

            elif tool_name == "calculate_cart_total":
                return self.cart_service.calculate_total(session_id)

            elif tool_name == "check_inventory":
                db = get_session()
                try:
                    product = db.get(Product, args["product_id"])
                    if product:
                        return {
                            "product_id": product.id,
                            "name": product.name,
                            "stock": product.stock,
                            "in_stock": product.stock > 0,
                        }
                    return {"error": "Product not found."}
                finally:
                    db.close()

            elif tool_name == "prepare_checkout":
                total_info = self.cart_service.calculate_total(session_id)
                self.audit_service.log_event(
                    session_id=session_id,
                    actor="AI_AGENT",
                    action_type="CHECKOUT_STARTED",
                    tool_name=tool_name,
                    description=f"Prepared checkout for {total_info['item_count']} items (₹{total_info['total']})",
                    output_data=total_info,
                    risk_level="MEDIUM",
                    entity_type="CART",
                )
                return {"cart": total_info, "ready_for_confirmation": True}

            elif tool_name == "create_payment_order":
                return self._handle_create_payment(session_id)

            elif tool_name == "get_payment_status":
                order_id = args.get("order_id", "")
                db = get_session()
                try:
                    order = db.query(Order).filter(Order.internal_order_id == order_id).first()
                    if order:
                        return order.to_dict()
                    return {"error": "Order not found."}
                finally:
                    db.close()

            else:
                return {"error": f"Unknown tool: {tool_name}"}

        except Exception as e:
            self.audit_service.log_event(
                session_id=session_id,
                actor="AI_AGENT",
                action_type="TOOL_ERROR",
                tool_name=tool_name,
                description=f"Tool error: {str(e)}",
                status="FAILED",
                risk_level="MEDIUM",
            )
            return {"error": f"Tool execution failed: {str(e)}"}

    def _handle_create_payment(self, session_id: str) -> dict:
        """Process payment creation under 14-point Payment Guard validation."""
        cart_total_result = self.cart_service.calculate_total(session_id)
        cart_total = cart_total_result["total"]

        if cart_total <= 0:
            self.audit_service.log_event(
                session_id=session_id,
                actor="PAYMENT_GUARD",
                action_type="PAYMENT_BLOCKED",
                tool_name="create_payment_order",
                description="Payment Guard blocked empty cart checkout",
                status="BLOCKED",
                risk_level="HIGH",
            )
            return {"success": False, "error": "Cart is empty. Add products before checkout."}

        # 14-point deterministic validation
        guard_result = self.payment_guard.validate_payment(
            session_id=session_id,
            requested_amount=cart_total,
            currency="INR",
            customer_confirmed=self.payment_confirmed.get(session_id, False),
        )

        self.audit_service.log_event(
            session_id=session_id,
            actor="PAYMENT_GUARD",
            action_type="PAYMENT_GUARD_CHECK",
            tool_name="payment_guard",
            description=f"14-Point Guard Check for ₹{cart_total}: {'APPROVED' if guard_result['approved'] else 'BLOCKED (' + guard_result.get('reason', '') + ')'}",
            input_data={"amount": cart_total},
            output_data={"approved": guard_result["approved"], "failed_checks": guard_result.get("failed_checks", [])},
            status="SUCCESS" if guard_result["approved"] else "BLOCKED",
            risk_level="HIGH",
        )

        if not guard_result["approved"]:
            return {
                "success": False,
                "blocked": True,
                "reason": guard_result.get("reason", "VALIDATION_FAILED"),
                "detail": guard_result.get("detail", "Validation failed"),
                "failed_checks": guard_result.get("failed_checks", []),
                "checks": guard_result.get("checks", []),
                "message": guard_result.get("message", "Payment blocked by Payment Guard."),
            }

        # Initiate Razorpay Test or Demo order
        internal_order_id = f"PP-{uuid.uuid4().hex[:12].upper()}"
        order_result = self.razorpay_client.create_order(
            amount_inr=cart_total,
            currency="INR",
            receipt=internal_order_id,
        )

        if not order_result.get("success"):
            self.audit_service.log_event(
                session_id=session_id,
                actor="SYSTEM",
                action_type="PAYMENT_FAILED",
                tool_name="create_payment_order",
                description=f"Order creation failed: {order_result.get('error', 'Unknown')}",
                status="FAILED",
                risk_level="HIGH",
            )
            return {
                "success": False,
                "error": order_result.get("error", "Failed to create payment order."),
            }

        # Create immutable Order snapshot with line items
        snapshot = self.cart_service.create_order_snapshot(
            session_id=session_id,
            internal_order_id=internal_order_id,
            razorpay_order_id=order_result.get("order_id", ""),
            payment_mode=order_result["mode"],
        )

        audit_action = "PAYMENT_ORDER_CREATED" if order_result["mode"] == "razorpay_test" else "DEMO_PAYMENT_STARTED"
        self.audit_service.log_event(
            session_id=session_id,
            actor="RAZORPAY" if order_result["mode"] == "razorpay_test" else "SYSTEM",
            action_type=audit_action,
            tool_name="create_payment_order",
            description=f"{'Razorpay Test' if order_result['mode'] == 'razorpay_test' else 'Demo'} order created: {order_result.get('order_id', '')} for ₹{cart_total}",
            input_data={"amount": cart_total},
            output_data={"order_id": order_result.get("order_id", ""), "mode": order_result["mode"]},
            status="SUCCESS",
            risk_level="HIGH",
            entity_type="ORDER",
            entity_id=internal_order_id,
        )

        # Reset session confirmation flag
        self.payment_confirmed[session_id] = False

        return {
            "success": True,
            "internal_order_id": internal_order_id,
            "razorpay_order_id": order_result.get("order_id", ""),
            "amount": cart_total,
            "amount_paise": int(round(cart_total * 100)),
            "currency": "INR",
            "mode": order_result["mode"],
            "razorpay_key_id": order_result.get("razorpay_key_id", ""),
            "message": f"Payment order created for ₹{cart_total}.",
        }

    def confirm_payment(self, session_id: str):
        """Record explicit customer payment approval."""
        self.payment_confirmed[session_id] = True
        self.audit_service.log_event(
            session_id=session_id,
            actor="USER",
            action_type="PAYMENT_CONFIRMATION_REQUESTED",
            tool_name="confirm_payment",
            description="Customer explicitly confirmed intent to proceed with payment",
            status="SUCCESS",
            risk_level="HIGH",
        )

    def _generate_with_retry(self, contents, tools_config, max_retries=3):
        """Generate content with retry and fallback for high demand/503 spikes."""
        import time
        models_to_try = [self.model_name]
        for fallback in ["gemini-2.5-flash", "gemini-3.6-flash"]:
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        last_err = None
        for model in models_to_try:
            for attempt in range(max_retries):
                try:
                    return self.client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_PROMPT,
                            tools=[tools_config],
                            temperature=0.7,
                        ),
                    )
                except Exception as e:
                    last_err = e
                    err_str = str(e)
                    if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                    else:
                        break
        raise last_err

    async def chat(self, session_id: str, user_message: str) -> dict:
        """Process a user message through the AI agent with tool calling and memory."""
        if not self.is_available:
            return {
                "response": "AI shopping assistant is temporarily offline. You can still browse products, add items to cart, and checkout seamlessly using the interface.",
                "tool_calls": [],
                "agent_trace": [],
                "error": "ai_unavailable",
            }

        self.audit_service.log_event(
            session_id=session_id,
            actor="USER",
            action_type="USER_REQUEST",
            tool_name="chat",
            description=f"Customer: {user_message[:200]}",
            risk_level="LOW",
        )

        if session_id not in self.conversations:
            self.conversations[session_id] = []

        # Check for affirmative payment confirmation
        confirm_tokens = {"yes", "proceed", "go ahead", "confirm", "pay", "do it", "sure", "okay", "ok", "yep", "yeah", "yes proceed"}
        msg_norm = user_message.strip().lower().rstrip(".,!?")
        if msg_norm in confirm_tokens:
            self.confirm_payment(session_id)

        history = list(self.conversations[session_id])
        history.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

        tool_calls_log = []
        agent_trace = []
        payment_order = None

        try:
            tools = self._get_tools_config()
            max_iterations = 10
            iteration = 0

            while iteration < max_iterations:
                iteration += 1

                response = self._generate_with_retry(
                    contents=history,
                    tools_config=tools,
                )

                has_function_calls = False
                if response.candidates and response.candidates[0].content.parts:
                    for part in response.candidates[0].content.parts:
                        if part.function_call:
                            has_function_calls = True
                            break

                if not has_function_calls:
                    history.append(response.candidates[0].content)
                    break

                model_content = response.candidates[0].content
                history.append(model_content)

                function_response_parts = []
                for part in model_content.parts:
                    if part.function_call:
                        fc = part.function_call
                        tool_name = fc.name
                        tool_args = dict(fc.args) if fc.args else {}

                        result = self._execute_tool(tool_name, tool_args, session_id)
                        summary = _summarize_result(result)

                        tool_calls_log.append({
                            "tool": tool_name,
                            "args": tool_args,
                            "result_summary": summary,
                        })

                        agent_trace.append({
                            "intent": _classify_intent(tool_name),
                            "tool": tool_name,
                            "params": tool_args,
                            "summary": summary,
                        })

                        if tool_name == "create_payment_order" and result.get("success"):
                            payment_order = result

                        function_response_parts.append(
                            types.Part.from_function_response(
                                name=tool_name,
                                response=result,
                            )
                        )

                history.append(types.Content(role="user", parts=function_response_parts))

            text_response = ""
            if response.candidates and response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if part.text:
                        text_response += part.text

            if not text_response:
                text_response = "I processed your request. How else can I assist you with your fitness gear today?"

            self.conversations[session_id] = history[-24:]

            result_payload = {
                "response": text_response,
                "tool_calls": tool_calls_log,
                "agent_trace": agent_trace,
            }
            if payment_order:
                result_payload["payment_order"] = payment_order

            return result_payload

        except Exception as e:
            err_str = str(e)
            print(f"[PayPilot] Agent execution error: {err_str}")
            traceback.print_exc()
            self.audit_service.log_event(
                session_id=session_id,
                actor="AI_AGENT",
                action_type="AGENT_ERROR",
                tool_name="chat",
                description=f"Agent error: {err_str[:200]}",
                status="FAILED",
                risk_level="MEDIUM",
            )
            return {
                "response": "I encountered an issue processing your request. Please browse products directly or try again in a moment.",
                "tool_calls": tool_calls_log,
                "agent_trace": agent_trace,
                "error": "agent_error",
            }


def _classify_intent(tool_name: str) -> str:
    """Classify high-level intent category for agent trace view."""
    if "search" in tool_name or "get_product" in tool_name:
        return "Product Discovery"
    if "compare" in tool_name:
        return "Product Comparison"
    if "recommend" in tool_name or "cross_sell" in tool_name:
        return "AI Recommendation & Cross-Sell"
    if "cart" in tool_name:
        return "Cart Operation"
    if "checkout" in tool_name or "payment" in tool_name:
        return "Checkout & Payment Verification"
    if "inventory" in tool_name:
        return "Inventory Check"
    return "Assistance"


def _summarize_result(result: dict) -> str:
    """Format safe summary of tool outcome."""
    if not isinstance(result, dict):
        return str(result)[:100]
    if "error" in result:
        return f"Error: {result['error']}"
    if "products" in result:
        return f"Found {result.get('count', len(result['products']))} items"
    if "recommendations" in result:
        return f"Ranked {len(result['recommendations'])} recommendations"
    if "cross_sell_products" in result:
        return f"Suggested {len(result['cross_sell_products'])} complementary items"
    if "success" in result:
        return result.get("message", "Operation successful")
    if "items" in result:
        return f"Cart: {result.get('item_count', 0)} item(s) (₹{result.get('total', 0)})"
    return str(result)[:100]
