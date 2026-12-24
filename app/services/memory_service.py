# Import FastAPI error handling
from fastapi import HTTPException

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import SavedMemory model
from app.models.saved_memory import SavedMemory

# Import memory repository
from app.repositories.memory_repository import SavedMemoryRepository


# Define MemoryService class
class MemoryService:

    # Explicitly save a new memory
    @staticmethod
    def save_memory(
        db: Session,
        owner_id: int,
        title: str,
        content: str,
        category: str | None = None
    ) -> SavedMemory:

        # Validate title
        title = title.strip()

        if not title or len(title) > 200:
            raise HTTPException(
                status_code=400,
                detail="Title must contain 1 to 200 characters"
            )

        # Validate memory content
        if not content.strip():
            raise HTTPException(
                status_code=400,
                detail="Memory content cannot be empty"
            )

        # Validate optional category
        if category is not None:
            category = category.strip() or None

            if category is not None and len(category) > 100:
                raise HTTPException(
                    status_code=400,
                    detail="Category cannot exceed 100 characters"
                )

        # Save memory through repository
        return SavedMemoryRepository.create(
            db=db,
            owner_id=owner_id,
            title=title,
            content=content,
            category=category
        )

    # Retrieve all memories belonging to a user
    @staticmethod
    def get_memories(
        db: Session,
        owner_id: int
    ) -> list[SavedMemory]:

        return SavedMemoryRepository.get_all_by_owner(
            db, owner_id
        )

    # Retrieve one memory belonging to a user
    @staticmethod
    def get_memory(
        db: Session,
        memory_id: int,
        owner_id: int
    ) -> SavedMemory:

        memory = SavedMemoryRepository.get_by_id(
            db, memory_id, owner_id
        )

        if memory is None:
            raise HTTPException(
                status_code=404,
                detail="Memory not found"
            )

        return memory

    # Update an existing memory
    @staticmethod
    def update_memory(
        db: Session,
        memory_id: int,
        owner_id: int,
        title: str | None = None,
        content: str | None = None,
        category: str | None = None
    ) -> SavedMemory:

        # Require at least one field to update
        if title is None and content is None and category is None:
            raise HTTPException(
                status_code=400,
                detail="Provide at least one field to update"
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
                detail="Memory content cannot be empty"
            )

        # Validate category if provided
        if category is not None and len(category.strip()) > 100:
            raise HTTPException(
                status_code=400,
                detail="Category cannot exceed 100 characters"
            )

        # Update through repository
        memory = SavedMemoryRepository.update(
            db=db,
            memory_id=memory_id,
            owner_id=owner_id,
            title=title,
            content=content,
            category=category.strip() if category is not None else None
        )

        if memory is None:
            raise HTTPException(
                status_code=404,
                detail="Memory not found"
            )

        return memory

    # Delete a saved memory
    @staticmethod
    def delete_memory(
        db: Session,
        memory_id: int,
        owner_id: int
    ) -> bool:

        deleted = SavedMemoryRepository.delete(
            db, memory_id, owner_id
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Memory not found"
            )

        return True