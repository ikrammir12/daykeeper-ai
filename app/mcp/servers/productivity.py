"""MCP tools for Daykeeper tasks and goals."""

from __future__ import annotations

from datetime import date

from mcp.server import MCPServer

from app.mcp.authorization import has_scope, require_owner, run_authorized
from app.mcp.serialization import goal_dict, task_dict, parse_aware_datetime


def create_productivity_server(owner_id: int) -> MCPServer:
    require_owner(owner_id)
    server = MCPServer(
        "daykeeper-productivity",
        title="Daykeeper Productivity",
        description="Create and manage the current user's tasks and goals.",
        instructions="Use these tools for task and goal operations. The owner identity is fixed by the trusted host.",
        version="0.1.0",
    )

    if has_scope("productivity:write"):
        @server.tool()
        def create_task(
            title: str,
            description: str = "",
            due_at: str = "",
            priority: str = "medium",
            category: str = "",
        ) -> dict:
            """Create a task. Optional due_at must be ISO-8601 and include its timezone offset."""
            def operation(db):
                from app.services.task_service import TaskService
                task = TaskService.create_task(
                    db=db,
                    owner_id=owner_id,
                    title=title,
                    description=description or None,
                    due_at=parse_aware_datetime(due_at) if due_at else None,
                    priority=priority,
                    category=category or None,
                )
                return {"task": task_dict(task)}
            return run_authorized(owner_id, "productivity:write", operation)

        @server.tool()
        def update_task(
            task_id: int,
            title: str = "",
            description: str = "",
            due_at: str = "",
            priority: str = "",
            category: str = "",
        ) -> dict:
            """Update selected fields of one task owned by the current user."""
            def operation(db):
                from app.services.task_service import TaskService
                updates = {}
                if title:
                    updates["title"] = title
                if description:
                    updates["description"] = description
                if due_at:
                    updates["due_at"] = parse_aware_datetime(due_at)
                if priority:
                    updates["priority"] = priority
                if category:
                    updates["category"] = category
                task = TaskService.update_task(db, task_id, owner_id, updates)
                return {"task": task_dict(task)}
            return run_authorized(owner_id, "productivity:write", operation)

        @server.tool()
        def complete_task(task_id: int) -> dict:
            """Mark one of the current user's tasks as completed."""
            def operation(db):
                from app.services.task_service import TaskService
                return {"task": task_dict(TaskService.complete_task(db, task_id, owner_id))}
            return run_authorized(owner_id, "productivity:write", operation)

        @server.tool()
        def create_goal(
            title: str,
            description: str = "",
            target_date: str = "",
        ) -> dict:
            """Create a goal. target_date, when supplied, must use YYYY-MM-DD."""
            def operation(db):
                from app.services.goal_service import GoalService
                try:
                    parsed_date = date.fromisoformat(target_date) if target_date else None
                except ValueError as error:
                    raise ValueError("target_date must use YYYY-MM-DD format.") from error
                goal = GoalService.create_goal(
                    db, owner_id, title, description or None, parsed_date
                )
                return {"goal": goal_dict(goal)}
            return run_authorized(owner_id, "productivity:write", operation)

        @server.tool()
        def update_goal(
            goal_id: int,
            title: str = "",
            description: str = "",
            target_date: str = "",
            status: str = "",
        ) -> dict:
            """Update a goal owned by the current user. Only non-empty fields are changed."""
            def operation(db):
                from app.services.goal_service import GoalService
                updates = {}
                if title:
                    updates["title"] = title
                if description:
                    updates["description"] = description
                if target_date:
                    try:
                        updates["target_date"] = date.fromisoformat(target_date)
                    except ValueError as error:
                        raise ValueError("target_date must use YYYY-MM-DD format.") from error
                if status:
                    updates["status"] = status
                goal = GoalService.update_goal(db, goal_id, owner_id, updates)
                return {"goal": goal_dict(goal)}
            return run_authorized(owner_id, "productivity:write", operation)

    if has_scope("productivity:read"):
        @server.tool()
        def list_tasks() -> dict:
            """List tasks belonging to the current user."""
            def operation(db):
                from app.services.task_service import TaskService
                tasks = TaskService.get_tasks(db, owner_id)
                return {"tasks": [task_dict(item) for item in tasks]}
            return run_authorized(owner_id, "productivity:read", operation)

        @server.tool()
        def list_goals() -> dict:
            """List goals belonging to the current user."""
            def operation(db):
                from app.services.goal_service import GoalService
                goals = GoalService.get_goals(db, owner_id)
                return {"goals": [goal_dict(item) for item in goals]}
            return run_authorized(owner_id, "productivity:read", operation)

    return server
