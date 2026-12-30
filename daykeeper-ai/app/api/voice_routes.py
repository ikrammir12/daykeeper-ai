"""Browser audio upload and server-side speech transcription."""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import GROQ_STT_MODEL
from app.schemas import AudioTranscriptionResponse
from app.services.audio_transcription_service import (
    AudioTranscriptionConfigurationError,
    AudioTranscriptionError,
    transcribe_audio,
)

router = APIRouter(prefix="/api/voice", tags=["Voice Input"])
MAX_AUDIO_BYTES = 25 * 1024 * 1024
ALLOWED_AUDIO_EXTENSIONS = {
    ".flac", ".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".ogg", ".wav", ".webm"
}


@router.post("/transcribe", response_model=AudioTranscriptionResponse)
async def transcribe_browser_audio(
    audio: UploadFile = File(...),
    language: str | None = Form(default=None),
):
    """Transcribe a browser recording without using browser speech recognition."""
    filename = (audio.filename or "recording.webm").strip()
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "unsupported_audio_type",
                "message": "Use a WebM, MP4, WAV, MP3, M4A, OGG or FLAC audio recording.",
            },
        )

    audio_bytes = await audio.read(MAX_AUDIO_BYTES + 1)
    await audio.close()
    if not audio_bytes:
        raise HTTPException(
            status_code=422,
            detail={"code": "empty_audio", "message": "The audio recording is empty."},
        )
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "audio_too_large",
                "message": "The recording exceeds 25 MB. Record a shorter voice message.",
            },
        )

    content_type = (audio.content_type or "application/octet-stream").split(";")[0].strip()
    try:
        transcript = await transcribe_audio(
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=content_type,
            language=language,
        )
    except AudioTranscriptionConfigurationError as error:
        raise HTTPException(
            status_code=503,
            detail={"code": "speech_to_text_not_configured", "message": str(error)},
        ) from error
    except AudioTranscriptionError as error:
        raise HTTPException(
            status_code=502,
            detail={"code": "transcription_failed", "message": str(error)},
        ) from error

    return AudioTranscriptionResponse(
        transcript=transcript,
        model=GROQ_STT_MODEL,
    )
