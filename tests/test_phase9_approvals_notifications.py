from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.base import Base
import app.models  # noqa: F401 - register every model
from app.models.user import User
from app.models.reminder import Reminder
from app.models.document import Document
from app.models.approval_request import ApprovalRequest
from app.models.approval_audit_log import ApprovalAuditLog
from app.models.in_app_notification import InAppNotification
from app.services.approval_service import ApprovalService
from app.services.in_app_notification_service import InAppNotificationService


def make_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return engine


def make_user(db):
    user = User(name="Phase Nine", email="phase9@example.com")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_bulk_reschedule_is_unchanged_until_approved_and_is_audited():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        user = make_user(db)
        original = datetime.now(UTC) + timedelta(days=1)
        reminder = Reminder(
            owner_id=user.id, title="Study", due_at=original,
            timezone="Asia/Karachi", status="scheduled", channel="in_app",
        )
        db.add(reminder)
        db.commit()
        proposed = (datetime.now(UTC) + timedelta(days=2)).isoformat()

        approval = ApprovalService.request_bulk_reschedule(
            db, owner_id=user.id,
            changes=[{"reminder_id": reminder.id, "due_at": proposed}],
        )
        db.refresh(reminder)
        assert approval.status == "pending"
        # SQLite drops timezone metadata for DateTime(timezone=True); compare instants.
        assert reminder.due_at.replace(tzinfo=UTC) == original

        rejected = ApprovalService.decide(
            db, owner_id=user.id, approval_id=approval.id, decision="reject"
        )
        db.refresh(reminder)
        assert rejected["status"] == "rejected"
        assert reminder.due_at.replace(tzinfo=UTC) == original

        audit = ApprovalService.audit(db, owner_id=user.id, approval_id=approval.id)
        assert [item["event"] for item in audit] == ["requested", "rejected"]

        second = ApprovalService.request_bulk_reschedule(
            db, owner_id=user.id,
            changes=[{"reminder_id": reminder.id, "due_at": proposed}],
        )
        approved = ApprovalService.decide(
            db, owner_id=user.id, approval_id=second.id, decision="approve"
        )
        db.refresh(reminder)
        assert approved["status"] == "completed"
        assert reminder.due_at.replace(tzinfo=UTC) == datetime.fromisoformat(proposed).astimezone(UTC)

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_approval_requests_are_owner_scoped():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        owner = make_user(db)
        other = User(name="Other", email="other-phase9@example.com")
        db.add(other)
        db.commit()
        reminder = Reminder(
            owner_id=owner.id, title="Private",
            due_at=datetime.now(UTC) + timedelta(days=1),
            timezone="Asia/Karachi", status="scheduled", channel="in_app",
        )
        db.add(reminder)
        db.commit()
        approval = ApprovalService.request_bulk_reschedule(
            db, owner_id=owner.id,
            changes=[{"reminder_id": reminder.id, "due_at": (datetime.now(UTC) + timedelta(days=3)).isoformat()}],
        )
        with pytest.raises(ValueError, match="not found"):
            ApprovalService.get(db, owner_id=other.id, approval_id=approval.id)

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_edit_requested_path_requires_review_after_edit():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        user = make_user(db)
        reminder = Reminder(
            owner_id=user.id, title="Read",
            due_at=datetime.now(UTC) + timedelta(days=1),
            timezone="Asia/Karachi", status="scheduled", channel="in_app",
        )
        db.add(reminder)
        db.commit()
        first_due = (datetime.now(UTC) + timedelta(days=2)).isoformat()
        approval = ApprovalService.request_bulk_reschedule(
            db, owner_id=user.id,
            changes=[{"reminder_id": reminder.id, "due_at": first_due}],
        )
        changed = ApprovalService.decide(
            db, owner_id=user.id, approval_id=approval.id, decision="edit_requested",
        )
        assert changed["status"] == "edit_requested"
        revised_due = (datetime.now(UTC) + timedelta(days=4)).isoformat()
        edited = ApprovalService.edit_request(
            db, owner_id=user.id, approval_id=approval.id,
            payload={"changes": [{"reminder_id": reminder.id, "due_at": revised_due}]},
        )
        assert edited["status"] == "pending"
        approved = ApprovalService.decide(
            db, owner_id=user.id, approval_id=approval.id, decision="approve",
        )
        assert approved["status"] == "completed"
        db.refresh(reminder)
        assert reminder.due_at.replace(tzinfo=UTC) == datetime.fromisoformat(revised_due).astimezone(UTC)

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_notification_preferences_support_global_and_category_opt_out():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        user = make_user(db)
        preferences = InAppNotificationService.get_or_create_preferences(db, user.id)
        assert preferences.notifications_enabled is True
        assert InAppNotificationService.create(
            db, owner_id=user.id, category="system",
            title="Welcome", message="Daykeeper is ready.",
        ) is not None

        InAppNotificationService.update_preferences(
            db, user.id, {"notifications_enabled": False}
        )
        assert InAppNotificationService.create(
            db, owner_id=user.id, category="approvals",
            title="Approval required", message="Please review.",
        ) is None

        rows = db.scalars(select(InAppNotification).where(InAppNotification.owner_id == user.id)).all()
        assert len(rows) == 1
        assert rows[0].is_read is False
        marked = InAppNotificationService.mark_read(db, user.id, rows[0].id)
        assert marked["is_read"] is True

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_naive_due_time_is_rejected_for_bulk_reschedule():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        user = make_user(db)
        reminder = Reminder(
            owner_id=user.id, title="Study",
            due_at=datetime.now(UTC) + timedelta(days=1),
            timezone="Asia/Karachi", status="scheduled", channel="in_app",
        )
        db.add(reminder)
        db.commit()
        with pytest.raises(ValueError, match="timezone offset"):
            ApprovalService.request_bulk_reschedule(
                db, owner_id=user.id,
                changes=[{"reminder_id": reminder.id, "due_at": "2026-12-29T12:00:00"}],
            )

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_document_deletion_requires_approval_and_rejection_preserves_document():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        user = make_user(db)
        document = Document(
            owner_id=user.id, original_filename="important.pdf",
            storage_path="storage/documents/important.pdf",
            content_type="application/pdf", size_bytes=123,
        )
        db.add(document)
        db.commit()
        approval = ApprovalService.request_document_deletion(
            db, owner_id=user.id, document_id=document.id
        )
        assert approval.status == "pending"
        assert db.get(Document, document.id) is not None
        rejected = ApprovalService.decide(
            db, owner_id=user.id, approval_id=approval.id, decision="reject"
        )
        assert rejected["status"] == "rejected"
        assert db.get(Document, document.id) is not None

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_research_opt_out_suppresses_research_approval_notification():
    engine = make_db()
    with Session(engine, expire_on_commit=False) as db:
        user = make_user(db)
        InAppNotificationService.update_preferences(
            db, user.id, {"research_enabled": False}
        )
        approval = ApprovalService.create_request(
            db, owner_id=user.id, action_type="save_research_report",
            resource_type="research_job", resource_id=42,
            title="Approve research report", description="Review before saving.",
            payload={"job_id": 42},
        )
        rows = db.scalars(select(InAppNotification).where(
            InAppNotification.owner_id == user.id
        )).all()
        assert approval.status == "pending"
        assert rows == []

    Base.metadata.drop_all(engine)
    engine.dispose()
