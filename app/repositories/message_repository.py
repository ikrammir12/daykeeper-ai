
# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import select for database queries
from sqlalchemy import select

# Import Message model
from app.models.message import Message

# Import ConversationSession model
from app.models.conversation_session import ConversationSession


# Define MessageRepository class
class MessageRepository:

    # Create and save a new message
    @staticmethod
    def create(
        db: Session,
        session_id: int,
        owner_id: int,
        role: str,
        content: str
    ) -> Message:

        # Verify that the conversation belongs to this user
        conversation = db.execute(
            select(ConversationSession).where(
                ConversationSession.id == session_id,
                ConversationSession.owner_id == owner_id
            )
        ).scalar_one_or_none()

        # Stop if conversation does not exist or is not owned by user
        if conversation is None:
            raise ValueError("Conversation not found or access denied")

        # Create a new message object
        message = Message(
            session_id=session_id,
            owner_id=owner_id,
            role=role,
            content=content
        )

        # Add message to database session
        db.add(message)

        # Save changes to PostgreSQL
        db.commit()

        # Refresh object with database-generated values
        db.refresh(message)

        # Return created message
        return message

    # Retrieve one message while checking ownership
    @staticmethod
    def get_by_id(
        db: Session,
        message_id: int,
        owner_id: int
    ) -> Message | None:

        # Build query using message ID and owner ID
        statement = select(Message).where(
            Message.id == message_id,
            Message.owner_id == owner_id
        )

        # Execute query and return one result or None
        return db.execute(statement).scalar_one_or_none()

    # Retrieve all messages from a specific conversation
    @staticmethod
    def get_all_by_session(
        db: Session,
        session_id: int,
        owner_id: int
    ) -> list[Message]:

        # Verify that the conversation belongs to this user
        conversation = db.execute(
            select(ConversationSession).where(
                ConversationSession.id == session_id,
                ConversationSession.owner_id == owner_id
            )
        ).scalar_one_or_none()

        # Return an empty list if conversation is unavailable
        if conversation is None:
            return []

        # Retrieve messages belonging to this user and session
        statement = (
            select(Message)
            .where(
                Message.session_id == session_id,
                Message.owner_id == owner_id
            )
            .order_by(Message.created_at.asc())
        )

        # Execute query and return messages in chronological order
        return list(db.scalars(statement).all())

    # Update the content of an existing message
    @staticmethod
    def update(
        db: Session,
        message_id: int,
        owner_id: int,
        content: str
    ) -> Message | None:

        # Find message and verify ownership
        message = MessageRepository.get_by_id(
            db, message_id, owner_id
        )

        # Stop if message does not exist or is not owned by user
        if message is None:
            return None

        # Update message content
        message.content = content

        # Save updated message
        db.commit()

        # Refresh object with database values
        db.refresh(message)

        # Return updated message
        return message

    # Delete a message owned by a specific user
    @staticmethod
    def delete(
        db: Session,
        message_id: int,
        owner_id: int
    ) -> bool:

        # Find message and verify ownership
        message = MessageRepository.get_by_id(
            db, message_id, owner_id
        )

        # Return False if message was not found
        if message is None:
            return False

        # Mark message for deletion
        db.delete(message)

        # Commit deletion to PostgreSQL
        db.commit()

        # Confirm successful deletion
        return True
