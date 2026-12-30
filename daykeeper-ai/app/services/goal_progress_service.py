from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.goal_progress_event import GoalProgressEvent
from app.repositories.goal_progress_repository import GoalProgressRepository

class GoalProgressService:

    @staticmethod
    def add_progress(
        db: Session,
        owner_id: int,
        goal_id: int,
        progress_value: float,
        note: str | None = None
    ):

        if not 0 <= progress_value <= 100:
            raise HTTPException(
                400, "Progress must be between 0 and 100"
            )

        event = GoalProgressEvent(
            owner_id=owner_id,
            goal_id=goal_id,
            progress_value=progress_value,
            note=note
        )

        try:
            return GoalProgressRepository.create(db, event)
        except ValueError:
            raise HTTPException(404, "Goal not found")

    @staticmethod
    def get_progress_history(
        db: Session,
        goal_id: int,
        owner_id: int
    ):

        return GoalProgressRepository.get_all_by_goal(
            db, goal_id, owner_id
        )