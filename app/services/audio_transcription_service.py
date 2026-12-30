"""Transcribe browser-recorded audio through Groq Whisper."""

from __future__ import annotations

import logging
import re

import httpx

from app.config import GROQ_API_KEY, GROQ_STT_MODEL

logger = logging.getLogger(__name__)
GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


class AudioTranscriptionConfigurationError(Exception):
    """Raised when speech-to-text is not configured."""


class AudioTranscriptionError(Exception):
    """Raised when the audio provider cannot transcribe the recording."""


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str,
    content_type: str,
    language: str | None = None,
) -> str:
    """Send an in-memory audio file to Groq and return the transcript.

    The browser recording is never written to disk. When ``language`` is omitted,
    Whisper detects the spoken language automatically.
    """
    if not GROQ_API_KEY:
        raise AudioTranscriptionConfigurationError(
            "GROQ_API_KEY is missing. Add it to the project's .env file."
        )
    if not audio_bytes:
        raise AudioTranscriptionError("The uploaded audio recording is empty.")
    if language and not re.fullmatch(r"[a-z]{2}", language.strip().lower()):
        raise AudioTranscriptionError("Language must be a two-letter ISO language code.")

    data = {
        "model": GROQ_STT_MODEL,
        "response_format": "json",
        "temperature": "0",
    }
    if language:
        data["language"] = language.strip().lower()

    files = {
        "file": (filename, audio_bytes, content_type or "application/octet-stream")
    }
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    timeout = httpx.Timeout(90.0, connect=10.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                GROQ_TRANSCRIPTION_URL,
                headers=headers,
                data=data,
                files=files,
            )
    except httpx.TimeoutException as error:
        raise AudioTranscriptionError(
            "Groq speech transcription timed out. Try a shorter recording."
        ) from error
    except httpx.HTTPError as error:
        logger.warning("Groq speech transcription connection failed: %s", error)
        raise AudioTranscriptionError(
            "Could not connect to Groq speech transcription. Check the backend internet connection."
        ) from error

    if response.is_error:
        try:
            payload = response.json()
            provider_message = payload.get("error", {}).get("message")
        except (ValueError, AttributeError):
            provider_message = None
        logger.warning(
            "Groq transcription returned HTTP %s: %s",
            response.status_code,
            provider_message or "no provider detail",
        )
        if response.status_code == 401:
            raise AudioTranscriptionConfigurationError(
                "Groq rejected the API key. Check GROQ_API_KEY in .env."
            )
        if response.status_code == 413:
            raise AudioTranscriptionError(
                "The audio file is too large for Groq. Record a shorter voice message."
            )
        raise AudioTranscriptionError(
            "Groq could not transcribe this recording. Check your API key, model availability and Groq limits."
        )

    try:
        transcript = str(response.json().get("text", "")).strip()
    except (ValueError, AttributeError) as error:
        raise AudioTranscriptionError(
            "Groq returned an invalid transcription response."
        ) from error

    if not transcript:
        raise AudioTranscriptionError(
            "No speech was detected. Speak clearly and try recording again."
        )
    return transcript
