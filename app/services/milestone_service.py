from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.milestone import Milestone
from app.repositories.milestone_repository import MilestoneRepository

class MilestoneService:

    @staticmethod
    def create_milestone(
        db: Session,
        owner_id: int,
        goal_id: int,
        title: str,
        target_date: date | None = None
    ):

        title = title.strip()

        if not title or len(title) > 200:
            raise HTTPException(400, "Invalid milestone title")

        milestone = Milestone(
            owner_id=owner_id,
            goal_id=goal_id,
            title=title,
            target_date=target_date
        )

        try:
            return MilestoneRepository.create(db, milestone)
        except ValueError:
            raise HTTPException(404, "Goal not found")

    @staticmethod
    def get_milestones(db: Session, goal_id: int, owner_id: int):

        return MilestoneRepository.get_all_by_goal(
            db, goal_id, owner_id
        )

    @staticmethod
    def get_milestone(db: Session, milestone_id: int, owner_id: int):

        milestone = MilestoneRepository.get_by_id(
            db, milestone_id, owner_id
        )

        if milestone is None:
            raise HTTPException(404, "Milestone not found")

        return milestone

    @staticmethod
    def update_milestone(
        db: Session,
        milestone_id: int,
        owner_id: int,
        updates: dict
    ):

        allowed = {"title", "target_date", "status", "completed_at"}

        if not updates or not set(updates).issubset(allowed):
            raise HTTPException(400, "Invalid milestone update fields")

        if "title" in updates:
            title = updates["title"]

            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
                raise HTTPException(400, "Invalid milestone title")

            updates["title"] = title.strip()

        if "status" in updates and updates["status"] not in {
            "pending", "in_progress", "completed"
        }:
            raise HTTPException(400, "Invalid milestone status")

        milestone = MilestoneRepository.update(
            db, milestone_id, owner_id, updates
        )

        if milestone is None:
            raise HTTPException(404, "Milestone not found")

        return milestone

    @staticmethod
    def delete_milestone(db: Session, milestone_id: int, owner_id: int):

        deleted = MilestoneRepository.delete(
            db, milestone_id, owner_id
        )

        if not deleted:
            raise HTTPException(404, "Milestone not found")

        return True