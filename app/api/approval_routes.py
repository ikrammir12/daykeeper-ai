"""Human approval inbox and safe action decisions."""

from fastapi import APIRouter, Depends, HTTPException, Request
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.approval_audit_log import ApprovalAuditLog
from app.models.approval_request import ApprovalRequest

from app.db.session import get_db
from app.schemas import (
    ApprovalDecisionRequest,
    ApprovalEditRequest,
    BulkRescheduleApprovalRequest,
)
from app.services.approval_service import ApprovalService
from app.services.orchestration_service import _format_result
from app.services.orchestration_service import make_thread_id
from app.repositories.message_repository import MessageRepository

router = APIRouter(prefix="/api/approvals", tags=["Human Approvals"])


def _resume_linked_workflow(request: Request, db: Session, approval: dict, owner_id: int, decision: str):
    thread_id = approval.get("thread_id")
    if not thread_id:
        return None
    graph = getattr(request.app.state, "orchestrator", None)
    if graph is None:
        return {"resumed": False, "reason": "The orchestration graph is not available."}
    expected_thread = make_thread_id(owner_id, approval["conversation_id"]) if approval.get("conversation_id") else None
    if expected_thread and thread_id != expected_thread:
        raise HTTPException(status_code=403, detail="Approval workflow thread does not match this user and conversation.")
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(
        Command(resume={
            "approval_id": approval["id"],
            "decision": {"approve": "approved", "reject": "rejected", "cancel": "cancelled"}.get(decision, decision),
        }),
        config=config,
    )
    formatted = _format_result(result, approval.get("conversation_id") or 0)
    response_text = formatted.get("response") or formatted.get("question")
    if response_text and approval.get("conversation_id"):
        MessageRepository.create(
            db, session_id=approval["conversation_id"], owner_id=owner_id,
            role="assistant", content=response_text,
        )
    if decision == "approve" and formatted.get("status") == "completed":
        completed = ApprovalService.mark_completed(
            db, owner_id=owner_id, approval_id=approval["id"],
            result={"workflow_status": formatted.get("status")},
        )
        return {"resumed": True, "workflow": formatted, "approval": completed}
    return {"resumed": True, "workflow": formatted, "approval": ApprovalService.get(db, owner_id=owner_id, approval_id=approval["id"])}


@router.get("")
def list_approvals(owner_id: int, limit: int = 30, db: Session = Depends(get_db)):
    return {"approvals": ApprovalService.list(db, owner_id=owner_id, limit=limit)}


@router.get("/audit")
def list_audit_history(owner_id: int, limit: int = 30, db: Session = Depends(get_db)):
    rows = db.execute(
        select(ApprovalAuditLog, ApprovalRequest)
        .join(ApprovalRequest, ApprovalRequest.id == ApprovalAuditLog.approval_request_id)
        .where(ApprovalAuditLog.owner_id == owner_id, ApprovalRequest.owner_id == owner_id)
        .order_by(ApprovalAuditLog.id.desc())
        .limit(min(max(limit, 1), 100))
    ).all()
    return {"events": [
        {"id": log.id, "approval_id": item.id, "event": log.event, "created_at": log.created_at,
         "title": item.title, "decision": item.decision, "status": item.status,
         "error": item.error_message}
        for log, item in rows
    ]}


@router.get("/{approval_id}")
def get_approval(approval_id: int, owner_id: int, db: Session = Depends(get_db)):
    try:
        return ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/{approval_id}/audit")
def get_approval_audit(approval_id: int, owner_id: int, db: Session = Depends(get_db)):
    try:
        return {"approval_id": approval_id, "events": ApprovalService.audit(db, owner_id=owner_id, approval_id=approval_id)}
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/{approval_id}/decision")
def decide_approval(
    approval_id: int,
    owner_id: int,
    body: ApprovalDecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        current = ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id)
        result = ApprovalService.decide(
            db,
            owner_id=owner_id,
            approval_id=approval_id,
            decision=body.decision,
            note=body.note,
            defer_completion=bool(current.get("thread_id") and body.decision == "approve"),
        )
        if body.decision == "edit_requested":
            return {"approval": result, "workflow": {"resumed": False, "reason": "Edit the proposed payload, then approve or reject it."}}
        resumed = _resume_linked_workflow(request, db, result, owner_id, body.decision)
        return {"approval": ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id), "workflow": resumed}
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.patch("/{approval_id}/edit")
def edit_approval(
    approval_id: int,
    owner_id: int,
    body: ApprovalEditRequest,
    db: Session = Depends(get_db),
):
    try:
        return ApprovalService.edit_request(
            db,
            owner_id=owner_id,
            approval_id=approval_id,
            payload=body.payload,
            note=body.note,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{approval_id}/retry")
def retry_approval(approval_id: int, owner_id: int, request: Request, db: Session = Depends(get_db)):
    try:
        before = ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id)
        result = ApprovalService.retry(
            db, owner_id=owner_id, approval_id=approval_id,
            defer_completion=bool(before.get("thread_id")),
        )
        if before.get("thread_id"):
            resumed = _resume_linked_workflow(request, db, before, owner_id, "approve")
            return {"approval": ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id), "workflow": resumed}
        return result
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{approval_id}/resume")
def resume_approval_workflow(approval_id: int, owner_id: int, request: Request, db: Session = Depends(get_db)):
    try:
        approval = ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id)
        resume_decision = {"approved": "approve", "rejected": "reject", "cancelled": "cancel"}.get(approval.get("status"))
        if not resume_decision or not approval.get("thread_id"):
            raise ValueError("This approval does not have a decided paused workflow to resume.")
        resumed = _resume_linked_workflow(request, db, approval, owner_id, resume_decision)
        return {"approval": ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id), "workflow": resumed}
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{approval_id}/cancel")
def cancel_approval(approval_id: int, owner_id: int, request: Request, db: Session = Depends(get_db)):
    try:
        result = ApprovalService.cancel(db, owner_id=owner_id, approval_id=approval_id)
        resumed = _resume_linked_workflow(request, db, result, owner_id, "cancel")
        return {"approval": ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id), "workflow": resumed}
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/reschedule-reminders")
def request_bulk_reschedule(
    owner_id: int,
    body: BulkRescheduleApprovalRequest,
    db: Session = Depends(get_db),
):
    try:
        approval = ApprovalService.request_bulk_reschedule(
            db,
            owner_id=owner_id,
            changes=body.changes,
            conversation_id=body.conversation_id,
        )
        return {"status": approval.status, "approval": ApprovalService.to_dict(approval)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
