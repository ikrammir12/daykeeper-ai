from datetime import datetime
from types import SimpleNamespace
import sys

import pytest

from app.mcp.authorization import (
    MCPAuthorizationError,
    allowed_owner_ids,
    has_scope,
    require_owner,
    require_scope,
    run_authorized,
)
from app.mcp.client_manager import MCPClientManager
from app.mcp.registry import WORKFLOW_TOOL_ALLOWLIST
from app.mcp.serialization import json_value, parse_aware_datetime
from app.mcp.schemas import MCPToolCallRequest


def test_owner_allow_list_is_required(monkeypatch):
    monkeypatch.delenv("MCP_ALLOWED_OWNER_IDS", raising=False)
    with pytest.raises(MCPAuthorizationError):
        require_owner(1)


def test_owner_allow_list_accepts_only_configured_ids(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1, 7")
    assert allowed_owner_ids() == {1, 7}
    require_owner(7)
    with pytest.raises(MCPAuthorizationError):
        require_owner(2)


def test_scope_is_enforced_on_server_side(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    assert has_scope("memory:read")
    with pytest.raises(MCPAuthorizationError):
        require_scope(1, "memory:write")


def test_unauthorized_operation_returns_structured_error_without_running(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    called = []

    result = run_authorized(1, "memory:write", lambda db: called.append(True))

    assert result["ok"] is False
    assert result["error"]["code"] == "unauthorized"
    assert called == []


def test_workflow_allow_list_prevents_cross_server_tool_calls():
    assert "create_task" in WORKFLOW_TOOL_ALLOWLIST["productivity"]
    assert "cancel_reminder" not in WORKFLOW_TOOL_ALLOWLIST["productivity"]
    assert "approve_research_report" not in WORKFLOW_TOOL_ALLOWLIST["research"]

    manager = MCPClientManager()
    with pytest.raises(PermissionError):
        manager.call_tool_sync(1, "productivity", "cancel_reminder", {})


def test_tool_caller_cannot_supply_owner_id_as_an_argument():
    manager = MCPClientManager()
    with pytest.raises(PermissionError):
        manager.call_tool_sync(1, "memory", "delete_everything", {"owner_id": 999})


def test_mcp_datetime_requires_timezone_offset():
    parsed = parse_aware_datetime("2026-12-28T14:00:00+05:00")
    assert isinstance(parsed, datetime)
    assert parsed.utcoffset().total_seconds() == 5 * 60 * 60

    with pytest.raises(ValueError, match="timezone offset"):
        parse_aware_datetime("2026-12-28T14:00:00")


def _fake_database_module(monkeypatch):
    class FakeSession:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    created = []

    def session_factory():
        session = FakeSession()
        created.append(session)
        return session

    monkeypatch.setitem(sys.modules, "app.db.session", SimpleNamespace(SessionLocal=session_factory))
    return created


def test_authorized_tool_operation_returns_structured_success(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    sessions = _fake_database_module(monkeypatch)

    result = run_authorized(1, "memory:read", lambda db: {"items": ["one"]})

    assert result == {"ok": True, "data": {"items": ["one"]}, "error": None}
    assert len(sessions) == 1
    assert sessions[0].closed is True


def test_invalid_service_arguments_return_structured_error(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "productivity:write")
    _fake_database_module(monkeypatch)

    def invalid_operation(db):
        raise ValueError("priority must be low, medium, or high")

    result = run_authorized(1, "productivity:write", invalid_operation)

    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_argument"
    assert "priority" in result["error"]["message"]


def test_service_failure_returns_safe_structured_error(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    _fake_database_module(monkeypatch)

    def failed_operation(db):
        raise RuntimeError("private database connection detail")

    result = run_authorized(1, "memory:read", failed_operation)

    assert result["ok"] is False
    assert result["error"]["code"] == "tool_failed"
    assert "private database" not in result["error"]["message"]


def test_http_tool_request_schema_rejects_unapproved_workflow():
    with pytest.raises(Exception):
        MCPToolCallRequest(
            workflow="admin",
            tool_name="delete_everything",
            arguments={"owner_id": 999},
        )

def test_http_tool_request_has_object_arguments():
    request = MCPToolCallRequest(
        workflow="productivity",
        tool_name="create_task",
        arguments={"title": "Study"},
    )
    assert request.arguments == {"title": "Study"}

def test_json_value_converts_nested_dates():
    from datetime import date
    value = json_value({"day": date(2026, 12, 27), "items": [datetime(2026, 12, 27, 9, 0)]})
    assert value == {"day": "2026-12-27", "items": ["2026-12-27T09:00:00"]}
