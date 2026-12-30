# Daykeeper AI Dashboard

React + TypeScript + Vite frontend for the Daykeeper FastAPI backend. The seven supplied HTML design exports are installed as the routed views for Overview, Voice Assistant, Reminders, Knowledge Base, Research Center, Approvals and Settings. The original page markup, styling, animated elements, navigation bars, cards, panels and context rails are retained under `public/designs/`. The existing React Productivity page remains available at `/productivity`.

## Run locally on Windows

The ZIP contains source code and design assets only. It intentionally excludes `.env`, virtual environments, `node_modules`, runtime databases, uploaded files and generated caches. Keep your existing PostgreSQL Docker volume, `.env`, uploaded documents and ChromaDB storage outside this source archive.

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

### Terminal 2: install and start the frontend

```powershell
cd D:\project\daykeeper-ai\frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite development server proxies `/api/*` and `/health` to FastAPI on port 8000. To check a production bundle, run `npm run build` after installing dependencies.

## Pages and connected functionality

- **Overview:** live task, reminder, schedule, notification, approval, document, note, memory, conversation and service-health data.
- **Voice Assistant:** the exported animated orb, Idle/Listening/Thinking/Speaking/Paused states, browser microphone recording, Groq Whisper transcription, LangGraph orchestration and browser speech output.
- **Productivity:** the existing React task, goal, milestone, schedule and daily activity workspace.
- **Reminders:** create, edit, snooze, reschedule and cancel reminders; recurring rules, timezone and quiet-hours settings.
- **Knowledge Base:** document upload, library filters, re-indexing, semantic search and grounded knowledge-base questions.
- **Research Center:** create and inspect research jobs, review source records and request approval, rejection or changes.
- **Approvals:** pending approval queue, approve/reject/edit-request decisions and audit history.
- **Settings:** backend notification/reminder preferences plus browser-local profile, regional and voice preferences.

`public/designs/daykeeper-bridge.js` is the integration layer. It calls the existing FastAPI APIs and updates each exported page with live records. It does not invent backend functionality where no endpoint exists.

## Voice interaction

Click the microphone orb to start a browser recording, then click it again to send that recording. The bridge uploads the audio to `POST /api/voice/transcribe`, submits the transcript to `POST /api/orchestrator/run`, and speaks the returned response with browser speech synthesis. Click the orb again to start another turn. This is push-to-record interaction; wake-word detection, continuous listening, streamed audio and full-duplex barge-in are not implemented. Microphone permission is required.

The transcription endpoint uses Groq Whisper. Keep `GROQ_API_KEY` in the project-root `.env` file. The API accepts WebM, MP4, WAV, MP3, M4A, OGG and FLAC audio up to 25 MB. Raw audio is processed in memory rather than saved to disk.

## Owner ID and security

The current backend uses an `owner_id` query parameter; the frontend defaults to owner ID `1`. To use another database user, open the browser developer console on the dashboard and run:

```javascript
localStorage.setItem('daykeeper.ownerId', 'YOUR_NUMERIC_USER_ID');
```

Then refresh the page. This is a local development convenience, not authentication. Do not expose this API publicly until the backend binds identity to authenticated sessions and enforces authorization server-side.

## Current backend limitations

Reminder channels currently support `desktop`, `console` and `in_app`. Email and voice reminder delivery are not implemented. Profile, regional display and voice preferences without backend endpoints are stored only in the current browser's local storage. The Settings connection panel can check local API health but does not independently verify every configured external provider. Credentials and provider configuration must be supplied in the project-root `.env`; secret files are not included in the ZIP.
