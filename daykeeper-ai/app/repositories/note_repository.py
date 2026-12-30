
# Import SQLAlchemy Session for database operations
from sqlalchemy.orm import Session

# Import select to construct database queries
from sqlalchemy import select

# Import the Note model
from app.models.note import Note


# Define the NoteRepository class
class NoteRepository:

    # Create and save a new note
    @staticmethod
    def create(
        db: Session,
        owner_id: int,
        title: str,
        content: str
    ) -> Note:

        # Create a new Note object
        note = Note(
            owner_id=owner_id,
            title=title,
            content=content
        )

        # Add the note to the database session
        db.add(note)

        # Save the changes permanently
        db.commit()

        # Load the generated ID and database values
        db.refresh(note)

        # Return the newly created note
        return note

    # Retrieve one note belonging to a specific user
    @staticmethod
    def get_by_id(
        db: Session,
        note_id: int,
        owner_id: int
    ) -> Note | None:

        # Build a query matching both note ID and owner ID
        statement = select(Note).where(
            Note.id == note_id,
            Note.owner_id == owner_id
        )

        # Execute the query and return one result or None
        return db.execute(statement).scalar_one_or_none()

    # Retrieve all notes belonging to a specific user
    @staticmethod
    def get_all_by_owner(
        db: Session,
        owner_id: int
    ) -> list[Note]:

        # Build a query that only selects this user's notes
        statement = (
            select(Note)
            .where(Note.owner_id == owner_id)
            .order_by(Note.created_at.desc())
        )

        # Execute the query and return all matching notes
        return list(db.scalars(statement).all())

    # Update an existing note owned by a specific user
    @staticmethod
    def update(
        db: Session,
        note_id: int,
        owner_id: int,
        title: str | None = None,
        content: str | None = None
    ) -> Note | None:

        # Retrieve the note while checking ownership
        note = NoteRepository.get_by_id(db, note_id, owner_id)

        # Return None if the note does not exist or belongs to another user
        if note is None:
            return None

        # Update the title only when a new title is provided
        if title is not None:
            note.title = title

        # Update the content only when new content is provided
        if content is not None:
            note.content = content

        # Save the updated values
        db.commit()

        # Refresh the object with database values
        db.refresh(note)

        # Return the updated note
        return note

    # Delete a note owned by a specific user
    @staticmethod
    def delete(
        db: Session,
        note_id: int,
        owner_id: int
    ) -> bool:

        # Retrieve the note while checking ownership
        note = NoteRepository.get_by_id(db, note_id, owner_id)

        # Return False if the note does not exist or is not owned by this user
        if note is None:
            return False

        # Mark the note for deletion
        db.delete(note)

        # Apply the deletion to the database
        db.commit()

        # Confirm successful deletion
        return True
