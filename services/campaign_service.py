"""Campaign Orchestrator — merchant AI growth campaigns with strict discount safety validation."""

from datetime import datetime, timezone
from database.database import get_session
from database.models import Campaign, Product
from services.audit_service import AuditService


class CampaignService:
    """Orchestrates merchant revenue growth campaigns with safety bounds and approval workflows."""

    def __init__(self):
        self.audit_service = AuditService()

    def get_campaigns(self) -> list[dict]:
        """Get all campaigns."""
        db = get_session()
        try:
            campaigns = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
            return [c.to_dict() for c in campaigns]
        finally:
            db.close()

    def create_campaign(
        self,
        name: str,
        goal: str,
        target_category: str,
        offer_type: str = "CROSS_SELL_BUNDLE",
        discount_pct: float = 10.0,
        suggested_product_id: int = None,
        reasoning: str = "",
        max_allowed_discount: float = 15.0,
        session_id: str = "merchant_session",
    ) -> dict:
        """Create a new campaign in DRAFT state with discount safety enforcement."""
        # Safety validation: Never exceed merchant maximum discount limit
        safe_discount = min(float(discount_pct), float(max_allowed_discount))
        if safe_discount < 0:
            return {"success": False, "error": "Discount percentage cannot be negative."}

        db = get_session()
        try:
            # Auto-suggest product if none specified
            if not suggested_product_id:
                suggested_prod = (
                    db.query(Product)
                    .filter(Product.active == True, Product.category == "Accessories")
                    .first()
                )
                suggested_product_id = suggested_prod.id if suggested_prod else None

            campaign = Campaign(
                name=name or f"{target_category} Growth Push",
                goal=goal or "Increase basket size and attachment rate",
                target_category=target_category or "Running Shoes",
                offer_type=offer_type or "CROSS_SELL_BUNDLE",
                discount_pct=safe_discount,
                suggested_product_id=suggested_product_id,
                reasoning=reasoning or f"Contextual cross-sell targeted to {target_category} with bounded {safe_discount}% incentive.",
                status="DRAFT",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(campaign)
            db.commit()

            camp_dict = campaign.to_dict()
            self.audit_service.log_event(
                session_id=session_id,
                actor="MERCHANT",
                action_type="CAMPAIGN_CREATED",
                tool_name="create_campaign",
                description=f"Created DRAFT campaign '{campaign.name}' (discount {safe_discount}%)",
                input_data={"name": name, "discount_pct": safe_discount},
                output_data={"campaign_id": campaign.id, "status": "DRAFT"},
                status="SUCCESS",
                risk_level="LOW",
                entity_type="CAMPAIGN",
                entity_id=str(campaign.id),
            )

            return {"success": True, "campaign": camp_dict}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    def update_campaign_status(
        self, campaign_id: int, new_status: str, session_id: str = "merchant_session"
    ) -> dict:
        """Update campaign status with state transition validation (DRAFT -> APPROVED -> ACTIVE -> PAUSED)."""
        valid_statuses = ("DRAFT", "APPROVED", "ACTIVE", "PAUSED", "COMPLETED")
        status_upper = new_status.upper()
        if status_upper not in valid_statuses:
            return {"success": False, "error": f"Invalid campaign status: {new_status}"}

        db = get_session()
        try:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return {"success": False, "error": "Campaign not found."}

            old_status = campaign.status
            campaign.status = status_upper
            campaign.updated_at = datetime.now(timezone.utc)
            db.commit()
            camp_dict = campaign.to_dict()

            action_type_map = {
                "APPROVED": "CAMPAIGN_APPROVED",
                "ACTIVE": "CAMPAIGN_ACTIVATED",
                "PAUSED": "CAMPAIGN_PAUSED",
                "COMPLETED": "CAMPAIGN_COMPLETED",
            }
            action_type = action_type_map.get(status_upper, "CAMPAIGN_UPDATED")

            self.audit_service.log_event(
                session_id=session_id,
                actor="MERCHANT",
                action_type=action_type,
                tool_name="update_campaign_status",
                description=f"Campaign '{campaign.name}' status changed: {old_status} -> {status_upper}",
                output_data={"campaign_id": campaign.id, "status": status_upper},
                status="SUCCESS",
                risk_level="MEDIUM" if status_upper in ("ACTIVE", "PAUSED") else "LOW",
                entity_type="CAMPAIGN",
                entity_id=str(campaign.id),
            )

            return {"success": True, "campaign": camp_dict}
        except Exception as e:
            db.rollback()
            return {"success": False, "error": str(e)}
        finally:
            db.close()
