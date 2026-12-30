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


## Phase 5: Personal Knowledge Base and RAG

Daykeeper can search uploaded documents, notes, and conversations explicitly selected by the user.

- Original documents and structured records remain in the existing filesystem and PostgreSQL database.
- ChromaDB stores only the searchable chunk index under `storage/chroma/`.
- Chroma's local `all-MiniLM-L6-v2` embedding function creates embeddings. The model is downloaded automatically the first time it is used.
- Supported document types: text-based PDF, DOCX, and TXT. Scanned PDFs that contain no extractable text are not OCR-processed.
- Text is cleaned and split into overlapping chunks. Metadata retains owner, source, page or section, and character offsets.
- Search is restricted by `owner_id`; RAG answers use retrieved excerpts and return source references.

### Phase 5 API

1. `POST /api/knowledge-base/reindex?owner_id=1` rebuilds the owner's vector index from original files, notes, and selected conversations. Run this after adding or editing source content.
2. `POST /api/knowledge-base/search?owner_id=1` accepts `{ "query": "...", "top_k": 5, "source_type": "document" }`. `source_type` is optional and accepts `document`, `note`, or `conversation`.
3. `POST /api/knowledge-base/ask?owner_id=1` accepts the same request and returns a grounded answer plus source references.
4. `PATCH /api/conversations/{conversation_id}/knowledge-base?owner_id=1` accepts `{ "include_in_knowledge_base": true }` to select a conversation. Set it to `false` to exclude it, then re-index.

The first indexing operation may download the local embedding model, so it can take longer than later searches.


## Phase 6: LangGraph orchestration

Phase 6 adds a LangGraph layer that coordinates the existing Daykeeper services. It does not replace the task, reminder, memory, or knowledge-base services.

### Main workflows

- **Memory:** explicitly save a memory or retrieve saved memories.
- **Productivity:** create a task from natural language or list existing tasks.
- **Reminders:** create reminders with clarification pauses or list existing reminders.
- **Knowledge:** answer from the Phase 5 personal knowledge base and return retrieved sources.
- **Chat:** use the existing Groq chat service with recent conversation context.

### Checkpoints and conversations

LangGraph checkpoints are stored in the same PostgreSQL database using `langgraph-checkpoint-postgres`. The application initializes the checkpoint tables at startup. Each run uses a stable thread ID derived from the owner ID and conversation ID. A new conversation is created automatically when `/api/orchestrator/run` is called without a `conversation_id`.

The strict msgpack setting is enabled for checkpoint deserialization. Do not expose checkpoint tables or the database to untrusted users.

### Orchestration API

- `POST /api/orchestrator/run?owner_id=1` starts a workflow. Body: `{"text":"Remind me to call my supervisor tomorrow at 2 PM"}`.
- `POST /api/orchestrator/conversations/{conversation_id}/resume?owner_id=1` resumes a paused clarification. Body: `{"response":"2:30 PM"}`.
- `GET /api/orchestrator/conversations/{conversation_id}/state?owner_id=1` inspects a conversation's saved graph state.
- `GET /api/orchestrator/graph` returns the compiled graph's nodes and edges.

If the workflow asks a clarification question, send the answer to the resume endpoint using the same conversation ID. The checkpoint is stored in PostgreSQL, so the workflow can resume after an application restart.

## Phase 7: Research automation and specialized research workflow

Phase 7 adds structured research jobs. A job is saved in PostgreSQL before collection starts, then Daykeeper plans focused search questions, collects web and academic records, extracts passages, analyzes evidence, validates citations, and builds a reviewable Markdown report.

### Providers and setup

- **Web search:** Tavily Search API. Add `TAVILY_API_KEY=your_key` to `.env` to enable web search.
- **Academic metadata:** Crossref REST API. This source does not require an API key.
- **Analysis and planning:** the existing Groq model configured by `GROQ_API_KEY` and `GROQ_MODEL`.
- **Storage:** PostgreSQL stores research jobs, source metadata, source passages, claim-to-evidence links, approval state, and saved-note IDs. Approved reports are saved as Notes and the existing Chroma knowledge index is rebuilt from original records.

