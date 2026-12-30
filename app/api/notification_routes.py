"""In-app notification inbox and user notification controls."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import NotificationPreferencesUpdateRequest
from app.services.in_app_notification_service import InAppNotificationService

router = APIRouter(prefix="/api/notifications", tags=["In-app Notifications"])


@router.get("")
def list_notifications(owner_id: int, unread_only: bool = False, limit: int = 50, db: Session = Depends(get_db)):
    items = InAppNotificationService.list_notifications(db, owner_id, unread_only, limit)
    return {"total": len(items), "notifications": items}


@router.post("/read-all")
def mark_all_read(owner_id: int, db: Session = Depends(get_db)):
    return {"updated": InAppNotificationService.mark_all_read(db, owner_id)}


@router.post("/{notification_id}/read")
def mark_notification_read(notification_id: int, owner_id: int, db: Session = Depends(get_db)):
    try:
        return InAppNotificationService.mark_read(db, owner_id, notification_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/preferences")
def get_notification_preferences(owner_id: int, db: Session = Depends(get_db)):
    preferences = InAppNotificationService.get_or_create_preferences(db, owner_id)
    return InAppNotificationService.preferences_dict(preferences)


@router.patch("/preferences")
def update_notification_preferences(
    owner_id: int,
    body: NotificationPreferencesUpdateRequest,
    db: Session = Depends(get_db),
):
    updates = body.model_dump(exclude_unset=True, exclude_none=True)
    try:
        preferences = InAppNotificationService.update_preferences(db, owner_id, updates)
        return InAppNotificationService.preferences_dict(preferences)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
