import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.platform import ActivityLog, Notification


class PlatformRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def log_activity(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: int | None = None,
        actor_user_id: int | None = None,
        organization_id: int | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> ActivityLog:
        entry = ActivityLog(
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=json.dumps(details) if details is not None else None,
            ip_address=ip_address,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def create_notification(
        self,
        *,
        user_id: int,
        notification_type: str,
        title: str,
        message: str,
        entity_type: str | None = None,
        entity_id: int | None = None,
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        self.db.add(notification)
        self.db.flush()
        return notification
