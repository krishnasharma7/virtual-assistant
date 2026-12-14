"""Intent classification: text command -> one of nine Spotify intents.

The command is lowercased, stopwords are removed and the remaining words are
lemmatised. The Universal Sentence Encoder turns it into a 512-dimensional
embedding, and an LSTM classifier (trained on data/Final_Dataset.csv) picks the intent.
"""

import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
LSTM_MODEL_PATH = MODELS_DIR / "intent_lstm.keras"
RFC_BASELINE_PATH = MODELS_DIR / "rfc_baseline.pkl"

# Downloaded and cached by tensorflow_hub on first use. Set USE_MODEL_PATH in .env
# to load a local copy instead.
USE_MODEL_URL = "https://tfhub.dev/google/universal-sentence-encoder/4"

# Order matches the one-hot encoder used in training.
CATEGORIES = [
    "Pause_Music_Spotify",
    "Play_Music_Spotify",
    "Repeat_Track_Spotify",
    "Resume_Playing_Spotify",
    "Seek_Song_Spotify",
    "Skip_Music_Spotify",
    "Toggle_Shuffle_Spotify",
    "Volume_Decrease_Spotify",
    "Volume_Increase_Spotify",
]

_stopwords = None
_lemmatizer = None


def _load_nltk():
    """Load stopwords and the WordNet lemmatiser once, downloading the NLTK data if missing."""
    global _stopwords, _lemmatizer
    if _stopwords is None:
        import nltk
        from nltk.corpus import stopwords
        from nltk.stem import WordNetLemmatizer

        for resource, path in (("stopwords", "corpora/stopwords"), ("wordnet", "corpora/wordnet")):
            try:
                nltk.data.find(path)
            except LookupError:
                nltk.download(resource, quiet=True)
        _stopwords = set(stopwords.words("english"))
        _lemmatizer = WordNetLemmatizer()
    return _stopwords, _lemmatizer


def load_sent_encoder():
    """Load the Universal Sentence Encoder (once per session)."""
    import tensorflow_hub as hub

    return hub.load(os.getenv("USE_MODEL_PATH") or USE_MODEL_URL)


def load_tensorflow_model():
    """Load the trained LSTM intent classifier.

    The architecture is rebuilt here and only the weights are read from the saved
    file, because newer Keras 3 releases can't deserialise the LSTM's saved config
    (it was saved with Keras 3.4.1).
    """
    import keras

    model = keras.Sequential([
        keras.Input(shape=(1, 512)),  # one timestep holding the 512-d sentence embedding
        keras.layers.LSTM(128),
        keras.layers.Dense(len(CATEGORIES), activation="softmax"),
    ])
    model.load_weights(LSTM_MODEL_PATH)
    return model


def load_rfc_baseline():
    """Random Forest baseline trained on the same embeddings (not used by the pipeline)."""
    import joblib

    return joblib.load(RFC_BASELINE_PATH)


def process_text(command):
    """Lowercase, drop stopwords and lemmatise the remaining words."""
    stopword_set, lemmatizer = _load_nltk()
    words = command.lower().split()
    tokens = [lemmatizer.lemmatize(word) for word in words if word not in stopword_set]
    return " ".join(tokens)


def encode_command(command, encoder):
    if isinstance(command, str):
        command = [command]
    return encoder(command)


def predict(command, encoder, tf_model):
    """Return a one-hot vector over CATEGORIES for the predicted intent."""
    processed = process_text(command)
    embedding = encode_command(processed, encoder)

    # The LSTM expects (batch size, timesteps, 512): one command is one timestep.
    embedding = np.reshape(embedding, (1, 1, -1))
    probabilities = tf_model.predict(embedding, verbose=0)[0]

    prediction = np.zeros(len(CATEGORIES))
    prediction[int(np.argmax(probabilities))] = 1
    return prediction
