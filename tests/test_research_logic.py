from datetime import datetime, timezone

import pytest

from app.research.analysis import (
    ResearchAnalysis,
    ResearchAgreement,
    ResearchDisagreement,
    ResearchFinding,
    validate_citations,
)
from app.research.planner import ResearchPlan, _parse_json
from app.research.report import generate_report, validate_report_citations
from app.research.sources import _clean_html
from app.research.reviewer import FindingReview, ResearchReview, apply_review
from app.schemas import ResearchCreateRequest


def sample_analysis():
    return ResearchAnalysis(
        executive_summary="Collected evidence suggests the approach can help detect phishing, but results depend on data quality.",
        findings=[
            ResearchFinding(
                claim="The evaluated approach improved detection on the reported benchmark dataset.",
                source_labels=["S1"],
                assessment="consistent",
                confidence="medium",
            )
        ],
        agreements=[ResearchAgreement(statement="The available sources identify data quality as an important factor.", source_labels=["S1"])],
        disagreements=[
            ResearchDisagreement(
                topic="Generalization",
                description="The sources report different levels of generalization to unseen datasets.",
                source_labels=["S1", "S2"],
            )
        ],
        limitations=["Only the retrieved passages were compared; the full papers were not independently audited."],
        conclusion="The evidence is promising but is not sufficient to establish universal performance.",
    )


def sample_sources():
    return [
        {
            "id": 10,
            "citation_label": "S1",
            "source_type": "academic",
            "title": "A study of phishing detection",
            "authors": ["A. Author"],
            "publication_date": "2024",
            "retrieved_at": datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc),
            "source_url": "https://doi.org/10.1234/example1",
            "publisher": "Example Publisher",
            "publication_name": "Example Journal",
            "publication_type": "journal-article",
            "peer_reviewed": None,
            "passage": "The paper reports improved detection on its benchmark dataset.",
            "source_metadata": {"provider": "Crossref"},
        },
        {
            "id": 11,
            "citation_label": "S2",
            "source_type": "web",
            "title": "Phishing detection limitations",
            "authors": [],
            "publication_date": None,
            "retrieved_at": datetime(2026, 12, 27, 6, 1, tzinfo=timezone.utc),
            "source_url": "https://example.com/phishing",
            "publisher": "example.com",
            "publication_name": None,
            "publication_type": "web_page",
            "peer_reviewed": None,
            "passage": "Performance can vary when a model is tested on a different dataset.",
            "source_metadata": {"provider": "Tavily"},
        },
    ]


def test_planner_parses_structured_json():
    plan = ResearchPlan.model_validate(
        _parse_json(
            '{"title":"Test research","scope":"A focused test scope.","subquestions":['
            '{"question":"What evidence exists for the topic?","purpose":"Find supporting work."},'
            '{"question":"What limitations are reported?","purpose":"Find weaknesses."}]}'
        )
    )
    assert len(plan.subquestions) == 2


def test_html_extraction_removes_script_and_tags():
    assert _clean_html("<p>Useful text</p><script>bad()</script>") == "Useful text"


def test_research_request_requires_at_least_one_source():
    with pytest.raises(Exception):
        ResearchCreateRequest(
            query="A sufficiently long research question?",
            include_web=False,
            include_academic=False,
        )


def test_research_report_contains_methodology_and_references():
    report = generate_report(
        question="What evidence exists for phishing detection?",
        plan={
            "title": "Phishing Detection Evidence",
            "scope": "A focused review of retrieved sources.",
            "subquestions": [
                {"question": "What methods are evaluated?", "purpose": "Map the evidence."}
            ],
        },
        sources=sample_sources(),
        analysis=sample_analysis(),
    )
    assert "## Methodology" in report
    assert "## Findings" in report
    assert "## Limitations and uncertainty" in report
    assert "[S1]" in report and "[S2]" in report
    assert "Retrieved 2026-12-27 06:00 UTC" in report


def test_citation_validator_rejects_unknown_source_labels():
    with pytest.raises(ValueError, match="unknown source labels"):
        validate_citations(sample_analysis(), {"S1"})


def test_report_citation_validator_rejects_unknown_reference():
    with pytest.raises(ValueError, match="without collected source records"):
        validate_report_citations("Finding [S9]", {"S1"})


def test_reviewer_downgrades_partial_claim_and_removes_unsupported_claim():
    analysis = sample_analysis()
    analysis.findings.append(
        ResearchFinding(
            claim="This extra claim is not supported by the supplied sources.",
            source_labels=["S1"],
        )
    )
    review = ResearchReview(
        coverage_assessment="The search covered the central question but has gaps in independent validation.",
        finding_reviews=[
            FindingReview(finding_index=1, verdict="partially_supported", reason="The source supports only part of the wording."),
            FindingReview(finding_index=2, verdict="unsupported", reason="The cited passage does not support this claim."),
        ],
    )
    result = apply_review(analysis, review)
    assert len(result.findings) == 1
    assert result.findings[0].confidence == "low"
    assert result.coverage_assessment.startswith("The search covered")
