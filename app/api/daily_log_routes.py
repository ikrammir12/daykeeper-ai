from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.daily_log_service import DailyLogService
from app.schemas import DailyLogCreateRequest
from datetime import date
from app.services.daily_summary_service import DailySummaryService

router = APIRouter(
    prefix="/api/daily-logs",
    tags=["Daily Activity"]
)


@router.post("")
def create_daily_log(
    owner_id: int,
    request: DailyLogCreateRequest,
    db: Session = Depends(get_db)
):
    log = DailyLogService.create_log(
        db=db,
        owner_id=owner_id,
        **request.model_dump()
    )

    return {
        "id": log.id,
        "activity": log.activity,
        "activity_date": log.activity_date,
        "duration_minutes": log.duration_minutes,
        "related_task_id": log.related_task_id,
        "notes": log.notes
    }


@router.get("")
def get_daily_logs(
    owner_id: int,
    db: Session = Depends(get_db)
):
    logs = DailyLogService.get_logs(db, owner_id)

    return {
        "total": len(logs),
        "logs": [
            {
                "id": item.id,
                "activity": item.activity,
                "activity_date": item.activity_date,
                "duration_minutes": item.duration_minutes,
                "related_task_id": item.related_task_id,
                "notes": item.notes
            }
            for item in logs
        ]
    }


# Generate a daily productivity summary
@router.get("/summary")
def get_daily_summary(
    owner_id: int,
    summary_date: date | None = None,
    db: Session = Depends(get_db)
):

    return DailySummaryService.get_summary(
        db=db,
        owner_id=owner_id,
        summary_date=summary_date
    )