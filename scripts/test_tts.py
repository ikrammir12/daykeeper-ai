"""Manually test text-to-speech without starting FastAPI or using the LLM."""

from app.voice.text_to_speech import speak


if __name__ == "__main__":
    speak("Welcome to Daykeeper. Text to speech is working.")
    print("TTS test completed.")
