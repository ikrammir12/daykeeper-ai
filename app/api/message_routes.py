# Import FastAPI tools
from fastapi import APIRouter, Depends

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import database dependency
from app.db.session import get_db

# Import message service
from app.services.message_service import MessageService

# Import request schemas
from app.schemas import MessageCreateRequest, MessageUpdateRequest


# Create message router
router = APIRouter(tags=["Messages"])


# Create a message inside a conversation
@router.post("/api/conversations/{session_id}/messages")
def create_message(
    session_id: int,
    owner_id: int,
    request: MessageCreateRequest,
    db: Session = Depends(get_db)
):

    message = MessageService.create_message(
        db=db,
        session_id=session_id,
        owner_id=owner_id,
        role=request.role,
        content=request.content
    )

    return {
        "message": "Message saved successfully",
        "id": message.id,
        "session_id": message.session_id,
        "owner_id": message.owner_id,
        "role": message.role,
        "content": message.content
    }


# Retrieve all messages from a conversation
@router.get("/api/conversations/{session_id}/messages")
def get_conversation_messages(
    session_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    messages = MessageService.get_messages(
        db=db,
        session_id=session_id,
        owner_id=owner_id
    )

    return {
        "session_id": session_id,
        "total_messages": len(messages),
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at
            }
            for message in messages
        ]
    }


# Retrieve one message
@router.get("/api/messages/{message_id}")
def get_single_message(
    message_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    message = MessageService.get_message(
        db=db,
        message_id=message_id,
        owner_id=owner_id
    )

    return {
        "id": message.id,
        "session_id": message.session_id,
        "role": message.role,
        "content": message.content
    }


# Update a message
@router.patch("/api/messages/{message_id}")
def update_message(
    message_id: int,
    owner_id: int,
    request: MessageUpdateRequest,
    db: Session = Depends(get_db)
):

    message = MessageService.update_message(
        db=db,
        message_id=message_id,
        owner_id=owner_id,
        content=request.content
    )

    return {
        "message": "Message updated successfully",
        "id": message.id,
        "content": message.content
    }


# Delete a message
@router.delete("/api/messages/{message_id}")
def delete_message(
    message_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    MessageService.delete_message(
        db=db,
        message_id=message_id,
        owner_id=owner_id
    )

    return {
        "message": "Message deleted successfully",
        "message_id": message_id
    }