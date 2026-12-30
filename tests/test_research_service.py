from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.base import Base
import app.models
from app.models.note import Note
from app.models.research_job import ResearchEvidence
from app.models.user import User
from app.research.analysis import ResearchAnalysis, ResearchAgreement, ResearchFinding
from app.research.planner import ResearchPlan, ResearchSubQuestion
from app.research.reviewer import FindingReview, ResearchReview
from app.services import research_service as research_module
from app.services.research_service import ResearchService


def test_research_job_waits_for_approval_then_saves_and_indexes(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    plan = ResearchPlan(
        title="Evidence Review",
        scope="A focused review of retrieved research evidence.",
        subquestions=[
            ResearchSubQuestion(question="What evidence exists for this topic?", purpose="Find relevant studies."),
            ResearchSubQuestion(question="What limitations are reported?", purpose="Identify evidence gaps."),
        ],
    )
    retrieved = datetime.now(timezone.utc)
    sources = [{
        "source_type": "academic",
        "title": "A research study",
        "authors": ["A. Author"],
        "publication_date": "2024",
        "retrieved_at": retrieved,
        "source_url": "https://doi.org/10.1234/daykeeper-test",
        "publisher": "Example Publisher",
        "publication_name": "Example Journal",
        "publication_type": "journal-article",
        "peer_reviewed": None,
        "passage": "The study reports an improvement in the evaluated sample.",
        "source_metadata": {"provider": "Crossref"},
    }]
    analysis = ResearchAnalysis(
        executive_summary="The collected passage reports an improvement in the evaluated sample.",
        findings=[ResearchFinding(
            claim="The study reports an improvement in its evaluated sample.",
            source_labels=["S1"],
        )],
        agreements=[ResearchAgreement(
            statement="The source reports the improvement in its own evaluated sample.",
            source_labels=["S1"],
        )],
        limitations=["Only one source passage was used in this test."],
        conclusion="The finding is limited to the reported evaluated sample.",
    )
    review = ResearchReview(
        coverage_assessment="The collected source only partially covers the planned research scope.",
        finding_reviews=[FindingReview(
            finding_index=1,
            verdict="supported",
            reason="The source passage directly supports the statement.",
        )],
    )

    monkeypatch.setattr(research_module.ResearchPlanner, "create_plan", staticmethod(lambda query: plan))
    monkeypatch.setattr(research_module, "collect_research_sources", lambda *args, **kwargs: sources)
    monkeypatch.setattr(research_module, "analyze_evidence", lambda query, items: analysis)
    monkeypatch.setattr(research_module, "review_analysis", lambda query, plan_data, items, result: review)

    from app.services.knowledge_base_service import KnowledgeBaseService
    reindex_calls = []
    monkeypatch.setattr(
        KnowledgeBaseService,
        "reindex_owner",
        staticmethod(lambda db, owner_id: reindex_calls.append(owner_id) or {"chunks": 1}),
    )

    with Session(engine, expire_on_commit=False) as db:
        user = User(name="Research Test", email="research-test@example.com")
        db.add(user)
        db.commit()
        db.refresh(user)

        draft = ResearchService.create_and_run(
            db,
            owner_id=user.id,
            query="What evidence supports this research topic?",
            include_web=False,
            include_academic=True,
            require_approval=True,
        )
        assert draft["status"] == "awaiting_approval"
        assert draft["saved_note_id"] is None
        assert len(draft["sources"]) == 1
        assert len(draft["evidence"]) == 2
        assert db.scalars(select(Note).where(Note.owner_id == user.id)).all() == []

        approved = ResearchService.approve_or_reject(
            db,
            owner_id=user.id,
            job_id=draft["id"],
            approved=True,
        )
        assert approved["status"] == "approved"
        assert approved["saved_note_id"] is not None
        assert approved["indexed_in_knowledge_base"] is True
        assert reindex_calls == [user.id]
        saved_note = db.get(Note, approved["saved_note_id"])
        assert saved_note is not None
        assert "## References" in saved_note.content

    Base.metadata.drop_all(engine)
    engine.dispose()
