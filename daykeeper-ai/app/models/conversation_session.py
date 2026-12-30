
# Import SQLAlchemy column types and foreign key support
from sqlalchemy import String, ForeignKey, DateTime, func, Boolean, text

# Import ORM typing tools
from sqlalchemy.orm import Mapped, mapped_column

# Import Python datetime type
from datetime import datetime

# Import shared model base
from app.db.base import Base


# Define ConversationSession database model
class ConversationSession(Base):

    # Database table name
    __tablename__ = "conversation_sessions"

    # Unique session ID
    id: Mapped[int] = mapped_column(primary_key=True)

    # User who owns this conversation
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    # Optional title for the conversation
    title: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True
    )

    # Only conversations explicitly selected by the user are indexed for RAG.
    include_in_knowledge_base: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )

    # Timestamp when conversation started
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Timestamp of the latest conversation update
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
