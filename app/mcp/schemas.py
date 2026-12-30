"""Typed HTTP schemas for the MCP host endpoints."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class MCPToolCallRequest(BaseModel):
    workflow: Literal["memory", "productivity", "reminder", "research"]
    tool_name: str = Field(min_length=1, max_length=100)
    arguments: dict[str, Any] = Field(default_factory=dict)
