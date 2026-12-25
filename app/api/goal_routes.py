from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.goal_service import GoalService
from app.services.milestone_service import MilestoneService
from app.services.goal_progress_service import GoalProgressService

from app.schemas import (
    GoalCreateRequest,
    GoalUpdateRequest,
    MilestoneCreateRequest,
    MilestoneUpdateRequest,
    GoalProgressRequest
)

router = APIRouter(tags=["Goals and Milestones"])


# ---------------- GOALS ----------------

@router.post("/api/goals")
def create_goal(
    owner_id: int,
    request: GoalCreateRequest,
    db: Session = Depends(get_db)
):
    goal = GoalService.create_goal(
        db, owner_id, **request.model_dump()
    )

    return {
        "id": goal.id,
        "title": goal.title,
        "description": goal.description,
        "target_date": goal.target_date,
        "status": goal.status
    }


@router.get("/api/goals")
def get_goals(
    owner_id: int,
    db: Session = Depends(get_db)
):
    goals = GoalService.get_goals(db, owner_id)

    return {
        "total": len(goals),
        "goals": [
            {
                "id": goal.id,
                "title": goal.title,
                "description": goal.description,
                "target_date": goal.target_date,
                "status": goal.status
            }
            for goal in goals
        ]
    }


@router.get("/api/goals/{goal_id}")
def get_goal(
    goal_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    goal = GoalService.get_goal(db, goal_id, owner_id)

    return {
        "id": goal.id,
        "title": goal.title,
        "description": goal.description,
        "target_date": goal.target_date,
        "status": goal.status
    }


@router.patch("/api/goals/{goal_id}")
def update_goal(
    goal_id: int,
    owner_id: int,
    request: GoalUpdateRequest,
    db: Session = Depends(get_db)
):
    goal = GoalService.update_goal(
        db,
        goal_id,
        owner_id,
        request.model_dump(exclude_unset=True)
    )

    return {
        "message": "Goal updated",
        "id": goal.id,
        "title": goal.title,
        "status": goal.status
    }


@router.delete("/api/goals/{goal_id}")
def delete_goal(
    goal_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    GoalService.delete_goal(db, goal_id, owner_id)
    return {"message": "Goal deleted", "goal_id": goal_id}


# ---------------- MILESTONES ----------------

@router.post("/api/goals/{goal_id}/milestones")
def create_milestone(
    goal_id: int,
    owner_id: int,
    request: MilestoneCreateRequest,
    db: Session = Depends(get_db)
):
    milestone = MilestoneService.create_milestone(
        db,
        owner_id,
        goal_id,
        request.title,
        request.target_date
    )

    return {
        "id": milestone.id,
        "goal_id": milestone.goal_id,
        "title": milestone.title,
        "target_date": milestone.target_date,
        "status": milestone.status
    }


@router.get("/api/goals/{goal_id}/milestones")
def get_milestones(
    goal_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    milestones = MilestoneService.get_milestones(
        db, goal_id, owner_id
    )

    return {
        "total": len(milestones),
        "milestones": [
            {
                "id": item.id,
                "title": item.title,
                "target_date": item.target_date,
                "status": item.status
            }
            for item in milestones
        ]
    }


@router.get("/api/milestones/{milestone_id}")
def get_milestone(
    milestone_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    item = MilestoneService.get_milestone(
        db, milestone_id, owner_id
    )

    return {
        "id": item.id,
        "goal_id": item.goal_id,
        "title": item.title,
        "status": item.status
    }


@router.patch("/api/milestones/{milestone_id}")
def update_milestone(
    milestone_id: int,
    owner_id: int,
    request: MilestoneUpdateRequest,
    db: Session = Depends(get_db)
):
    item = MilestoneService.update_milestone(
        db,
        milestone_id,
        owner_id,
        request.model_dump(exclude_unset=True)
    )

    return {
        "message": "Milestone updated",
        "id": item.id,
        "title": item.title,
        "status": item.status
    }


@router.delete("/api/milestones/{milestone_id}")
def delete_milestone(
    milestone_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    MilestoneService.delete_milestone(
        db, milestone_id, owner_id
    )
    return {"message": "Milestone deleted"}


# ---------------- GOAL PROGRESS ----------------

@router.post("/api/goals/{goal_id}/progress")
def add_goal_progress(
    goal_id: int,
    owner_id: int,
    request: GoalProgressRequest,
    db: Session = Depends(get_db)
):
    event = GoalProgressService.add_progress(
        db,
        owner_id,
        goal_id,
        request.progress_value,
        request.note
    )

    return {
        "id": event.id,
        "goal_id": event.goal_id,
        "progress_value": event.progress_value,
        "note": event.note,
        "recorded_at": event.recorded_at
    }


@router.get("/api/goals/{goal_id}/progress")
def get_goal_progress(
    goal_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    events = GoalProgressService.get_progress_history(
        db, goal_id, owner_id
    )

    return {
        "total": len(events),
        "history": [
            {
                "id": event.id,
                "progress_value": event.progress_value,
                "note": event.note,
                "recorded_at": event.recorded_at
            }
            for event in events
        ]
    }