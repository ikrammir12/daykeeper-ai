"""Tests for the server-side Groq Whisper transcription service."""

import asyncio

import pytest

from app.services import audio_transcription_service as transcription


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.is_error = status_code >= 400

    def json(self):
        return self._payload


class FakeAsyncClient:
    def __init__(self, response, captured):
        self.response = response
        self.captured = captured

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def post(self, url, **kwargs):
        self.captured["url"] = url
        self.captured.update(kwargs)
        return self.response


def test_transcribe_audio_returns_transcript_and_sends_webm(monkeypatch):
    captured = {}
    response = FakeResponse({"text": "Remind me to study Python tomorrow."})
    monkeypatch.setattr(transcription, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(transcription, "GROQ_STT_MODEL", "whisper-large-v3-turbo")
    monkeypatch.setattr(
        transcription.httpx,
        "AsyncClient",
        lambda **kwargs: FakeAsyncClient(response, captured),
    )

    result = asyncio.run(
        transcription.transcribe_audio(
            audio_bytes=b"fake-webm-data",
            filename="recording.webm",
            content_type="audio/webm",
        )
    )

    assert result == "Remind me to study Python tomorrow."
    assert captured["url"] == transcription.GROQ_TRANSCRIPTION_URL
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["data"]["model"] == "whisper-large-v3-turbo"
    assert captured["files"]["file"][0] == "recording.webm"
    assert "language" not in captured["data"]  # Whisper auto-detects language.


def test_transcribe_audio_requires_api_key(monkeypatch):
    monkeypatch.setattr(transcription, "GROQ_API_KEY", "")

    with pytest.raises(transcription.AudioTranscriptionConfigurationError):
        asyncio.run(
            transcription.transcribe_audio(
                audio_bytes=b"audio",
                filename="recording.webm",
                content_type="audio/webm",
            )
        )


def test_transcribe_audio_rejects_empty_audio(monkeypatch):
    monkeypatch.setattr(transcription, "GROQ_API_KEY", "test-key")

    with pytest.raises(transcription.AudioTranscriptionError, match="empty"):
        asyncio.run(
            transcription.transcribe_audio(
                audio_bytes=b"",
                filename="recording.webm",
                content_type="audio/webm",
            )
        )


def test_transcribe_audio_reports_empty_transcript(monkeypatch):
    captured = {}
    monkeypatch.setattr(transcription, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        transcription.httpx,
        "AsyncClient",
        lambda **kwargs: FakeAsyncClient(FakeResponse({"text": "  "}), captured),
    )

    with pytest.raises(transcription.AudioTranscriptionError, match="No speech"):
        asyncio.run(
            transcription.transcribe_audio(
                audio_bytes=b"audio",
                filename="recording.webm",
                content_type="audio/webm",
            )
        )


def test_transcribe_audio_maps_invalid_api_key(monkeypatch):
    captured = {}
    monkeypatch.setattr(transcription, "GROQ_API_KEY", "bad-key")
    monkeypatch.setattr(
        transcription.httpx,
        "AsyncClient",
        lambda **kwargs: FakeAsyncClient(
            FakeResponse({"error": {"message": "Unauthorized"}}, status_code=401),
            captured,
        ),
    )

    with pytest.raises(transcription.AudioTranscriptionConfigurationError, match="rejected"):
        asyncio.run(
            transcription.transcribe_audio(
                audio_bytes=b"audio",
                filename="recording.webm",
                content_type="audio/webm",
            )
        )
