# Voice Assistant reference layout update

This update matches the supplied Voice Assistant reference composition.

## Voice screen
- Main central voice experience with animated orb, cyan waveform, and a two-row user/Daykeeper transcript card.
- Visible state indicators: Idle, Listening, Thinking, Speaking, and Paused.
- Pause/Resume is available while listening; End Conversation stops the voice session.
- Conversation history is opened on demand with the History control, not shown as a permanent history column.

## Context rail
- Recent Context shows a compact list of recent conversations, including the current conversation.
- Assistant Activity shows the current voice/workflow state and recent in-app notifications.
- Assistant Status reflects the live `/health` endpoint.

## Bottom service strip
- API connection state, LangGraph, Groq Whisper, and Personal Memory status labels.

## Installation
Merge this project folder into the existing `D:\project\daykeeper-ai` directory. Preserve your local `.env`, `.venv`, `node_modules`, PostgreSQL data, uploaded documents, and ChromaDB data.

Then restart the frontend:

```powershell
cd D:\project\daykeeper-ai\frontend
npm run dev
```

The update does not require a database migration or backend dependency change.
