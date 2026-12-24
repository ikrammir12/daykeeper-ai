
# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import select for database queries
from sqlalchemy import select

# Import SavedMemory model
from app.models.saved_memory import SavedMemory


# Define the SavedMemoryRepository class
class SavedMemoryRepository:

    # Create and save a new memory
    @staticmethod
    def create(
        db: Session,
        owner_id: int,
        title: str,
        content: str,
        category: str | None = None
    ) -> SavedMemory:

        # Create a new memory object
        memory = SavedMemory(
            owner_id=owner_id,
            title=title,
            content=content,
            category=category
        )

        # Add memory to the database session
        db.add(memory)

        # Save changes to PostgreSQL
        db.commit()

        # Refresh the object with database-generated values
        db.refresh(memory)

        # Return the created memory
        return memory

    # Get one memory while checking user ownership
    @staticmethod
    def get_by_id(
        db: Session,
        memory_id: int,
        owner_id: int
    ) -> SavedMemory | None:

        # Build query using memory ID and owner ID
        statement = select(SavedMemory).where(
            SavedMemory.id == memory_id,
            SavedMemory.owner_id == owner_id
        )

        # Execute query and return one result or None
        return db.execute(statement).scalar_one_or_none()

    # Get all memories belonging to a user
    @staticmethod
    def get_all_by_owner(
        db: Session,
        owner_id: int
    ) -> list[SavedMemory]:

        # Select only memories owned by this user
        statement = (
            select(SavedMemory)
            .where(SavedMemory.owner_id == owner_id)
            .order_by(SavedMemory.created_at.desc())
        )

        # Execute query and return all matching memories
        return list(db.scalars(statement).all())

    # Update an existing memory
    @staticmethod
    def update(
        db: Session,
        memory_id: int,
        owner_id: int,
        title: str | None = None,
        content: str | None = None,
        category: str | None = None
    ) -> SavedMemory | None:

        # Find memory and verify ownership
        memory = SavedMemoryRepository.get_by_id(
            db, memory_id, owner_id
        )

        # Stop if memory does not exist or is not owned by user
        if memory is None:
            return None

        # Update supplied fields
        if title is not None:
            memory.title = title

        if content is not None:
            memory.content = content

        if category is not None:
            memory.category = category

        # Save updates
        db.commit()

        # Refresh memory with database values
        db.refresh(memory)

        # Return updated memory
        return memory

    # Delete a memory owned by a specific user
    @staticmethod
    def delete(
        db: Session,
        memory_id: int,
        owner_id: int
    ) -> bool:

        # Find memory and verify ownership
        memory = SavedMemoryRepository.get_by_id(
            db, memory_id, owner_id
        )

        # Return False if memory was not found
        if memory is None:
            return False

        # Mark memory for deletion
        db.delete(memory)

        # Commit deletion to PostgreSQL
        db.commit()

        # Confirm successful deletion
        return True
