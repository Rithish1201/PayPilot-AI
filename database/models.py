"""SQLAlchemy models for PayPilot AI."""

from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy declarative models."""
    pass


class Product(Base):
    """Product catalog."""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    stock = Column(Integer, nullable=False, default=0)
    tags = Column(String(500), default="")
    rating = Column(Float, default=0.0)
    rating_count = Column(Integer, default=50)
    image_url = Column(String(500), default="")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "price": self.price,
            "stock": self.stock,
            "tags": [t.strip() for t in self.tags.split(",") if t.strip()] if self.tags else [],
            "rating": self.rating,
            "rating_count": self.rating_count,
            "image_url": self.image_url,
            "active": self.active,
        }


class CartItem(Base):
    """Shopping cart items."""
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(100), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    price_at_addition = Column(Float, nullable=False)
    attribution = Column(String(50), default="DIRECT")  # DIRECT, AI_RECOMMENDED, AI_CROSS_SELL, MANUAL_BROWSE
    added_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    product = relationship("Product")

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "price_at_addition": self.price_at_addition,
            "attribution": self.attribution or "DIRECT",
            "added_at": self.added_at.isoformat() if self.added_at else None,
            "product": self.product.to_dict() if self.product else None,
        }


class Order(Base):
    """Persistent orders with full lifecycle states."""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    internal_order_id = Column(String(100), unique=True, nullable=False, index=True)
    razorpay_order_id = Column(String(100), default="")
    razorpay_payment_id = Column(String(100), default="")
    razorpay_signature = Column(String(200), default="")
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="INR")
    status = Column(String(50), default="CHECKOUT_PENDING")  # CART, CHECKOUT_PENDING, PAYMENT_ORDER_CREATED, PAYMENT_PENDING, PAID, PAYMENT_FAILED, CANCELLED, BLOCKED
    payment_mode = Column(String(20), default="demo")  # test, demo
    session_id = Column(String(100), nullable=False, index=True)
    inventory_decremented = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "internal_order_id": self.internal_order_id,
            "razorpay_order_id": self.razorpay_order_id,
            "razorpay_payment_id": self.razorpay_payment_id,
            "amount": self.amount,
            "currency": self.currency,
            "status": self.status,
            "payment_mode": self.payment_mode,
            "session_id": self.session_id,
            "inventory_decremented": self.inventory_decremented,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "items": [item.to_dict() for item in self.items] if self.items else [],
        }


class OrderItem(Base):
    """Immutable snapshot of order items upon checkout creation."""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, nullable=False)
    product_name = Column(String(200), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)
    attribution = Column(String(50), default="DIRECT")  # DIRECT, AI_RECOMMENDED, AI_CROSS_SELL, MANUAL_BROWSE

    order = relationship("Order", back_populates="items")

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "line_total": self.line_total,
            "attribution": self.attribution,
        }


class AuditLog(Base):
    """Audit trail for all agent, user, guard, razorpay and merchant actions."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    session_id = Column(String(100), nullable=False, index=True)
    actor = Column(String(50), default="SYSTEM")  # USER, AI_AGENT, SYSTEM, PAYMENT_GUARD, RAZORPAY, MERCHANT
    action_type = Column(String(100), nullable=False, index=True)
    tool_name = Column(String(100), default="")
    description = Column(Text, default="")
    input_data = Column(Text, default="")
    output_data = Column(Text, default="")
    status = Column(String(50), default="SUCCESS")  # SUCCESS, FAILED, BLOCKED, PENDING
    risk_level = Column(String(20), default="LOW")  # LOW, MEDIUM, HIGH
    entity_type = Column(String(50), default="")  # PRODUCT, CART, ORDER, CAMPAIGN
    entity_id = Column(String(100), default="")

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "session_id": self.session_id,
            "actor": self.actor or "SYSTEM",
            "action_type": self.action_type,
            "tool_name": self.tool_name,
            "description": self.description,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "status": self.status,
            "risk_level": self.risk_level,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
        }


class Campaign(Base):
    """AI Growth Campaign orchestrator records."""
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    goal = Column(String(200), nullable=False)
    target_category = Column(String(100), nullable=False)
    offer_type = Column(String(100), default="DISCOUNT")
    discount_pct = Column(Float, default=0.0)
    suggested_product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    reasoning = Column(Text, default="")
    status = Column(String(50), default="DRAFT")  # DRAFT, APPROVED, ACTIVE, PAUSED, COMPLETED
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    suggested_product = relationship("Product", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "goal": self.goal,
            "target_category": self.target_category,
            "offer_type": self.offer_type,
            "discount_pct": self.discount_pct,
            "suggested_product_id": self.suggested_product_id,
            "suggested_product_name": self.suggested_product.name if self.suggested_product else None,
            "reasoning": self.reasoning,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ConversationSession(Base):
    """Customer anonymous session registry."""
    __tablename__ = "conversation_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(100), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_active_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    is_active = Column(Boolean, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_active_at": self.last_active_at.isoformat() if self.last_active_at else None,
            "is_active": self.is_active,
        }
