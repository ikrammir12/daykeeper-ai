"""Permission-checked, auditable approval workflows."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.approval_audit_log import ApprovalAuditLog
from app.models.approval_request import ApprovalRequest

ALLOWED_ACTIONS = {"save_research_report", "delete_document", "bulk_reschedule_reminders"}
TERMINAL_STATUSES = {"completed", "rejected", "cancelled"}


def _now() -> datetime:
    return datetime.now(UTC)


def _aware_iso(value: Any) -> str:
    from datetime import datetime
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("Each new due_at value must be a valid ISO datetime.") from error
    else:
        raise ValueError("Each new due_at value must be a valid ISO datetime.")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Each new due_at value must include a timezone offset.")
    return parsed.astimezone(UTC).isoformat()


class ApprovalService:
    @staticmethod
    def _audit(db: Session, approval: ApprovalRequest, event: str, details: dict | None = None) -> None:
        db.add(ApprovalAuditLog(
            approval_request_id=approval.id,
            owner_id=approval.owner_id,
            event=event,
            details=details or {},
        ))

    @staticmethod
    def create_request(
        db: Session,
        *,
        owner_id: int,
        action_type: str,
        resource_type: str,
        resource_id: str | int,
        title: str,
        description: str,
        payload: dict[str, Any],
        conversation_id: int | None = None,
        thread_id: str | None = None,
    ) -> ApprovalRequest:
        if owner_id <= 0:
            raise ValueError("A valid owner_id is required.")
        if action_type not in ALLOWED_ACTIONS:
            raise ValueError("This action cannot be requested for approval.")
        if not isinstance(payload, dict):
            raise ValueError("Approval payload must be an object.")
        if thread_id is not None:
            expected_thread = (
                f"daykeeper:user:{owner_id}:conversation:{conversation_id}"
                if conversation_id is not None else None
            )
            if expected_thread is None or thread_id != expected_thread:
                raise ValueError("Approval workflow thread does not match its owner and conversation.")

        existing = db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.owner_id == owner_id,
                ApprovalRequest.action_type == action_type,
                ApprovalRequest.resource_type == resource_type,
                ApprovalRequest.resource_id == str(resource_id),
                ApprovalRequest.status.in_(["pending", "edit_requested", "approved"]),
            ).order_by(ApprovalRequest.id.desc())
        ).scalars().first()
        if existing is not None:
            return existing

        approval = ApprovalRequest(
            owner_id=owner_id,
            conversation_id=conversation_id,
            thread_id=thread_id,
            action_type=action_type,
            resource_type=resource_type,
            resource_id=str(resource_id),
            title=title[:200],
            description=description,
            payload=payload,
            status="pending",
        )
        db.add(approval)
        db.flush()
        ApprovalService._audit(db, approval, "requested", {
            "action_type": action_type,
            "resource_type": resource_type,
            "resource_id": str(resource_id),
        })
        db.commit()
        db.refresh(approval)

        try:
            from app.services.in_app_notification_service import InAppNotificationService
            InAppNotificationService.create(
                db,
                owner_id=owner_id,
                category="approvals",
                title="Approval required",
                message=title,
                related_type=("research_approval" if action_type == "save_research_report" else "approval_request"),
                related_id=approval.id,
            )
        except Exception:
            # The approval itself remains durable even if a notification cannot be created.
            db.rollback()
        return approval

    @staticmethod
    def request_document_deletion(db: Session, *, owner_id: int, document_id: int) -> ApprovalRequest:
        from app.services.document_service import DocumentService
        document = DocumentService.get_document(db, document_id, owner_id)
        return ApprovalService.create_request(
            db,
            owner_id=owner_id,
            action_type="delete_document",
            resource_type="document",
            resource_id=document_id,
            title=f"Delete document: {document.original_filename}",
            description="This permanently deletes the document record and its stored file.",
            payload={"document_id": document_id},
        )

    @staticmethod
    def request_bulk_reschedule(
        db: Session, *, owner_id: int, changes: list[dict[str, Any]], conversation_id: int | None = None
    ) -> ApprovalRequest:
        from app.models.reminder import Reminder
        from app.services.reminder_service import ReminderNotFoundError

        if not changes or len(changes) > 20:
            raise ValueError("Provide between 1 and 20 reminder changes.")
        normalized = []
        for change in changes:
            reminder_id = change.get("reminder_id")
            if type(reminder_id) is not int or reminder_id <= 0:
                raise ValueError("Each change needs a valid reminder_id.")
            due_at = _aware_iso(change.get("due_at"))
            reminder = db.execute(select(Reminder).where(
                Reminder.id == reminder_id,
                Reminder.owner_id == owner_id,
            )).scalar_one_or_none()
            if reminder is None:
                raise ValueError(f"Reminder {reminder_id} was not found for this user.")
            normalized.append({"reminder_id": reminder_id, "due_at": due_at})
        if len({item["reminder_id"] for item in normalized}) != len(normalized):
            raise ValueError("A reminder can appear only once in a reschedule request.")
        return ApprovalService.create_request(
            db,
            owner_id=owner_id,
            action_type="bulk_reschedule_reminders",
            resource_type="reminders",
            resource_id="-".join(str(item["reminder_id"]) for item in normalized),
            title=f"Reschedule {len(normalized)} reminders",
            description="Review the proposed changes before multiple reminders are rescheduled.",
            payload={"changes": normalized},
            conversation_id=conversation_id,
        )

    @staticmethod
    def _get(db: Session, owner_id: int, approval_id: int) -> ApprovalRequest:
        approval = db.execute(select(ApprovalRequest).where(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.owner_id == owner_id,
        )).scalar_one_or_none()
        if approval is None:
            raise ValueError("Approval request not found.")
        return approval

    @staticmethod
    def _validate_payload(action_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action_type == "save_research_report":
            job_id = payload.get("job_id")
            if not isinstance(job_id, int) or job_id <= 0:
                raise ValueError("Research approval needs a valid job_id.")
            return {"job_id": job_id}
        if action_type == "delete_document":
            document_id = payload.get("document_id")
            if not isinstance(document_id, int) or document_id <= 0:
                raise ValueError("Document deletion approval needs a valid document_id.")
            return {"document_id": document_id}
        if action_type == "bulk_reschedule_reminders":
            changes = payload.get("changes")
            if not isinstance(changes, list) or not changes or len(changes) > 20:
                raise ValueError("Reschedule approval needs between 1 and 20 changes.")
            normalized = []
            seen_ids = set()
            for item in changes:
                if not isinstance(item, dict):
                    raise ValueError("Each reschedule change must be an object.")
                reminder_id = item.get("reminder_id")
                if type(reminder_id) is not int or reminder_id <= 0:
                    raise ValueError("Each reschedule change needs a positive reminder_id.")
                if reminder_id in seen_ids:
                    raise ValueError("A reminder can appear only once in a reschedule request.")
                seen_ids.add(reminder_id)
                normalized.append({
                    "reminder_id": reminder_id,
                    "due_at": _aware_iso(item.get("due_at")),
                })
            return {"changes": normalized}
        raise ValueError("Unsupported approval action.")

    @staticmethod
    def _execute(db: Session, approval: ApprovalRequest, payload: dict[str, Any]) -> dict[str, Any]:
        if approval.action_type == "save_research_report":
            from app.models.research_job import ResearchJob
            from app.services.research_service import ResearchService
            job = db.execute(select(ResearchJob).where(
                ResearchJob.id == payload["job_id"],
                ResearchJob.owner_id == approval.owner_id,
            )).scalar_one_or_none()
            if job is None or job.status not in {"awaiting_approval", "approved"} or job.saved_note_id is not None:
                raise ValueError("The research report is no longer available for approval or retry.")
            job.status = "approved"
            db.commit()
            ResearchService._save_report_as_note(db, job)
            return {"job_id": job.id, "saved_note_id": job.saved_note_id}

        if approval.action_type == "delete_document":
            from app.services.document_service import DocumentService
            DocumentService.delete_document(db, payload["document_id"], approval.owner_id)
            return {"document_id": payload["document_id"], "deleted": True}

        if approval.action_type == "bulk_reschedule_reminders":
            from app.models.reminder import Reminder
            from datetime import datetime
            changes = payload["changes"]
            rows = {}
            for item in changes:
                row = db.execute(select(Reminder).where(
                    Reminder.id == item["reminder_id"],
                    Reminder.owner_id == approval.owner_id,
                )).scalar_one_or_none()
                if row is None:
                    raise ValueError(f"Reminder {item['reminder_id']} is no longer available.")
                rows[row.id] = row
            for item in changes:
                row = rows[item["reminder_id"]]
                row.due_at = datetime.fromisoformat(item["due_at"])
                row.status = "scheduled"
                row.sent_at = None
            db.commit()
            return {"rescheduled_reminder_ids": list(rows.keys())}

        raise ValueError("Unsupported approval action.")

    @staticmethod
    def edit_request(db: Session, *, owner_id: int, approval_id: int, payload: dict[str, Any], note: str | None = None) -> dict:
        approval = ApprovalService._get(db, owner_id, approval_id)
        if approval.status not in {"pending", "edit_requested"}:
            raise ValueError("Only a pending approval can be edited.")
        approval.edited_payload = ApprovalService._validate_payload(approval.action_type, payload)
        approval.status = "pending"
        approval.decision = None
        approval.decision_note = note
        ApprovalService._audit(db, approval, "edited", {"note": note or ""})
        db.commit()
        db.refresh(approval)
        return ApprovalService.to_dict(approval)

    @staticmethod
    def decide(
        db: Session,
        *,
        owner_id: int,
        approval_id: int,
        decision: str,
        note: str | None = None,
        defer_completion: bool = False,
    ) -> dict:
        approval = ApprovalService._get(db, owner_id, approval_id)
        if decision not in {"approve", "reject", "edit_requested"}:
            raise ValueError("decision must be approve, reject, or edit_requested.")
        if approval.status not in {"pending", "edit_requested"}:
            raise ValueError("This approval request is no longer pending.")

        if decision == "edit_requested":
            approval.status = "edit_requested"
            approval.decision = decision
            approval.decision_note = note
            ApprovalService._audit(db, approval, "edit_requested", {"note": note or ""})
            db.commit()
            db.refresh(approval)
            return ApprovalService.to_dict(approval)

        if decision == "reject":
            approval.status = "rejected"
            approval.decision = "rejected"
            approval.decision_note = note
            approval.decided_at = _now()
            if approval.action_type == "save_research_report":
                from app.models.research_job import ResearchJob
                job = db.execute(select(ResearchJob).where(
                    ResearchJob.id == int(approval.resource_id),
                    ResearchJob.owner_id == owner_id,
                )).scalar_one_or_none()
                if job is not None and job.status == "awaiting_approval":
                    job.status = "rejected"
            ApprovalService._audit(db, approval, "rejected", {"note": note or ""})
            db.commit()
            db.refresh(approval)
            return ApprovalService.to_dict(approval)

        payload = approval.edited_payload or approval.payload
        payload = ApprovalService._validate_payload(approval.action_type, payload)
        approval.status = "approved"
        approval.decision = "approved"
        approval.decision_note = note
        approval.decided_at = _now()
        approval.error_message = None
        ApprovalService._audit(db, approval, "approved", {"note": note or ""})
        db.commit()

        try:
            result = ApprovalService._execute(db, approval, payload)
            approval = ApprovalService._get(db, owner_id, approval_id)
            approval.error_message = None
            if not defer_completion:
                approval.status = "completed"
                approval.completed_at = _now()
                ApprovalService._audit(db, approval, "completed", {"result": result})
            db.commit()
            db.refresh(approval)
            response = ApprovalService.to_dict(approval)
            response["execution_result"] = result
            return response
        except Exception as error:
            db.rollback()
            approval = ApprovalService._get(db, owner_id, approval_id)
            approval.status = "failed"
            approval.error_message = str(error)[:1000]
            ApprovalService._audit(db, approval, "failed", {"error": str(error)[:1000]})
            db.commit()
            raise ValueError(f"Approval was recorded, but the action failed: {str(error)}") from error

    @staticmethod
    def mark_completed(db: Session, *, owner_id: int, approval_id: int, result: dict | None = None) -> dict:
        approval = ApprovalService._get(db, owner_id, approval_id)
        if approval.status != "approved":
            raise ValueError("Only an approved action can be marked complete.")
        approval.status = "completed"
        approval.completed_at = _now()
        ApprovalService._audit(db, approval, "completed", {"result": result or {}})
        db.commit()
        db.refresh(approval)
        return ApprovalService.to_dict(approval)

    @staticmethod
    def retry(db: Session, *, owner_id: int, approval_id: int, defer_completion: bool = False) -> dict:
        approval = ApprovalService._get(db, owner_id, approval_id)
        if approval.status != "failed":
            raise ValueError("Only a failed approval action can be retried.")
        payload = ApprovalService._validate_payload(
            approval.action_type, approval.edited_payload or approval.payload
        )
        approval.status = "approved"
        approval.error_message = None
        ApprovalService._audit(db, approval, "retried", {})
        db.commit()
        try:
            result = ApprovalService._execute(db, approval, payload)
            approval = ApprovalService._get(db, owner_id, approval_id)
            if not defer_completion:
                approval.status = "completed"
                approval.completed_at = _now()
                ApprovalService._audit(db, approval, "completed", {"result": result})
            db.commit()
            db.refresh(approval)
            response = ApprovalService.to_dict(approval)
            response["execution_result"] = result
            return response
        except Exception as error:
            db.rollback()
            approval = ApprovalService._get(db, owner_id, approval_id)
            approval.status = "failed"
            approval.error_message = str(error)[:1000]
            ApprovalService._audit(db, approval, "failed", {"error": str(error)[:1000]})
            db.commit()
            raise ValueError(f"Retry failed: {str(error)}") from error

    @staticmethod
    def cancel(db: Session, *, owner_id: int, approval_id: int) -> dict:
        approval = ApprovalService._get(db, owner_id, approval_id)
        if approval.status not in {"pending", "edit_requested", "failed"}:
            raise ValueError("This approval request cannot be cancelled.")
        approval.status = "cancelled"
        if approval.action_type == "save_research_report":
            from app.models.research_job import ResearchJob
            job = db.execute(select(ResearchJob).where(
                ResearchJob.id == int(approval.resource_id),
                ResearchJob.owner_id == owner_id,
            )).scalar_one_or_none()
            if job is not None and job.status == "awaiting_approval":
                job.status = "cancelled"
        ApprovalService._audit(db, approval, "cancelled", {})
        db.commit()
        db.refresh(approval)
        return ApprovalService.to_dict(approval)

    @staticmethod
    def get(db: Session, *, owner_id: int, approval_id: int) -> dict:
        approval = ApprovalService._get(db, owner_id, approval_id)
        return ApprovalService.to_dict(approval)

    @staticmethod
    def list(db: Session, *, owner_id: int, limit: int = 30) -> list[dict]:
        rows = db.scalars(select(ApprovalRequest).where(
            ApprovalRequest.owner_id == owner_id
        ).order_by(ApprovalRequest.created_at.desc()).limit(min(max(limit, 1), 100))).all()
        return [ApprovalService.to_dict(row) for row in rows]

    @staticmethod
    def audit(db: Session, *, owner_id: int, approval_id: int) -> list[dict]:
        approval = ApprovalService._get(db, owner_id, approval_id)
        rows = db.scalars(select(ApprovalAuditLog).where(
            ApprovalAuditLog.approval_request_id == approval.id,
            ApprovalAuditLog.owner_id == owner_id,
        ).order_by(ApprovalAuditLog.created_at.asc(), ApprovalAuditLog.id.asc())).all()
        return [{
            "id": row.id,
            "event": row.event,
            "details": row.details or {},
            "created_at": row.created_at,
        } for row in rows]

    @staticmethod
    def to_dict(item: ApprovalRequest) -> dict:
        return {
            "id": item.id,
            "owner_id": item.owner_id,
            "conversation_id": item.conversation_id,
            "thread_id": item.thread_id,
            "action_type": item.action_type,
            "resource_type": item.resource_type,
            "resource_id": item.resource_id,
            "title": item.title,
            "description": item.description,
            "payload": item.edited_payload or item.payload,
            "status": item.status,
            "decision": item.decision,
            "decision_note": item.decision_note,
            "error_message": item.error_message,
            "requested_at": item.requested_at,
            "decided_at": item.decided_at,
            "completed_at": item.completed_at,
        }
