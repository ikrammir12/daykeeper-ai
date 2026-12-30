"""FastAPI entry point for Daykeeper AI."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.document_routes import router as document_router
from app.logging_config import configure_logging
from app.schemas import ChatRequest, ChatResponse, VoiceResponse
from app.services.llm_service import LLMServiceError, generate_response
from app.services.voice_service import handle_voice_conversation
from app.voice.errors import (
    SpeechOutputError,
    SpeechRecognitionError,
    VoiceInputError,
)
from app.api.note_routes import router as note_router
from app.api.memory_routes import router as memory_router
from app.api.conversation_routes import router as conversation_router
from app.api.message_routes import router as message_router
from app.api.task_routes import router as task_router
from app.api.goal_routes import router as goal_router
from app.api.schedule_routes import router as schedule_router
from app.api.daily_log_routes import router as daily_log_router
from app.api.reminder_routes import router as reminder_router
from app.api.knowledge_base_routes import router as knowledge_base_router
from app.api.orchestration_routes import router as orchestration_router
from app.api.research_routes import router as research_router
from app.api.mcp_routes import router as mcp_router
from app.api.approval_routes import router as approval_router
from app.api.notification_routes import router as notification_router
from app.api.voice_routes import router as voice_input_router
from app.api.workspace_routes import router as workspace_router
from app.orchestration.checkpointer import create_postgres_checkpointer
from app.orchestration.graph import build_orchestrator
from app.services.reminder_scheduler import reminder_scheduler_loop
configure_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the reminder worker and durable LangGraph workflows."""
    checkpoint_pool = None
    scheduler_task = None
    try:
        checkpoint_pool, checkpointer = create_postgres_checkpointer()
        app.state.orchestrator = build_orchestrator(checkpointer)
        app.state.checkpoint_pool = checkpoint_pool
        scheduler_task = asyncio.create_task(reminder_scheduler_loop())
        app.state.reminder_scheduler_task = scheduler_task
        yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError):
                await scheduler_task
        if checkpoint_pool is not None:
            checkpoint_pool.close()


app = FastAPI(
    title="Daykeeper API",
    description="Voice-first personal assistant with productivity, reminders, RAG, orchestration, and research automation.",
    version="0.3.0",
    lifespan=lifespan,
)

# Allow the local Vite dashboard to call the API directly during development.
# This is a local-origin allow-list, not an authentication boundary.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(document_router)
app.include_router(note_router)
app.include_router(memory_router)
app.include_router(conversation_router)
app.include_router(message_router)
app.include_router(task_router)
app.include_router(goal_router)
app.include_router(schedule_router)
app.include_router(daily_log_router)
app.include_router(reminder_router)
app.include_router(knowledge_base_router)
app.include_router(orchestration_router)
app.include_router(research_router)
app.include_router(mcp_router)
app.include_router(approval_router)
app.include_router(notification_router)
app.include_router(voice_input_router)
app.include_router(workspace_router)
@app.get("/")
def root():
    """Simple welcome route."""
    return {"message": "Welcome to Daykeeper"}


@app.get("/health")
def health_check():
    """Basic health check. It does not call Groq or access the microphone."""
    return {"status": "healthy", "application": "Daykeeper"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Accept text, send it to the LLM, and return a text response."""
    try:
        answer = generate_response(request.text)
        return ChatResponse(response=answer)
    except LLMServiceError as error:
        logger.warning("Chat request could not be completed: %s", error)
        raise HTTPException(
            status_code=502,
            detail={"code": "llm_service_error", "message": str(error)},
        ) from error


@app.post("/api/voice", response_model=VoiceResponse)
def voice_chat():
    """Use the microphone and speakers on the computer running this API."""
    try:
        user_text, assistant_text = handle_voice_conversation()
        return VoiceResponse(user_text=user_text, response=assistant_text)
    except VoiceInputError as error:
        raise HTTPException(
            status_code=400,
            detail={"code": "microphone_error", "message": str(error)},
        ) from error
    except SpeechRecognitionError as error:
        raise HTTPException(
            status_code=502,
            detail={"code": "speech_recognition_error", "message": str(error)},
        ) from error
    except LLMServiceError as error:
        raise HTTPException(
            status_code=502,
            detail={"code": "llm_service_error", "message": str(error)},
        ) from error
    except SpeechOutputError as error:
        raise HTTPException(
            status_code=500,
            detail={"code": "speech_output_error", "message": str(error)},
        ) from error


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, error: RequestValidationError):
    """Return validation errors in a predictable JSON shape."""
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "validation_error",
                "message": "The request data is invalid.",
                "details": error.errors(),
            }
        },
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request, error: Exception):
    """Log unexpected errors without exposing internal details to clients."""
    logger.exception("Unhandled application error.")
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected server error occurred.",
            }
        },
    )
