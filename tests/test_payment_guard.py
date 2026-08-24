"""Tests for 14-Point Payment Guard — deterministic financial safety validations."""

import sys
import os
import pytest
from database.database import init_db, get_session, engine
from database.models import Base, Product, CartItem
from database.seed import seed_database
from services.cart_service import CartService
from payments.payment_guard import PaymentGuard

TEST_SESSION = "test_session_guard"


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def guard():
    return PaymentGuard()


@pytest.fixture
def cart():
    return CartService()


def populate_cart(cart_service):
    """Helper: Add Sprint Pro (₹2799) + Performance Socks (₹499) = ₹3298."""
    cart_service.add_to_cart(TEST_SESSION, product_id=1, quantity=1)
    cart_service.add_to_cart(TEST_SESSION, product_id=5, quantity=1)
    return 3298.0


class TestPaymentGuard14Points:
    """Test 14-point Payment Guard safety validation checks."""

    def test_valid_approved_payment(self, guard, cart):
        total = populate_cart(cart)
        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=total,
            currency="INR",
            customer_confirmed=True,
        )
        assert res["approved"] is True
        assert len(res["checks"]) == 14
        assert res["calculated_amount"] == 3298.0

    def test_amount_mismatch_blocked(self, guard, cart):
        populate_cart(cart)
        # Attempt tampered ₹5298 instead of actual ₹3298
        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=5298.0,
            currency="INR",
            customer_confirmed=True,
        )
        assert res["approved"] is False
        assert "AMOUNT_MATCH" in res["reason"] or "Amount Match" in res["failed_checks"]

    def test_missing_customer_approval_blocked(self, guard, cart):
        total = populate_cart(cart)
        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=total,
            currency="INR",
            customer_confirmed=False,  # Not confirmed
        )
        assert res["approved"] is False
        assert "Customer Confirmation" in res["failed_checks"]

    def test_empty_cart_blocked(self, guard):
        res = guard.validate_payment(
            session_id="nonexistent_empty_session",
            requested_amount=1000.0,
            currency="INR",
            customer_confirmed=True,
        )
        assert res["approved"] is False
        assert "Cart Items Present" in res["failed_checks"]

    def test_currency_mismatch_blocked(self, guard, cart):
        total = populate_cart(cart)
        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=total,
            currency="USD",  # Non-INR currency
            customer_confirmed=True,
        )
        assert res["approved"] is False
        assert "Currency Validation" in res["failed_checks"]

    def test_safety_limit_exceeded_blocked(self, guard, cart):
        populate_cart(cart)
        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=150000.0,  # Exceeds max 100k limit
            currency="INR",
            customer_confirmed=True,
        )
        assert res["approved"] is False
        assert "Safety Limit Compliance" in res["failed_checks"]

    def test_inactive_product_blocked(self, guard, cart):
        populate_cart(cart)
        db = get_session()
        p = db.get(Product, 1)
        p.active = False
        db.commit()
        db.close()

        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=3298.0,
            currency="INR",
            customer_confirmed=True,
        )
        assert res["approved"] is False
        assert "Product Status Active" in res["failed_checks"]

    def test_price_tampering_blocked(self, guard, cart):
        populate_cart(cart)
        # Change catalog price after item was added to cart
        db = get_session()
        p = db.get(Product, 1)
        p.price = 1599.0
        db.commit()
        db.close()

        res = guard.validate_payment(
            session_id=TEST_SESSION,
            requested_amount=3298.0,
            currency="INR",
            customer_confirmed=True,
        )
        assert res["approved"] is False
        assert "Price Integrity" in res["failed_checks"]
