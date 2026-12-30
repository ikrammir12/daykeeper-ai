"""Manage persistent research jobs, source evidence, approvals, and report saving."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation_session import ConversationSession
from app.models.note import Note
from app.models.research_job import ResearchEvidence, ResearchJob, ResearchSource
from app.research.analysis import ResearchAnalysis, analyze_evidence
from app.research.planner import ResearchPlanner
from app.research.report import generate_report
from app.research.reviewer import apply_review, review_analysis
from app.research.planner import ResearchSubQuestion, ResearchPlan
from app.research.sources import ResearchSourceError, collect_research_sources

logger = logging.getLogger(__name__)


class ResearchServiceError(Exception):
    """Raised when a research job cannot be planned, collected, or reported."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ResearchService:
    @staticmethod
    def create_and_run(
        db: Session,
        *,
        owner_id: int,
        query: str,
        conversation_id: int | None = None,
        max_sources: int = 8,
        include_web: bool = True,
        include_academic: bool = True,
        require_approval: bool = True,
        workflow_thread_id: str | None = None,
    ) -> dict[str, Any]:
        query = query.strip()
        if owner_id <= 0:
            raise ValueError("A valid owner_id is required.")
        if not query or len(query) > 2000:
            raise ValueError("The research question must contain 1 to 2,000 characters.")
        if not include_web and not include_academic:
            raise ValueError("Enable at least one research source type.")
        if conversation_id is not None:
            conversation = db.execute(
                select(ConversationSession).where(
                    ConversationSession.id == conversation_id,
                    ConversationSession.owner_id == owner_id,
                )
            ).scalar_one_or_none()
            if conversation is None:
                raise ValueError("Conversation not found or access denied.")

        job = ResearchJob(
            owner_id=owner_id,
            conversation_id=conversation_id,
            query=query,
            status="running",
            stage="planning",
            approval_required=require_approval,
            started_at=_utcnow(),
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        def set_stage(stage: str) -> None:
            job.stage = stage
            db.commit()

        try:
            plan = ResearchPlanner.create_plan(query)
            plan_data = plan.model_dump(mode="json")
            job.research_plan = plan_data
            db.commit()

            source_data = collect_research_sources(
                plan,
                include_web=include_web,
                include_academic=include_academic,
                max_sources=max_sources,
                on_stage=set_stage,
            )
            # One refinement pass: if the first collection is sparse, search two
            # broader evidence-focused questions before giving up.
            usable_count = sum(1 for item in source_data if (item.get("passage") or "").strip())
            if usable_count < 3:
                refinement_plan = ResearchPlan(
                    title=plan.title,
                    scope=plan.scope + " A second search pass broadened sparse areas of evidence.",
                    subquestions=[
                        ResearchSubQuestion(
                            question=f"{query} systematic reviews and evidence synthesis",
                            purpose="Broaden retrieval when the first search pass returns limited usable evidence.",
                        ),
                        ResearchSubQuestion(
                            question=f"{query} primary studies research findings limitations",
                            purpose="Find primary research and reported limitations missed by the first pass.",
                        ),
                    ],
                )
                refined = collect_research_sources(
                    refinement_plan,
                    include_web=include_web,
                    include_academic=include_academic,
                    max_sources=max_sources,
                )
                combined: dict[str, dict[str, Any]] = {}
                for item in source_data + refined:
                    key = item["source_url"].split("#", 1)[0].rstrip("/").lower()
                    if key:
                        combined.setdefault(key, item)
                # Prefer records with an extracted passage over metadata-only hits.
                source_data = sorted(
                    combined.values(),
                    key=lambda item: bool((item.get("passage") or "").strip()),
                    reverse=True,
                )[:max_sources]

            if not source_data:
                raise ResearchServiceError(
                    "No usable sources were found. Broaden the question or enable another source type."
                )

            set_stage("extracting")
            source_rows: list[ResearchSource] = []
            for index, item in enumerate(source_data, start=1):
                source = ResearchSource(
                    job_id=job.id,
                    citation_label=f"S{index}",
                    source_type=item["source_type"],
                    title=item["title"],
                    authors=item.get("authors") or [],
                    publication_date=item.get("publication_date"),
                    retrieved_at=item["retrieved_at"],
                    source_url=item["source_url"],
                    publisher=item.get("publisher"),
                    publication_name=item.get("publication_name"),
                    publication_type=item.get("publication_type"),
                    peer_reviewed=item.get("peer_reviewed"),
                    passage=item.get("passage") or "",
                    source_metadata=item.get("source_metadata") or {},
                )
                db.add(source)
                source_rows.append(source)
            db.commit()
            for source in source_rows:
                db.refresh(source)

            source_dicts = [ResearchService._source_dict(item) for item in source_rows]
            set_stage("analyzing")
            analysis = analyze_evidence(query, source_dicts)
            set_stage("citations")
            review = review_analysis(query, plan_data, source_dicts, analysis)
            analysis = apply_review(analysis, review)
            ResearchService._save_evidence(db, job.id, source_rows, analysis)

            set_stage("report")
            report = generate_report(
                question=query,
                plan=plan_data,
                sources=[ResearchService._source_dict(item) for item in source_rows],
                analysis=analysis,
            )

            job.findings = analysis.model_dump(mode="json")
            job.report_markdown = report
            job.methodology = (
                "Focused subquestions were planned by the research planner. Web search used Tavily "
                "when enabled; academic records were retrieved from Crossref when enabled. "
                "Collected passages were analyzed, and report citation labels were checked "
                "against source records persisted for this job. Publication and retrieval dates "
                "are stored separately."
            )
            job.completed_at = _utcnow()
            job.error = None
            job.status = "awaiting_approval" if require_approval else "approved"
            if not require_approval:
                db.commit()
                ResearchService._save_report_as_note(db, job)
            db.commit()
            db.refresh(job)
            if require_approval:
                from app.services.approval_service import ApprovalService

                ApprovalService.create_request(
                    db,
                    owner_id=owner_id,
                    action_type="save_research_report",
                    resource_type="research_job",
                    resource_id=job.id,
                    title=f"Approve research report: {query[:150]}",
                    description="Review the research draft and approve it before it is saved to Notes and indexed in your knowledge base.",
                    payload={"job_id": job.id},
                    conversation_id=conversation_id,
                    thread_id=workflow_thread_id,
                )
            return ResearchService.get_job(db, owner_id, job.id)

        except Exception as error:
            db.rollback()
            job = db.get(ResearchJob, job.id)
            if job is not None:
                job.status = "failed"
                job.error = str(error)[:2000]
                job.completed_at = _utcnow()
                db.commit()
            logger.exception("Research job %s failed.", job.id if job else "unknown")
            if isinstance(error, (ValueError, ResearchServiceError, ResearchSourceError)):
                raise ResearchServiceError(str(error)) from error
            raise ResearchServiceError(
                "The research job failed. Check the configured LLM and research providers, then retry."
            ) from error

    @staticmethod
    def _source_dict(source: ResearchSource) -> dict[str, Any]:
        return {
            "id": source.id,
            "citation_label": source.citation_label,
            "source_type": source.source_type,
            "title": source.title,
            "authors": source.authors or [],
            "publication_date": source.publication_date,
            "retrieved_at": source.retrieved_at,
            "source_url": source.source_url,
            "publisher": source.publisher,
            "publication_name": source.publication_name,
            "publication_type": source.publication_type,
            "peer_reviewed": source.peer_reviewed,
            "passage": source.passage,
            "source_metadata": source.source_metadata or {},
        }

    @staticmethod
    def _save_evidence(
        db: Session,
        job_id: int,
        sources: list[ResearchSource],
        analysis: ResearchAnalysis,
    ) -> None:
        by_label = {source.citation_label: source for source in sources}
        for finding in analysis.findings:
            for label in finding.source_labels:
                source = by_label[label]
                db.add(
                    ResearchEvidence(
                        job_id=job_id,
                        source_id=source.id,
                        claim=finding.claim,
                        relation="cited_for",
                        passage=source.passage,
                    )
                )
        for agreement in analysis.agreements:
            for label in agreement.source_labels:
                source = by_label[label]
                db.add(
                    ResearchEvidence(
                        job_id=job_id,
                        source_id=source.id,
                        claim=agreement.statement,
                        relation="agreement",
                        passage=source.passage,
                    )
                )
        for disagreement in analysis.disagreements:
            for label in disagreement.source_labels:
                source = by_label[label]
                db.add(
                    ResearchEvidence(
                        job_id=job_id,
                        source_id=source.id,
                        claim=f"Disagreement about {disagreement.topic}: {disagreement.description}",
                        relation="disagreement",
                        passage=source.passage,
                    )
                )
        db.commit()

    @staticmethod
    def _save_report_as_note(db: Session, job: ResearchJob) -> None:
        if not job.report_markdown:
            raise ResearchServiceError("This research job has no completed report to save.")
        if job.saved_note_id is None:
            title = f"Research: {job.query[:180]}".strip()
            note = Note(owner_id=job.owner_id, title=title[:200], content=job.report_markdown)
            db.add(note)
            db.flush()
            job.saved_note_id = note.id
            job.approved_at = _utcnow()
            db.commit()

        try:
            from app.services.knowledge_base_service import KnowledgeBaseService

            KnowledgeBaseService.reindex_owner(db, job.owner_id)
            job.indexed_in_knowledge_base = True
            job.index_error = None
        except Exception as error:
            # The original report remains safely saved as a PostgreSQL note.
            logger.exception("Research report %s was saved but could not be indexed.", job.id)
            job.indexed_in_knowledge_base = False
            job.index_error = str(error)[:1000]
        db.commit()
        db.refresh(job)

    @staticmethod
    def approve_or_reject(
        db: Session,
        *,
        owner_id: int,
        job_id: int,
        approved: bool,
    ) -> dict[str, Any]:
        """Backward-compatible research approval endpoint backed by the audit workflow."""
        from app.models.approval_request import ApprovalRequest
        from app.services.approval_service import ApprovalService

        job = db.execute(
            select(ResearchJob).where(
                ResearchJob.id == job_id,
                ResearchJob.owner_id == owner_id,
            )
        ).scalar_one_or_none()
        if job is None:
            raise ValueError("Research job not found.")
        if job.status != "awaiting_approval":
            raise ValueError("This research job is not waiting for approval.")

        approval = db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.owner_id == owner_id,
                ApprovalRequest.action_type == "save_research_report",
                ApprovalRequest.resource_type == "research_job",
                ApprovalRequest.resource_id == str(job_id),
                ApprovalRequest.status.in_(["pending", "edit_requested"]),
            ).order_by(ApprovalRequest.id.desc())
        ).scalars().first()
        if approval is None:
            approval = ApprovalService.create_request(
                db, owner_id=owner_id, action_type="save_research_report",
                resource_type="research_job", resource_id=job_id,
                title=f"Approve research report: {job.query[:150]}",
                description="Review the research draft before saving it.",
                payload={"job_id": job_id}, conversation_id=job.conversation_id,
            )

        ApprovalService.decide(
            db, owner_id=owner_id, approval_id=approval.id,
            decision="approve" if approved else "reject",
        )
        return ResearchService.get_job(db, owner_id, job_id)

    @staticmethod
    def retry_indexing(db: Session, *, owner_id: int, job_id: int) -> dict[str, Any]:
        job = db.execute(
            select(ResearchJob).where(
                ResearchJob.id == job_id,
                ResearchJob.owner_id == owner_id,
            )
        ).scalar_one_or_none()
        if job is None:
            raise ValueError("Research job not found.")
        if job.status != "approved" or job.saved_note_id is None:
            raise ValueError("Only an approved and saved research report can be indexed.")
        ResearchService._save_report_as_note(db, job)
        return ResearchService.get_job(db, owner_id, job_id)

    @staticmethod
    def get_job(db: Session, owner_id: int, job_id: int) -> dict[str, Any]:
        job = db.execute(
            select(ResearchJob).where(
                ResearchJob.id == job_id,
                ResearchJob.owner_id == owner_id,
            )
        ).scalar_one_or_none()
        if job is None:
            raise ValueError("Research job not found.")
        sources = db.scalars(
            select(ResearchSource)
            .where(ResearchSource.job_id == job.id)
            .order_by(ResearchSource.id.asc())
        ).all()
        evidence = db.scalars(
            select(ResearchEvidence)
            .where(ResearchEvidence.job_id == job.id)
            .order_by(ResearchEvidence.id.asc())
        ).all()
        from app.models.approval_request import ApprovalRequest
        approval = db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.owner_id == owner_id,
                ApprovalRequest.action_type == "save_research_report",
                ApprovalRequest.resource_type == "research_job",
                ApprovalRequest.resource_id == str(job.id),
            ).order_by(ApprovalRequest.id.desc())
        ).scalars().first()
        return {
            "id": job.id,
            "owner_id": job.owner_id,
            "approval_request_id": approval.id if approval else None,
            "approval_status": approval.status if approval else None,
            "conversation_id": job.conversation_id,
            "query": job.query,
            "status": job.status,
            "stage": job.stage,
            "research_plan": job.research_plan,
            "findings": job.findings,
            "methodology": job.methodology,
            "report_markdown": job.report_markdown,
            "approval_required": job.approval_required,
            "approved_at": job.approved_at,
            "saved_note_id": job.saved_note_id,
            "indexed_in_knowledge_base": job.indexed_in_knowledge_base,
            "index_error": job.index_error,
            "error": job.error,
            "started_at": job.started_at,
            "completed_at": job.completed_at,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "sources": [ResearchService._source_dict(item) for item in sources],
            "evidence": [
                {
                    "id": item.id,
                    "source_id": item.source_id,
                    "claim": item.claim,
                    "relation": item.relation,
                    "passage": item.passage,
                }
                for item in evidence
            ],
        }

    @staticmethod
    def list_jobs(db: Session, *, owner_id: int, limit: int = 20) -> list[dict[str, Any]]:
        jobs = db.scalars(
            select(ResearchJob)
            .where(ResearchJob.owner_id == owner_id)
            .order_by(ResearchJob.created_at.desc())
            .limit(min(max(limit, 1), 50))
        ).all()
        counts = dict(db.execute(
            select(ResearchSource.job_id, func.count(ResearchSource.id))
            .where(ResearchSource.job_id.in_([item.id for item in jobs]))
            .group_by(ResearchSource.job_id)
        ).all()) if jobs else {}
        return [
            {
                "stage": item.stage,
                "source_count": counts.get(item.id, 0),
                "id": item.id,
                "query": item.query,
                "status": item.status,
                "created_at": item.created_at,
                "completed_at": item.completed_at,
                "saved_note_id": item.saved_note_id,
                "indexed_in_knowledge_base": item.indexed_in_knowledge_base,
                "error": item.error,
            }
            for item in jobs
        ]
