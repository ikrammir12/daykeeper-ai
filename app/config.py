"""Load application settings from the project's .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# app/config.py -> app -> project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)

# LangGraph checkpoints use a strict msgpack deserializer for safer persistence.
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
).strip()
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
# Persistent local vector index used by the Phase 5 knowledge base.
CHROMA_PERSIST_DIRECTORY = Path(
    os.getenv("CHROMA_PERSIST_DIRECTORY", str(PROJECT_ROOT / "storage" / "chroma"))
).resolve()

# Optional web research provider. Academic search via Crossref does not require a key.
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
