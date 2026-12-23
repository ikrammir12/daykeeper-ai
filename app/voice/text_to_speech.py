"""Speak text using the local Windows speech engine through pyttsx3."""

import logging

import pyttsx3

from app.voice.errors import SpeechOutputError

logger = logging.getLogger(__name__)


def speak(text: str) -> None:
    """Read text aloud. This does not require an internet connection."""
    if not text or not text.strip():
        return

    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        engine.stop()
    except Exception as error:
        logger.exception("Text-to-speech failed.")
        raise SpeechOutputError("The computer could not speak the response.") from error
