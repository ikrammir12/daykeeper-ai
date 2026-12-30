"""API endpoints for the LangGraph orchestration foundation."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import OrchestrationRequest, OrchestrationResumeRequest
from app.services.orchestration_service import OrchestrationService

router = APIRouter(prefix="/api/orchestrator", tags=["LangGraph Orchestration"])


def _get_graph(request: Request):
    graph = getattr(request.app.state, "orchestrator", None)
    if graph is None:
        raise HTTPException(
            status_code=503,
            detail="The orchestration graph is not available. Check the application startup logs.",
        )
    return graph


@router.post("/run")
def run_workflow(
    owner_id: int,
    request: OrchestrationRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    graph = _get_graph(http_request)
    try:
        return OrchestrationService.run(
            db=db,
            graph=graph,
            owner_id=owner_id,
            text=request.text,
            conversation_id=request.conversation_id,
        )
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail="The workflow could not be completed.") from error


@router.post("/conversations/{conversation_id}/resume")
def resume_workflow(
    conversation_id: int,
    owner_id: int,
    request: OrchestrationResumeRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    graph = _get_graph(http_request)
    try:
        return OrchestrationService.resume(
            db=db,
            graph=graph,
            owner_id=owner_id,
            conversation_id=conversation_id,
            clarification=request.response,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail="The paused workflow could not be resumed.") from error


@router.get("/conversations/{conversation_id}/state")
def get_workflow_state(
    conversation_id: int,
    owner_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
):
    graph = _get_graph(http_request)
    try:
        return OrchestrationService.inspect_state(
            db, graph, owner_id, conversation_id
        )
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail="Workflow state could not be inspected.") from error


@router.get("/graph")
def inspect_graph(http_request: Request):
    graph = _get_graph(http_request)
    graph_view = graph.get_graph()
    return {
        "name": "daykeeper_orchestrator",
        "nodes": list(graph_view.nodes.keys()),
        "edges": [
            {"from": edge.source, "to": edge.target}
            for edge in graph_view.edges
        ],
    }
