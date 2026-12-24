import speech_recognition as sr

recongnizer = sr.Recognizer()

def list_to_user():

    try:
        with sr.Microphone() as source:
            print("\n [Microphone] Listening...")

            #Addjusting the microphone sensitivity 

            recongnizer.adjust_for_ambient_noise(
                source,
                duration=0.5
            )

            #Capture audio from microphone .
            #wait for the 5 seconds 
            #limit one spoken sentence to 15 seconds

            audio = recongnizer.listen(
                source,
                timeout=5,
                phrase_time_limit=15
            )

            return audio
    except sr.WaitTimeoutError:
        print("[Voice Error] No speech detected.")

    except sr.UnknownValueError:
        print("[Voice Error] Could not understand your speech")

    except sr.RequestError as error:
        print("[Voice Error] Speech recognition service unavalible")
