"""Registry of Daykeeper MCP server factories and workflow permissions."""

from __future__ import annotations

from app.mcp.authorization import require_owner

WORKFLOW_TOOL_ALLOWLIST: dict[str, set[str]] = {
    "memory": {"save_memory", "list_memories", "create_note", "list_notes", "search_memory", "answer_from_memory", "get_document"},
    "productivity": {"create_task", "update_task", "list_tasks", "complete_task", "create_goal", "update_goal", "list_goals"},
    "reminder": {"create_reminder", "list_reminders", "cancel_reminder", "snooze_reminder", "send_notification"},
    "research": {"start_research", "get_research_job"},
}


def create_server(workflow: str, owner_id: int):
    """Create only the focused MCP server approved for this workflow."""
    require_owner(owner_id)
    if workflow == "memory":
        from app.mcp.servers.memory import create_memory_server
        return create_memory_server(owner_id)
    if workflow == "productivity":
        from app.mcp.servers.productivity import create_productivity_server
        return create_productivity_server(owner_id)
    if workflow == "reminder":
        from app.mcp.servers.notifications import create_notification_server
        return create_notification_server(owner_id)
    if workflow == "research":
        from app.mcp.servers.research import create_research_server
        return create_research_server(owner_id)
    raise ValueError(f"Unknown MCP workflow: {workflow}")
