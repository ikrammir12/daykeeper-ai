
# Import SQLAlchemy column types and foreign key support
from sqlalchemy import String, Text, ForeignKey, DateTime, func

# Import ORM typing tools
from sqlalchemy.orm import Mapped, mapped_column

# Import Python datetime type
from datetime import datetime

# Import shared model base
from app.db.base import Base


# Define Message database model
class Message(Base):

    # Database table name
    __tablename__ = "messages"

    # Unique message ID
    id: Mapped[int] = mapped_column(primary_key=True)

    # Link message to its conversation session
    session_id: Mapped[int] = mapped_column(
        ForeignKey("conversation_sessions.id"),
        nullable=False
    )

    # Identify who owns the conversation
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    # Identify sender: user or assistant
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Store message text
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Timestamp when message was created
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
