"""Database model for scheduled reminders."""

from datetime import datetime

from sqlalchemy import String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # The next scheduled execution time.
    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True
    )

    # Timezone used when interpreting the user's reminder request.
    timezone: Mapped[str] = mapped_column(
        String(64),
        default="Asia/Karachi",
        nullable=False
    )

    # Example: FREQ=DAILY;INTERVAL=1
    # NULL means this is a one-time reminder.
    recurrence_rule: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    category: Mapped[str] = mapped_column(String(20), default="other", server_default="other", nullable=False)
    # scheduled, sent, failed, cancelled
    status: Mapped[str] = mapped_column(
        String(30),
        default="scheduled",
        nullable=False,
        index=True
    )

    # Supported channels: desktop, console and in_app.
    channel: Mapped[str] = mapped_column(
        String(30),
        default="desktop",
        nullable=False
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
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