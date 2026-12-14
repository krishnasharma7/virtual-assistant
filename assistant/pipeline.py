"""Run the assistant: command -> intent -> Spotify action, with a feedback loop.

    python assistant/pipeline.py           # type commands
    python assistant/pipeline.py --voice   # speak commands

After each command the assistant asks whether it got the intent right. Confirmed and
corrected commands are added to data/Updated_Dataset_with_Feedback.csv, which is used
to retrain the classifier.
"""

import argparse
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

import intent_classification
import spotify
from intent_classification import CATEGORIES

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BASE_DATASET = DATA_DIR / "Final_Dataset.csv"
FEEDBACK_DATASET = DATA_DIR / "Updated_Dataset_with_Feedback.csv"

load_dotenv(ROOT / ".env")


def prediction_to_function_call(prediction, command, token):
    """Call the Spotify function for the predicted intent.

    The prediction is one-hot over CATEGORIES, so the index of the 1 tells us which
    intent was predicted. The functions take different arguments, so an if/elif chain
    is clearer than a lookup table here.
    """
    calling_index = list(prediction).index(1)
    print(f"Intent: {CATEGORIES[calling_index]}")

    if calling_index == 0:
        spotify.pause(token)
    elif calling_index == 1:
        spotify.play_song(token, command)
    elif calling_index == 2:
        spotify.repeat_track(token)
    elif calling_index == 3:
        spotify.resume(token)
    elif calling_index == 4:
        spotify.seek_song(token)
    elif calling_index == 5:
        spotify.skip_song(token)
    elif calling_index == 6:
        spotify.toggle_shuffle(token)
    elif calling_index == 7:
        spotify.volume_up_down(token, "down")
    elif calling_index == 8:
        spotify.volume_up_down(token, "up")


def pipeline(command, encoder, tf_model):
    prediction = intent_classification.predict(command, encoder, tf_model)

    # Refresh per command: Spotify access tokens expire after an hour.
    token = spotify.refresh_token(os.getenv("CLIENT_ID"), os.getenv("CLIENT_SECRET"))
    if token is None:
        print("Could not get a Spotify access token. Check CLIENT_ID, CLIENT_SECRET and REFRESH_TOKEN in .env.")
    else:
        prediction_to_function_call(prediction, command, token)

    return prediction


def ask_feedback(command, prediction):
    """Return a {'Command', 'Intent'} row for the dataset, or None if skipped."""
    answer = input("Was the intent correct? [y/n, Enter to skip]: ").strip().lower()

    if answer == "y":
        return {"Command": command, "Intent": CATEGORIES[list(prediction).index(1)]}

    if answer == "n":
        print("Which intent was it?")
        for i, category in enumerate(CATEGORIES, start=1):
            print(f"  {i}: {category}")
        while True:
            choice = input("Number: ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(CATEGORIES):
                return {"Command": command, "Intent": CATEGORIES[int(choice) - 1]}
            print(f"Please enter a number from 1 to {len(CATEGORIES)}.")

    return None


def main():
    parser = argparse.ArgumentParser(description="Spotify virtual assistant")
    parser.add_argument("--voice", action="store_true", help="speak commands instead of typing them")
    args = parser.parse_args()

    if args.voice:
        from speech_to_text import speechrecog

    # Load the encoder and model once, not on every command.
    print("Loading models...")
    encoder = intent_classification.load_sent_encoder()
    tf_model = intent_classification.load_tensorflow_model()

    # Keep building on earlier feedback if it exists.
    df = pd.read_csv(FEEDBACK_DATASET if FEEDBACK_DATASET.exists() else BASE_DATASET)

    print("Ready. Say or type 'quit' to stop.")
    while True:
        command = speechrecog() if args.voice else input("Command: ")
        if not command:
            continue
        command = command.strip()
        if command.lower() == "quit":
            break

        prediction = pipeline(command, encoder, tf_model)

        row = ask_feedback(command, prediction)
        if row is not None:
            df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)

    # Write once on exit rather than after every command.
    df.to_csv(FEEDBACK_DATASET, index=False)
    print(f"Saved feedback to {FEEDBACK_DATASET}")


if __name__ == "__main__":
    main()
