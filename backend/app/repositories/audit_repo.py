"""Audit log persistence repository."""

from sqlalchemy.orm import Session

from app.models.agent import AuditLog


class AuditRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def log(
        self,
        *,
        user_id: str | None,
        correlation_id: str,
        event_type: str,
        resource_type: str = "",
        resource_id: str = "",
        decision: dict | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        row = AuditLog(
            user_id=user_id,
            correlation_id=correlation_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            decision=decision or {},
            ip_address=ip_address,
        )
        self.db.add(row)
        self.db.flush()
        return row
