
# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import select and delete for database queries
from sqlalchemy import select, delete

# Import ConversationSession model
from app.models.conversation_session import ConversationSession

# Import Message model
from app.models.message import Message


# Define ConversationRepository class
class ConversationRepository:

    # Create a new conversation session
    @staticmethod
    def create(
        db: Session,
        owner_id: int,
        title: str | None = None
    ) -> ConversationSession:

        # Create a new conversation object
        conversation = ConversationSession(
            owner_id=owner_id,
            title=title
        )

        # Add conversation to database session
        db.add(conversation)

        # Save changes to PostgreSQL
        db.commit()

        # Refresh object with database-generated values
        db.refresh(conversation)

        # Return created conversation
        return conversation

    # Retrieve one conversation while checking ownership
    @staticmethod
    def get_by_id(
        db: Session,
        conversation_id: int,
        owner_id: int
    ) -> ConversationSession | None:

        # Build query using conversation ID and owner ID
        statement = select(ConversationSession).where(
            ConversationSession.id == conversation_id,
            ConversationSession.owner_id == owner_id
        )

        # Execute query and return one result or None
        return db.execute(statement).scalar_one_or_none()

    # Retrieve all conversations belonging to a user
    @staticmethod
    def get_all_by_owner(
        db: Session,
        owner_id: int
    ) -> list[ConversationSession]:

        # Select only conversations owned by this user
        statement = (
            select(ConversationSession)
            .where(ConversationSession.owner_id == owner_id)
            .order_by(ConversationSession.updated_at.desc())
        )

        # Execute query and return all matching conversations
        return list(db.scalars(statement).all())

    # Update the title of an existing conversation
    @staticmethod
    def update(
        db: Session,
        conversation_id: int,
        owner_id: int,
        title: str
    ) -> ConversationSession | None:

        # Find conversation and verify ownership
        conversation = ConversationRepository.get_by_id(
            db, conversation_id, owner_id
        )

        # Stop if conversation does not exist or is not owned by user
        if conversation is None:
            return None

        # Update conversation title
        conversation.title = title

        # Save updated title
        db.commit()

        # Refresh object with database values
        db.refresh(conversation)

        # Return updated conversation
        return conversation

    # Delete a conversation and its associated messages
    @staticmethod
    def delete(
        db: Session,
        conversation_id: int,
        owner_id: int
    ) -> bool:

        # Find conversation and verify ownership
        conversation = ConversationRepository.get_by_id(
            db, conversation_id, owner_id
        )

        # Return False if conversation was not found
        if conversation is None:
            return False

        # Delete messages belonging to this conversation
        db.execute(
            delete(Message).where(
                Message.session_id == conversation_id,
                Message.owner_id == owner_id
            )
        )

        # Delete the conversation itself
        db.delete(conversation)

        # Save both deletions to PostgreSQL
        db.commit()

        # Confirm successful deletion
        return True
