# Import FastAPI error handling
from fastapi import HTTPException

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import Conversation model
from app.models.conversation_session import ConversationSession

# Import Conversation repository
from app.repositories.conversation_repository import ConversationRepository


# Define ConversationService class
class ConversationService:

    # Create a new conversation session
    @staticmethod
    def create_conversation(
        db: Session,
        owner_id: int,
        title: str | None = None
    ) -> ConversationSession:

        # Validate optional title
        if title is not None:
            title = title.strip()

            if not title or len(title) > 200:
                raise HTTPException(
                    status_code=400,
                    detail="Title must contain 1 to 200 characters"
                )

        # Create conversation through repository
        return ConversationRepository.create(
            db=db,
            owner_id=owner_id,
            title=title
        )

    # Retrieve all conversations belonging to a user
    @staticmethod
    def get_conversations(
        db: Session,
        owner_id: int
    ) -> list[ConversationSession]:

        return ConversationRepository.get_all_by_owner(
            db, owner_id
        )

    # Retrieve one conversation
    @staticmethod
    def get_conversation(
        db: Session,
        conversation_id: int,
        owner_id: int
    ) -> ConversationSession:

        conversation = ConversationRepository.get_by_id(
            db, conversation_id, owner_id
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        return conversation

    # Update conversation title
    @staticmethod
    def update_conversation(
        db: Session,
        conversation_id: int,
        owner_id: int,
        title: str
    ) -> ConversationSession:

        # Validate title
        title = title.strip()

        if not title or len(title) > 200:
            raise HTTPException(
                status_code=400,
                detail="Title must contain 1 to 200 characters"
            )

        # Update through repository
        conversation = ConversationRepository.update(
            db=db,
            conversation_id=conversation_id,
            owner_id=owner_id,
            title=title
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        return conversation

    # Delete a conversation and its messages
    @staticmethod
    def delete_conversation(
        db: Session,
        conversation_id: int,
        owner_id: int
    ) -> bool:

        deleted = ConversationRepository.delete(
            db, conversation_id, owner_id
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        return True