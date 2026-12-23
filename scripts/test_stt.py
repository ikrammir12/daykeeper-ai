"""Manually test microphone capture and speech-to-text."""

from app.voice.speech_to_text import listen_and_transcribe
from app.voice.errors import SpeechRecognitionError, VoiceInputError


if __name__ == "__main__":
    try:
        print("Daykeeper is listening. Please speak a short sentence.")
        recognized_text = listen_and_transcribe()
        print("Recognized text:", recognized_text)
    except (VoiceInputError, SpeechRecognitionError) as error:
        print("Voice test failed:", error)
