"""Predictable Markdown report generation and final citation validation."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.research.analysis import ResearchAnalysis


_CITATION_PATTERN = re.compile(r"\[(S\d+)\]")


def generate_report(
    *,
    question: str,
    plan: dict[str, Any],
    sources: list[dict[str, Any]],
    analysis: ResearchAnalysis,
) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    labels = sorted(
        {label for finding in analysis.findings for label in finding.source_labels},
        key=lambda value: int(value[1:]),
    )
    lines = [
        f"# {plan['title']}",
        "",
        f"**Research question:** {question}",
        f"**Report generated:** {now}",
        f"**Sources collected:** {len(sources)}",
        "",
        "## Methodology",
        "",
        plan["scope"],
        "",
        "The research planner divided the question into focused subquestions. Web results were collected through Tavily when enabled; academic metadata was collected through Crossref when enabled. Source passages were extracted, analyzed, and checked against the source labels stored for this job. Publication dates and retrieval dates are recorded separately. Peer-review status is not assumed when provider metadata does not verify it.",
        "",
        "### Search questions",
        "",
    ]
    for item in plan.get("subquestions", []):
        lines.append(f"- **{item['question']}**: {item['purpose']}")

    lines.extend(["", "## Source coverage review", "", analysis.coverage_assessment or "The reviewer did not provide a separate coverage note.", ""])
    lines.extend(["## Executive summary", "", analysis.executive_summary + (" " + "".join(f"[{label}]" for label in labels) if labels else "")])

    lines.extend(["", "## Findings", ""])
    for index, finding in enumerate(analysis.findings, start=1):
        citations = " ".join(f"[{label}]" for label in finding.source_labels)
        lines.append(
            f"{index}. {finding.claim} {citations}  \n"
            f"   **Evidence assessment:** {finding.assessment}. **Confidence:** {finding.confidence}."
        )

    lines.extend(["", "## Areas of agreement", ""])
    if analysis.agreements:
        for item in analysis.agreements:
            citations = " ".join(f"[{label}]" for label in item.source_labels)
            lines.append(f"- {item.statement} {citations}")
    else:
        lines.append("The collected sources did not establish a clear area of agreement.")

    lines.extend(["", "## Disagreements and competing evidence", ""])
    if analysis.disagreements:
        for item in analysis.disagreements:
            citations = " ".join(f"[{label}]" for label in item.source_labels)
            lines.append(f"- **{item.topic}:** {item.description} {citations}")
    else:
        lines.append("No material disagreement was identified in the collected passages. This does not prove that no disagreement exists.")

    lines.extend(["", "## Limitations and uncertainty", ""])
    lines.append("These are limitations of the collected evidence and this analysis, not additional factual findings about the topic.")
    lines.extend(f"- {item}" for item in analysis.limitations)
    lines.extend([
        "- Web search ranking and provider coverage are not exhaustive.",
        "- Academic search uses Crossref metadata; inclusion in Crossref does not, by itself, verify peer review or study quality.",
        "- Some records may not expose an abstract or full text. Such records are listed as references but were not used as evidence for findings.",
        "",
        "## Conclusion",
        "",
        analysis.conclusion + (" " + "".join(f"[{label}]" for label in labels) if labels else ""),
        "",
        "## References",
        "",
    ])
    for source in sources:
        authors = ", ".join(source.get("authors") or []) or "Authors not provided"
        publication_date = source.get("publication_date") or "Publication date not provided"
        retrieved_at = source.get("retrieved_at")
        if isinstance(retrieved_at, datetime):
            retrieved = retrieved_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        else:
            retrieved = str(retrieved_at or "Retrieval date not provided")
        venue = source.get("publication_name") or source.get("publisher") or "Publication not provided"
        peer_status = "Peer-review status unverified" if source.get("peer_reviewed") is None else ("Peer-reviewed" if source["peer_reviewed"] else "Not peer-reviewed")
        lines.append(
            f"- **[{source['citation_label']}] {source['title']}**. {authors}. {venue}. "
            f"{publication_date}. Retrieved {retrieved}. {peer_status}. "
            f"[{source['source_url']}]({source['source_url']})."
        )

    report = "\n".join(lines).strip() + "\n"
    validate_report_citations(report, {source["citation_label"] for source in sources})
    return report


def validate_report_citations(report: str, valid_labels: set[str]) -> None:
    found = set(_CITATION_PATTERN.findall(report))
    unknown = found - valid_labels
    if unknown:
        raise ValueError(f"The report contains citations without collected source records: {sorted(unknown)}")
    # Every numbered finding is required to end with at least one source label.
    summary_section = report.split("## Executive summary", 1)[-1].split("## Findings", 1)[0]
    if valid_labels and not _CITATION_PATTERN.search(summary_section):
        raise ValueError("The executive summary is missing source citations.")
    conclusion_section = report.split("## Conclusion", 1)[-1].split("## References", 1)[0]
    if valid_labels and not _CITATION_PATTERN.search(conclusion_section):
        raise ValueError("The conclusion is missing source citations.")
    findings_section = report.split("## Findings", 1)[-1].split("## Areas of agreement", 1)[0]
    for line in findings_section.splitlines():
        if re.match(r"\s*\d+\.\s", line) and not _CITATION_PATTERN.search(line):
            raise ValueError("A report finding is missing a source citation.")
    agreements_section = report.split("## Areas of agreement", 1)[-1].split("## Disagreements", 1)[0]
    for line in agreements_section.splitlines():
        if line.startswith("-") and not _CITATION_PATTERN.search(line):
            raise ValueError("An agreement is missing a source citation.")
