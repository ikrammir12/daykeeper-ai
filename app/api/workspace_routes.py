"""Preferences and system connection status."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import config
from app.db.session import get_db
from app.services.preferences_service import PreferencesService, PreferencesUpdate

router = APIRouter(tags=["Workspace"])


@router.get("/api/preferences")
def get_preferences(owner_id: int, db: Session = Depends(get_db)):
    try:
        return PreferencesService.get(db, owner_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.patch("/api/preferences")
def update_preferences(owner_id: int, body: PreferencesUpdate, db: Session = Depends(get_db)):
    try:
        return PreferencesService.update(db, owner_id, body.model_dump(exclude_unset=True))
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


def _check(probe) -> bool:
    try:
        return bool(probe())
    except Exception:
        return False


@router.get("/api/system/status")
def system_status(owner_id: int, request: Request, db: Session = Depends(get_db)):
    from app.mcp.authorization import allowed_owner_ids
    from app.services.knowledge_base_service import _get_collection

    checks = [
        ("PostgreSQL", "Database", _check(lambda: db.execute(text("SELECT 1")).scalar())),
        ("ChromaDB", "Vector index", _check(lambda: _get_collection().count() >= 0)),
        ("Groq", "API key set" if config.GROQ_API_KEY else "API key missing", bool(config.GROQ_API_KEY)),
        ("LangGraph", "Workflows", getattr(request.app.state, "orchestrator", None) is not None),
        ("MCP", "Tool access", _check(lambda: owner_id in allowed_owner_ids())),
    ]
    return {"services": [{"name": n, "detail": d, "ok": ok} for n, d, ok in checks]}
