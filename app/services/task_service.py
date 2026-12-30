
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.task import Task
from app.models.daily_log import DailyLog
from app.repositories.task_repository import TaskRepository
from app.repositories.daily_log_repository import DailyLogRepository


class TaskService:

    # Validate timezone-aware datetime
    @staticmethod
    def validate_datetime(value):
        if value is not None and value.tzinfo is None:
            raise HTTPException(
                status_code=400,
                detail="Date and time must include a timezone"
            )

    # Create a task
    @staticmethod
    def create_task(
        db: Session,
        owner_id: int,
        title: str,
        description: str | None = None,
        due_at: datetime | None = None,
        priority: str = "medium",
        category: str | None = None
    ) -> Task:

        title = title.strip()
        priority = priority.lower().strip()

        if not title or len(title) > 200:
            raise HTTPException(400, "Invalid task title")

        if priority not in {"low", "medium", "high"}:
            raise HTTPException(400, "Invalid task priority")

        TaskService.validate_datetime(due_at)

        task = Task(
            owner_id=owner_id,
            title=title,
            description=description,
            due_at=due_at,
            priority=priority,
            category=category.strip() if category else None
        )

        return TaskRepository.create(db, task)

    # Retrieve all tasks
    @staticmethod
    def get_tasks(db: Session, owner_id: int):
        return TaskRepository.get_all_by_owner(db, owner_id)

    # Retrieve one task
    @staticmethod
    def get_task(db: Session, task_id: int, owner_id: int):
        task = TaskRepository.get_by_id(db, task_id, owner_id)

        if task is None:
            raise HTTPException(404, "Task not found")

        return task

    # Update task details
    @staticmethod
    def update_task(
        db: Session,
        task_id: int,
        owner_id: int,
        updates: dict
    ):

        allowed = {
            "title", "description", "due_at",
            "priority", "category", "progress", "status"
        }

        if not updates or not set(updates).issubset(allowed):
            raise HTTPException(400, "Invalid task update fields")

        if "title" in updates:
            title = updates["title"]

            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
                raise HTTPException(400, "Invalid task title")

            updates["title"] = title.strip()

        if "priority" in updates:
            priority = updates["priority"]

            if priority not in {"low", "medium", "high"}:
                raise HTTPException(400, "Invalid task priority")

        if "due_at" in updates:
            TaskService.validate_datetime(updates["due_at"])

        if "progress" in updates and updates["progress"] is None:
            updates.pop("progress")
        status = updates.pop("status", None)
        if status == "completed":
            TaskService.complete_task(db, task_id, owner_id)
            updates["progress"] = 100
        elif status:
            updates["status"] = status
            updates["completed_at"] = None
            if status == "pending":
                updates.setdefault("progress", 0)
        if not updates:
            return TaskService.get_task(db, task_id, owner_id)

        task = TaskRepository.update(
            db, task_id, owner_id, updates
        )

        if task is None:
            raise HTTPException(404, "Task not found")

        return task

    # Complete a task
    @staticmethod
    def complete_task(db: Session, task_id: int, owner_id: int):

        task = TaskService.get_task(db, task_id, owner_id)

        # Avoid recording duplicate completion logs
        if task.status == "completed":
            return task

        # Get current Pakistan time
        now = datetime.now(ZoneInfo("Asia/Karachi"))

        # Update completion status and timestamp
        updated_task = TaskRepository.update(
            db,
            task_id,
            owner_id,
            {
                "status": "completed",
                "progress": 100,
                "completed_at": now
            }
        )

        # Record completed activity in daily logs
        log = DailyLog(
            owner_id=owner_id,
            activity=f"Completed task: {task.title}",
            activity_date=now.date(),
            related_task_id=task_id
        )

        DailyLogRepository.create(db, log)

        return updated_task

    # Record partial completion
    @staticmethod
    def partial_complete_task(
        db: Session,
        task_id: int,
        owner_id: int,
        note: str,
        duration_minutes: int | None = None
    ):

        task = TaskService.get_task(db, task_id, owner_id)

        if not note.strip():
            raise HTTPException(400, "Progress note cannot be empty")

        if duration_minutes is not None and duration_minutes <= 0:
            raise HTTPException(400, "Duration must be positive")

        now = datetime.now(ZoneInfo("Asia/Karachi"))

        # Mark task as partially completed
        updated_task = TaskRepository.update(
            db,
            task_id,
            owner_id,
            {
                "status": "partially_completed",
                "completed_at": None
            }
        )

        # Record actual progress
        log = DailyLog(
            owner_id=owner_id,
            activity=f"Partial progress: {task.title}",
            duration_minutes=duration_minutes,
            activity_date=now.date(),
            related_task_id=task_id,
            notes=note.strip()
        )

        DailyLogRepository.create(db, log)

        return updated_task

    # Postpone a task
    @staticmethod
    def postpone_task(
        db: Session,
        task_id: int,
        owner_id: int,
        new_due_at: datetime
    ):

        TaskService.get_task(db, task_id, owner_id)
        TaskService.validate_datetime(new_due_at)

        return TaskRepository.update(
            db,
            task_id,
            owner_id,
            {
                "due_at": new_due_at,
                "status": "postponed",
                "completed_at": None
            }
        )

    # Delete a task
    @staticmethod
    def delete_task(db: Session, task_id: int, owner_id: int):

        deleted = TaskRepository.delete(
            db, task_id, owner_id
        )

        if not deleted:
            raise HTTPException(404, "Task not found")

        return True
