from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.daily_log import DailyLog
from app.repositories.daily_log_repository import DailyLogRepository

class DailyLogService:

    @staticmethod
    def create_log(
        db: Session,
        owner_id: int,
        activity: str,
        activity_date: date,
        duration_minutes: int | None = None,
        related_task_id: int | None = None,
        notes: str | None = None
    ):

        activity = activity.strip()

        if not activity or len(activity) > 200:
            raise HTTPException(400, "Invalid activity description")

        if duration_minutes is not None and duration_minutes <= 0:
            raise HTTPException(400, "Duration must be positive")

        log = DailyLog(
            owner_id=owner_id,
            activity=activity,
            activity_date=activity_date,
            duration_minutes=duration_minutes,
            related_task_id=related_task_id,
            notes=notes
        )

        try:
            return DailyLogRepository.create(db, log)
        except ValueError:
            raise HTTPException(404, "Related task not found")

    @staticmethod
    def get_logs(db: Session, owner_id: int):

        return DailyLogRepository.get_all_by_owner(db, owner_id)