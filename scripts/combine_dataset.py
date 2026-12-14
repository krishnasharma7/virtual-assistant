"""Merge the newer intents into the feedback dataset to build data/Final_Dataset.csv."""

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

df_old = pd.read_csv(DATA_DIR / "Updated_Dataset_with_Feedback.csv")
df_new = pd.read_csv(DATA_DIR / "resume_seek_repeat_intent_dataset.csv")

df_final = pd.concat([df_old, df_new], ignore_index=True)
df_final.to_csv(DATA_DIR / "Final_Dataset.csv", index=False)
