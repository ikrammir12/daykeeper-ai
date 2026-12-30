from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.schedule_entry import ScheduleEntry
from app.models.task import Task


class ScheduleRepository:

    @staticmethod
    def create(db: Session, entry: ScheduleEntry) -> ScheduleEntry:
        task = db.execute(
            select(Task).where(
                Task.id == entry.task_id,
                Task.owner_id == entry.owner_id
            )
        ).scalar_one_or_none()

        if task is None:
            raise ValueError("Task not found")

        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry

    @staticmethod
    def get_all_by_owner(
        db: Session, owner_id: int
    ) -> list[ScheduleEntry]:

        statement = (
            select(ScheduleEntry)
            .where(ScheduleEntry.owner_id == owner_id)
            .order_by(ScheduleEntry.planned_start.asc())
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def delete(
        db: Session, entry_id: int, owner_id: int
    ) -> bool:

        statement = select(ScheduleEntry).where(
            ScheduleEntry.id == entry_id,
            ScheduleEntry.owner_id == owner_id
        )

        entry = db.execute(statement).scalar_one_or_none()

        if entry is None:
            return False

        db.delete(entry)
        db.commit()
        return True