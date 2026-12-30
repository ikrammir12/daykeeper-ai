from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.goal_progress_event import GoalProgressEvent
from app.models.goal import Goal


class GoalProgressRepository:

    @staticmethod
    def create(db: Session, event: GoalProgressEvent) -> GoalProgressEvent:
        goal = db.execute(
            select(Goal).where(
                Goal.id == event.goal_id,
                Goal.owner_id == event.owner_id
            )
        ).scalar_one_or_none()

        if goal is None:
            raise ValueError("Goal not found")

        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    @staticmethod
    def get_all_by_goal(
        db: Session, goal_id: int, owner_id: int
    ) -> list[GoalProgressEvent]:

        statement = (
            select(GoalProgressEvent)
            .where(
                GoalProgressEvent.goal_id == goal_id,
                GoalProgressEvent.owner_id == owner_id
            )
            .order_by(GoalProgressEvent.recorded_at.asc())
        )

        return list(db.scalars(statement).all())