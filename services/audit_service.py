"""Audit service — records all system, agent, guard, payment, and merchant actions."""

import json
from datetime import datetime, timezone
from database.database import get_session
from database.models import AuditLog


class AuditService:
    """Records and retrieves audit events with actor attribution and risk classification."""

    def log_event(
        self,
        session_id: str,
        action_type: str,
        tool_name: str = "",
        description: str = "",
        actor: str = "SYSTEM",
        input_data: dict = None,
        output_data: dict = None,
        status: str = "SUCCESS",
        risk_level: str = "LOW",
        entity_type: str = "",
        entity_id: str = "",
    ) -> dict:
        """Record an immutable audit event."""
        db = get_session()
        try:
            log = AuditLog(
                timestamp=datetime.now(timezone.utc),
                session_id=session_id,
                actor=actor,
                action_type=action_type,
                tool_name=tool_name,
                description=description,
                input_data=json.dumps(input_data) if isinstance(input_data, dict) else str(input_data or ""),
                output_data=json.dumps(output_data) if isinstance(output_data, dict) else str(output_data or ""),
                status=status,
                risk_level=risk_level,
                entity_type=entity_type,
                entity_id=str(entity_id) if entity_id else "",
            )
            db.add(log)
            db.commit()
            return log.to_dict()
        except Exception as e:
            db.rollback()
            return {"error": str(e)}
        finally:
            db.close()

    def get_events(self, session_id: str = None, limit: int = 100, category: str = "all") -> list[dict]:
        """Get audit events with optional session and category filters."""
        db = get_session()
        try:
            q = db.query(AuditLog)
            if session_id:
                q = q.filter(AuditLog.session_id == session_id)

            # Category filter mapping
            if category == "ai":
                q = q.filter(AuditLog.action_type.in_([
                    "USER_REQUEST", "PRODUCT_SEARCH", "PRODUCT_RECOMMENDATION", "PRODUCT_COMPARISON", "UPSELL_SUGGESTION"
                ]))
            elif category == "cart":
                q = q.filter(AuditLog.action_type.in_(["CART_UPDATED", "CART_CLEARED"]))
            elif category == "payment":
                q = q.filter(AuditLog.action_type.in_([
                    "CHECKOUT_STARTED", "PAYMENT_ORDER_CREATED", "RAZORPAY_TEST_PAYMENT_VERIFIED",
                    "DEMO_PAYMENT_STARTED", "DEMO_PAYMENT_COMPLETED", "PAYMENT_FAILED", "RAZORPAY_PAYMENT_FAILED",
                    "PAYMENT_VERIFICATION_FAILED", "PAYMENT_VERIFIED"
                ]))
            elif category == "safety":
                q = q.filter(AuditLog.action_type.in_(["PAYMENT_GUARD_CHECK", "PAYMENT_BLOCKED"]))
            elif category == "campaign":
                q = q.filter(AuditLog.action_type.like("CAMPAIGN_%"))
            elif category == "merchant":
                q = q.filter(AuditLog.actor == "MERCHANT")

            events = q.order_by(AuditLog.timestamp.desc()).limit(limit).all()
            return [e.to_dict() for e in events]
        finally:
            db.close()

    def get_stats(self, session_id: str = None) -> dict:
        """Get high-level audit summary stats."""
        db = get_session()
        try:
            q = db.query(AuditLog)
            if session_id:
                q = q.filter(AuditLog.session_id == session_id)

            events = q.all()
            total = len(events)
            successful = sum(1 for e in events if e.status == "SUCCESS")
            blocked = sum(1 for e in events if e.status == "BLOCKED")
            failed = sum(1 for e in events if e.status == "FAILED")

            return {
                "total_events": total,
                "successful": successful,
                "blocked": blocked,
                "failed": failed,
            }
        finally:
            db.close()
