# Import FastAPI tools
from fastapi import APIRouter, Depends

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import database dependency
from app.db.session import get_db

# Import NoteService
from app.services.note_service import NoteService

# Import Note request schemas
from app.schemas import NoteCreateRequest, NoteUpdateRequest


# Create Note API router
router = APIRouter(
    prefix="/api/notes",
    tags=["Notes"]
)


# Create a new note
@router.post("")
def create_note(
    owner_id: int,
    request: NoteCreateRequest,
    db: Session = Depends(get_db)
):

    # Save note through service
    note = NoteService.create_note(
        db=db,
        owner_id=owner_id,
        title=request.title,
        content=request.content
    )

    return {
        "message": "Note created successfully",
        "id": note.id,
        "title": note.title,
        "content": note.content
    }


# Retrieve all notes belonging to a user
@router.get("")
def get_all_notes(
    owner_id: int,
    db: Session = Depends(get_db)
):

    # Retrieve notes through service
    notes = NoteService.get_notes(db, owner_id)

    return {
        "owner_id": owner_id,
        "total_notes": len(notes),
        "notes": [
            {
                "id": note.id,
                "title": note.title,
                "created_at": note.created_at,
                "content": note.content
            }
            for note in notes
        ]
    }


# Retrieve one note
@router.get("/{note_id}")
def get_single_note(
    note_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    note = NoteService.get_note(
        db=db,
        note_id=note_id,
        owner_id=owner_id
    )

    return {
        "id": note.id,
        "owner_id": note.owner_id,
        "title": note.title,
        "content": note.content
    }


# Update an existing note
@router.patch("/{note_id}")
def update_note(
    note_id: int,
    owner_id: int,
    request: NoteUpdateRequest,
    db: Session = Depends(get_db)
):

    # Extract only fields provided by the client
    updates = request.model_dump(exclude_unset=True)

    # Update note through service
    note = NoteService.update_note(
        db=db,
        note_id=note_id,
        owner_id=owner_id,
        title=updates.get("title"),
        content=updates.get("content")
    )

    return {
        "message": "Note updated successfully",
        "id": note.id,
        "title": note.title,
        "content": note.content
    }


# Delete a note
@router.delete("/{note_id}")
def delete_note(
    note_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    NoteService.delete_note(
        db=db,
        note_id=note_id,
        owner_id=owner_id
    )

    return {
        "message": "Note deleted successfully",
        "note_id": note_id
    }