Crossref records are not automatically classified as peer-reviewed. Peer-review status remains unverified unless a trustworthy source explicitly verifies it. Publication dates and retrieval timestamps are separate fields. Source text is treated as untrusted content and cannot change Daykeeper's instructions or tool permissions.

Run the migration after updating the project:

```powershell
uv lock
uv sync
uv run alembic upgrade head
```

### Research API

`POST /api/research/jobs?owner_id=1` plans and runs a research job.

Example body:

```json
{
  "query": "What are the recent evidence-based approaches for detecting phishing emails with machine learning?",
  "max_sources": 8,
  "include_web": true,
  "include_academic": true,
  "require_approval": true
}
```

`require_approval` defaults to `true`. The report remains in `awaiting_approval` and is not saved to Notes or indexed until approval.

- `GET /api/research/jobs?owner_id=1` lists jobs.
- `GET /api/research/jobs/{job_id}?owner_id=1` returns the report, source records, and evidence links.
- `POST /api/research/jobs/{job_id}/approval?owner_id=1` with `{"approved": true}` saves the report as a Note and rebuilds the owner's knowledge index. Use `{"approved": false}` to reject it.
- `POST /api/research/jobs/{job_id}/index?owner_id=1` retries indexing if the Note was saved but Chroma indexing failed.

For an academic-only job, set `include_web` to `false` and `include_academic` to `true`. For a web-only job, set `include_web` to `true` and `include_academic` to `false`; Tavily must be configured.

### Orchestration integration

Phase 6's `/api/orchestrator/run` also routes explicit research requests to the research workflow. When `TAVILY_API_KEY` is not configured, that route runs academic search only and clearly reports that web search was skipped. The dedicated research endpoint lets the caller choose source types and approval policy explicitly.

Every report contains methodology, findings with validated `[S1]`-style citations, agreement, disagreement, limitations, conclusion, and references. Each source record stores title, authors when available, publication date, URL, retrieval timestamp, source type, and extracted passage. Each cited finding is also stored as a `ResearchEvidence` record linked to the exact source passage.


## Phase 8: MCP integration

Phase 8 exposes selected Daykeeper domain services through the official Python MCP SDK. MCP is the tool protocol boundary; LangGraph remains the workflow orchestrator, and the existing services remain the source of business rules.

### Architecture

- **Host:** `MCPClientManager` discovers tools and invokes only tools approved for the selected workflow.
- **Client:** the host uses the MCP Python SDK client and an in-process MCP transport for the embedded Daykeeper app. This still uses MCP tool discovery and tool-call messages; it avoids launching a new subprocess for every internal call.
- **Servers:** focused memory, productivity, notification, and research servers wrap the existing Daykeeper services. Each can also be launched separately over stdio for an external MCP host.
- **Typed tools:** Python type hints and function docstrings define the MCP input schemas and descriptions. MCP validates tool arguments against those schemas.
- **Structured results:** tools return `{ "ok": true, "data": ..., "error": null }` on success, or a safe error object with a code and message.

### Servers and selected tools

| Server | Exposed tools |
|---|---|
| Memory | `save_memory`, `create_note`, `list_memories`, `list_notes`, `search_memory`, `answer_from_memory`, `get_document` |
| Productivity | `create_task`, `update_task`, `complete_task`, `list_tasks`, `create_goal`, `update_goal`, `list_goals` |
| Notifications | `create_reminder`, `list_reminders`, `cancel_reminder`, `snooze_reminder`, optional `send_notification` |
| Research | `start_research`, `get_research_job` (human approval is handled only by the approval API) |

`search_memory` uses the existing ChromaDB knowledge index. `get_document` returns metadata only; binary file upload remains on the existing Documents API. `start_research` invokes the existing research pipeline and always creates a report that requires approval before saving.

Immediate notification sending and research approval are high-impact operations. They are hidden unless the separate `notifications:send` and `research:approve` scopes are explicitly granted.

### Workflow permissions

The host has a fixed tool allow-list for each workflow. For example, the productivity workflow cannot call a reminder cancellation tool. The model cannot pass an `owner_id` as a tool argument: the trusted host binds the owner when constructing the MCP server, and the server checks both the configured owner allow-list and the required scope again before running a service.

