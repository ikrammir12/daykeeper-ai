"""The only module that knows how to create and call the Groq chat model."""

import logging
from functools import lru_cache

from langchain_groq import ChatGroq

from app.config import GROQ_API_KEY, GROQ_MODEL

logger = logging.getLogger(__name__)


class LLMServiceError(Exception):
    """Raised when the LLM is not configured or the provider call fails."""


@lru_cache(maxsize=1)
def get_llm() -> ChatGroq:
    """Create the model once and reuse it for later requests."""
    if not GROQ_API_KEY:
        raise LLMServiceError(
            "GROQ_API_KEY is missing. Add your key to the project's .env file."
        )

    return ChatGroq(
        api_key=GROQ_API_KEY,
        model=GROQ_MODEL,
        temperature=0.2,
    )


def generate_response(user_text: str) -> str:
    """Send plain text to Groq and return the assistant's plain-text answer."""
    try:
        result = get_llm().invoke(user_text)
        answer = result.content

        # Chat model content is normally a string for text-only messages.
        if not isinstance(answer, str):
            answer = str(answer)

        return answer.strip()
    except LLMServiceError:
        raise
    except Exception as error:
        logger.exception("The Groq request failed.")
        raise LLMServiceError("The language model request failed.") from error
