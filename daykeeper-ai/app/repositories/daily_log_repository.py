from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.daily_log import DailyLog
from app.models.task import Task


class DailyLogRepository:

    @staticmethod
    def create(db: Session, log: DailyLog) -> DailyLog:

        # Verify that the linked task belongs to this user
        if log.related_task_id is not None:
            task = db.execute(
                select(Task).where(
                    Task.id == log.related_task_id,
                    Task.owner_id == log.owner_id
                )
            ).scalar_one_or_none()

            if task is None:
                raise ValueError("Task not found")

        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    @staticmethod
    def get_all_by_owner(
        db: Session, owner_id: int
    ) -> list[DailyLog]:

        statement = (
            select(DailyLog)
            .where(DailyLog.owner_id == owner_id)
            .order_by(DailyLog.activity_date.desc())
        )

        return list(db.scalars(statement).all())