import pandas as pd

from pathlib import Path
from urllib.parse import urlparse

from services.url_features import EXTRACTOR
from services.domain_analysis import decode_hostname


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"


# Load external dataset

df = pd.read_excel(
    DATASET_DIR / "compphish_external.xlsx",
    sheet_name="Sheet1"
)

df = df[["url", "label"]].copy()

original_count = len(df)

print("Original dataset:", original_count)


# Remove missing values

df = df.dropna(subset=["url", "label"])

df["url"] = df["url"].astype(str).str.strip()

if not set(df["label"].unique()).issubset({0, 1}):

    raise ValueError("Unexpected label values")


# Remove conflicting URL labels

label_counts = df.groupby("url")["label"].nunique()

conflicting_urls = label_counts[
    label_counts > 1
].index

conflicting_count = df["url"].isin(
    conflicting_urls
).sum()

df = df[
    ~df["url"].isin(conflicting_urls)
].copy()


# Remove duplicate URLs

duplicate_count = df.duplicated(
    subset=["url"]
).sum()

df = df.drop_duplicates(
    subset=["url"]
).copy()


# Extract canonical domain group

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

        registered_domain = (
            extracted.top_domain_under_public_suffix
        )

        return registered_domain or hostname

    except (ValueError, UnicodeError):

        return None


# Extract CompPhish domains

print("\nExtracting CompPhish domains...")

df["domain_group"] = df["url"].apply(
    get_domain_group
)

invalid_count = df["domain_group"].isna().sum()

df = df.dropna(
    subset=["domain_group"]
).copy()


# Load previous datasets

print("\nLoading previous datasets...")

phiusiil = pd.read_csv(
    DATASET_DIR / "cleaned_urls.csv",
    usecols=["URL"]
)

url_phish = pd.read_csv(
    DATASET_DIR / "external_urls.csv",
    usecols=["url"]
)


# Combine previously encountered URLs

previous_urls = pd.concat(

    [

        phiusiil["URL"],

        url_phish["url"]

    ],

    ignore_index=True

).dropna().astype(str).str.strip()

previous_urls = previous_urls.drop_duplicates()


# Extract previous domain groups

print("Extracting previous domain groups...")

previous_domains = set()

total = len(previous_urls)

for i, url in enumerate(previous_urls, start=1):

    domain = get_domain_group(url)

    if domain:

        previous_domains.add(domain)

    if i % 50000 == 0:

        print(f"Processed {i}/{total}")


# Remove overlapping domains

overlap_mask = df["domain_group"].isin(
    previous_domains
)

overlapping = df[overlap_mask].copy()

filtered = df[~overlap_mask].copy()


# Verify domain and URL separation

assert not set(
    filtered["domain_group"]
).intersection(previous_domains)

assert not set(
    filtered["url"]
).intersection(set(previous_urls))

assert not filtered["url"].duplicated().any()


# Add source information

filtered["source"] = "CompPhish"

filtered = filtered.reset_index(drop=True)


# Save datasets

filtered.to_csv(

    DATASET_DIR / "compphish_filtered.csv",

    index=False

)

overlapping.to_csv(

    DATASET_DIR / "compphish_overlapping.csv",

    index=False

)


# Display cleaning report

print("\n===== CLEANING REPORT =====")

print("Original records:", original_count)

print("Conflicting label records:", conflicting_count)

print("Duplicate URLs removed:", duplicate_count)

print("Invalid URLs removed:", invalid_count)

print("Previous unique domains:", len(previous_domains))

print("Overlapping records removed:", len(overlapping))

print("Remaining records:", len(filtered))

print(
    "Remaining unique domains:",
    filtered["domain_group"].nunique()
)


# Class distribution

print("\n===== FINAL CLASS DISTRIBUTION =====")

print(filtered["label"].value_counts())


print("\n===== CLASS-WISE RETENTION =====")

print("Before overlap removal:")

print(df["label"].value_counts())

print("\nAfter overlap removal:")

print(filtered["label"].value_counts())


print("\n===== FINAL VERIFICATION =====")

print("Domain overlap: 0")

print("Exact URL overlap: 0")

print(
    "Missing values:",
    filtered.isna().sum().sum()
)

print("\nCompPhish preparation completed!")