"""API endpoints for indexing, semantic search, and grounded RAG answers."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import KnowledgeBaseAskRequest, KnowledgeBaseSearchRequest
from app.services.knowledge_base_service import (
    KnowledgeBaseError,
    KnowledgeBaseService,
)

router = APIRouter(
    prefix="/api/knowledge-base",
    tags=["Personal Knowledge Base"],
)


def _raise_knowledge_error(error: Exception) -> None:
    status_code = 502 if "language model" in str(error).lower() else 503
    raise HTTPException(status_code=status_code, detail=str(error)) from error


@router.post("/reindex")
def reindex_knowledge_base(
    owner_id: int,
    db: Session = Depends(get_db),
):
    """Rebuild the owner's vector index from original PostgreSQL/filesystem data."""
    try:
        counts = KnowledgeBaseService.reindex_owner(db, owner_id)
    except KnowledgeBaseError as error:
        _raise_knowledge_error(error)

    return {
        "message": "Knowledge base re-indexed successfully.",
        "owner_id": owner_id,
        **counts,
    }


@router.post("/search")
def search_knowledge_base(
    owner_id: int,
    request: KnowledgeBaseSearchRequest,
):
    """Find semantically relevant chunks and their source references."""
    try:
        matches = KnowledgeBaseService.search(
            owner_id=owner_id,
            query=request.query,
            top_k=request.top_k,
            source_type=request.source_type,
        )
    except KnowledgeBaseError as error:
        _raise_knowledge_error(error)

    return {
        "owner_id": owner_id,
        "query": request.query,
        "total_matches": len(matches),
        "matches": matches,
    }


@router.post("/ask")
def ask_knowledge_base(
    owner_id: int,
    request: KnowledgeBaseAskRequest,
):
    """Answer a question using retrieved chunks and return their citations."""
    try:
        result = KnowledgeBaseService.ask(
            owner_id=owner_id,
            question=request.query,
            top_k=request.top_k,
            source_type=request.source_type,
        )
    except KnowledgeBaseError as error:
        _raise_knowledge_error(error)

    return {
        "owner_id": owner_id,
        "question": request.query,
        **result,
    }
