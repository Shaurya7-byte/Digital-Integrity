import pandas as pd

from pathlib import Path
from urllib.parse import urlparse

from services.url_features import EXTRACTOR
from services.domain_analysis import decode_hostname


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

RANDOM_STATE = 42

SAMPLES_PER_CLASS = 2500


# Generate canonical domain group

def get_domain_group(url):

    try:

        parsed = urlparse(url)

        if parsed.scheme not in ["http", "https"]:
            return None

        if not parsed.hostname:
            return None

        hostname = decode_hostname(
            parsed.hostname
        ).lower().rstrip(".")

        extracted = EXTRACTOR(hostname)

        return (
            extracted.top_domain_under_public_suffix
            or hostname
        )

    except (ValueError, UnicodeError):

        return None


# Load external dataset

df = pd.read_csv(
    DATASET_DIR / "external_urls.csv",
    usecols=["url", "label"]
)

print("Original samples:", len(df))


# Basic cleaning

df = df.dropna().copy()

df["url"] = df["url"].str.strip()

df = df[df["label"].isin([0, 1])]


# Remove conflicting labels

label_counts = df.groupby("url")["label"].nunique()

conflicting_urls = label_counts[
    label_counts > 1
].index

print("Conflicting URLs:", len(conflicting_urls))

df = df[
    ~df["url"].isin(conflicting_urls)
]


# Remove duplicate URLs

before = len(df)

df = df.drop_duplicates(subset="url")

print("Duplicates removed:", before - len(df))


# Extract external domain groups

print("\nExtracting external domains...")

df["domain_group"] = df["url"].apply(
    get_domain_group
)

before = len(df)

df = df.dropna(subset=["domain_group"])

print("Invalid URLs removed:", before - len(df))


# Load original development dataset

development = pd.read_csv(
    DATASET_DIR / "cleaned_urls.csv",
    usecols=["URL"]
)

print("\nExtracting development domains...")

development_domains = set(
    development["URL"].apply(
        get_domain_group
    ).dropna()
)

print(
    "Unique development domains:",
    len(development_domains)
)


# Remove overlapping domains

overlap_mask = df["domain_group"].isin(
    development_domains
)

print(
    "Overlapping URL records:",
    overlap_mask.sum()
)

df = df[~overlap_mask].copy()


# Verify domain separation

assert set(df["domain_group"]).isdisjoint(
    development_domains
)


print("\nAvailable independent samples:")

print(df["label"].value_counts())


# Separate classes

legitimate = df[df["label"] == 0]

phishing = df[df["label"] == 1]


# Balanced sampling

sample_size = min(
    SAMPLES_PER_CLASS,
    len(legitimate),
    len(phishing)
)

if sample_size == 0:

    raise ValueError(
        "Insufficient independent samples"
    )


legitimate_sample = legitimate.sample(
    n=sample_size,
    random_state=RANDOM_STATE
)

phishing_sample = phishing.sample(
    n=sample_size,
    random_state=RANDOM_STATE
)


final_df = pd.concat([
    legitimate_sample,
    phishing_sample
])

final_df = final_df.sample(
    frac=1,
    random_state=RANDOM_STATE
).reset_index(drop=True)


# Save complete filtered dataset

df.to_csv(
    DATASET_DIR / "external_filtered.csv",
    index=False
)


# Save balanced evaluation dataset

final_df.to_csv(
    DATASET_DIR / "external_evaluation.csv",
    index=False
)


print("\n===== INDEPENDENT DATASET READY =====")

print("Final dataset shape:", final_df.shape)

print("\nClass distribution:")

print(final_df["label"].value_counts())

print(
    "\nUnique evaluation domains:",
    final_df["domain_group"].nunique()
)

print(
    "Development domain overlap:",
    len(
        set(final_df["domain_group"])
        & development_domains
    )
)

print("\nDataset preparation completed!")