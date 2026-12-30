from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.reminder_repository import ReminderRepository
from app.schemas import (
    ReminderCreateRequest,
    ReminderFromTextRequest,
    ReminderSettingsUpdateRequest,
    ReminderSnoozeRequest,
    ReminderUpdateRequest,
)
from app.services.llm_service import LLMServiceError
from app.services.reminder_extraction_service import ReminderExtractionService
from app.services.reminder_service import ReminderNotFoundError, ReminderService
from app.voice.speech_to_text import listen_and_transcribe

router = APIRouter(prefix="/api/reminders", tags=["Reminders"])


def reminder_response(reminder):
    return {
        "id": reminder.id,
        "owner_id": reminder.owner_id,
        "title": reminder.title,
        "message": reminder.message,
        "due_at": reminder.due_at,
        "timezone": reminder.timezone,
        "recurrence_rule": reminder.recurrence_rule,
        "status": reminder.status,
        "channel": reminder.channel,
        "category": reminder.category,
        "sent_at": reminder.sent_at,
        "created_at": reminder.created_at,
        "updated_at": reminder.updated_at,
    }


def settings_response(settings):
    return {
        "owner_id": settings.owner_id,
        "timezone": settings.timezone,
        "default_channel": settings.default_channel,
        "quiet_hours_enabled": settings.quiet_hours_enabled,
        "quiet_hours_start": settings.quiet_hours_start,
        "quiet_hours_end": settings.quiet_hours_end,
    }


def delivery_response(delivery):
    return {
        "id": delivery.id,
        "reminder_id": delivery.reminder_id,
        "scheduled_for": delivery.scheduled_for,
        "channel": delivery.channel,
        "status": delivery.status,
        "attempts": delivery.attempts,
        "next_retry_at": delivery.next_retry_at,
        "delivered_at": delivery.delivered_at,
        "last_error": delivery.last_error,
    }


def _raise_service_error(error: Exception):
    if isinstance(error, ReminderNotFoundError):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=422, detail=str(error)) from error
    raise error


@router.post("")
def create_reminder(
    owner_id: int,
    request: ReminderCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        reminder = ReminderService.create_reminder(
            db=db,
            owner_id=owner_id,
            **request.model_dump(),
        )
    except (ValueError, ReminderNotFoundError) as error:
        _raise_service_error(error)
    return {"created": True, "reminder": reminder_response(reminder)}


@router.post("/from-text")
def create_reminder_from_text(
    owner_id: int,
    request: ReminderFromTextRequest,
    db: Session = Depends(get_db),
):
    try:
        extracted = ReminderExtractionService.extract_reminder(request.text)
    except LLMServiceError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    if extracted.needs_clarification or extracted.due_at is None:
        return {
            "created": False,
            "needs_clarification": True,
            "question": extracted.clarification_question
            or "What exact date and time should I use?",
            "extracted_fields": extracted.model_dump(),
        }

    try:
        reminder = ReminderService.create_reminder(
            db=db,
            owner_id=owner_id,
            title=extracted.title,
            message=extracted.message,
            due_at=extracted.due_at,
            timezone=extracted.timezone,
            recurrence_rule=extracted.recurrence_rule,
        )
    except ValueError as error:
        _raise_service_error(error)
    return {
        "created": True,
        "message": "Reminder scheduled successfully",
        "reminder": reminder_response(reminder),
    }


@router.post("/from-voice")
def create_reminder_from_voice(
    owner_id: int,
    db: Session = Depends(get_db),
):
    spoken_text = listen_and_transcribe()
    if (
        spoken_text == "Could not understand audio."
        or spoken_text.startswith("Recognition error:")
    ):
        return {"created": False, "error": spoken_text}

    try:
        extracted = ReminderExtractionService.extract_reminder(spoken_text)
    except LLMServiceError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    if extracted.needs_clarification or extracted.due_at is None:
        return {
            "created": False,
            "needs_clarification": True,
            "spoken_text": spoken_text,
            "question": extracted.clarification_question
            or "What exact date and time should I use?",
            "extracted_fields": extracted.model_dump(),
        }

    try:
        reminder = ReminderService.create_reminder(
            db=db,
            owner_id=owner_id,
            title=extracted.title,
            message=extracted.message,
            due_at=extracted.due_at,
            timezone=extracted.timezone,
            recurrence_rule=extracted.recurrence_rule,
        )
    except ValueError as error:
        _raise_service_error(error)
    return {
        "created": True,
        "spoken_text": spoken_text,
        "message": "Voice reminder scheduled successfully",
        "reminder": reminder_response(reminder),
    }


@router.get("")
def get_reminders(owner_id: int, db: Session = Depends(get_db)):
    reminders = ReminderService.get_reminders(db, owner_id)
    return {
        "total": len(reminders),
        "reminders": [reminder_response(item) for item in reminders],
    }


@router.get("/settings")
def get_reminder_settings(owner_id: int, db: Session = Depends(get_db)):
    return settings_response(ReminderService.get_settings(db, owner_id))


@router.patch("/settings")
def update_reminder_settings(
    owner_id: int,
    request: ReminderSettingsUpdateRequest,
    db: Session = Depends(get_db),
):
    try:
        settings = ReminderService.update_settings(
            db,
            owner_id,
            request.model_dump(exclude_unset=True),
        )
    except ValueError as error:
        _raise_service_error(error)
    return settings_response(settings)


@router.get("/{reminder_id}")
def get_reminder(
    reminder_id: int,
    owner_id: int,
    db: Session = Depends(get_db),
):
    try:
        reminder = ReminderService.get_reminder(db, reminder_id, owner_id)
    except ReminderNotFoundError as error:
        _raise_service_error(error)
    return reminder_response(reminder)


@router.patch("/{reminder_id}")
def update_reminder(
    reminder_id: int,
    owner_id: int,
    request: ReminderUpdateRequest,
    db: Session = Depends(get_db),
):
    try:
        reminder = ReminderService.update_reminder(
            db,
            reminder_id,
            owner_id,
            request.model_dump(exclude_unset=True),
        )
    except (ValueError, ReminderNotFoundError) as error:
        _raise_service_error(error)
    return reminder_response(reminder)


@router.post("/{reminder_id}/snooze")
def snooze_reminder(
    reminder_id: int,
    owner_id: int,
    request: ReminderSnoozeRequest,
    db: Session = Depends(get_db),
):
    try:
        reminder = ReminderService.snooze_reminder(
            db, reminder_id, owner_id, request.minutes
        )
    except ReminderNotFoundError as error:
        _raise_service_error(error)
    return reminder_response(reminder)


@router.post("/{reminder_id}/cancel")
def cancel_reminder(
    reminder_id: int,
    owner_id: int,
    db: Session = Depends(get_db),
):
    try:
        reminder = ReminderService.cancel_reminder(db, reminder_id, owner_id)
    except ReminderNotFoundError as error:
        _raise_service_error(error)
    return reminder_response(reminder)


@router.get("/{reminder_id}/deliveries")
def get_reminder_deliveries(
    reminder_id: int,
    owner_id: int,
    db: Session = Depends(get_db),
):
    try:
        ReminderService.get_reminder(db, reminder_id, owner_id)
    except ReminderNotFoundError as error:
        _raise_service_error(error)
    deliveries = ReminderRepository.get_deliveries(db, reminder_id, owner_id)
    return {
        "total": len(deliveries),
        "deliveries": [delivery_response(item) for item in deliveries],
    }
