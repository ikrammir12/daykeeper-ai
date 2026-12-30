"""Read and update workspace preferences."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.user_preferences import UserPreferences


class PreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    workspace_name: str | None = Field(default=None, min_length=1, max_length=80)
    interaction_mode: Literal["voice", "text"] | None = None
    response_style: Literal["concise", "balanced", "detailed"] | None = None
    personalize: bool | None = None
    memory_enabled: bool | None = None
    knowledge_source: Literal["all", "document", "note", "conversation"] | None = None
    default_language: Literal["en", "ur"] | None = None
    date_format: Literal["medium", "us", "iso"] | None = None
    time_format: Literal["12h", "24h"] | None = None
    mcp_permissions: dict[Literal["memory", "productivity", "reminder", "research"], bool] | None = None


DEFAULTS: dict[str, Any] = {
    "workspace_name": "My Workspace",
    "interaction_mode": "voice",
    "response_style": "balanced",
    "personalize": False,
    "memory_enabled": True,
    "knowledge_source": "all",
    "default_language": "en",
    "date_format": "medium",
    "time_format": "12h",
    "mcp_permissions": {"memory": True, "productivity": True, "reminder": True, "research": True},
}


class PreferencesService:
    @staticmethod
    def values(db: Session, owner_id: int) -> dict[str, Any]:
        row = db.get(UserPreferences, owner_id)
        data = {**DEFAULTS, **(row.data if row else {})}
        data["mcp_permissions"] = {**DEFAULTS["mcp_permissions"], **data["mcp_permissions"]}
        return data

    @staticmethod
    def get(db: Session, owner_id: int) -> dict[str, Any]:
        user = db.get(User, owner_id)
        if user is None:
            raise ValueError("User not found.")
        return {
            **PreferencesService.values(db, owner_id),
            "owner_id": owner_id,
            "display_name": user.name,
            "email": user.email,
            "member_since": user.created_at,
        }

    @staticmethod
    def update(db: Session, owner_id: int, changes: dict[str, Any]) -> dict[str, Any]:
        user = db.get(User, owner_id)
        if user is None:
            raise ValueError("User not found.")
        changes = {key: value for key, value in changes.items() if value is not None}
        name = changes.pop("display_name", None)
        if name:
            user.name = name.strip()
        row = db.get(UserPreferences, owner_id)
        if row is None:
            row = UserPreferences(owner_id=owner_id, data={})
            db.add(row)
        row.data = {**row.data, **changes}
        db.commit()
        return PreferencesService.get(db, owner_id)
