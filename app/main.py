"""FastAPI entry point for Daykeeper AI."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException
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
from app.services.reminder_scheduler import reminder_scheduler_loop
configure_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run the persistent reminder worker for the lifetime of the API."""
    scheduler_task = asyncio.create_task(reminder_scheduler_loop())
    app.state.reminder_scheduler_task = scheduler_task
    try:
        yield
    finally:
        scheduler_task.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler_task


app = FastAPI(
    title="Daykeeper API",
    description="Phase 1: text chat and local voice interaction.",
    version="0.2.0",
    lifespan=lifespan,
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
