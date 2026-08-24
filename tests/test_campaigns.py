"""Tests for AI Growth Campaign Orchestrator and discount safety bounds."""

import sys
import os
import pytest
from database.database import init_db, get_session, engine
from database.models import Base, Campaign
from database.seed import seed_database
from services.campaign_service import CampaignService


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed_database()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def campaign_svc():
    return CampaignService()


class TestCampaignOrchestrator:
    """Test campaign creation, safety bounds, and lifecycle status changes."""

    def test_list_campaigns(self, campaign_svc):
        camps = campaign_svc.get_campaigns()
        assert len(camps) >= 1
        assert camps[0]["status"] == "DRAFT"

    def test_create_campaign_draft(self, campaign_svc):
        res = campaign_svc.create_campaign(
            name="Fitness Accessories Push",
            goal="Increase fitness tracker attachments",
            target_category="Fitness",
            offer_type="CROSS_SELL_BUNDLE",
            discount_pct=10.0,
            max_allowed_discount=15.0,
        )
        assert res["success"] is True
        assert res["campaign"]["status"] == "DRAFT"
        assert res["campaign"]["discount_pct"] == 10.0

    def test_discount_bound_enforced(self, campaign_svc):
        # Attempt 25% discount when max allowed is 15%
        res = campaign_svc.create_campaign(
            name="Excessive Discount Campaign",
            goal="High discount test",
            target_category="Running Shoes",
            discount_pct=25.0,
            max_allowed_discount=15.0,
        )
        assert res["success"] is True
        # Must be capped at 15.0%
        assert res["campaign"]["discount_pct"] == 15.0

    def test_campaign_status_transitions(self, campaign_svc):
        camps = campaign_svc.get_campaigns()
        camp_id = camps[0]["id"]

        # Activate
        res_active = campaign_svc.update_campaign_status(camp_id, "ACTIVE")
        assert res_active["success"] is True
        assert res_active["campaign"]["status"] == "ACTIVE"

        # Pause
        res_pause = campaign_svc.update_campaign_status(camp_id, "PAUSED")
        assert res_pause["success"] is True
        assert res_pause["campaign"]["status"] == "PAUSED"
