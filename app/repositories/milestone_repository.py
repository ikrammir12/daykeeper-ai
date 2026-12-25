from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.milestone import Milestone
from app.models.goal import Goal


class MilestoneRepository:

    @staticmethod
    def create(db: Session, milestone: Milestone) -> Milestone:
        goal = db.execute(
            select(Goal).where(
                Goal.id == milestone.goal_id,
                Goal.owner_id == milestone.owner_id
            )
        ).scalar_one_or_none()

        if goal is None:
            raise ValueError("Goal not found")

        db.add(milestone)
        db.commit()
        db.refresh(milestone)
        return milestone

    @staticmethod
    def get_by_id(db: Session, milestone_id: int, owner_id: int):
        statement = select(Milestone).where(
            Milestone.id == milestone_id,
            Milestone.owner_id == owner_id
        )
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_all_by_goal(
        db: Session, goal_id: int, owner_id: int
    ) -> list[Milestone]:

        statement = (
            select(Milestone)
            .where(
                Milestone.goal_id == goal_id,
                Milestone.owner_id == owner_id
            )
            .order_by(Milestone.created_at.asc())
        )
        return list(db.scalars(statement).all())

    @staticmethod
    def update(
        db: Session, milestone_id: int, owner_id: int, updates: dict
    ):
        milestone = MilestoneRepository.get_by_id(
            db, milestone_id, owner_id
        )

        if milestone is None:
            return None

        allowed_fields = {"title", "target_date", "status", "completed_at"}

        for field, value in updates.items():
            if field in allowed_fields:
                setattr(milestone, field, value)

        db.commit()
        db.refresh(milestone)
        return milestone

    @staticmethod
    def delete(
        db: Session, milestone_id: int, owner_id: int
    ) -> bool:
        milestone = MilestoneRepository.get_by_id(
            db, milestone_id, owner_id
        )

        if milestone is None:
            return False

        db.delete(milestone)
        db.commit()
        return True