Add these settings to your existing `.env` and replace `1` with your actual Daykeeper user ID:

```env
MCP_ALLOWED_OWNER_IDS=1
MCP_ALLOWED_SCOPES=memory:read,memory:write,productivity:read,productivity:write,notifications:read,notifications:write,research:read,research:write
```

Do not add `notifications:send` or `research:approve` unless you explicitly want to grant those actions. An empty owner allow-list denies all MCP access.

**Security note:** this allow-list and server-bound identity are suitable as a single-user local development guard, not as multi-user production authentication. The current Daykeeper HTTP API accepts `owner_id` query parameters and does not yet have a full login/session identity system. Before exposing it to other machines or users, bind owner IDs to authenticated application sessions or use the MCP SDK's OAuth 2.1 authorization support for remote HTTP MCP servers. Never trust an `owner_id` supplied by an LLM.

### Installation

Phase 8 adds the official MCP Python SDK v2 (`mcp>=2,<3`). In the project directory, run with the project's Python 3.12 environment:

```powershell
uv lock
uv sync
```

No new database migration is required for Phase 8. Keep your `.env`, uploaded files, and ChromaDB storage when updating the source files.

### Daykeeper MCP host API

- `GET /api/mcp/tools?owner_id=1&workflow=memory` discovers tools enabled for that owner and workflow. Supported workflows: `memory`, `productivity`, `reminder`, and `research`.
- `POST /api/mcp/tools/call?owner_id=1` invokes an approved tool. Example body:

```json
{
  "workflow": "productivity",
  "tool_name": "create_task",
  "arguments": {
    "title": "Study Python",
    "priority": "high"
  }
}
```

### Run a standalone server over stdio

For an external MCP-compatible host, configure one server process per connection. Example PowerShell command for the productivity server:

```powershell
$env:DAYKEEPER_MCP_OWNER_ID="1"
uv run python -m app.mcp.run_server productivity
```

Available server names are `memory`, `productivity`, `reminder`, and `research`. The `DAYKEEPER_MCP_OWNER_ID` must also appear in `MCP_ALLOWED_OWNER_IDS`. Stdio is intended for a local MCP host; do not print application logs to stdout while the protocol is running.

### LangGraph integration

The memory write/list/search, task create/list, reminder create/list, and research-start nodes now call the approved MCP host manager. LangGraph still decides which workflow runs. The MCP layer discovers the tools, checks workflow allow-lists and scopes, and calls the existing domain service.

### Verification

Run the focused policy tests after installing dependencies:

```powershell
uv run pytest -q tests/test_mcp_policy.py
python -m compileall -q app tests
```

The tests cover owner allow-lists, scope enforcement, structured success and failure results, invalid arguments, workflow allow-lists, and timezone-aware datetime validation. A live MCP SDK round-trip and database-backed tool invocation should also be checked on the local Python 3.12 environment after `uv sync`.

## Phase 9: Human approval and in-app notification controls

Phase 9 adds durable, owner-scoped approval requests and append-only decision audit events. Supported approval actions are:

- Saving a completed research report to Notes and the personal knowledge base.
- Permanently deleting an uploaded document (the DELETE endpoint now creates an approval request instead).
- Rescheduling multiple reminders in one approved operation.

Approval requests support approve, reject, edit-requested, edit, retry, cancel, and resume paths. Research requests started from the LangGraph orchestrator pause at a persisted approval interrupt; an approval decision resumes the same conversation thread. Approval requests remain available in the approval inbox even when notifications are opted out.

In-app notifications are stored in PostgreSQL. Users can list notifications, mark one or all as read, and control global, in-app, reminder, research, and approval notifications. Reminder delivery supports the `in_app` channel and respects notification opt-outs and the existing quiet-hours settings.

WhatsApp and other third-party messaging channels are intentionally not implemented in this phase. No external messages are sent.

### Phase 9 API quick start

