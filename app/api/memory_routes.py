# Import FastAPI tools
from fastapi import APIRouter, Depends

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import database dependency
from app.db.session import get_db

# Import MemoryService
from app.services.memory_service import MemoryService

# Import memory request schemas
from app.schemas import MemoryCreateRequest, MemoryUpdateRequest


# Create Saved Memory API router
router = APIRouter(
    prefix="/api/memories",
    tags=["Saved Memories"]
)


# Explicitly save a new memory
@router.post("")
def save_memory(
    owner_id: int,
    request: MemoryCreateRequest,
    db: Session = Depends(get_db)
):

    # Save memory through service
    memory = MemoryService.save_memory(
        db=db,
        owner_id=owner_id,
        title=request.title,
        content=request.content,
        category=request.category
    )

    return {
        "message": "Memory saved successfully",
        "id": memory.id,
        "title": memory.title,
        "content": memory.content,
        "category": memory.category
    }


# Retrieve all saved memories
@router.get("")
def get_all_memories(
    owner_id: int,
    db: Session = Depends(get_db)
):

    memories = MemoryService.get_memories(db, owner_id)

    return {
        "owner_id": owner_id,
        "total_memories": len(memories),
        "memories": [
            {
                "id": memory.id,
                "title": memory.title,
                "created_at": memory.created_at,
                "content": memory.content,
                "category": memory.category
            }
            for memory in memories
        ]
    }


# Retrieve one saved memory
@router.get("/{memory_id}")
def get_single_memory(
    memory_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    memory = MemoryService.get_memory(
        db=db,
        memory_id=memory_id,
        owner_id=owner_id
    )

    return {
        "id": memory.id,
        "owner_id": memory.owner_id,
        "title": memory.title,
        "content": memory.content,
        "category": memory.category
    }


# Update a saved memory
@router.patch("/{memory_id}")
def update_memory(
    memory_id: int,
    owner_id: int,
    request: MemoryUpdateRequest,
    db: Session = Depends(get_db)
):

    # Extract only fields provided by the client
    updates = request.model_dump(exclude_unset=True)

    # Update memory through service
    memory = MemoryService.update_memory(
        db=db,
        memory_id=memory_id,
        owner_id=owner_id,
        title=updates.get("title"),
        content=updates.get("content"),
        category=updates.get("category")
    )

    return {
        "message": "Memory updated successfully",
        "id": memory.id,
        "title": memory.title,
        "content": memory.content,
        "category": memory.category
    }


# Delete a saved memory
@router.delete("/{memory_id}")
def delete_memory(
    memory_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    MemoryService.delete_memory(
        db=db,
        memory_id=memory_id,
        owner_id=owner_id
    )

    return {
        "message": "Memory deleted successfully",
        "memory_id": memory_id
    }