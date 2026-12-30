# Daykeeper AI Dashboard

React + TypeScript + Vite frontend for the Daykeeper FastAPI backend. The interface follows the supplied Daykeeper visual references: midnight navy surfaces, electric violet and cyan accents, a consistent sidebar/top bar, and a voice-first assistant screen.

## Run locally on Windows

Keep your existing root `.env`, PostgreSQL Docker volume, uploaded documents and ChromaDB storage. They are not part of the source ZIP.

### Terminal 1: start the backend

From the project root:

```powershell
cd D:\project\daykeeper-ai

uv sync
docker start daykeeper-db
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Wait until FastAPI reports that it is running at `http://127.0.0.1:8000`.

### Terminal 2: start the dashboard

```powershell
cd D:\project\daykeeper-ai\frontend

npm install
npm run build
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite development server proxies `/api/*` and `/health` to `http://127.0.0.1:8000`.

## Pages

- **Overview:** real task, reminder, schedule, notification, approval, document, note, service-health and research-job data.
- **AI Assistant:** voice-first turn-based conversation, conversation history, LangGraph run/resume, Groq Whisper transcription and spoken responses. Text chat remains available as a secondary mode.
- **Productivity:** task management, goals, milestones, goal-progress history, schedule/calendar and daily summaries/activity logs.
- **Reminders:** natural-language and precise reminder creation, snooze, reschedule, cancel, recurring rules and quiet-hours settings.
- **Knowledge Base:** document upload, notes, selected conversations, Chroma re-indexing, semantic search, grounded answers and source references.
- **Research Center:** research jobs, evidence sources, report inspection, approval and knowledge indexing.
- **Approvals & Activity:** approval decisions, editing, audit history, notification inbox, LangGraph graph/checkpoint inspection and MCP tool discovery.
- **Settings:** local owner selector, notification preferences, reminder timezone/channel and quiet hours.

The pages use the existing API client and show actual empty/loading/error states; no sample tasks, reports or metrics are inserted. The right context rail shows recent conversations, notifications and backend status on workspace pages.

## Voice conversation

The AI Assistant opens in **Voice mode** by default. Press **Start voice conversation** once and allow microphone access. The browser uses `getUserMedia`, `MediaRecorder` and local Web Audio volume monitoring to detect speech and a pause of roughly one second. Each turn is uploaded to `POST /api/voice/transcribe`; FastAPI sends it to Groq Whisper using the root `.env` `GROQ_API_KEY` and returns the transcript. Daykeeper then submits the transcript through the same LangGraph orchestration route used by typed messages and speaks its response with browser speech synthesis. It resumes listening while the session remains active. No manual Send action is required during a voice session.

The voice session is user-initiated and the microphone is released when the session ends or the page closes. This is turn-based half-duplex: Daykeeper finishes speaking before listening again. Full-duplex interruption/barge-in and streamed audio are not implemented. Raw audio is processed in memory and is not written to local disk; the backend must be able to reach Groq. Default transcription model: `whisper-large-v3-turbo`; optional override: `GROQ_STT_MODEL`. Maximum upload size: 25 MB.

## Owner ID and security

The current backend uses an `owner_id` query parameter; the dashboard defaults to owner ID `1`. Change it in Settings to the user ID in your database. This is a local development convenience, not authentication. Do not expose this API publicly until the backend binds identity to authenticated sessions and enforces authorization server-side.

## Design implementation note

The standalone HTML files supplied as design references were used as visual guidance. The production UI remains React components connected to the existing FastAPI routes; static HTML prototypes are not embedded as page implementations.
