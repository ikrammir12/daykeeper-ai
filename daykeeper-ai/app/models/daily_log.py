from datetime import datetime, date
from sqlalchemy import String, Text, Date, Integer, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class DailyLog(Base):
    __tablename__ = "daily_logs"

    id: Mapped[int] = mapped_column(primary_key=True)

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )

    activity: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    duration_minutes: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    activity_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    related_task_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id"), nullable=True
    )

    notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )