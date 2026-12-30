from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.goal import Goal
from app.repositories.goal_repository import GoalRepository


class GoalService:

    @staticmethod
    def create_goal(
        db: Session,
        owner_id: int,
        title: str,
        description: str | None = None,
        target_date: date | None = None
    ) -> Goal:

        title = title.strip()

        if not title or len(title) > 200:
            raise HTTPException(400, "Invalid goal title")

        goal = Goal(
            owner_id=owner_id,
            title=title,
            description=description,
            target_date=target_date
        )

        return GoalRepository.create(db, goal)

    @staticmethod
    def get_goals(db: Session, owner_id: int):
        return GoalRepository.get_all_by_owner(db, owner_id)

    @staticmethod
    def get_goal(db: Session, goal_id: int, owner_id: int):

        goal = GoalRepository.get_by_id(db, goal_id, owner_id)

        if goal is None:
            raise HTTPException(404, "Goal not found")

        return goal

    @staticmethod
    def update_goal(
        db: Session,
        goal_id: int,
        owner_id: int,
        updates: dict
    ):

        allowed = {"title", "description", "target_date", "status"}

        if not updates or not set(updates).issubset(allowed):
            raise HTTPException(400, "Invalid goal update fields")

        if "title" in updates:
            title = updates["title"]

            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
                raise HTTPException(400, "Invalid goal title")

            updates["title"] = title.strip()

        if "status" in updates:
            if updates["status"] not in {
                "active", "completed", "paused", "cancelled"
            }:
                raise HTTPException(400, "Invalid goal status")

        goal = GoalRepository.update(
            db, goal_id, owner_id, updates
        )

        if goal is None:
            raise HTTPException(404, "Goal not found")

        return goal

    @staticmethod
    def delete_goal(db: Session, goal_id: int, owner_id: int):

        deleted = GoalRepository.delete(db, goal_id, owner_id)

        if not deleted:
            raise HTTPException(404, "Goal not found")

        return True