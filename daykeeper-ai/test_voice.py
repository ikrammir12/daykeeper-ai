import speech_recognition as sr
import pyttsx3

# Test Text-to-Speech
engine = pyttsx3.init()
engine.say("Welcome to Daykeeper. Voice system is working.")
engine.runAndWait()

# Test Speech-to-Text
recognizer = sr.Recognizer()

print("Adjusting microphone for background noise...")

with sr.Microphone() as source:
    recognizer.adjust_for_ambient_noise(source, duration=1)

    print("Speak now...")
    audio = recognizer.listen(source)

try:
    text = recognizer.recognize_google(audio)
    print("You said:", text)

except sr.UnknownValueError:
    print("Could not understand your speech.")

except sr.RequestError as error:
    print(f"Speech recognition service error: {error}")