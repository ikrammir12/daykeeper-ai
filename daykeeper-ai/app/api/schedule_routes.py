from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.schemas import ScheduleCreateRequest, ScheduleProposalRequest

from app.db.session import get_db
from app.services.schedule_service import ScheduleService
from app.schemas import ScheduleCreateRequest

router = APIRouter(
    prefix="/api/schedule",
    tags=["Schedule"]
)


@router.post("")
def create_schedule(
    owner_id: int,
    request: ScheduleCreateRequest,
    db: Session = Depends(get_db)
):
    entry = ScheduleService.create_schedule(
        db=db,
        owner_id=owner_id,
        **request.model_dump()
    )

    return {
        "id": entry.id,
        "task_id": entry.task_id,
        "planned_start": entry.planned_start,
        "planned_end": entry.planned_end,
        "status": entry.status
    }


@router.get("")
def get_schedule(
    owner_id: int,
    db: Session = Depends(get_db)
):
    entries = ScheduleService.get_schedule(db, owner_id)

    return {
        "total": len(entries),
        "schedule": [
            {
                "id": item.id,
                "task_id": item.task_id,
                "planned_start": item.planned_start,
                "planned_end": item.planned_end,
                "status": item.status
            }
            for item in entries
        ]
    }


@router.delete("/{entry_id}")
def delete_schedule(
    entry_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    ScheduleService.delete_schedule(
        db, entry_id, owner_id
    )

    return {"message": "Schedule entry deleted"}


# Generate a schedule proposal
@router.post("/propose")
def propose_schedule(
    owner_id: int,
    request: ScheduleProposalRequest,
    db: Session = Depends(get_db)
):

    return ScheduleService.propose_schedule(
        db=db,
        owner_id=owner_id,
        **request.model_dump()
    )