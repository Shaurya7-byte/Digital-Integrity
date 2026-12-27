import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_PATH = BASE_DIR / "datasets" / "phishing_urls.csv"
OUTPUT_PATH = BASE_DIR / "datasets" / "cleaned_urls.csv"

df = pd.read_csv(INPUT_PATH)

print("Original dataset:", df.shape)

# Select required columns
df = df[["URL", "label"]].copy()

# Remove missing values
df = df.dropna()

# Remove surrounding spaces
df["URL"] = df["URL"].str.strip()

# Keep valid labels and HTTP/HTTPS URLs
df = df[df["label"].isin([0, 1])]
df = df[df["URL"].str.startswith(("http://", "https://"))]

# Remove URLs with conflicting labels
conflicts = df.groupby("URL")["label"].nunique()
conflicting_urls = conflicts[conflicts > 1].index

df = df[~df["URL"].isin(conflicting_urls)]

# Remove duplicate URLs
df = df.drop_duplicates(subset="URL")

# Reverse original dataset labels
df["label"] = 1 - df["label"]

# Save cleaned dataset
df.to_csv(OUTPUT_PATH, index=False)

print("Cleaned dataset:", df.shape)
print("\nLabel distribution:")
print(df["label"].value_counts())

print("\nDataset saved successfully!")