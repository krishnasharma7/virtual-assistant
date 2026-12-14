# Spotify Virtual Assistant

Control Spotify with natural-language commands, typed or spoken. A Universal Sentence Encoder + LSTM classifier works out what you want (play, pause, skip, shuffle, volume and more), and the assistant calls the Spotify Web API to do it. After each command it asks whether it understood you correctly and saves your answer, so the training data grows with use.

Example session:

```
Command: play shape of you by ed sheeran
Intent: Play_Music_Spotify
Playing Shape of You by Ed Sheeran (204)
Was the intent correct? [y/n, Enter to skip]: y

Command: turn it down a bit
Intent: Volume_Decrease_Spotify
```

## How it works

```
voice / text ─► preprocess ─► Universal Sentence ─► LSTM ─► intent ─► Spotify Web API
                (stopwords,     Encoder (512-d)      classifier
                 lemmatise)                          (9 intents)
                                                         │
                                  you confirm or correct ◄┘ ─► data/Updated_Dataset_with_Feedback.csv
```

1. **Input.** Commands are typed, or spoken with `--voice` (SpeechRecognition with the Google Web Speech API).
2. **Preprocessing.** Lowercasing, stopword removal and WordNet lemmatisation with NLTK.
3. **Encoding.** Google's [Universal Sentence Encoder](https://tfhub.dev/google/universal-sentence-encoder/4) turns the command into a 512-dimensional embedding.
4. **Intent classification.** An LSTM (128 units, softmax over 9 intents) predicts the intent. A Random Forest baseline trained on the same embeddings is included in `models/rfc_baseline.pkl` for comparison.
5. **Action.** The intent maps to a Spotify Web API call. For "play", the assistant pulls the song and artist out of the command (`play <song> by <artist>`), searches Spotify and picks the result by that artist.
6. **Feedback loop.** You confirm or correct each prediction. Answers are appended to the dataset on exit and used to retrain the classifier.

### Intents

| Intent | Example | Spotify action |
|---|---|---|
| Play_Music_Spotify | "play blinding lights by the weeknd" | Search and play a track |
| Pause_Music_Spotify | "pause the music" | Pause |
| Resume_Playing_Spotify | "continue playing" | Resume |
| Skip_Music_Spotify | "next song" | Next track |
| Seek_Song_Spotify | "go back to the previous track" | Previous track |
| Repeat_Track_Spotify | "put this on repeat" | Repeat current track |
| Toggle_Shuffle_Spotify | "shuffle my music" | Toggle shuffle |
| Volume_Increase_Spotify | "turn it up" | Volume +10 |
| Volume_Decrease_Spotify | "lower the volume" | Volume −10 |

### Data

`data/Final_Dataset.csv` holds 915 labelled commands across the 9 intents. The Resume, Seek and Repeat intents were added later with `scripts/generate_dataset.py` and merged with `scripts/combine_dataset.py`. Corrections from the feedback loop are kept in `data/Updated_Dataset_with_Feedback.csv`.

## Setup

Requires Python 3.10+, Spotify Premium (needed for playback control through the API) and Spotify open and playing on a device.

```bash
git clone https://github.com/krishnasharma7/virtual-assistant.git
cd virtual-assistant
pip install -r requirements.txt
```

### Spotify credentials

1. Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and add `https://oauth.pstmn.io/v1/browser-callback` as a Redirect URI.
2. Copy `.env.example` to `.env` and fill in `CLIENT_ID` and `CLIENT_SECRET`.
3. Run `python scripts/get_refresh_token.py`, approve access in the browser, paste the redirect URL back, and put the `refresh_token` it prints into `.env`.

`.env` is ignored by git, so your credentials stay local.

## Usage

```bash
python assistant/pipeline.py           # type commands
python assistant/pipeline.py --voice   # speak commands (needs a microphone and PyAudio)
```

Type or say `quit` to exit. The first run downloads the Universal Sentence Encoder and the NLTK stopwords and WordNet data, so it takes a while; later runs use the cached copies.

## Project structure

```
assistant/
├── pipeline.py               # Entry point: input loop, intent → action, feedback
├── intent_classification.py  # Preprocessing, USE encoding, LSTM prediction
├── spotify.py                # Spotify Web API: auth, search, playback, volume, shuffle
└── speech_to_text.py         # Microphone input
models/
├── intent_lstm.keras         # Trained LSTM classifier (Keras 3)
└── rfc_baseline.pkl          # Random Forest baseline
data/                         # Training data and feedback
scripts/
├── get_refresh_token.py      # One-time Spotify OAuth flow
├── generate_dataset.py       # Template commands for Resume / Seek / Repeat
└── combine_dataset.py        # Builds Final_Dataset.csv
```

## Limitations

- Song requests work best in the form `play <song> by <artist>`. Without "by", the top search result is played.
- The classifier was trained in a separate notebook (not in this repo). Feedback is saved to the dataset, but retraining is a manual step.
- "Play" makes up 500 of the 915 training commands, which can bias ambiguous commands towards it.
