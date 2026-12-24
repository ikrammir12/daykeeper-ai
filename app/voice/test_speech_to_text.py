from voice.speech_to_text import get_text

def main():
    print("Daykeeper is listening...")

    text = get_text()

    if text:
        print("Recognized speech:", text)
    else:
        print("No speech recognized.")

if __name__ == "__main__":
    main()