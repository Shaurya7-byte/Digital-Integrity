import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = BASE_DIR / "datasets" / "phishing_urls.csv"

df = pd.read_csv(DATASET_PATH)

print("Dataset shape:")
print(df.shape)

print("\nColumn names:")
print(df.columns.tolist())

print("\nLabel distribution:")
print(df["label"].value_counts())

print("\nMissing values:")
print(df[["URL", "label"]].isnull().sum())

print("\nDuplicate URLs:")
print(df["URL"].duplicated().sum())