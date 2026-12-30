"""Top-level LangGraph router for Daykeeper services."""

from langgraph.graph import END, START, StateGraph

from app.orchestration.classifier import classify_intent
from app.orchestration.state import OrchestrationState
from app.orchestration.workflows import (
    build_chat_workflow,
    build_knowledge_workflow,
    build_memory_workflow,
    build_productivity_workflow,
    build_reminder_workflow,
    build_research_workflow,
)


def _request_intake(state: OrchestrationState) -> dict:
    request_text = state.get("request", "").strip()
    user_id = state.get("user_id")
    if not isinstance(user_id, int) or user_id <= 0:
        return {"status": "error", "error": "A valid user_id is required.", "response": "A valid user_id is required.", "route": "error"}
    if not request_text:
        return {"status": "error", "error": "Request text cannot be empty.", "response": "Please enter a request.", "route": "error"}
    if len(request_text) > 4000:
        return {"status": "error", "error": "Request text is too long.", "response": "Please keep the request under 4,000 characters.", "route": "error"}
    return {"request": request_text, "status": "running"}


def _load_context(state: OrchestrationState) -> dict:
    conversation_id = state.get("conversation_id")
    if not conversation_id:
        return {"recent_messages": []}

    from sqlalchemy import select
    from app.db.session import SessionLocal
    from app.models.conversation_session import ConversationSession
    from app.models.message import Message

    db = SessionLocal()
    try:
        conversation = db.execute(
            select(ConversationSession).where(
                ConversationSession.id == conversation_id,
                ConversationSession.owner_id == state["user_id"],
            )
        ).scalar_one_or_none()
        if conversation is None:
            return {"status": "error", "error": "Conversation not found or access denied.", "response": "That conversation could not be found.", "route": "error"}

        messages = list(db.scalars(
            select(Message)
            .where(
                Message.session_id == conversation_id,
                Message.owner_id == state["user_id"],
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(8)
        ).all())
        messages.reverse()
        # The current request is passed separately to the graph.
        if messages and messages[-1].role == "user" and messages[-1].content == state["request"]:
            messages.pop()
        return {
            "recent_messages": [
                {"role": item.role, "content": item.content}
                for item in messages
            ]
        }
    except Exception:
        return {"status": "error", "error": "Could not load conversation context.", "response": "I couldn't load this conversation's context.", "route": "error"}
    finally:
        db.close()


def _classify(state: OrchestrationState) -> dict:
    intent = classify_intent(state["request"])
    return {"intent": intent}


def _choose_route(state: OrchestrationState) -> dict:
    return {"route": state.get("intent", "chat")}


def _route(state: OrchestrationState) -> str:
    route = state.get("route", "chat")
    return route if route in {"memory", "productivity", "reminder", "knowledge", "research", "chat"} else "response"


def _handle_response(state: OrchestrationState) -> dict:
    if state.get("status") == "error":
        return {"response": state.get("response") or "The request could not be completed."}
    if state.get("status") == "needs_clarification":
        return {"response": state.get("response") or "I need one more detail to continue."}
    return {
        "status": "completed",
        "response": state.get("response") or "The request was processed.",
    }


def build_orchestrator(checkpointer=None):
    """Compile the root graph and its service-specific subgraphs."""
    builder = StateGraph(OrchestrationState)

    builder.add_node("request_intake", _request_intake)
    builder.add_node("context_loading", _load_context)
    builder.add_node("intent_classification", _classify)
    builder.add_node("workflow_selection", _choose_route)
    builder.add_node("memory_workflow", build_memory_workflow())
    builder.add_node("productivity_workflow", build_productivity_workflow())
    builder.add_node("reminder_workflow", build_reminder_workflow())
    builder.add_node("knowledge_workflow", build_knowledge_workflow())
    builder.add_node("research_workflow", build_research_workflow())
    builder.add_node("chat_workflow", build_chat_workflow())
    builder.add_node("response_handling", _handle_response)

    builder.add_edge(START, "request_intake")
    builder.add_conditional_edges(
        "request_intake",
        lambda state: "error" if state.get("route") == "error" else "continue",
        {"error": "response_handling", "continue": "context_loading"},
    )
    builder.add_conditional_edges(
        "context_loading",
        lambda state: "error" if state.get("route") == "error" else "continue",
        {"error": "response_handling", "continue": "intent_classification"},
    )
    builder.add_edge("intent_classification", "workflow_selection")
    builder.add_conditional_edges(
        "workflow_selection",
        _route,
        {
            "memory": "memory_workflow",
            "productivity": "productivity_workflow",
            "reminder": "reminder_workflow",
            "knowledge": "knowledge_workflow",
            "research": "research_workflow",
            "chat": "chat_workflow",
            "response": "response_handling",
        },
    )
    for node_name in (
        "memory_workflow",
        "productivity_workflow",
        "reminder_workflow",
        "knowledge_workflow",
        "research_workflow",
        "chat_workflow",
    ):
        builder.add_edge(node_name, "response_handling")
    builder.add_edge("response_handling", END)

    return builder.compile(checkpointer=checkpointer)
