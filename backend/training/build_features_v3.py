import pandas as pd

from pathlib import Path
from urllib.parse import urlparse

from services.feature_pipeline import build_url_features
from services.url_features import EXTRACTOR
from services.domain_analysis import decode_hostname


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"


df = pd.read_csv(
    DATASET_DIR / "multisource_urls.csv"
)


records = []
failures = []


print("Starting V3 feature engineering...")


for index, row in enumerate(
    df.itertuples(index=False),
    start=1
):

    try:

        parsed = urlparse(row.url)

        if parsed.scheme not in ["http", "https"]:
            raise ValueError("Invalid URL scheme")

        if not parsed.hostname:
            raise ValueError("Missing hostname")


        # Canonical domain grouping

        hostname = decode_hostname(
            parsed.hostname
        ).lower().rstrip(".")

        extracted = EXTRACTOR(hostname)

        domain_group = (
            extracted.top_domain_under_public_suffix
            or hostname
        )


        # Extract numerical features

        features = build_url_features(row.url)


        # Preserve metadata

        features["url"] = row.url

        features["domain_group"] = domain_group

        features["source"] = row.source

        features["label"] = row.label


        records.append(features)


    except (ValueError, UnicodeError) as error:

        failures.append({
            "url": row.url,
            "source": row.source,
            "label": row.label,
            "error": str(error)
        })


    if index % 1000 == 0:

        print(f"Processed {index}/{len(df)} URLs")


feature_df = pd.DataFrame(records)


if feature_df.empty:

    raise ValueError("No valid features generated")


# Identify numerical ML features

metadata_columns = [
    "url",
    "domain_group",
    "source",
    "label"
]

feature_columns = [
    column
    for column in feature_df.columns
    if column not in metadata_columns
]


# Save dataset

feature_df.to_csv(
    DATASET_DIR / "url_features_v3.csv",
    index=False
)


pd.DataFrame(
    failures,
    columns=["url", "source", "label", "error"]
).to_csv(
    DATASET_DIR / "feature_failures_v3.csv",
    index=False
)


print("\n===== FEATURE PIPELINE V3 =====")

print("Dataset shape:", feature_df.shape)

print("ML features:", len(feature_columns))

print("Failed URLs:", len(failures))

print(
    "Missing values:",
    feature_df.isna().sum().sum()
)

print(
    "Unique domains:",
    feature_df["domain_group"].nunique()
)


print("\nSource-wise class distribution:")

print(pd.crosstab(
    feature_df["source"],
    feature_df["label"]
))


print("\n===== FEATURE VALIDATION =====")

print("HTTPS distribution:")

print(pd.crosstab(
    [
        feature_df["source"],
        feature_df["label"]
    ],
    feature_df["uses_https"],
    normalize="index"
).round(4))


print("\nPath length comparison:")

print(
    feature_df.groupby(
        ["source", "label"]
    )["path_length"].mean().round(4)
)


print("\nV3 feature engineering completed!")