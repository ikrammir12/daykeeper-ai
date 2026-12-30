"""API endpoints for structured research jobs and approval."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from langgraph.types import Command

from app.db.session import get_db
from app.schemas import ResearchApprovalRequest, ResearchCreateRequest
from app.services.research_service import ResearchService, ResearchServiceError
from app.services.approval_service import ApprovalService
from app.services.orchestration_service import _format_result, make_thread_id
from app.repositories.message_repository import MessageRepository

router = APIRouter(prefix="/api/research", tags=["Research Automation"])


@router.post("/jobs")
def create_research_job(
    owner_id: int,
    request: ResearchCreateRequest,
    db: Session = Depends(get_db),
):
    """Plan a question, collect evidence, analyze it, and draft a report."""
    try:
        return ResearchService.create_and_run(
            db,
            owner_id=owner_id,
            query=request.query,
            conversation_id=request.conversation_id,
            max_sources=request.max_sources,
            include_web=request.include_web,
            include_academic=request.include_academic,
            require_approval=request.require_approval,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ResearchServiceError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.get("/jobs")
def list_research_jobs(
    owner_id: int,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    return {
        "owner_id": owner_id,
        "jobs": ResearchService.list_jobs(db, owner_id=owner_id, limit=limit),
    }


@router.get("/jobs/{job_id}")
def get_research_job(
    job_id: int,
    owner_id: int,
    db: Session = Depends(get_db),
):
    try:
        return ResearchService.get_job(db, owner_id, job_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/jobs/{job_id}/approval")
def approve_research_report(
    job_id: int,
    owner_id: int,
    approval_request: ResearchApprovalRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    """Compatibility route; records the decision and resumes a linked graph if present."""
    try:
        job = ResearchService.get_job(db, owner_id, job_id)
        approval_id = job.get("approval_request_id")
        if not approval_id:
            return ResearchService.approve_or_reject(
                db, owner_id=owner_id, job_id=job_id, approved=approval_request.approved
            )
        current = ApprovalService.get(db, owner_id=owner_id, approval_id=approval_id)
        decision = "approve" if approval_request.approved else "reject"
        result = ApprovalService.decide(
            db, owner_id=owner_id, approval_id=approval_id, decision=decision,
            defer_completion=bool(current.get("thread_id") and approval_request.approved),
        )
        if current.get("thread_id"):
            if current.get("conversation_id"):
                expected_thread = make_thread_id(owner_id, current["conversation_id"])
                if current["thread_id"] != expected_thread:
                    raise HTTPException(status_code=403, detail="Approval workflow thread does not match this user.")
            graph = getattr(http_request.app.state, "orchestrator", None)
            if graph is None:
                raise ValueError("The paused workflow cannot be resumed because the orchestrator is unavailable.")
            config = {"configurable": {"thread_id": current["thread_id"]}}
            resumed = graph.invoke(
                Command(resume={"approval_id": approval_id, "decision": "approved" if approval_request.approved else "rejected"}),
                config=config,
            )
            response_text = resumed.get("response")
            if response_text and current.get("conversation_id"):
                MessageRepository.create(
                    db, session_id=current["conversation_id"], owner_id=owner_id,
                    role="assistant", content=response_text,
                )
            if approval_request.approved and resumed.get("status") == "completed":
                ApprovalService.mark_completed(
                    db, owner_id=owner_id, approval_id=approval_id,
                    result={"workflow_status": resumed.get("status", "completed")},
                )
        return ResearchService.get_job(db, owner_id, job_id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/jobs/{job_id}/index")
def retry_research_report_indexing(
    job_id: int,
    owner_id: int,
    db: Session = Depends(get_db),
):
    """Retry Chroma indexing for an already-approved report note."""
    try:
        return ResearchService.retry_indexing(db, owner_id=owner_id, job_id=job_id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=503, detail="The report could not be indexed right now.") from error
