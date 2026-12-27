import pandas as pd

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "datasets" / "external_urls.csv"
)

print("===== EXTERNAL DATASET AUDIT =====")

print("\nDataset shape:")
print(df.shape)

print("\nColumns:")
print(df.columns.tolist())

print("\nLabel distribution:")
print(df["label"].value_counts())

print("\nMissing values:")
print(df[["url", "label"]].isna().sum())

print("\nDuplicate URLs:")
print(df["url"].duplicated().sum())

print("\nDataset inspection completed!")