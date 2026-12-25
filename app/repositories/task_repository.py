from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.task import Task


class TaskRepository:

    @staticmethod
    def create(db: Session, task: Task) -> Task:
        db.add(task)
        db.commit()
        db.refresh(task)
        return task

    @staticmethod
    def get_by_id(db: Session, task_id: int, owner_id: int):
        statement = select(Task).where(
            Task.id == task_id,
            Task.owner_id == owner_id
        )
        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_all_by_owner(db: Session, owner_id: int) -> list[Task]:
        statement = (
            select(Task)
            .where(Task.owner_id == owner_id)
            .order_by(Task.created_at.desc())
        )
        return list(db.scalars(statement).all())

    @staticmethod
    def update(db: Session, task_id: int, owner_id: int, updates: dict):
        task = TaskRepository.get_by_id(db, task_id, owner_id)

        if task is None:
            return None

        allowed_fields = {
            "title", "description", "due_at",
            "priority", "category", "status", "completed_at"
        }

        for field, value in updates.items():
            if field in allowed_fields:
                setattr(task, field, value)

        db.commit()
        db.refresh(task)
        return task

    @staticmethod
    def delete(db: Session, task_id: int, owner_id: int) -> bool:
        task = TaskRepository.get_by_id(db, task_id, owner_id)

        if task is None:
            return False

        db.delete(task)
        db.commit()
        return True