"""Tests for browser audio upload validation and transcription response."""

import asyncio
from io import BytesIO

import pytest
from fastapi import HTTPException
from starlette.datastructures import Headers, UploadFile

from app.api import voice_routes


def make_upload(filename: str, content: bytes = b"audio", content_type: str = "audio/webm"):
    return UploadFile(
        filename=filename,
        file=BytesIO(content),
        headers=Headers({"content-type": content_type}),
    )


def test_voice_route_accepts_webm_and_returns_transcript(monkeypatch):
    captured = {}

    async def fake_transcribe_audio(**kwargs):
        captured.update(kwargs)
        return "Create a task to study Python."

    monkeypatch.setattr(voice_routes, "transcribe_audio", fake_transcribe_audio)
    result = asyncio.run(
        voice_routes.transcribe_browser_audio(
            audio=make_upload("recording.webm"),
            language=None,
        )
    )

    assert result.transcript == "Create a task to study Python."
    assert result.model == voice_routes.GROQ_STT_MODEL
    assert captured["filename"] == "recording.webm"
    assert captured["content_type"] == "audio/webm"
    assert captured["audio_bytes"] == b"audio"


def test_voice_route_rejects_unsupported_file_extension():
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            voice_routes.transcribe_browser_audio(
                audio=make_upload("recording.exe"),
                language=None,
            )
        )

    assert error.value.status_code == 415


def test_voice_route_rejects_empty_upload():
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            voice_routes.transcribe_browser_audio(
                audio=make_upload("recording.webm", b""),
                language=None,
            )
        )

    assert error.value.status_code == 422


def test_voice_route_rejects_upload_over_25_mb():
    oversized_audio = b"x" * (voice_routes.MAX_AUDIO_BYTES + 1)
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            voice_routes.transcribe_browser_audio(
                audio=make_upload("recording.webm", oversized_audio),
                language=None,
            )
        )

    assert error.value.status_code == 413
