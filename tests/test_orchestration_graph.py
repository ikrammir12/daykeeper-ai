from langgraph.checkpoint.memory import MemorySaver

from app.orchestration.graph import build_orchestrator
from app.services.orchestration_service import make_thread_id


def test_graph_compiles_with_memory_checkpointer():
    graph = build_orchestrator(checkpointer=MemorySaver())
    node_names = set(graph.get_graph().nodes.keys())

    assert "request_intake" in node_names
    assert "context_loading" in node_names
    assert "intent_classification" in node_names
    assert "workflow_selection" in node_names
    assert "memory_workflow" in node_names
    assert "productivity_workflow" in node_names
    assert "reminder_workflow" in node_names
    assert "research_workflow" in node_names
    assert "response_handling" in node_names


def test_thread_id_is_stable_per_owner_and_conversation():
    assert make_thread_id(1, 25) == "daykeeper:user:1:conversation:25"
    assert make_thread_id(1, 25) != make_thread_id(2, 25)
