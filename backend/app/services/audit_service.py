"""Audit logging service for safety decisions, confirmations, and order events."""

import logging

from sqlalchemy.orm import Session

from app.core.logging import correlation_id_ctx
from app.repositories.audit_repo import AuditRepository

logger = logging.getLogger(__name__)


class AuditService:
    def __init__(self, db: Session) -> None:
        self.repo = AuditRepository(db)

    def record(
        self,
        *,
        user_id: str | None,
        event_type: str,
        resource_type: str = "",
        resource_id: str = "",
        decision: dict | None = None,
        ip_address: str | None = None,
    ) -> None:
        cid = correlation_id_ctx.get()
        self.repo.log(
            user_id=user_id,
            correlation_id=cid,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            decision=decision or {},
            ip_address=ip_address,
        )
        logger.info(
            f"audit:{event_type}",
            extra={
                "extra_data": {
                    "user_id": user_id,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "decision": decision or {},
                }
            },
        )
