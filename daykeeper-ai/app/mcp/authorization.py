"""Server-side owner and scope checks for MCP tool execution."""

from __future__ import annotations

import os

# Load the project .env even when a standalone stdio server is launched by another app.
from app.config import PROJECT_ROOT  # noqa: F401  (also loads the project .env)


class MCPAuthorizationError(PermissionError):
    """Raised when an MCP caller is outside the configured owner/scope policy."""


def _csv_values(name: str) -> set[str]:
    return {
        value.strip()
        for value in os.getenv(name, "").split(",")
        if value.strip()
    }


def allowed_owner_ids() -> set[int]:
    values = _csv_values("MCP_ALLOWED_OWNER_IDS")
    owners: set[int] = set()
    for value in values:
        try:
            owner_id = int(value)
        except ValueError as error:
            raise MCPAuthorizationError(
                "MCP_ALLOWED_OWNER_IDS must contain comma-separated integer IDs."
            ) from error
        if owner_id > 0:
            owners.add(owner_id)
    return owners


def allowed_scopes() -> set[str]:
    return _csv_values("MCP_ALLOWED_SCOPES")


def require_owner(owner_id: int) -> None:
    if not isinstance(owner_id, int) or owner_id <= 0:
        raise MCPAuthorizationError("A valid server-bound owner identity is required.")
    if owner_id not in allowed_owner_ids():
        raise MCPAuthorizationError(
            "This owner is not allowed to use Daykeeper MCP servers. "
            "Add the owner ID to MCP_ALLOWED_OWNER_IDS."
        )


def has_scope(scope: str) -> bool:
    return scope in allowed_scopes()


def require_scope(owner_id: int, scope: str) -> None:
    require_owner(owner_id)
    if not has_scope(scope):
        raise MCPAuthorizationError(
            f"The MCP action requires the '{scope}' permission, which is not enabled."
        )


def run_authorized(owner_id: int, scope: str, operation):
    """Run a service operation and return a consistent structured MCP result."""
    from fastapi import HTTPException

    try:
        require_scope(owner_id, scope)
        from app.db.session import SessionLocal
        db = SessionLocal()
        try:
            data = operation(db)
            return {"ok": True, "data": data, "error": None}
        finally:
            db.close()
    except MCPAuthorizationError as error:
        return {
            "ok": False,
            "data": None,
            "error": {"code": "unauthorized", "message": str(error)},
        }
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, str) else "The requested record could not be processed."
        return {
            "ok": False,
            "data": None,
            "error": {
                "code": "service_error",
                "message": detail,
                "status_code": error.status_code,
            },
        }
    except (ValueError, TypeError) as error:
        return {
            "ok": False,
            "data": None,
            "error": {"code": "invalid_argument", "message": str(error)},
        }
    except Exception:
        # Do not expose database credentials, stack traces, or provider internals to MCP callers.
        import logging

        logging.getLogger(__name__).exception("MCP service operation failed.")
        return {
            "ok": False,
            "data": None,
            "error": {"code": "tool_failed", "message": "The Daykeeper service could not complete this action."},
        }
