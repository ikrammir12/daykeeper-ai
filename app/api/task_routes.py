from fastapi import HTTPException
from app.voice.speech_to_text import listen_and_transcribe
from app.schemas import TaskExtractionRequest
from app.services.task_extraction_service import TaskExtractionService
from app.services.llm_service import LLMServiceError
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.task_service import TaskService
from app.schemas import (
    TaskCreateRequest,
    TaskUpdateRequest,
    TaskPartialRequest,
    TaskPostponeRequest
)

router = APIRouter(prefix="/api/tasks", tags=["Tasks"])


def task_response(task):
    return {
        "id": task.id,
        "owner_id": task.owner_id,
        "title": task.title,
        "description": task.description,
        "due_at": task.due_at,
        "priority": task.priority,
        "category": task.category,
        "status": task.status,
        "progress": task.progress,
        "created_at": task.created_at,
        "completed_at": task.completed_at
    }


@router.post("")
def create_task(
    owner_id: int,
    request: TaskCreateRequest,
    db: Session = Depends(get_db)
):
    task = TaskService.create_task(
        db=db,
        owner_id=owner_id,
        **request.model_dump()
    )
    return task_response(task)


@router.get("")
def get_tasks(
    owner_id: int,
    db: Session = Depends(get_db)
):
    tasks = TaskService.get_tasks(db, owner_id)
    return {
        "total": len(tasks),
        "tasks": [task_response(task) for task in tasks]
    }

# Create a task using a voice command
@router.post("/from-voice")
def create_task_from_voice(
    owner_id: int,
    db: Session = Depends(get_db)
):
    # Step 1: Listen and convert speech into text
    spoken_text = listen_and_transcribe()

    # Step 2: Handle speech recognition failures
    if (
        spoken_text == "Could not understand audio."
        or spoken_text.startswith("Recognition error:")
    ):
        return {
            "created": False,
            "error": spoken_text
        }

    # Step 3: Extract task fields using Groq
    try:
        extracted = TaskExtractionService.extract_task(spoken_text)

    except LLMServiceError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

    # Step 4: Ask for clarification if the command is ambiguous
    if extracted.needs_clarification:
        return {
            "created": False,
            "needs_clarification": True,
            "question": extracted.clarification_question,
            "spoken_text": spoken_text,
            "extracted_fields": extracted.model_dump()
        }

    # Step 5: Save task to PostgreSQL
    task = TaskService.create_task(
        db=db,
        owner_id=owner_id,
        title=extracted.title,
        description=extracted.description,
        due_at=extracted.due_at,
        priority=extracted.priority,
        category=extracted.category
    )

    # Step 6: Return result
    return {
        "created": True,
        "spoken_text": spoken_text,
        "message": "Voice task created successfully",
        "task": task_response(task)
    }

@router.get("/{task_id}")
def get_task(
    task_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    return task_response(
        TaskService.get_task(db, task_id, owner_id)
    )


@router.patch("/{task_id}")
def update_task(
    task_id: int,
    owner_id: int,
    request: TaskUpdateRequest,
    db: Session = Depends(get_db)
):
    task = TaskService.update_task(
        db,
        task_id,
        owner_id,
        request.model_dump(exclude_unset=True)
    )
    return task_response(task)


@router.post("/{task_id}/complete")
def complete_task(
    task_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    task = TaskService.complete_task(db, task_id, owner_id)
    return task_response(task)


@router.post("/{task_id}/partial")
def partial_complete_task(
    task_id: int,
    owner_id: int,
    request: TaskPartialRequest,
    db: Session = Depends(get_db)
):
    task = TaskService.partial_complete_task(
        db,
        task_id,
        owner_id,
        request.note,
        request.duration_minutes
    )
    return task_response(task)


@router.post("/{task_id}/postpone")
def postpone_task(
    task_id: int,
    owner_id: int,
    request: TaskPostponeRequest,
    db: Session = Depends(get_db)
):
    task = TaskService.postpone_task(
        db,
        task_id,
        owner_id,
        request.new_due_at
    )
    return task_response(task)


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):
    TaskService.delete_task(db, task_id, owner_id)
    return {"message": "Task deleted", "task_id": task_id}


# Create a task using natural-language input
@router.post("/from-text")
def create_task_from_text(
    owner_id: int,
    request: TaskExtractionRequest,
    db: Session = Depends(get_db)
):

    try:
        # Extract task fields using Groq
        extracted = TaskExtractionService.extract_task(request.text)

    except LLMServiceError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

    # Do not save an ambiguous request
    if extracted.needs_clarification:
        return {
            "created": False,
            "needs_clarification": True,
            "question": extracted.clarification_question,
            "extracted_fields": extracted.model_dump()
        }

    # Save the validated task
    task = TaskService.create_task(
        db=db,
        owner_id=owner_id,
        title=extracted.title,
        description=extracted.description,
        due_at=extracted.due_at,
        priority=extracted.priority,
        category=extracted.category
    )

    return {
        "created": True,
        "message": "Task created successfully",
        "task": task_response(task)
    }