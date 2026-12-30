"""Join STT, the LLM, and TTS into one voice conversation."""

from app.services.llm_service import generate_response
from app.voice.speech_to_text import listen_and_transcribe
from app.voice.text_to_speech import speak


def handle_voice_conversation() -> tuple[str, str]:
    """Listen to the user, get an LLM answer, speak it, and return both texts."""
    user_text = listen_and_transcribe()
    assistant_text = generate_response(user_text)
    speak(assistant_text)
    return user_text, assistant_text
