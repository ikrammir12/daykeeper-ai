"""User-specific reminder preferences."""

from datetime import datetime, time

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    Boolean,
    Time,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReminderSettings(Base):
    __tablename__ = "reminder_settings"

    id: Mapped[int] = mapped_column(primary_key=True)

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        unique=True,
        index=True
    )

    timezone: Mapped[str] = mapped_column(
        String(64),
        default="Asia/Karachi",
        nullable=False
    )

    default_channel: Mapped[str] = mapped_column(
        String(30),
        default="desktop",
        nullable=False
    )

    quiet_hours_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    quiet_hours_start: Mapped[time | None] = mapped_column(
        Time,
        nullable=True
    )

    quiet_hours_end: Mapped[time | None] = mapped_column(
        Time,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )