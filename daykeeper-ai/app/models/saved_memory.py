from sqlalchemy import String, Text , ForeignKey , DateTime , func

from sqlalchemy.orm import Mapped,mapped_column
from datetime import datetime

from app.db.base import Base


class SavedMemory(Base):
    __tablename__="saved_memories"

    id:Mapped[int] = mapped_column(primary_key=True,nullable=False)

    #User how own this memory

    owner_id : Mapped[int]= mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )
    title : Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    #Actual memory content
    content : Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    # Optional category for organizing memories
    category: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    # Timestamp when memory was created
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Timestamp when memory was last updated
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
