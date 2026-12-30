from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.repositories.task_repository import TaskRepository
from app.repositories.schedule_repository import ScheduleRepository
from app.repositories.daily_log_repository import DailyLogRepository


TIMEZONE = ZoneInfo("Asia/Karachi")


class DailySummaryService:

    @staticmethod
    def get_summary(
        db: Session,
        owner_id: int,
        summary_date: date | None = None
    ):

        # Default to today's date in Pakistan
        if summary_date is None:
            summary_date = datetime.now(TIMEZONE).date()

        # Retrieve user's records
        tasks = TaskRepository.get_all_by_owner(db, owner_id)
        schedules = ScheduleRepository.get_all_by_owner(db, owner_id)
        logs = DailyLogRepository.get_all_by_owner(db, owner_id)

        tasks_by_id = {task.id: task for task in tasks}

        # Keep schedule entries for the selected date
        daily_schedule = [
            entry for entry in schedules
            if entry.planned_start.astimezone(TIMEZONE).date() == summary_date
        ]

        # Keep actual activities for the selected date
        daily_logs = [
            log for log in logs
            if log.activity_date == summary_date
        ]

        # Identify completed and partially completed task IDs
        completed_ids = {
            log.related_task_id
            for log in daily_logs
            if log.related_task_id is not None
            and log.activity.startswith("Completed task:")
        }

        partial_ids = {
            log.related_task_id
            for log in daily_logs
            if log.related_task_id is not None
            and log.activity.startswith("Partial progress:")
        }

        # Compare planned tasks with actual recorded activity
        planned_tasks = []

        for entry in daily_schedule:
            task = tasks_by_id.get(entry.task_id)

            if task is None:
                continue

            if task.id in completed_ids:
                actual_status = "completed"
            elif task.id in partial_ids:
                actual_status = "partially_completed"
            elif task.status == "postponed":
                actual_status = "postponed"
            else:
                actual_status = "not_recorded"

            planned_tasks.append({
                "task_id": task.id,
                "title": task.title,
                "planned_start": entry.planned_start,
                "planned_end": entry.planned_end,
                "actual_status": actual_status
            })

        # Calculate actual recorded time
        total_minutes = sum(
            log.duration_minutes or 0
            for log in daily_logs
        )

        return {
            "date": summary_date,
            "planned_count": len(daily_schedule),
            "completed_count": len(completed_ids),
            "partially_completed_count": len(partial_ids),
            "postponed_count": sum(
                1 for task in planned_tasks
                if task["actual_status"] == "postponed"
            ),
            "total_minutes_recorded": total_minutes,
            "planned_tasks": planned_tasks,
            "actual_activities": [
                {
                    "activity": log.activity,
                    "duration_minutes": log.duration_minutes,
                    "notes": log.notes
                }
                for log in daily_logs
            ]
        }