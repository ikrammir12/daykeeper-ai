"""In-memory MCP client/server round-trip tests (requires the mcp SDK)."""

from __future__ import annotations

import asyncio
import sys
from types import ModuleType, SimpleNamespace

import pytest

mcp = pytest.importorskip("mcp", reason="Install project dependencies to run MCP protocol tests.")
from mcp import Client

from app.mcp.authorization import MCPAuthorizationError
from app.mcp.servers.memory import create_memory_server


class FakeSession:
    def close(self):
        pass


def _install_fake_db(monkeypatch):
    monkeypatch.setitem(
        sys.modules,
        "app.db.session",
        SimpleNamespace(SessionLocal=FakeSession),
    )


def _install_memory_service(monkeypatch, get_memories):
    module = ModuleType("app.services.memory_service")

    class MemoryService:
        @staticmethod
        def get_memories(db, owner_id):
            return get_memories(db, owner_id)

    module.MemoryService = MemoryService
    monkeypatch.setitem(sys.modules, "app.services.memory_service", module)


def test_mcp_protocol_discovers_and_calls_authorized_tool(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    _install_fake_db(monkeypatch)
    _install_memory_service(monkeypatch, lambda db, owner_id: [])
    server = create_memory_server(1)

    async def run():
        async with Client(server) as client:
            discovered = await client.list_tools()
            names = {tool.name for tool in discovered.tools}
            assert "list_memories" in names
            assert "save_memory" not in names
            result = await client.call_tool("list_memories", {})
            assert result.is_error is False
            assert result.structured_content["ok"] is True
            assert result.structured_content["data"] == {"memories": []}

    asyncio.run(run())


def test_mcp_protocol_returns_structured_invalid_argument(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    _install_fake_db(monkeypatch)
    _install_memory_service(monkeypatch, lambda db, owner_id: [])
    server = create_memory_server(1)

    async def run():
        async with Client(server) as client:
            result = await client.call_tool("search_memory", {"query": "test", "top_k": 0})
            # The service boundary returns our structured invalid-argument error.
            assert result.is_error is False
            assert result.structured_content["ok"] is False
            assert result.structured_content["error"]["code"] == "invalid_argument"

    asyncio.run(run())


def test_mcp_protocol_rejects_unapproved_owner(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    with pytest.raises(MCPAuthorizationError):
        create_memory_server(2)


def test_mcp_protocol_returns_safe_tool_failure(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv("MCP_ALLOWED_SCOPES", "memory:read")
    _install_fake_db(monkeypatch)

    def fail(db, owner_id):
        raise RuntimeError("secret database password")

    _install_memory_service(monkeypatch, fail)
    server = create_memory_server(1)

    async def run():
        async with Client(server) as client:
            result = await client.call_tool("list_memories", {})
            assert result.is_error is False
            assert result.structured_content["ok"] is False
            assert result.structured_content["error"]["code"] == "tool_failed"
            assert "secret database password" not in result.structured_content["error"]["message"]

    asyncio.run(run())


def test_high_impact_tools_are_hidden_without_explicit_scopes(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_OWNER_IDS", "1")
    monkeypatch.setenv(
        "MCP_ALLOWED_SCOPES",
        "memory:read,memory:write,productivity:read,productivity:write,notifications:read,notifications:write,research:read,research:write",
    )
    from app.mcp.servers.notifications import create_notification_server
    from app.mcp.servers.productivity import create_productivity_server
    from app.mcp.servers.research import create_research_server

    async def run():
        async with Client(create_notification_server(1)) as client:
            notification_tools = {tool.name for tool in (await client.list_tools()).tools}
            assert "send_notification" not in notification_tools
        async with Client(create_research_server(1)) as client:
            research_tools = {tool.name for tool in (await client.list_tools()).tools}
            assert "approve_research_report" not in research_tools
        async with Client(create_productivity_server(1)) as client:
            productivity_tools = await client.list_tools()
            update_task = next(tool for tool in productivity_tools.tools if tool.name == "update_task")
            assert "task_id" in update_task.input_schema["properties"]
            assert "owner_id" not in update_task.input_schema["properties"]

    asyncio.run(run())
