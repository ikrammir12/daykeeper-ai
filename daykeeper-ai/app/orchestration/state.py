"""Small, JSON-serializable state shared by Daykeeper workflow nodes."""

from typing import Any, Literal, TypedDict


Intent = Literal["memory", "productivity", "reminder", "knowledge", "research", "chat"]
WorkflowStatus = Literal["running", "completed", "needs_clarification", "error"]


class OrchestrationState(TypedDict, total=False):
    user_id: int
    conversation_id: int
    request: str
    intent: Intent
    route: str
    recent_messages: list[dict[str, str]]
    extracted_fields: dict[str, Any]
    result: dict[str, Any]
    sources: list[dict[str, Any]]
    response: str
    status: WorkflowStatus
    error: str
