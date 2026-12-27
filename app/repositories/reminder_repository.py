from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.notification_delivery import NotificationDelivery
from app.models.reminder import Reminder


class ReminderRepository:
    @staticmethod
    def create(db: Session, reminder: Reminder) -> Reminder:
        db.add(reminder)
        db.commit()
        db.refresh(reminder)
        return reminder

    @staticmethod
    def get_by_id(db: Session, reminder_id: int, owner_id: int) -> Reminder | None:
        statement = select(Reminder).where(
            Reminder.id == reminder_id,
            Reminder.owner_id == owner_id,
        )
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_all_by_owner(db: Session, owner_id: int) -> list[Reminder]:
        statement = (
            select(Reminder)
            .where(Reminder.owner_id == owner_id)
            .order_by(Reminder.due_at.asc())
        )
        return list(db.scalars(statement).all())

    @staticmethod
    def update(
        db: Session,
        reminder_id: int,
        owner_id: int,
        updates: dict,
    ) -> Reminder | None:
        reminder = ReminderRepository.get_by_id(db, reminder_id, owner_id)
        if reminder is None:
            return None

        allowed_fields = {
            "title", "message", "due_at", "timezone",
            "recurrence_rule", "status", "channel", "sent_at",
        }
        for field, value in updates.items():
            if field in allowed_fields:
                setattr(reminder, field, value)

        db.commit()
        db.refresh(reminder)
        return reminder

    @staticmethod
    def get_deliveries(
        db: Session,
        reminder_id: int,
        owner_id: int,
    ) -> list[NotificationDelivery]:
        statement = (
            select(NotificationDelivery)
            .join(Reminder, Reminder.id == NotificationDelivery.reminder_id)
            .where(
                Reminder.id == reminder_id,
                Reminder.owner_id == owner_id,
            )
            .order_by(NotificationDelivery.scheduled_for.desc())
        )
        return list(db.scalars(statement).all())
