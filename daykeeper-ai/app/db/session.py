#I have Three important concepts heir ,
#Engine = They established the connection between the python object and Database operation
#Session = They provide workspece for the performing the operation
#get_db() = They give connection to database and close it after used them 

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session,sessionmaker

from app.config import DATABASE_URL


if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is missing. Add this to your project .env file."
    )


#Create database Engine ,That communicate between the database and python

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True

)

#Create the database Session factory , that give place to database to performed actions

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)

#Previde the session to fastapi when they request and also close it 

def get_db()-> Generator[Session,None,None]:
    db=SessionLocal()

    try:
        yield db

    finally:
        db.close()
