"""Capture audio from the microphone. This module does not call the LLM."""

import logging

import speech_recognition as sr

from app.voice.errors import VoiceInputError

logger = logging.getLogger(__name__)


def capture_audio(timeout: int = 5, phrase_time_limit: int = 15):
    """Record one phrase and return SpeechRecognition's AudioData object."""
    recognizer = sr.Recognizer()

    try:
        with sr.Microphone() as source:
            print("[Microphone] Adjusting for background noise...")
            recognizer.adjust_for_ambient_noise(source, duration=0.5)

            print("[Microphone] Listening. Speak now...")
            audio = recognizer.listen(
                source,
                timeout=timeout,
                phrase_time_limit=phrase_time_limit,
            )
            return audio

    except sr.WaitTimeoutError as error:
        raise VoiceInputError("No speech was detected before the timeout.") from error
    except (OSError, AttributeError) as error:
        logger.exception("Microphone initialization or capture failed.")
        raise VoiceInputError(
            "Microphone is unavailable. Check its connection and Windows permissions."
        ) from error
