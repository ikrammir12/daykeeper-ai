from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.reminder_settings import ReminderSettings


class ReminderSettingsRepository:
    @staticmethod
    def create(db: Session, settings: ReminderSettings) -> ReminderSettings:
        db.add(settings)
        db.commit()
        db.refresh(settings)
        return settings

    @staticmethod
    def get_by_owner(db: Session, owner_id: int) -> ReminderSettings | None:
        statement = select(ReminderSettings).where(
            ReminderSettings.owner_id == owner_id
        )
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def update(
        db: Session,
        owner_id: int,
        updates: dict,
    ) -> ReminderSettings | None:
        settings = ReminderSettingsRepository.get_by_owner(db, owner_id)
        if settings is None:
            return None

        allowed_fields = {
            "timezone", "default_channel", "quiet_hours_enabled",
            "quiet_hours_start", "quiet_hours_end",
        }
        for field, value in updates.items():
            if field in allowed_fields:
                setattr(settings, field, value)

        db.commit()
        db.refresh(settings)
        return settings
