import speech_recognition as sr
from .microphone import list_to_user
def listen_and_transcribe():
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        print("Listening...")
        audio = recognizer.listen(source)

    try:
        text = recognizer.recognize_google(audio)
        return text

    except sr.UnknownValueError:
        return "Could not understand audio."

    except sr.RequestError as error:
        return f"Recognition error: {error}"