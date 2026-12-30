from sqlalchemy import String, Text, ForeignKey, DateTime, func

#Import sqlachmy modern orm typing tools
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from app.db.base import Base


class Note(Base):
    #set the database table Name 
    __tablename__="notes"

    id:Mapped[int]=mapped_column(primary_key=True)

    #Connect each note to their owner in the user table
    owner_id : Mapped[int]=mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )
    #Store note title
    title:Mapped[str] = mapped_column(String(200),nullable=False)

    #Store the full note content as long text
    content : Mapped[str]=mapped_column(
        Text,
        nullable=False


    ) 
    #Automatically store the creation timestamp

    created_at : Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    #Automatically Store the last update timestep
    update_at : Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False

    )
