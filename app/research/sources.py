"""Controlled web and academic source collection for research jobs."""

from __future__ import annotations

from datetime import datetime, timezone
from html.parser import HTMLParser
import logging
import re
from typing import Any, Callable
from urllib.parse import urlparse

import httpx

from app.config import TAVILY_API_KEY
from app.research.planner import ResearchPlan

logger = logging.getLogger(__name__)


class ResearchSourceError(Exception):
    """Raised when a configured research provider cannot be reached."""


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript", "svg"}:
            self._skip_depth += 1
        if tag in {"p", "br", "div", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript", "svg"} and self._skip_depth:
            self._skip_depth -= 1
        if tag in {"p", "div", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth and data.strip():
            self.parts.append(data.strip())


def _clean_html(value: str | None) -> str:
    if not value:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(value)
        text = " ".join(parser.parts)
    except Exception:
        text = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", text).strip()[:18000]


def _published_date(result: dict[str, Any]) -> str | None:
    value = result.get("published_date") or result.get("published")
    if isinstance(value, str) and value.strip():
        return value.strip()[:80]
    return None


def _web_search(query: str, max_results: int) -> list[dict[str, Any]]:
    if not TAVILY_API_KEY:
        raise ResearchSourceError(
            "Web research needs a Tavily API key. Add TAVILY_API_KEY to your .env file, or submit an academic-only research request."
        )
    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {TAVILY_API_KEY}"},
            json={
                "query": query,
                "search_depth": "basic",
                "max_results": max_results,
                "include_raw_content": "text",
                "include_answer": False,
            },
            timeout=25.0,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as error:
        logger.warning("Tavily returned HTTP %s", error.response.status_code)
        raise ResearchSourceError("The web search provider rejected the request. Check the Tavily key and quota.") from error
    except (httpx.HTTPError, ValueError) as error:
        raise ResearchSourceError("The web search provider could not be reached.") from error

    collected = []
    retrieved = datetime.now(timezone.utc)
    for item in data.get("results", []):
        url = str(item.get("url") or "").strip()
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            continue
        title = str(item.get("title") or parsed.netloc).strip()[:1000]
        passage = _clean_html(item.get("raw_content") or item.get("content"))
        if not passage:
            continue
        collected.append(
            {
                "source_type": "web",
                "title": title,
                "authors": [],
                "publication_date": _published_date(item),
                "retrieved_at": retrieved,
                "source_url": url,
                "publisher": parsed.netloc[:500],
                "publication_name": None,
                "publication_type": "web_page",
                # Search metadata does not establish peer-review status.
                "peer_reviewed": None,
                "passage": passage,
                "source_metadata": {
                    "provider": "Tavily",
                    "score": item.get("score"),
                    "domain": parsed.netloc,
                },
            }
        )
    return collected


def _crossref_date(item: dict[str, Any]) -> str | None:
    for field in ("published", "published-print", "published-online", "issued"):
        date_parts = (item.get(field) or {}).get("date-parts")
        if date_parts and date_parts[0]:
            parts = date_parts[0]
            return "-".join(str(part).zfill(2) if index > 0 else str(part) for index, part in enumerate(parts))
    return None


def _academic_search(query: str, max_results: int) -> list[dict[str, Any]]:
    try:
        response = httpx.get(
            "https://api.crossref.org/works",
            params={"query": query, "rows": max_results, "select": "DOI,title,author,published,published-print,published-online,issued,URL,type,publisher,container-title,abstract,subject"},
            headers={"User-Agent": "DaykeeperAI/0.1 (research assistant)"},
            timeout=25.0,
        )
        response.raise_for_status()
        items = response.json().get("message", {}).get("items", [])
    except (httpx.HTTPError, ValueError) as error:
        raise ResearchSourceError("The academic metadata service (Crossref) could not be reached.") from error

    collected = []
    retrieved = datetime.now(timezone.utc)
    for item in items:
        titles = item.get("title") or []
        title = str(titles[0] if titles else "Untitled academic record").strip()[:1000]
        doi = item.get("DOI")
        url = str(item.get("URL") or (f"https://doi.org/{doi}" if doi else "")).strip()
        if not url:
            continue
        authors = []
        for author in item.get("author", [])[:15]:
            name = " ".join(part for part in [author.get("given"), author.get("family")] if part).strip()
            if name:
                authors.append(name[:200])
        containers = item.get("container-title") or []
        abstract = _clean_html(item.get("abstract"))
        collected.append(
            {
                "source_type": "academic",
                "title": title,
                "authors": authors,
                "publication_date": _crossref_date(item),
                "retrieved_at": retrieved,
                "source_url": url,
                "publisher": str(item.get("publisher") or "")[:500] or None,
                "publication_name": str(containers[0])[:500] if containers else None,
                "publication_type": str(item.get("type") or "")[:100] or None,
                # Crossref is a metadata registry, not a peer-review verification service.
                "peer_reviewed": None,
                "passage": abstract,
                "source_metadata": {
                    "provider": "Crossref",
                    "doi": doi,
                    "subject": item.get("subject", [])[:20],
                    "abstract_available": bool(abstract),
                },
            }
        )
    return collected


def collect_research_sources(
    plan: ResearchPlan,
    *,
    include_web: bool,
    include_academic: bool,
    max_sources: int,
    on_stage: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    """Search every planned question, de-duplicate URLs, and balance coverage."""
    groups: list[list[dict[str, Any]]] = []
    per_query = max(2, min(4, (max_sources + len(plan.subquestions) - 1) // len(plan.subquestions)))

    # Search all planned subquestions before applying the overall source cap. This
    # prevents the first broad query from consuming the entire research budget.
    if on_stage and include_web:
        on_stage("web")
    web = [_web_search(item.question, per_query) if include_web else [] for item in plan.subquestions]
    if on_stage and include_academic:
        on_stage("academic")
    academic = [_academic_search(item.question, per_query) if include_academic else [] for item in plan.subquestions]
    for subquestion, web_results, academic_results in zip(plan.subquestions, web, academic):
        query = subquestion.question
        results: list[dict[str, Any]] = [*web_results, *academic_results]
        unique_for_question: dict[str, dict[str, Any]] = {}
        for source in results:
            key = source["source_url"].split("#", 1)[0].rstrip("/").lower()
            if key and key not in unique_for_question:
                source["source_metadata"]["matched_subquestion"] = query
                unique_for_question[key] = source
        groups.append(list(unique_for_question.values()))

    # Round-robin across subquestions so the source list covers the research plan.
    selected: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    max_group_size = max((len(group) for group in groups), default=0)
    for index in range(max_group_size):
        for group in groups:
            if index >= len(group):
                continue
            source = group[index]
            key = source["source_url"].split("#", 1)[0].rstrip("/").lower()
            if key and key not in seen_urls:
                seen_urls.add(key)
                selected.append(source)
            if len(selected) >= max_sources:
                return selected
    return selected
