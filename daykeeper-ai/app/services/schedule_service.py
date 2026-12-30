from fastapi import HTTPException
from sqlalchemy.orm import Session
from datetime import timedelta
from app.repositories.task_repository import TaskRepository

from app.models.schedule_entry import ScheduleEntry
from app.repositories.schedule_repository import ScheduleRepository


class ScheduleService:

    # Create a schedule entry
    @staticmethod
    def create_schedule(
        db: Session,
        owner_id: int,
        task_id: int,
        planned_start,
        planned_end
    ):

        # Ensure timezone-aware dates
        if planned_start.tzinfo is None or planned_end.tzinfo is None:
            raise HTTPException(
                status_code=400,
                detail="Schedule times must include a timezone"
            )

        # Validate schedule duration
        if planned_end <= planned_start:
            raise HTTPException(
                status_code=400,
                detail="End time must be after start time"
            )

        # Create schedule entry
        entry = ScheduleEntry(
            owner_id=owner_id,
            task_id=task_id,
            planned_start=planned_start,
            planned_end=planned_end
        )

        # Save through repository
        try:
            return ScheduleRepository.create(db, entry)
        except ValueError:
            raise HTTPException(
                status_code=404,
                detail="Task not found"
            )

    # Retrieve user's schedule
    @staticmethod
    def get_schedule(db: Session, owner_id: int):
        return ScheduleRepository.get_all_by_owner(db, owner_id)

    # Delete a schedule entry
    @staticmethod
    def delete_schedule(
        db: Session,
        entry_id: int,
        owner_id: int
    ):

        deleted = ScheduleRepository.delete(
            db, entry_id, owner_id
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Schedule entry not found"
            )

        return True

    # Generate a proposed schedule from pending tasks
    @staticmethod
    def propose_schedule(
        db: Session,
        owner_id: int,
        available_start,
        available_end,
        task_duration_minutes: int = 60
    ):

        if available_start.tzinfo is None or available_end.tzinfo is None:
            raise HTTPException(400, "Timezone is required")

        if available_end <= available_start:
            raise HTTPException(400, "Invalid availability window")

        # Retrieve user's tasks
        tasks = TaskRepository.get_all_by_owner(db, owner_id)

        # Include tasks that still need work
        pending_tasks = [
            task for task in tasks
            if task.status in {
                "pending", "postponed", "partially_completed"
            }
        ]

        # Sort by priority, then earliest deadline
        priority_order = {"high": 0, "medium": 1, "low": 2}

        pending_tasks.sort(
            key=lambda task: (
                priority_order.get(task.priority, 1),
                task.due_at.timestamp() if task.due_at else float("inf")
            )
        )

        proposed = []
        current_time = available_start

        # Allocate time slots
        for task in pending_tasks:

            end_time = current_time + timedelta(
                minutes=task_duration_minutes
            )

            if end_time > available_end:
                break

            proposed.append({
                "task_id": task.id,
                "title": task.title,
                "priority": task.priority,
                "planned_start": current_time,
                "planned_end": end_time
            })

            current_time = end_time

        scheduled_ids = {item["task_id"] for item in proposed}

        # Return tasks that could not fit
        unscheduled = [
            {
                "task_id": task.id,
                "title": task.title
            }
            for task in pending_tasks
            if task.id not in scheduled_ids
        ]

        return {
            "total_scheduled": len(proposed),
            "total_unscheduled": len(unscheduled),
            "proposed_schedule": proposed,
            "unscheduled_tasks": unscheduled
        }