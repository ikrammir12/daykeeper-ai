"""Run and resume Daykeeper workflows while saving conversation messages."""

from __future__ import annotations

from typing import Any

from langgraph.types import Command
from sqlalchemy.orm import Session

from app.models.conversation_session import ConversationSession
from app.repositories.message_repository import MessageRepository
from app.services.conversation_service import ConversationService


def make_thread_id(owner_id: int, conversation_id: int) -> str:
    return f"daykeeper:user:{owner_id}:conversation:{conversation_id}"


def _interrupt_payloads(result: dict[str, Any]) -> list[dict[str, Any]]:
    payloads = []
    for item in result.get("__interrupt__", []) or []:
        value = getattr(item, "value", item)
        if isinstance(value, dict):
            payloads.append(value)
        else:
            payloads.append({"kind": "input", "question": str(value)})
    return payloads


def _format_result(result: dict[str, Any], conversation_id: int) -> dict[str, Any]:
    interrupts = _interrupt_payloads(result)
    if interrupts:
        first = interrupts[0]
        thread_id = make_thread_id(result.get("user_id", 0), conversation_id)
        if first.get("kind") == "approval":
            return {
                "status": "paused_for_approval",
                "conversation_id": conversation_id,
                "thread_id": thread_id,
                "intent": result.get("intent"),
                "approval_id": first.get("approval_id"),
                "action_type": first.get("action_type"),
                "question": first.get("question", "This action is waiting for your approval."),
                "interrupts": interrupts,
                "result": result.get("result", {}),
            }
        return {
            "status": "needs_clarification",
            "conversation_id": conversation_id,
            "thread_id": thread_id,
            "intent": result.get("intent"),
            "question": first.get("question", "I need one more detail to continue."),
            "interrupts": interrupts,
            "result": result.get("result", {}),
        }

    return {
        "status": result.get("status", "completed"),
        "conversation_id": conversation_id,
        "thread_id": make_thread_id(result.get("user_id", 0), conversation_id),
        "intent": result.get("intent"),
        "response": result.get("response", "The request was processed."),
        "result": result.get("result", {}),
        "sources": result.get("sources", []),
        "error": result.get("error"),
    }


class OrchestrationService:
    @staticmethod
    def _get_or_create_conversation(
        db: Session,
        owner_id: int,
        conversation_id: int | None,
        initial_text: str,
    ) -> ConversationSession:
        if conversation_id is None:
            title = initial_text[:80].strip() or "Daykeeper conversation"
            return ConversationService.create_conversation(db, owner_id, title)
        return ConversationService.get_conversation(db, conversation_id, owner_id)

    @staticmethod
    def run(
        db: Session,
        graph,
        owner_id: int,
        text: str,
        conversation_id: int | None = None,
    ) -> dict[str, Any]:
        conversation = OrchestrationService._get_or_create_conversation(
            db, owner_id, conversation_id, text
        )
        MessageRepository.create(
            db,
            session_id=conversation.id,
            owner_id=owner_id,
            role="user",
            content=text,
        )
        config = {
            "configurable": {
                "thread_id": make_thread_id(owner_id, conversation.id),
            }
        }
        state = {
            "user_id": owner_id,
            "conversation_id": conversation.id,
            "request": text,
            "status": "running",
        }
        result = graph.invoke(state, config=config)
        formatted = _format_result(result, conversation.id)
        response_text = formatted.get("question") or formatted.get("response")
        if response_text:
            MessageRepository.create(
                db,
                session_id=conversation.id,
                owner_id=owner_id,
                role="assistant",
                content=response_text,
            )
        return formatted

    @staticmethod
    def resume(
        db: Session,
        graph,
        owner_id: int,
        conversation_id: int,
        clarification: str,
    ) -> dict[str, Any]:
        conversation = ConversationService.get_conversation(
            db, conversation_id, owner_id
        )
        config = {
            "configurable": {
                "thread_id": make_thread_id(owner_id, conversation.id),
            }
        }
        snapshot = graph.get_state(config)
        pending = []
        for task in getattr(snapshot, "tasks", ()) or ():
            pending.extend(getattr(task, "interrupts", ()) or ())
        if not pending:
            raise ValueError("This conversation has no paused workflow waiting for clarification.")
        first_interrupt = getattr(pending[0], "value", None)
        if isinstance(first_interrupt, dict) and first_interrupt.get("kind") == "approval":
            raise ValueError("This workflow is waiting for approval. Use the matching /api/approvals decision endpoint.")

        MessageRepository.create(
            db,
            session_id=conversation.id,
            owner_id=owner_id,
            role="user",
            content=clarification,
        )
        result = graph.invoke(Command(resume=clarification), config=config)
        formatted = _format_result(result, conversation.id)
        response_text = formatted.get("question") or formatted.get("response")
        if response_text:
            MessageRepository.create(
                db,
                session_id=conversation.id,
                owner_id=owner_id,
                role="assistant",
                content=response_text,
            )
        return formatted

    @staticmethod
    def inspect_state(db: Session, graph, owner_id: int, conversation_id: int) -> dict[str, Any]:
        ConversationService.get_conversation(db, conversation_id, owner_id)
        config = {"configurable": {"thread_id": make_thread_id(owner_id, conversation_id)}}
        snapshot = graph.get_state(config)
        values = dict(getattr(snapshot, "values", {}) or {})
        # Keep the inspection endpoint small and avoid returning the full conversation text.
        safe_values = {
            key: value
            for key, value in values.items()
            if key not in {"recent_messages", "request"}
        }
        tasks = []
        for task in getattr(snapshot, "tasks", ()) or ():
            tasks.append({
                "name": getattr(task, "name", None),
                "interrupts": [
                    getattr(item, "value", str(item))
                    for item in (getattr(task, "interrupts", ()) or ())
                ],
            })
        return {
            "conversation_id": conversation_id,
            "thread_id": make_thread_id(owner_id, conversation_id),
            "next_nodes": list(getattr(snapshot, "next", ()) or ()),
            "state": safe_values,
            "pending_tasks": tasks,
        }
