import pandas as pd

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

RANDOM_STATE = 42


# Load original development dataset

original = pd.read_csv(
    DATASET_DIR / "cleaned_urls.csv"
)

original = original.rename(
    columns={"URL": "url"}
)

original = original.sample(
    n=min(20000, len(original)),
    random_state=RANDOM_STATE
).copy()

original["source"] = "PhiUSIIL"


# Load filtered external dataset

external = pd.read_csv(
    DATASET_DIR / "external_filtered.csv"
)

external_legitimate = external[
    external["label"] == 0
]

external_phishing = external[
    external["label"] == 1
]


# Balanced external sampling

sample_size = min(
    6000,
    len(external_legitimate),
    len(external_phishing)
)

external_sample = pd.concat([

    external_legitimate.sample(
        n=sample_size,
        random_state=RANDOM_STATE
    ),

    external_phishing.sample(
        n=sample_size,
        random_state=RANDOM_STATE
    )

], ignore_index=True)

external_sample["source"] = "URL-Phish"


# Combine datasets

combined = pd.concat([

    original[["url", "label", "source"]],

    external_sample[
        ["url", "label", "source"]
    ]

], ignore_index=True)


# Remove conflicting labels

conflicts = combined.groupby(
    "url"
)["label"].nunique()

conflicting_urls = conflicts[
    conflicts > 1
].index

combined = combined[
    ~combined["url"].isin(conflicting_urls)
]


# Remove duplicates

combined = combined.drop_duplicates(
    subset="url"
)


# Shuffle dataset

combined = combined.sample(
    frac=1,
    random_state=RANDOM_STATE
).reset_index(drop=True)


# Save combined dataset

combined.to_csv(
    DATASET_DIR / "multisource_urls.csv",
    index=False
)


print("===== MULTI-SOURCE DATASET =====")

print("\nDataset shape:")

print(combined.shape)

print("\nSource distribution:")

print(combined["source"].value_counts())

print("\nLabel distribution:")

print(combined["label"].value_counts())

print("\nSource-wise class distribution:")

print(pd.crosstab(
    combined["source"],
    combined["label"]
))

print("\nMissing values:")

print(combined.isna().sum())

print("\nDuplicate URLs:")

print(combined["url"].duplicated().sum())

print("\nMulti-source dataset saved successfully!")