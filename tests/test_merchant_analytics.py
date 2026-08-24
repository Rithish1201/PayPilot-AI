"""Tests for Merchant Analytics, Funnel Calculations, and AI Revenue Attribution."""

import sys
import os
import pytest
from database.database import init_db, get_session, engine
from database.models import Base, Product, Order, OrderItem, AuditLog
from database.seed import seed_database
from services.merchant_service import MerchantService


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def merchant():
    return MerchantService()


class TestMerchantAnalytics:
    """Test data-driven merchant KPI calculations and funnel metrics."""

    def test_initial_metrics_zero_or_real(self, merchant):
        metrics = merchant.get_metrics()
        assert "total_conversations" in metrics
        assert "total_test_revenue" in metrics
        assert "ai_attributed_revenue" in metrics
        assert "cross_sell_revenue" in metrics
        assert "average_order_value" in metrics
        assert metrics["total_test_revenue"] == 0.0

    def test_metrics_after_paid_order_with_attribution(self, merchant):
        db = get_session()
        order = Order(
            internal_order_id="PP-TEST-ORDER-001",
            amount=3298.0,
            currency="INR",
            status="PAID",
            payment_mode="test",
            session_id="session_test_123",
        )
        db.add(order)
        db.flush()

        item1 = OrderItem(
            order_id=order.id,
            product_id=1,
            product_name="Sprint Pro Running Shoes",
            quantity=1,
            unit_price=2799.0,
            line_total=2799.0,
            attribution="AI_RECOMMENDED",
        )
        item2 = OrderItem(
            order_id=order.id,
            product_id=5,
            product_name="Performance Running Socks",
            quantity=1,
            unit_price=499.0,
            line_total=499.0,
            attribution="AI_CROSS_SELL",
        )
        db.add(item1)
        db.add(item2)
        db.commit()
        db.close()

        metrics = merchant.get_metrics()
        assert metrics["verified_test_orders"] == 1
        assert metrics["total_test_revenue"] == 3298.0
        assert metrics["ai_attributed_revenue"] == 3298.0  # 2799 + 499
        assert metrics["cross_sell_revenue"] == 499.0
        assert metrics["average_order_value"] == 3298.0

    def test_funnel_calculation(self, merchant):
        funnel = merchant.get_funnel()
        assert "stages" in funnel
        assert len(funnel["stages"]) == 6
        assert "overall_conversion_rate" in funnel
        stage_names = [s["stage"] for s in funnel["stages"]]
        assert "Conversations" in stage_names
        assert "Payment Verified" in stage_names

    def test_opportunities_engine(self, merchant):
        opps = merchant.get_opportunities()
        assert isinstance(opps, list)
        assert len(opps) > 0

    def test_csv_export_orders(self, merchant):
        csv_str = merchant.export_orders_csv()
        assert "Internal Order ID" in csv_str
        assert "Amount (INR)" in csv_str

    def test_csv_export_audit(self, merchant):
        csv_str = merchant.export_audit_csv()
        assert "Timestamp (UTC)" in csv_str
        assert "Action Type" in csv_str
