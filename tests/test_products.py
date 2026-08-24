"""Tests for product search, filtering, comparison, and recommendation explainability."""

import sys
import os
import pytest
from database.database import init_db, get_session, engine
from database.models import Base, Product
from database.seed import seed_database
from services.recommendation_service import RecommendationService


@pytest.fixture(autouse=True)
def setup_db():
    """Setup fresh isolated test database for each test."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def rec_service():
    return RecommendationService()


class TestProductSearchAndCompare:
    """Test catalog search, filtering, and side-by-side comparison."""

    def test_search_all_products(self, rec_service):
        results = rec_service.search_products()
        assert len(results) >= 15

    def test_search_by_keyword(self, rec_service):
        results = rec_service.search_products(query="running shoes")
        assert len(results) > 0
        assert any("running" in p["name"].lower() or "running" in p["category"].lower() for p in results)

    def test_search_by_category(self, rec_service):
        results = rec_service.search_products(category="Running Shoes")
        assert len(results) > 0
        for p in results:
            assert "Running Shoes" in p["category"]

    def test_search_by_price_filter(self, rec_service):
        results = rec_service.search_products(min_price=1000, max_price=3000)
        assert len(results) > 0
        for p in results:
            assert 1000 <= p["price"] <= 3000

    def test_search_by_rating_filter(self, rec_service):
        results = rec_service.search_products(min_rating=4.5)
        assert len(results) > 0
        for p in results:
            assert p["rating"] >= 4.5

    def test_search_sort_by_price_asc(self, rec_service):
        results = rec_service.search_products(sort_by="price_asc")
        prices = [p["price"] for p in results]
        assert prices == sorted(prices)

    def test_compare_products_success(self, rec_service):
        comparison = rec_service.compare_products([1, 3])
        assert "products" in comparison
        assert comparison["count"] == 2
        assert "summary" in comparison
        assert len(comparison["products"]) == 2

    def test_recommendation_scoring_breakdown(self, rec_service):
        recs = rec_service.recommend_products([1, 3, 5], customer_request="I need lightweight running shoes under 3000")
        assert len(recs) > 0
        top = recs[0]
        assert "recommendation_score" in top
        assert "explanation" in top
        assert "score_breakdown" in top
        breakdown = top["score_breakdown"]
        assert "budget_fit_pct" in breakdown
        assert "category_match_pct" in breakdown
        assert "preference_match_pct" in breakdown
        assert "rating_score_pct" in breakdown

    def test_cross_sell_products_mapping(self, rec_service):
        cross_sells = rec_service.get_cross_sell_products([1], limit=3)
        assert len(cross_sells) > 0
        # Complementary items should not include the source product itself
        for cs in cross_sells:
            assert cs["id"] != 1
            assert "pairing_rationale" in cs
