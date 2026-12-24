
# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import select for database queries
from sqlalchemy import select

# Import Document model
from app.models.document import Document


# Define DocumentRepository class
class DocumentRepository:

    # Save a Document object to PostgreSQL
    @staticmethod
    def create(
        db: Session,
        document: Document
    ) -> Document:

        # Add document to the database session
        db.add(document)

        # Commit changes to PostgreSQL
        db.commit()

        # Refresh object with database-generated values
        db.refresh(document)

        # Return saved document
        return document

    # Retrieve one document while checking ownership
    @staticmethod
    def get_by_id(
        db: Session,
        document_id: int,
        owner_id: int
    ) -> Document | None:

        # Build query using document ID and owner ID
        statement = select(Document).where(
            Document.id == document_id,
            Document.owner_id == owner_id
        )

        # Execute query and return one result or None
        return db.execute(statement).scalar_one_or_none()

    # Retrieve all documents belonging to a user
    @staticmethod
    def get_all_by_owner(
        db: Session,
        owner_id: int
    ) -> list[Document]:

        # Select only documents owned by this user
        statement = (
            select(Document)
            .where(Document.owner_id == owner_id)
            .order_by(Document.id.desc())
        )

        # Execute query and return all matching documents
        return list(db.scalars(statement).all())

    # Update editable metadata fields
    @staticmethod
    def update(
        db: Session,
        document_id: int,
        owner_id: int,
        updates: dict
    ) -> Document | None:

        # Find document and verify ownership
        document = DocumentRepository.get_by_id(
            db, document_id, owner_id
        )

        # Stop if document does not exist or is not owned by user
        if document is None:
            return None

        # Prevent changes to identity and ownership fields
        protected_fields = {"id", "owner_id", "created_at", "updated_at"}

        # Get the actual column names defined in the Document model
        valid_fields = set(Document.__table__.columns.keys())

        # Apply only valid, non-protected fields
        for field, value in updates.items():
            if field in valid_fields and field not in protected_fields:
                setattr(document, field, value)

        # Save metadata updates
        db.commit()

        # Refresh object with database values
        db.refresh(document)

        # Return updated document
        return document

    # Delete a document record owned by a specific user
    @staticmethod
    def delete(
        db: Session,
        document_id: int,
        owner_id: int
    ) -> bool:

        # Find document and verify ownership
        document = DocumentRepository.get_by_id(
            db, document_id, owner_id
        )

        # Return False if document was not found
        if document is None:
            return False

        # Mark document record for deletion
        db.delete(document)

        # Commit deletion to PostgreSQL
        db.commit()

        # Confirm successful deletion
        return True
