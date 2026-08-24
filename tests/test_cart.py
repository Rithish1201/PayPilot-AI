"""Tests for cart service, price locking, and attribution tracking."""

import sys
import os
import pytest
from database.database import init_db, get_session, engine
from database.models import Base, Product
from database.seed import seed_database
from services.cart_service import CartService

TEST_SESSION = "test_session_cart"


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def cart():
    return CartService()


class TestCartService:
    """Test cart CRUD, calculations, and attribution."""

    def test_empty_cart(self, cart):
        res = cart.get_cart(TEST_SESSION)
        assert res["item_count"] == 0
        assert res["total"] == 0.0

    def test_add_to_cart_with_attribution(self, cart):
        res = cart.add_to_cart(TEST_SESSION, product_id=1, quantity=1, attribution="AI_RECOMMENDED")
        assert res["success"] is True
        assert res["attribution"] == "AI_RECOMMENDED"

        cart_data = cart.get_cart(TEST_SESSION)
        assert cart_data["item_count"] == 1
        assert cart_data["items"][0]["attribution"] == "AI_RECOMMENDED"

    def test_add_cross_sell_item(self, cart):
        cart.add_to_cart(TEST_SESSION, product_id=1, quantity=1, attribution="DIRECT")
        cart.add_to_cart(TEST_SESSION, product_id=5, quantity=1, attribution="AI_CROSS_SELL")

        cart_data = cart.get_cart(TEST_SESSION)
        assert cart_data["item_count"] == 2
        assert cart_data["total"] == 3298.0  # 2799 + 499

    def test_update_quantity_and_remove(self, cart):
        cart.add_to_cart(TEST_SESSION, product_id=1, quantity=1)
        cart.update_quantity(TEST_SESSION, product_id=1, quantity=3)

        cart_data = cart.get_cart(TEST_SESSION)
        assert cart_data["items"][0]["quantity"] == 3

        cart.remove_from_cart(TEST_SESSION, product_id=1)
        cart_after = cart.get_cart(TEST_SESSION)
        assert cart_after["item_count"] == 0

    def test_invalid_quantity_rejected(self, cart):
        res_zero = cart.add_to_cart(TEST_SESSION, product_id=1, quantity=0)
        assert res_zero["success"] is False

        res_neg = cart.add_to_cart(TEST_SESSION, product_id=1, quantity=-2)
        assert res_neg["success"] is False

    def test_insufficient_stock_rejected(self, cart):
        res = cart.add_to_cart(TEST_SESSION, product_id=1, quantity=1000)
        assert res["success"] is False
        assert "stock" in res["error"].lower()

    def test_clear_cart(self, cart):
        cart.add_to_cart(TEST_SESSION, product_id=1, quantity=1)
        cart.add_to_cart(TEST_SESSION, product_id=5, quantity=1)
        cart.clear_cart(TEST_SESSION)

        cart_data = cart.get_cart(TEST_SESSION)
        assert cart_data["item_count"] == 0
