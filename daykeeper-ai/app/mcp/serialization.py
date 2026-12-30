"""Small JSON-safe serializers shared by MCP tool servers."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any


def json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    return value


def task_dict(task) -> dict[str, Any]:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "due_at": json_value(task.due_at),
        "priority": task.priority,
        "category": task.category,
        "status": task.status,
        "completed_at": json_value(task.completed_at),
    }


def goal_dict(goal) -> dict[str, Any]:
    return {
        "id": goal.id,
        "title": goal.title,
        "description": goal.description,
        "target_date": json_value(goal.target_date),
        "status": goal.status,
    }


def reminder_dict(reminder) -> dict[str, Any]:
    return {
        "id": reminder.id,
        "title": reminder.title,
        "message": reminder.message,
        "due_at": json_value(reminder.due_at),
        "timezone": reminder.timezone,
        "recurrence_rule": reminder.recurrence_rule,
        "status": reminder.status,
        "channel": reminder.channel,
    }


def memory_dict(memory) -> dict[str, Any]:
    return {
        "id": memory.id,
        "title": memory.title,
        "content": memory.content,
        "category": memory.category,
    }


def note_dict(note) -> dict[str, Any]:
    return {
        "id": note.id,
        "title": note.title,
        "content": note.content,
    }


def parse_aware_datetime(value: str):
    from datetime import datetime

    if not isinstance(value, str) or not value.strip():
        raise ValueError("due_at must be an ISO-8601 datetime including a timezone offset.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("due_at must be a valid ISO-8601 datetime.") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("due_at must include a timezone offset, such as +05:00.")
    return parsed


def document_dict(document) -> dict[str, Any]:
    """Return safe document metadata without exposing its local storage path."""
    return {
        "id": document.id,
        "filename": document.original_filename,
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "created_at": json_value(document.created_at),
    }
