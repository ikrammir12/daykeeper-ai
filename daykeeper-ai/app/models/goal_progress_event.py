from datetime import datetime
from sqlalchemy import Float, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class GoalProgressEvent(Base):
    __tablename__ = "goal_progress_events"

    id: Mapped[int] = mapped_column(primary_key=True)

    goal_id: Mapped[int] = mapped_column(
        ForeignKey("goals.id"), nullable=False, index=True
    )

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )

    progress_value: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    note: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )