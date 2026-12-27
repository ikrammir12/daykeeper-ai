# Daykeeper

**Your day. Your knowledge. One assistant.**

Daykeeper is a personal AI assistant built with FastAPI, PostgreSQL, Groq, and local voice input/output. The project includes productivity features and a persistent reminder engine that continues checking saved reminders whenever the API is running.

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

Keep the `DATABASE_URL` value already configured for your PostgreSQL database. Add your Groq settings to `.env`:

```text
DATABASE_URL=postgresql+psycopg://YOUR_USER:YOUR_PASSWORD@localhost:5432/daykeeper
GROQ_API_KEY=your_real_key_here
GROQ_MODEL=openai/gpt-oss-20b
LOG_LEVEL=INFO
```

Replace the database placeholders with your actual local PostgreSQL credentials. Do not include quotes unless a value needs them. Never share or commit `.env`.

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

## Reminder engine

The reminder engine stores reminders in PostgreSQL and checks for due records in a
background worker while the FastAPI application is running. Overdue reminders remain
in PostgreSQL and are checked again after an application restart.

Run the new database migration after updating the project:

```powershell
uv sync
uv run alembic upgrade head
```

The initial timezone is `Asia/Karachi`, and timestamps are stored as timezone-aware
UTC values. API datetimes must include an offset, for example
`2026-12-28T14:00:00+05:00`. Recurrence supports `FREQ=DAILY`, `FREQ=WEEKLY`,
and `FREQ=MONTHLY`, with an optional `INTERVAL` (1 through 365). Monthly reminders
retain their original day-of-month, clamping to the last day in shorter months.

Example request:

```json
{
  "title": "Study Python",
  "due_at": "2026-12-28T14:00:00+05:00",
  "channel": "desktop",
  "recurrence_rule": "FREQ=DAILY;INTERVAL=1"
}
```

Reminder endpoints (all require `owner_id`):

- `POST /api/reminders` creates a reminder.
- `POST /api/reminders/from-text` extracts a reminder from natural language and
  returns a clarification question when the requested time is ambiguous.
- `POST /api/reminders/from-voice` records a spoken reminder using the local microphone.
- `GET /api/reminders` and `GET /api/reminders/{reminder_id}` list or read reminders.
- `PATCH /api/reminders/{reminder_id}` edits a reminder.
- `POST /api/reminders/{reminder_id}/snooze` accepts `{"minutes": 10}`.
- `POST /api/reminders/{reminder_id}/cancel` cancels a reminder.
- `GET` and `PATCH /api/reminders/settings` read or update timezone, channel, and quiet hours.
- `GET /api/reminders/{reminder_id}/deliveries` returns delivery attempts and errors.

Supported delivery channels are `desktop` (`desktop-notifier` Windows/WinRT desktop notification) and `console`
(application log, useful for testing). Quiet hours defer a notification until the
configured end time. Failed delivery attempts use exponential retry delays and stop
after five attempts; the failure is visible in the reminder and delivery log. The API
process must be running to deliver at the scheduled time. If it is stopped, overdue
reminders are processed when the API starts again. Windows notifications also depend
on Windows notification permissions and focus settings.

A unique database constraint permits only one delivery-log row per reminder occurrence,
and PostgreSQL row locks prevent two scheduler workers from claiming the same due
reminder at once. As with any external notification system, a process crash in the tiny
interval after the operating system displays a notification but before PostgreSQL records
success can cause a retry and a duplicate toast; exactly-once display cannot be guaranteed
by a database transaction around an operating-system notification.
