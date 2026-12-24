# Import FastAPI error handling
from fastapi import HTTPException

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import Message model
from app.models.message import Message

# Import repositories
from app.repositories.message_repository import MessageRepository
from app.repositories.conversation_repository import ConversationRepository


# Define MessageService class
class MessageService:

    # Create a new message inside a conversation
    @staticmethod
    def create_message(
        db: Session,
        session_id: int,
        owner_id: int,
        role: str,
        content: str
    ) -> Message:

        # Check that the conversation belongs to this user
        conversation = ConversationRepository.get_by_id(
            db, session_id, owner_id
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        # Validate message role
        role = role.strip().lower()

        if role not in {"user", "assistant"}:
            raise HTTPException(
                status_code=400,
                detail="Role must be user or assistant"
            )

        # Validate message content
        content = content.strip()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Message content cannot be empty"
            )

        # Save message through repository
        return MessageRepository.create(
            db=db,
            session_id=session_id,
            owner_id=owner_id,
            role=role,
            content=content
        )

    # Retrieve all messages from a conversation
    @staticmethod
    def get_messages(
        db: Session,
        session_id: int,
        owner_id: int
    ) -> list[Message]:

        # Verify conversation ownership first
        conversation = ConversationRepository.get_by_id(
            db, session_id, owner_id
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        # Retrieve messages through repository
        return MessageRepository.get_all_by_session(
            db, session_id, owner_id
        )

    # Retrieve one message
    @staticmethod
    def get_message(
        db: Session,
        message_id: int,
        owner_id: int
    ) -> Message:

        message = MessageRepository.get_by_id(
            db, message_id, owner_id
        )

        if message is None:
            raise HTTPException(
                status_code=404,
                detail="Message not found"
            )

        return message

    # Update message content
    @staticmethod
    def update_message(
        db: Session,
        message_id: int,
        owner_id: int,
        content: str
    ) -> Message:

        # Validate content
        content = content.strip()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Message content cannot be empty"
            )

        # Update through repository
        message = MessageRepository.update(
            db=db,
            message_id=message_id,
            owner_id=owner_id,
            content=content
        )

        if message is None:
            raise HTTPException(
                status_code=404,
                detail="Message not found"
            )

        return message

    # Delete a message
    @staticmethod
    def delete_message(
        db: Session,
        message_id: int,
        owner_id: int
    ) -> bool:

        deleted = MessageRepository.delete(
            db, message_id, owner_id
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Message not found"
            )

        return True