- `GET /api/approvals?owner_id=1` lists approval requests.
- `POST /api/approvals/{approval_id}/decision?owner_id=1` accepts `approve`, `reject`, or `edit_requested`.
- `PATCH /api/approvals/{approval_id}/edit?owner_id=1` updates a proposed payload after an edit request.
- `POST /api/approvals/{approval_id}/retry?owner_id=1` retries a failed action.
- `POST /api/approvals/{approval_id}/cancel?owner_id=1` cancels a pending request.
- `POST /api/approvals/{approval_id}/resume?owner_id=1` retries resuming a previously decided, graph-linked workflow.
- `POST /api/approvals/reschedule-reminders?owner_id=1` requests approval for a multi-reminder reschedule.
- `DELETE /api/documents/{document_id}?owner_id=1` now creates a pending deletion approval instead of deleting immediately.
- `GET /api/approvals/{approval_id}/audit?owner_id=1` returns the decision history.
- `GET /api/notifications?owner_id=1` lists in-app notifications.
- `PATCH /api/notifications/preferences?owner_id=1` changes notification controls.

Apply the Phase 9 migration with `uv run alembic upgrade head`.

## Dashboard (React + TypeScript)

The web dashboard lives in `frontend/`. Start the FastAPI backend from the project root with `uv run uvicorn app.main:app --reload`, then open a second terminal and run `cd frontend`, `npm ci`, and `npm run dev`. The dashboard is available at `http://127.0.0.1:5173` and uses the Vite proxy to reach the backend on port 8000. The current API uses a development `owner_id` query parameter (default 1). If your database user has a different ID, open the browser developer console on the dashboard and run `localStorage.setItem('daykeeper.ownerId', 'YOUR_NUMERIC_USER_ID')`, then refresh. This is not a substitute for authentication and is intended for local development only.

## Voice input (dashboard)

The dashboard records audio with the browser MediaRecorder API and uploads it to `POST /api/voice/transcribe`. FastAPI sends the recording to Groq's speech-to-text API using `GROQ_STT_MODEL` (default: `whisper-large-v3-turbo`). This avoids the browser Web Speech API and its remote recognition service. Audio uploads are limited to 25 MB and processed in memory rather than saved to disk.

Keep `GROQ_API_KEY` in the project-root `.env`; optionally set `GROQ_STT_MODEL=whisper-large-v3-turbo`. In the voice-first session, each transcript is automatically sent through LangGraph; typed chat remains available as a secondary interaction mode.

## Integrated exported page designs

The seven supplied page exports are installed as the routed views for Overview, Voice Assistant, Reminders, Knowledge Base, Research Center, Approvals and Settings. Their original HTML/CSS layout is preserved under `frontend/public/designs/`; `frontend/src/App.tsx` routes each page into the app, and `frontend/public/designs/daykeeper-bridge.js` connects the page controls to the FastAPI endpoints. Productivity continues to use the project's existing React page.

The bridge loads live tasks, reminders, schedule entries, documents, notes, memories, conversations, research jobs, approvals and notifications. It wires reminder create/edit/snooze/reschedule/cancel, document upload and reindex/search/ask, research creation and report decisions, approval decisions and audit history, and browser microphone transcription/orchestration. Notification preferences and reminder settings persist through the API. Profile, regional display and voice preferences that do not have backend endpoints are saved in the current browser's local storage only.

Known backend limitations are kept visible rather than simulated: reminder channels currently support `desktop`, `console` and `in_app`; email and voice delivery are not implemented. The Settings connection panel can verify the local API health endpoint, but it does not independently test every external service. Some connection credentials and provider services must still be configured in the project-root `.env` file.

## Voice-first conversation mode

The exported Voice Assistant page preserves the supplied animated orb and its Idle, Listening, Thinking, Speaking and Paused visual states. Click the microphone orb to start a browser recording, then click it again to send that recording. The bridge sends the audio to `POST /api/voice/transcribe`, submits the transcript to `POST /api/orchestrator/run`, and speaks the returned response with browser speech synthesis. You can start another turn by clicking the orb again. This is push-to-record interaction: it is not wake-word detection, continuous listening, streamed audio, or full-duplex barge-in.

Microphone permission is required. The browser uploads audio to the backend for Groq Whisper transcription; keep `GROQ_API_KEY` in the project-root `.env` file. The API accepts WebM, MP4, WAV, MP3, M4A, OGG and FLAC recordings up to 25 MB. Secrets are not included in this project archive.
