"""Cart service — server-side cart management, order snapshotting, and atomic inventory management."""

from datetime import datetime, timezone
from database.database import get_session
from database.models import Product, CartItem, Order, OrderItem


class CartService:
    """Manages shopping cart operations, immutable order snapshots, and stock lifecycle."""

    def get_cart(self, session_id: str) -> dict:
        """Get all cart items for a session with authoritative pricing."""
        db = get_session()
        try:
            items = (
                db.query(CartItem)
                .filter(CartItem.session_id == session_id)
                .all()
            )
            cart_items = []
            subtotal = 0.0
            for item in items:
                product = db.get(Product, item.product_id)
                if product:
                    item_total = round(item.price_at_addition * item.quantity, 2)
                    subtotal += item_total
                    cart_items.append({
                        "id": item.id,
                        "product_id": item.product_id,
                        "name": product.name,
                        "price": item.price_at_addition,
                        "current_price": product.price,
                        "quantity": item.quantity,
                        "stock": product.stock,
                        "attribution": item.attribution or "DIRECT",
                        "item_total": round(item_total, 2),
                    })

            return {
                "items": cart_items,
                "item_count": sum(i["quantity"] for i in cart_items),
                "total": round(subtotal, 2),
                "session_id": session_id,
            }
        finally:
            db.close()

    def add_to_cart(
        self, session_id: str, product_id: int, quantity: int = 1, attribution: str = "DIRECT"
    ) -> dict:
        """Add a product to cart. Price is locked from DB at addition time."""
        if quantity < 1:
            return {"success": False, "error": "Quantity must be at least 1."}

        db = get_session()
        try:
            product = db.get(Product, product_id)
            if not product:
                return {"success": False, "error": "Product not found."}
            if not product.active:
                return {"success": False, "error": f"{product.name} is currently unavailable."}
            if product.stock < quantity:
                return {"success": False, "error": f"Insufficient stock for {product.name}. Available: {product.stock}."}

            # Normalize attribution
            valid_attr = ("DIRECT", "AI_RECOMMENDED", "AI_CROSS_SELL", "MANUAL_BROWSE")
            item_attr = attribution if attribution in valid_attr else "DIRECT"

            # Check if already in cart
            existing = (
                db.query(CartItem)
                .filter(
                    CartItem.session_id == session_id,
                    CartItem.product_id == product_id,
                )
                .first()
            )

            if existing:
                new_qty = existing.quantity + quantity
                if new_qty > product.stock:
                    return {
                        "success": False,
                        "error": f"Cannot add more. In stock: {product.stock}, already in cart: {existing.quantity}.",
                    }
                existing.quantity = new_qty
                if item_attr != "DIRECT":
                    existing.attribution = item_attr
                db.commit()
                return {
                    "success": True,
                    "message": f"Updated {product.name} quantity to {new_qty} in cart.",
                    "product_id": product.id,
                    "product_name": product.name,
                    "quantity": new_qty,
                    "price": product.price,
                    "attribution": existing.attribution,
                }
            else:
                cart_item = CartItem(
                    session_id=session_id,
                    product_id=product_id,
                    quantity=quantity,
                    price_at_addition=product.price,
                    attribution=item_attr,
                    added_at=datetime.now(timezone.utc),
                )
                db.add(cart_item)
                db.commit()
                return {
                    "success": True,
                    "message": f"Added {product.name} (x{quantity}) to cart at ₹{product.price}.",
                    "product_id": product.id,
                    "product_name": product.name,
                    "quantity": quantity,
                    "price": product.price,
                    "attribution": item_attr,
                }
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    def remove_from_cart(self, session_id: str, product_id: int) -> dict:
        """Remove a product from cart."""
        db = get_session()
        try:
            item = (
                db.query(CartItem)
                .filter(
                    CartItem.session_id == session_id,
                    CartItem.product_id == product_id,
                )
                .first()
            )
            if not item:
                return {"success": False, "error": "Product not found in cart."}

            product_name = item.product.name if item.product else f"Product #{product_id}"
            db.delete(item)
            db.commit()
            return {"success": True, "message": f"Removed {product_name} from cart."}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    def update_quantity(self, session_id: str, product_id: int, quantity: int) -> dict:
        """Update quantity of a cart item."""
        if quantity < 1:
            return self.remove_from_cart(session_id, product_id)

        db = get_session()
        try:
            item = (
                db.query(CartItem)
                .filter(
                    CartItem.session_id == session_id,
                    CartItem.product_id == product_id,
                )
                .first()
            )
            if not item:
                return {"success": False, "error": "Product not found in cart."}

            product = db.get(Product, product_id)
            if product and quantity > product.stock:
                return {"success": False, "error": f"Insufficient stock. Available: {product.stock}."}

            item.quantity = quantity
            db.commit()
            product_name = product.name if product else f"Product #{product_id}"
            return {"success": True, "message": f"Updated {product_name} quantity to {quantity}."}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    def calculate_total(self, session_id: str) -> dict:
        """Calculate authoritative cart total from server-side data."""
        db = get_session()
        try:
            items = (
                db.query(CartItem)
                .filter(CartItem.session_id == session_id)
                .all()
            )
            if not items:
                return {"total": 0.0, "item_count": 0, "items": []}

            total = 0.0
            item_details = []
            for item in items:
                product = db.get(Product, item.product_id)
                if product:
                    line_total = round(product.price * item.quantity, 2)
                    total += line_total
                    item_details.append({
                        "product_id": product.id,
                        "name": product.name,
                        "price": product.price,
                        "quantity": item.quantity,
                        "attribution": item.attribution or "DIRECT",
                        "line_total": round(line_total, 2),
                    })

            return {
                "total": round(total, 2),
                "item_count": sum(i["quantity"] for i in item_details),
                "items": item_details,
            }
        finally:
            db.close()

    def create_order_snapshot(
        self, session_id: str, internal_order_id: str, razorpay_order_id: str = "", payment_mode: str = "demo"
    ) -> dict:
        """Create an immutable server-side order snapshot from current cart."""
        db = get_session()
        try:
            cart_data = self.calculate_total(session_id)
            if cart_data["item_count"] == 0 or cart_data["total"] <= 0:
                return {"success": False, "error": "Cannot create order from empty cart."}

            # Check if order already exists
            existing = db.query(Order).filter(Order.internal_order_id == internal_order_id).first()
            if existing:
                return {"success": True, "order": existing.to_dict()}

            order = Order(
                internal_order_id=internal_order_id,
                razorpay_order_id=razorpay_order_id,
                amount=cart_data["total"],
                currency="INR",
                status="PAYMENT_ORDER_CREATED",
                payment_mode=payment_mode,
                session_id=session_id,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(order)
            db.flush()

            for item in cart_data["items"]:
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=item["product_id"],
                    product_name=item["name"],
                    quantity=item["quantity"],
                    unit_price=item["price"],
                    line_total=item["line_total"],
                    attribution=item.get("attribution", "DIRECT"),
                )
                db.add(order_item)

            db.commit()
            return {"success": True, "order": order.to_dict()}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    def decrement_inventory_for_order(self, internal_order_id: str) -> dict:
        """Atomically reduce stock for all items in a verified paid order."""
        db = get_session()
        try:
            order = db.query(Order).filter(Order.internal_order_id == internal_order_id).first()
            if not order:
                return {"success": False, "error": "Order not found."}

            if order.status != "PAID":
                return {"success": False, "error": f"Cannot decrement inventory for order in status {order.status}."}

            if getattr(order, "inventory_decremented", False):
                return {"success": True, "message": "Inventory already decremented for this order.", "updated_items": []}

            updated_items = []
            for item in order.items:
                product = db.get(Product, item.product_id)
                if product:
                    if product.stock < item.quantity:
                        db.rollback()
                        return {
                            "success": False,
                            "error": f"Stock conflict: {product.name} only has {product.stock} available.",
                        }
                    product.stock = max(0, product.stock - item.quantity)
                    updated_items.append({
                        "product_id": product.id,
                        "name": product.name,
                        "new_stock": product.stock,
                    })

            order.inventory_decremented = True
            db.commit()
            return {"success": True, "updated_items": updated_items}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    def clear_cart(self, session_id: str) -> dict:
        """Clear all items from cart for a given session."""
        db = get_session()
        try:
            db.query(CartItem).filter(CartItem.session_id == session_id).delete()
            db.commit()
            return {"success": True, "message": "Cart cleared."}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()
