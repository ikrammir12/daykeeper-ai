"""Business logic for creating and managing reminders."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.reminder import Reminder
from app.models.reminder_settings import ReminderSettings
from app.repositories.reminder_repository import ReminderRepository
from app.repositories.reminder_settings_repository import ReminderSettingsRepository
from app.services.reminder_time import (
    DEFAULT_TIMEZONE,
    normalize_recurrence_rule,
    require_aware,
    validate_timezone,
)


SUPPORTED_CHANNELS = {"desktop", "console", "in_app", "voice", "email"}


from app.services.notification_service import email_configured

class ReminderNotFoundError(Exception):
    pass


class ReminderService:
    @staticmethod
    def get_or_create_settings(db: Session, owner_id: int) -> ReminderSettings:
        settings = ReminderSettingsRepository.get_by_owner(db, owner_id)
        if settings is None:
            settings = ReminderSettingsRepository.create(
                db,
                ReminderSettings(
                    owner_id=owner_id,
                    timezone=DEFAULT_TIMEZONE,
                    default_channel="desktop",
                    quiet_hours_enabled=False,
                ),
            )
        return settings

    @staticmethod
    def create_reminder(
        db: Session,
        owner_id: int,
        title: str,
        due_at: datetime,
        message: str | None = None,
        timezone: str | None = None,
        recurrence_rule: str | None = None,
        channel: str | None = None,
        category: str = "other",
    ) -> Reminder:
        settings = ReminderService.get_or_create_settings(db, owner_id)
        timezone_name = validate_timezone(timezone or settings.timezone or DEFAULT_TIMEZONE)
        selected_channel = channel or settings.default_channel
        if selected_channel not in SUPPORTED_CHANNELS:
            raise ValueError("channel must be 'desktop', 'console', or 'in_app'")

        if selected_channel == "email" and not email_configured():
            raise ValueError("Email is not set up. Add SMTP_HOST and SMTP_FROM to .env.")

        require_aware(due_at, "due_at")
        anchor_day = due_at.astimezone(ZoneInfo(timezone_name)).day
        normalized_rule = normalize_recurrence_rule(
            recurrence_rule,
            anchor_day=anchor_day,
        )
        reminder = Reminder(
            owner_id=owner_id,
            title=title.strip(),
            message=message,
            due_at=due_at.astimezone(UTC),
            timezone=timezone_name,
            recurrence_rule=normalized_rule,
            status="scheduled",
            channel=selected_channel,
            category=category,
        )
        return ReminderRepository.create(db, reminder)

    @staticmethod
    def get_reminders(db: Session, owner_id: int) -> list[Reminder]:
        return ReminderRepository.get_all_by_owner(db, owner_id)

    @staticmethod
    def get_reminder(db: Session, reminder_id: int, owner_id: int) -> Reminder:
        reminder = ReminderRepository.get_by_id(db, reminder_id, owner_id)
        if reminder is None:
            raise ReminderNotFoundError("Reminder not found")
        return reminder

    @staticmethod
    def update_reminder(
        db: Session,
        reminder_id: int,
        owner_id: int,
        updates: dict,
    ) -> Reminder:
        current_reminder = ReminderService.get_reminder(db, reminder_id, owner_id)
        # Null is allowed only for nullable fields such as message and recurrence_rule.
        for field in ("title", "due_at", "timezone", "channel", "category"):
            if field in updates and updates[field] is None:
                updates.pop(field)
        if "due_at" in updates and updates["due_at"] is not None:
            require_aware(updates["due_at"], "due_at")
            updates["due_at"] = updates["due_at"].astimezone(UTC)
            updates["status"] = "scheduled"
            updates["sent_at"] = None
        if updates.get("channel") == "email" and not email_configured():
            raise ValueError("Email is not set up. Add SMTP_HOST and SMTP_FROM to .env.")
        if "timezone" in updates and updates["timezone"] is not None:
            validate_timezone(updates["timezone"])
        if "recurrence_rule" in updates:
            target_due_at = updates.get("due_at", current_reminder.due_at)
            target_timezone = updates.get("timezone", current_reminder.timezone)
            anchor_day = target_due_at.astimezone(ZoneInfo(target_timezone)).day
            updates["recurrence_rule"] = normalize_recurrence_rule(
                updates["recurrence_rule"],
                anchor_day=anchor_day,
            )
        if "channel" in updates and updates["channel"] not in SUPPORTED_CHANNELS:
            raise ValueError("channel must be 'desktop', 'console', or 'in_app'")
        reminder = ReminderRepository.update(
            db, reminder_id, owner_id, updates
        )
        if reminder is None:
            raise ReminderNotFoundError("Reminder not found")
        return reminder

    @staticmethod
    def snooze_reminder(
        db: Session,
        reminder_id: int,
        owner_id: int,
        minutes: int,
    ) -> Reminder:
        ReminderService.get_reminder(db, reminder_id, owner_id)
        new_due_at = datetime.now(UTC) + timedelta(minutes=minutes)
        updated = ReminderRepository.update(
            db,
            reminder_id,
            owner_id,
            {"due_at": new_due_at, "status": "scheduled", "sent_at": None},
        )
        if updated is None:
            raise ReminderNotFoundError("Reminder not found")
        return updated

    @staticmethod
    def cancel_reminder(
        db: Session,
        reminder_id: int,
        owner_id: int,
    ) -> Reminder:
        ReminderService.get_reminder(db, reminder_id, owner_id)
        updated = ReminderRepository.update(
            db, reminder_id, owner_id, {"status": "cancelled"}
        )
        if updated is None:
            raise ReminderNotFoundError("Reminder not found")
        return updated

    @staticmethod
    def get_settings(db: Session, owner_id: int) -> ReminderSettings:
        return ReminderService.get_or_create_settings(db, owner_id)

    @staticmethod
    def update_settings(
        db: Session,
        owner_id: int,
        updates: dict,
    ) -> ReminderSettings:
        current = ReminderService.get_or_create_settings(db, owner_id)
        for field in ("timezone", "default_channel", "quiet_hours_enabled"):
            if field in updates and updates[field] is None:
                updates.pop(field)
        if updates.get("timezone") is not None:
            validate_timezone(updates["timezone"])
        channel = updates.get("default_channel")
        if channel is not None and channel not in SUPPORTED_CHANNELS:
            raise ValueError("default_channel must be 'desktop', 'console', or 'in_app'")

        enabled = updates.get("quiet_hours_enabled", current.quiet_hours_enabled)
        start = updates.get("quiet_hours_start", current.quiet_hours_start)
        end = updates.get("quiet_hours_end", current.quiet_hours_end)
        if enabled and (start is None or end is None):
            raise ValueError(
                "quiet_hours_start and quiet_hours_end are required when quiet hours are enabled"
            )
        if enabled and start == end:
            raise ValueError("quiet_hours_start and quiet_hours_end must be different")

        result = ReminderSettingsRepository.update(db, owner_id, updates)
        if result is None:
            raise ReminderNotFoundError("Reminder settings not found")
        return result
