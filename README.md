# Daykeeper

**Your day. Your knowledge. One assistant.**

Daykeeper is a personal AI assistant. Phase 1 establishes the foundations: FastAPI, a Groq-powered text chat endpoint, and a local voice path that captures microphone audio, transcribes it, asks the LLM, and speaks the response.

## Requirements

- Windows 10/11
- Python 3.12
- `uv`
- Internet access for Groq and the Google Speech Recognition web service
- A working microphone and speakers
- A Groq API key

`pyttsx3` uses the local Windows speech engine and can speak offline. `recognize_google()` requires internet access.

## Setup (PowerShell)

```powershell
cd D:\project\daykeeper-ai
uv python pin 3.12
uv sync --all-groups
Copy-Item .env.example .env
notepad .env
```

Put your real key in `.env`:

```text
GROQ_API_KEY=your_real_key_here
GROQ_MODEL=openai/gpt-oss-20b
LOG_LEVEL=INFO
```

Do not include quotes unless your key itself needs them. Never commit `.env`.

## Run the API

Run from the repository root:

```powershell
uv run uvicorn app.main:app --reload
```

Open:

- Health: http://127.0.0.1:8000/health
- API documentation: http://127.0.0.1:8000/docs

## Test the components independently

Run each command from the repository root:

```powershell
uv run python -m scripts.test_tts
uv run python -m scripts.test_stt
uv run python -m scripts.test_llm
```

The STT test uses Google's online recognition service. TTS is local on Windows.

## Test the complete voice flow

With the API running, open http://127.0.0.1:8000/docs and try `POST /api/voice`. The microphone is captured on the computer running FastAPI. This is intended for local development, not remote hosting.

## API examples

`GET /health`

`POST /api/chat`

```json
{"text": "Explain Python decorators in simple language."}
```

`POST /api/voice` captures audio from the server computer's microphone, transcribes it, calls Groq, and speaks the response through the server computer's speakers.

## Phase 1 scope

Included: configuration, logging, validation, error responses, FastAPI health/chat/voice endpoints, separate microphone/STT/TTS/LLM modules, and basic tests.

Not included yet: PostgreSQL, document storage, RAG, LangGraph workflows, MCP servers, WhatsApp reminders, authentication, or deployment.
