"""MCP tools for the existing reminder and notification services."""

from __future__ import annotations

import asyncio

from mcp.server import MCPServer

from app.mcp.authorization import has_scope, require_owner, run_authorized
from app.mcp.serialization import reminder_dict, parse_aware_datetime


def create_notification_server(owner_id: int) -> MCPServer:
    require_owner(owner_id)
    server = MCPServer(
        "daykeeper-notifications",
        title="Daykeeper Notifications",
        description="Schedule and manage reminders for the current user.",
        instructions="Use these tools for reminders. due_at must include a timezone offset. User identity is fixed by the trusted host.",
        version="0.1.0",
    )

    if has_scope("notifications:write"):
        @server.tool()
        def create_reminder(
            title: str,
            due_at: str,
            message: str = "",
            timezone: str = "Asia/Karachi",
            recurrence_rule: str = "",
            channel: str = "",
        ) -> dict:
            """Create a reminder. due_at must be an ISO-8601 datetime with timezone."""
            def operation(db):
                from app.services.reminder_service import ReminderService
                reminder = ReminderService.create_reminder(
                    db=db,
                    owner_id=owner_id,
                    title=title,
                    due_at=parse_aware_datetime(due_at),
                    message=message or None,
                    timezone=timezone,
                    recurrence_rule=recurrence_rule or None,
                    channel=channel or None,
                )
                return {"reminder": reminder_dict(reminder)}
            return run_authorized(owner_id, "notifications:write", operation)

        @server.tool()
        def cancel_reminder(reminder_id: int) -> dict:
            """Cancel a reminder belonging to the current user."""
            def operation(db):
                from app.services.reminder_service import ReminderService
                return {"reminder": reminder_dict(ReminderService.cancel_reminder(db, reminder_id, owner_id))}
            return run_authorized(owner_id, "notifications:write", operation)

        @server.tool()
        def snooze_reminder(reminder_id: int, minutes: int) -> dict:
            """Snooze a reminder by 1 to 10,080 minutes (seven days)."""
            def operation(db):
                from app.services.reminder_service import ReminderService
                if not 1 <= minutes <= 10080:
                    raise ValueError("minutes must be between 1 and 10,080.")
                return {"reminder": reminder_dict(ReminderService.snooze_reminder(db, reminder_id, owner_id, minutes))}
            return run_authorized(owner_id, "notifications:write", operation)

    # Sending an immediate notification is a separate opt-in permission.
    if has_scope("notifications:send"):
        @server.tool()
        async def send_notification(
            title: str,
            message: str,
            channel: str = "desktop",
        ) -> dict:
            """Send an immediate notification only when notifications:send is explicitly enabled."""
            def operation(db):
                from app.services.notification_service import NotificationService
                if not title.strip() or not message.strip():
                    raise ValueError("title and message cannot be empty.")
                if channel not in {"desktop", "console"}:
                    raise ValueError("channel must be 'desktop' or 'console'.")
                NotificationService.deliver(title.strip(), message.strip(), channel)
                return {"sent": True, "channel": channel, "title": title.strip()}
            # The desktop notifier uses asyncio.run internally, so execute the synchronous
            # service adapter in a worker thread rather than inside the MCP event loop.
            return await asyncio.to_thread(
                run_authorized, owner_id, "notifications:send", operation
            )

    if has_scope("notifications:read"):
        @server.tool()
        def list_reminders() -> dict:
            """List reminders belonging to the current user."""
            def operation(db):
                from app.services.reminder_service import ReminderService
                reminders = ReminderService.get_reminders(db, owner_id)
                return {"reminders": [reminder_dict(item) for item in reminders]}
            return run_authorized(owner_id, "notifications:read", operation)

    return server
