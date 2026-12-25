from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.goal import Goal


class GoalRepository:

    @staticmethod
    def create(db: Session, goal: Goal) -> Goal:
        db.add(goal)
        db.commit()
        db.refresh(goal)
        return goal

    @staticmethod
    def get_by_id(db: Session, goal_id: int, owner_id: int):
        statement = select(Goal).where(
            Goal.id == goal_id,
            Goal.owner_id == owner_id
        )
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_all_by_owner(db: Session, owner_id: int) -> list[Goal]:
        statement = (
            select(Goal)
            .where(Goal.owner_id == owner_id)
            .order_by(Goal.created_at.desc())
        )
        return list(db.scalars(statement).all())

    @staticmethod
    def update(db: Session, goal_id: int, owner_id: int, updates: dict):
        goal = GoalRepository.get_by_id(db, goal_id, owner_id)

        if goal is None:
            return None

        allowed_fields = {"title", "description", "target_date", "status"}

        for field, value in updates.items():
            if field in allowed_fields:
                setattr(goal, field, value)

        db.commit()
        db.refresh(goal)
        return goal

    @staticmethod
    def delete(db: Session, goal_id: int, owner_id: int) -> bool:
        goal = GoalRepository.get_by_id(db, goal_id, owner_id)

        if goal is None:
            return False

        db.delete(goal)
        db.commit()
        return True