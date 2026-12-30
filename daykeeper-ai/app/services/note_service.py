# Import FastAPI error handling
from fastapi import HTTPException

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import Note model
from app.models.note import Note

# Import Note repository
from app.repositories.note_repository import NoteRepository


# Define NoteService class
class NoteService:

    # Create a new note
    @staticmethod
    def create_note(
        db: Session,
        owner_id: int,
        title: str,
        content: str
    ) -> Note:

        # Validate title
        title = title.strip()

        if not title or len(title) > 200:
            raise HTTPException(
                status_code=400,
                detail="Title must contain 1 to 200 characters"
            )

        # Validate content
        if not content.strip():
            raise HTTPException(
                status_code=400,
                detail="Note content cannot be empty"
            )

        # Save note through repository
        return NoteRepository.create(
            db=db,
            owner_id=owner_id,
            title=title,
            content=content
        )

    # Retrieve all notes belonging to a user
    @staticmethod
    def get_notes(
        db: Session,
        owner_id: int
    ) -> list[Note]:

        return NoteRepository.get_all_by_owner(db, owner_id)

    # Retrieve one note belonging to a user
    @staticmethod
    def get_note(
        db: Session,
        note_id: int,
        owner_id: int
    ) -> Note:

        note = NoteRepository.get_by_id(
            db, note_id, owner_id
        )

        if note is None:
            raise HTTPException(
                status_code=404,
                detail="Note not found"
            )

        return note

    # Update an existing note
    @staticmethod
    def update_note(
        db: Session,
        note_id: int,
        owner_id: int,
        title: str | None = None,
        content: str | None = None
    ) -> Note:

        # Require at least one field to update
        if title is None and content is None:
            raise HTTPException(
                status_code=400,
                detail="Provide a title or content to update"
            )

        # Validate title if provided
        if title is not None:
            title = title.strip()

            if not title or len(title) > 200:
                raise HTTPException(
                    status_code=400,
                    detail="Title must contain 1 to 200 characters"
                )

        # Validate content if provided
        if content is not None and not content.strip():
            raise HTTPException(
                status_code=400,
                detail="Note content cannot be empty"
            )

        # Update through repository
        note = NoteRepository.update(
            db=db,
            note_id=note_id,
            owner_id=owner_id,
            title=title,
            content=content
        )

        if note is None:
            raise HTTPException(
                status_code=404,
                detail="Note not found"
            )

        return note

    # Delete a note
    @staticmethod
    def delete_note(
        db: Session,
        note_id: int,
        owner_id: int
    ) -> bool:

        deleted = NoteRepository.delete(
            db, note_id, owner_id
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Note not found"
            )

        return True