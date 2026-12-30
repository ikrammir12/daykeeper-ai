"""Persistent reminder scheduler. PostgreSQL is the source of truth."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.notification_delivery import NotificationDelivery
from app.models.reminder import Reminder
from app.models.user import User
from app.models.reminder_settings import ReminderSettings
from app.models.notification_preferences import NotificationPreferences
from app.models.in_app_notification import InAppNotification
from app.services.notification_service import NotificationService
from app.services.reminder_time import calculate_next_run, quiet_hours_end

logger = logging.getLogger(__name__)
POLL_INTERVAL_SECONDS = 10
BATCH_SIZE = 50
MAX_ATTEMPTS = 5
PROCESSING_LEASE = timedelta(minutes=2)


def _as_utc_aware(value: datetime) -> datetime:
    """Normalize timestamps; SQLite test databases may return naive UTC values."""
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _claim_due_deliveries(now: datetime) -> list[tuple[int, int]]:
    """Claim due reminder occurrences using row locks and unique delivery rows."""
    claimed: list[tuple[int, int]] = []
    db = SessionLocal()
    try:
        statement = (
            select(Reminder)
            .where(
                Reminder.status == "scheduled",
                Reminder.due_at <= now,
            )
            .order_by(Reminder.due_at.asc())
            .limit(BATCH_SIZE)
            .with_for_update(skip_locked=True)
        )
        reminders = list(db.scalars(statement).all())

        for reminder in reminders:
            scheduled_for = reminder.due_at
            log_statement = (
                select(NotificationDelivery)
                .where(
                    NotificationDelivery.reminder_id == reminder.id,
                    NotificationDelivery.scheduled_for == scheduled_for,
                )
                .with_for_update()
            )
            delivery = db.execute(log_statement).scalar_one_or_none()

            if delivery is not None:
                if delivery.status == "sent":
                    continue
                if delivery.status == "failed" and delivery.attempts >= MAX_ATTEMPTS:
                    reminder.status = "failed"
                    continue
                if delivery.status == "processing":
                    started = delivery.processing_started_at
                    if (
                        started is not None
                        and _as_utc_aware(started) > now - PROCESSING_LEASE
                    ):
                        continue
                    if delivery.attempts >= MAX_ATTEMPTS:
                        delivery.status = "failed"
                        delivery.last_error = (
                            delivery.last_error
                            or "Worker stopped during the final delivery attempt."
                        )
                        delivery.processing_started_at = None
                        reminder.status = "failed"
                        continue
                if (
                    delivery.next_retry_at is not None
                    and _as_utc_aware(delivery.next_retry_at) > now
                ):
                    continue

            settings = db.execute(
                select(ReminderSettings).where(
                    ReminderSettings.owner_id == reminder.owner_id
                )
            ).scalar_one_or_none()

            timezone_name = (
                settings.timezone if settings is not None else reminder.timezone
            )
            if (
                settings is not None
                and settings.quiet_hours_enabled
                and settings.quiet_hours_start is not None
                and settings.quiet_hours_end is not None
            ):
                from zoneinfo import ZoneInfo

                local_now = now.astimezone(ZoneInfo(timezone_name))
                deferred_until = quiet_hours_end(
                    local_now,
                    settings.quiet_hours_start,
                    settings.quiet_hours_end,
                )
                if deferred_until is not None:
                    if delivery is None:
                        delivery = NotificationDelivery(
                            reminder_id=reminder.id,
                            scheduled_for=scheduled_for,
                            channel=reminder.channel,
                            status="pending",
                            attempts=0,
                            next_retry_at=deferred_until.astimezone(UTC),
                        )
                        db.add(delivery)
                    else:
                        delivery.status = "pending"
                        delivery.next_retry_at = deferred_until.astimezone(UTC)
                        delivery.processing_started_at = None
                    continue

            if delivery is None:
                delivery = NotificationDelivery(
                    reminder_id=reminder.id,
                    scheduled_for=scheduled_for,
                    channel=reminder.channel,
                    status="processing",
                    attempts=1,
                    processing_started_at=now,
                )
                db.add(delivery)
                db.flush()
            else:
                delivery.status = "processing"
                delivery.attempts += 1
                delivery.processing_started_at = now
                delivery.next_retry_at = None

            claimed.append((reminder.id, delivery.id))

        db.commit()
        return claimed
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _deliver_claim(reminder_id: int, delivery_id: int) -> None:
    """Send one claimed notification and persist success or retry state."""
    db = SessionLocal()
    try:
        reminder = db.get(Reminder, reminder_id)
        delivery = db.get(NotificationDelivery, delivery_id)
        if reminder is None or delivery is None:
            return
        if reminder.status != "scheduled":
            delivery.status = "cancelled"
            delivery.processing_started_at = None
            db.commit()
            return
        title = reminder.title
        message = reminder.message or reminder.title
        channel = delivery.channel
        user = db.get(User, reminder.owner_id) if channel == "email" else None
        recipient = user.email if user else None
        preferences = db.execute(
            select(NotificationPreferences).where(
                NotificationPreferences.owner_id == reminder.owner_id
            )
        ).scalar_one_or_none()
        allowed = (
            preferences is None
            or (preferences.notifications_enabled and preferences.reminders_enabled)
        )
        if channel in ("in_app", "voice") and preferences is not None:
            allowed = allowed and preferences.in_app_enabled

        if not allowed:
            delivery.status = "suppressed"
            delivery.processing_started_at = None
            delivery.next_retry_at = None
            if reminder.recurrence_rule:
                reminder.due_at = calculate_next_run(
                    _as_utc_aware(delivery.scheduled_for),
                    reminder.recurrence_rule,
                    reminder.timezone,
                )
                reminder.status = "scheduled"
            else:
                reminder.status = "suppressed"
                reminder.sent_at = datetime.now(UTC)
            db.commit()
            return

        if channel in ("in_app", "voice"):
            db.add(InAppNotification(
                owner_id=reminder.owner_id,
                category="reminders",
                title=title[:200],
                message=message,
                related_type="voice_reminder" if channel == "voice" else "reminder",
                related_id=str(reminder.id),
            ))
            now = datetime.now(UTC)
            delivery.status = "sent"
            delivery.delivered_at = now
            delivery.processing_started_at = None
            delivery.next_retry_at = None
            delivery.last_error = None
            if reminder.recurrence_rule:
                reminder.due_at = calculate_next_run(
                    _as_utc_aware(delivery.scheduled_for),
                    reminder.recurrence_rule,
                    reminder.timezone,
                )
                reminder.status = "scheduled"
            else:
                reminder.status = "sent"
                reminder.sent_at = now
            db.commit()
            return
        db.commit()
    finally:
        db.close()

    try:
        if channel == "email":
            NotificationService.deliver(title, message, channel, recipient)
        else:
            NotificationService.deliver(title, message, channel)
    except Exception as error:
        failure_db = SessionLocal()
        try:
            reminder = failure_db.get(Reminder, reminder_id)
            delivery = failure_db.get(NotificationDelivery, delivery_id)
            if reminder is None or delivery is None:
                return
            delivery.last_error = str(error)[:2000]
            delivery.processing_started_at = None
            if delivery.attempts >= MAX_ATTEMPTS:
                delivery.status = "failed"
                reminder.status = "failed"
            else:
                retry_seconds = min(30 * (2 ** (delivery.attempts - 1)), 900)
                delivery.status = "pending"
                delivery.next_retry_at = datetime.now(UTC) + timedelta(
                    seconds=retry_seconds
                )
            failure_db.commit()
        except Exception:
            failure_db.rollback()
            logger.exception("Could not record reminder delivery failure")
        finally:
            failure_db.close()
        logger.warning(
            "Reminder %s delivery attempt %s failed: %s",
            reminder_id,
            delivery.attempts if delivery is not None else "?",
            error,
        )
        return

    success_db = SessionLocal()
    try:
        reminder = success_db.get(Reminder, reminder_id)
        delivery = success_db.get(NotificationDelivery, delivery_id)
        if reminder is None or delivery is None:
            return

        now = datetime.now(UTC)
        delivery.status = "sent"
        delivery.delivered_at = now
        delivery.processing_started_at = None
        delivery.next_retry_at = None
        delivery.last_error = None

        if reminder.recurrence_rule:
            try:
                reminder.due_at = calculate_next_run(
                    _as_utc_aware(delivery.scheduled_for),
                    reminder.recurrence_rule,
                    reminder.timezone,
                )
                reminder.status = "scheduled"
            except ValueError as error:
                reminder.status = "failed"
                delivery.last_error = (
                    f"Notification sent, but recurrence could not be advanced: {error}"
                )
        else:
            reminder.status = "sent"
            reminder.sent_at = now
        success_db.commit()
    except Exception:
        success_db.rollback()
        logger.exception("Could not finalize reminder delivery %s", delivery_id)
    finally:
        success_db.close()


def process_due_reminders(now: datetime | None = None) -> int:
    """Process due reminders once; safe to call at startup and on each poll."""
    current_time = now or datetime.now(UTC)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("Scheduler time must be timezone-aware")
    claims = _claim_due_deliveries(current_time.astimezone(UTC))
    for reminder_id, delivery_id in claims:
        _deliver_claim(reminder_id, delivery_id)
    return len(claims)


async def reminder_scheduler_loop() -> None:
    """Poll persisted reminders. Overdue records are picked up after restarts."""
    while True:
        try:
            await asyncio.to_thread(process_due_reminders)
        except Exception:
            logger.exception("Reminder scheduler iteration failed")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
