"""MCP host-side discovery and invocation with per-workflow tool allow-lists."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from app.mcp.registry import WORKFLOW_TOOL_ALLOWLIST, create_server


class MCPHostError(RuntimeError):
    """Raised when the trusted host cannot discover or invoke an MCP tool."""


class MCPClientManager:
    """Trusted Daykeeper MCP host. The LLM never supplies the owner identity."""

    async def discover_tools(self, owner_id: int, workflow: str) -> list[dict[str, Any]]:
        approved_names = WORKFLOW_TOOL_ALLOWLIST.get(workflow)
        if approved_names is None:
            raise ValueError(f"Unsupported workflow: {workflow}")

        from mcp import Client

        server = create_server(workflow, owner_id)
        async with Client(server) as client:
            discovered = await client.list_tools()

        output = []
        for tool in discovered.tools:
            if tool.name not in approved_names:
                continue
            output.append(
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": getattr(tool, "input_schema", {}),
                }
            )
        return output

    async def call_tool(
        self,
        owner_id: int,
        workflow: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        approved_names = WORKFLOW_TOOL_ALLOWLIST.get(workflow)
        if approved_names is None:
            raise ValueError(f"Unsupported workflow: {workflow}")
        if tool_name not in approved_names:
            raise PermissionError(
                f"Tool '{tool_name}' is not approved for the '{workflow}' workflow."
            )
        if arguments is not None and not isinstance(arguments, dict):
            raise ValueError("MCP tool arguments must be a JSON object.")

        from mcp import Client

        server = create_server(workflow, owner_id)
        async with Client(server) as client:
            discovered = await client.list_tools()
            discovered_names = {tool.name for tool in discovered.tools}
            if tool_name not in discovered_names:
                raise PermissionError(
                    f"Tool '{tool_name}' is not enabled by the configured MCP scopes."
                )
            result = await client.call_tool(tool_name, arguments or {})

        if getattr(result, "is_error", False):
            raise MCPHostError(f"MCP tool '{tool_name}' returned a protocol error.")

        structured = getattr(result, "structured_content", None)
        if structured is not None:
            return structured

        # Defensive fallback for servers that return a JSON text content block.
        for block in getattr(result, "content", []) or []:
            text = getattr(block, "text", None)
            if text:
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    pass
        raise MCPHostError(f"MCP tool '{tool_name}' did not return structured content.")

    @staticmethod
    def _run_sync(coroutine):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coroutine)
        raise RuntimeError(
            "Synchronous MCP calls cannot run inside an active event loop. "
            "Use discover_tools() or call_tool() with await instead."
        )

    def discover_tools_sync(self, owner_id: int, workflow: str) -> list[dict[str, Any]]:
        return self._run_sync(self.discover_tools(owner_id, workflow))

    def call_tool_sync(
        self,
        owner_id: int,
        workflow: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._run_sync(self.call_tool(owner_id, workflow, tool_name, arguments))
