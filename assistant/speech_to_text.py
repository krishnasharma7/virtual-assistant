"""Microphone input via the SpeechRecognition library (Google Web Speech API)."""

import speech_recognition as sr


def speechrecog():
    """Listen for up to 5 seconds and return the recognised text, or None."""
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source)
        print("Please speak the command:")
        try:
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=5)
        except sr.WaitTimeoutError:
            print("No speech heard.")
            return None

    try:
        text = recognizer.recognize_google(audio)
        print("Heard: " + text)
        return text
    except sr.UnknownValueError:
        print("Sorry, I didn't catch that.")
    except sr.RequestError as e:
        print(f"Speech service error: {e}")
    return None
