"""Basic application logging configuration."""

import logging

from app.config import LOG_LEVEL


def configure_logging() -> None:
    # Configure logging once when the API starts.
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
