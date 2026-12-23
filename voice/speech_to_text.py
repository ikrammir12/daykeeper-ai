import speech_recognition as sr
from microphone import list_to_user
from ..app.main import get_text

#Convers microphone audio into text
recongnizer = sr.Recognizer()
STT_LANGUAGE = "en-US"

def text_to_speech():
    audio = list_to_user()

    user_text = recongnizer.recognize_google(
        audio,
        language=STT_LANGUAGE
    )
    print("[You SAID]",user_text)

    return user_text

def get_response():
    user_text = text_to_speech()
    llm = get_text()

    response=llm.invoke(user_text)

    return response