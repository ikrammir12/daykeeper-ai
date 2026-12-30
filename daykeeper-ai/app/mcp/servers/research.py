"""MCP tools for the existing structured research service."""

from __future__ import annotations

from mcp.server import MCPServer

from app.config import TAVILY_API_KEY
from app.mcp.authorization import has_scope, require_owner, run_authorized
from app.mcp.serialization import json_value


def create_research_server(owner_id: int) -> MCPServer:
    require_owner(owner_id)
    server = MCPServer(
        "daykeeper-research",
        title="Daykeeper Research",
        description="Start and inspect structured research jobs. Human approval is handled by the approval API, not by an agent tool.",
        instructions="Research reports always require a human approval decision before saving. This MCP server cannot approve or reject reports.",
        version="0.1.0",
    )

    if has_scope("research:write"):
        @server.tool()
        def start_research(
            query: str,
            max_sources: int = 8,
            include_web: bool = True,
            include_academic: bool = True,
            conversation_id: int = 0,
            workflow_thread_id: str = "",
        ) -> dict:
            """Start a structured research job. The resulting report always requires user approval before saving."""
            def operation(db):
                from app.services.research_service import ResearchService
                if not 1 <= max_sources <= 20:
                    raise ValueError("max_sources must be between 1 and 20.")
                job = ResearchService.create_and_run(
                    db,
                    owner_id=owner_id,
                    query=query,
                    max_sources=max_sources,
                    include_web=bool(include_web and TAVILY_API_KEY),
                    include_academic=include_academic,
                    require_approval=True,
                    conversation_id=conversation_id or None,
                    workflow_thread_id=workflow_thread_id or None,
                )
                return {
                    "job_id": job["id"],
                    "approval_request_id": job.get("approval_request_id"),
                    "status": job["status"],
                    "source_count": len(job.get("sources", [])),
                    "report_markdown": job.get("report_markdown"),
                    "approval_required": True,
                    "web_search_skipped": bool(include_web and not TAVILY_API_KEY),
                }
            return run_authorized(owner_id, "research:write", operation)

    if has_scope("research:read"):
        @server.tool()
        def get_research_job(job_id: int) -> dict:
            """Read one research job and its collected sources and evidence."""
            def operation(db):
                from app.services.research_service import ResearchService
                return json_value(ResearchService.get_job(db, owner_id, job_id))
            return run_authorized(owner_id, "research:read", operation)

    return server
