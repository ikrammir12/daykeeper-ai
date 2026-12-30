"""Create and manage persisted in-app notifications."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.in_app_notification import InAppNotification
from app.models.notification_preferences import NotificationPreferences


CATEGORY_FIELDS = {
    "reminders": "reminders_enabled",
    "research": "research_enabled",
    "approvals": "approvals_enabled",
    "system": None,
}


class InAppNotificationService:
    @staticmethod
    def get_or_create_preferences(db: Session, owner_id: int) -> NotificationPreferences:
        preferences = db.execute(
            select(NotificationPreferences).where(
                NotificationPreferences.owner_id == owner_id
            )
        ).scalar_one_or_none()
        if preferences is None:
            preferences = NotificationPreferences(owner_id=owner_id)
            db.add(preferences)
            db.commit()
            db.refresh(preferences)
        return preferences

    @staticmethod
    def is_enabled(db: Session, owner_id: int, category: str, channel: str = "in_app") -> bool:
        preferences = InAppNotificationService.get_or_create_preferences(db, owner_id)
        if not preferences.notifications_enabled:
            return False
        field = CATEGORY_FIELDS.get(category)
        if field and not getattr(preferences, field):
            return False
        if channel == "in_app" and not preferences.in_app_enabled:
            return False
        return True

    @staticmethod
    def create(
        db: Session,
        *,
        owner_id: int,
        category: str,
        title: str,
        message: str,
        related_type: str | None = None,
        related_id: str | int | None = None,
    ) -> InAppNotification | None:
        if category not in CATEGORY_FIELDS:
            raise ValueError("Unsupported notification category.")
        if not InAppNotificationService.is_enabled(db, owner_id, category):
            return None
        preferences = InAppNotificationService.get_or_create_preferences(db, owner_id)
        if related_type == "research_approval" and not preferences.research_enabled:
            return None
        notification = InAppNotification(
            owner_id=owner_id,
            category=category,
            title=title[:200],
            message=message,
            related_type=related_type,
            related_id=str(related_id) if related_id is not None else None,
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification

    @staticmethod
    def list_notifications(db: Session, owner_id: int, unread_only: bool = False, limit: int = 50):
        statement = select(InAppNotification).where(
            InAppNotification.owner_id == owner_id
        )
        if unread_only:
            statement = statement.where(InAppNotification.is_read.is_(False))
        statement = statement.order_by(
            InAppNotification.created_at.desc(), InAppNotification.id.desc()
        ).limit(min(max(limit, 1), 100))
        items = list(db.scalars(statement).all())
        return [InAppNotificationService.to_dict(item) for item in items]

    @staticmethod
    def mark_read(db: Session, owner_id: int, notification_id: int) -> dict:
        notification = db.execute(
            select(InAppNotification).where(
                InAppNotification.id == notification_id,
                InAppNotification.owner_id == owner_id,
            )
        ).scalar_one_or_none()
        if notification is None:
            raise ValueError("Notification not found.")
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(notification)
        return InAppNotificationService.to_dict(notification)

    @staticmethod
    def mark_all_read(db: Session, owner_id: int) -> int:
        items = list(db.scalars(
            select(InAppNotification).where(
                InAppNotification.owner_id == owner_id,
                InAppNotification.is_read.is_(False),
            )
        ).all())
        now = datetime.now(UTC)
        for item in items:
            item.is_read = True
            item.read_at = now
        db.commit()
        return len(items)

    @staticmethod
    def update_preferences(db: Session, owner_id: int, updates: dict) -> NotificationPreferences:
        preferences = InAppNotificationService.get_or_create_preferences(db, owner_id)
        allowed = {
            "notifications_enabled", "in_app_enabled", "reminders_enabled",
            "research_enabled", "approvals_enabled",
        }
        if not updates or not set(updates).issubset(allowed):
            raise ValueError("Provide one or more supported notification preference fields.")
        for key, value in updates.items():
            setattr(preferences, key, value)
        db.commit()
        db.refresh(preferences)
        return preferences

    @staticmethod
    def preferences_dict(item: NotificationPreferences) -> dict:
        return {
            "owner_id": item.owner_id,
            "notifications_enabled": item.notifications_enabled,
            "in_app_enabled": item.in_app_enabled,
            "reminders_enabled": item.reminders_enabled,
            "research_enabled": item.research_enabled,
            "approvals_enabled": item.approvals_enabled,
        }

    @staticmethod
    def to_dict(item: InAppNotification) -> dict:
        return {
            "id": item.id,
            "owner_id": item.owner_id,
            "category": item.category,
            "title": item.title,
            "message": item.message,
            "related_type": item.related_type,
            "related_id": item.related_id,
            "is_read": item.is_read,
            "read_at": item.read_at,
            "created_at": item.created_at,
        }
