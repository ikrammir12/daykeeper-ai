# Import FastAPI tools
from fastapi import APIRouter, Depends

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import database dependency
from app.db.session import get_db

# Import conversation service
from app.services.conversation_service import ConversationService

# Import request schemas
from app.schemas import (
    ConversationCreateRequest,
    ConversationUpdateRequest,
    ConversationKnowledgeBaseRequest,
)


# Create conversation router
router = APIRouter(
    prefix="/api/conversations",
    tags=["Conversations"]
)


# Create a new conversation session
@router.post("")
def create_conversation(
    owner_id: int,
    request: ConversationCreateRequest,
    db: Session = Depends(get_db)
):

    conversation = ConversationService.create_conversation(
        db=db,
        owner_id=owner_id,
        title=request.title
    )

    return {
        "message": "Conversation created successfully",
        "id": conversation.id,
        "title": conversation.title,
        "owner_id": conversation.owner_id
    }


# Retrieve all conversations belonging to a user
@router.get("")
def get_all_conversations(
    owner_id: int,
    db: Session = Depends(get_db)
):

    conversations = ConversationService.get_conversations(
        db, owner_id
    )

    return {
        "owner_id": owner_id,
        "total_conversations": len(conversations),
        "conversations": [
            {
                "id": conversation.id,
                "title": conversation.title,
                "created_at": conversation.created_at,
                "updated_at": conversation.updated_at,
                "include_in_knowledge_base": conversation.include_in_knowledge_base
            }
            for conversation in conversations
        ]
    }


# Retrieve one conversation
@router.get("/{conversation_id}")
def get_single_conversation(
    conversation_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    conversation = ConversationService.get_conversation(
        db=db,
        conversation_id=conversation_id,
        owner_id=owner_id
    )

    return {
        "id": conversation.id,
        "owner_id": conversation.owner_id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "include_in_knowledge_base": conversation.include_in_knowledge_base
    }


# Update conversation title
@router.patch("/{conversation_id}")
def update_conversation(
    conversation_id: int,
    owner_id: int,
    request: ConversationUpdateRequest,
    db: Session = Depends(get_db)
):

    conversation = ConversationService.update_conversation(
        db=db,
        conversation_id=conversation_id,
        owner_id=owner_id,
        title=request.title
    )

    return {
        "message": "Conversation updated successfully",
        "id": conversation.id,
        "title": conversation.title
    }


# Delete a conversation and its messages
@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    ConversationService.delete_conversation(
        db=db,
        conversation_id=conversation_id,
        owner_id=owner_id
    )

    return {
        "message": "Conversation deleted successfully",
        "conversation_id": conversation_id
    }

# Select or remove a conversation from the personal knowledge base.
@router.patch("/{conversation_id}/knowledge-base")
def set_conversation_knowledge_base(
    conversation_id: int,
    owner_id: int,
    request: ConversationKnowledgeBaseRequest,
    db: Session = Depends(get_db),
):
    conversation = ConversationService.get_conversation(
        db=db,
        conversation_id=conversation_id,
        owner_id=owner_id,
    )
    conversation.include_in_knowledge_base = request.include_in_knowledge_base
    db.commit()
    db.refresh(conversation)

    return {
        "message": (
            "Conversation selected for knowledge base. Re-index to include it."
            if conversation.include_in_knowledge_base
            else "Conversation removed from knowledge base. Re-index to remove its chunks."
        ),
        "conversation_id": conversation.id,
        "include_in_knowledge_base": conversation.include_in_knowledge_base,
    }
