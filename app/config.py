"""Load application settings from the project's .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# app/config.py -> app -> project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
).strip()

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()