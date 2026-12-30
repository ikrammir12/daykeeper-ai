from sqlalchemy.orm import Mapped , mapped_column 
from sqlalchemy import String, DateTime ,func ,ForeignKey
from app.db.base import Base
from datetime import datetime

class Document(Base):
    __tablename__ = "documents"

    id : Mapped[int] = mapped_column(
        primary_key=True
    )
    owner_id : Mapped[int]=mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    original_filename :Mapped[str]=mapped_column(String(100))
    storage_path: Mapped[str] = mapped_column(
    "stroage_path",
    nullable=False
)
    content_type:Mapped[str] = mapped_column(
        nullable= False
    )
    size_bytes : Mapped[int] = mapped_column(
        nullable=False
    )
    page_count: Mapped[int | None] = mapped_column(nullable=True)
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at : Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False

    )

