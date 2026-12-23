"""Convert captured microphone audio into text."""

import logging

import speech_recognition as sr

from app.voice.errors import SpeechRecognitionError
from app.voice.microphone import capture_audio

logger = logging.getLogger(__name__)


def transcribe_audio(audio, language: str = "en-US") -> str:
    """Send AudioData to Google's online speech recognition service."""
    recognizer = sr.Recognizer()

    try:
        text = recognizer.recognize_google(audio, language=language)
        return text.strip()
    except sr.UnknownValueError as error:
        raise SpeechRecognitionError(
            "I could not understand the audio. Please speak again."
        ) from error
    except sr.RequestError as error:
        logger.exception("Speech recognition provider request failed.")
        raise SpeechRecognitionError(
            "The speech recognition service is unavailable. Check your internet connection."
        ) from error


def listen_and_transcribe(language: str = "en-US") -> str:
    """Capture audio, then convert it into text."""
    audio = capture_audio()
    return transcribe_audio(audio, language=language)
