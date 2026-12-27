import pandas as pd

from pathlib import Path
from urllib.parse import urlparse

from services.feature_pipeline import build_url_features
from services.url_features import EXTRACTOR


BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_PATH = BASE_DIR / "datasets" / "cleaned_urls.csv"

OUTPUT_PATH = BASE_DIR / "datasets" / "url_features_v2.csv"


df = pd.read_csv(INPUT_PATH)

df = df.sample(
    n=min(20000, len(df)),
    random_state=42
)

records = []
skipped = 0

for index, row in enumerate(
    df.itertuples(index=False),
    start=1
):

    url = row.URL

    try:

        features = build_url_features(url)

        hostname = urlparse(url).hostname

        if not hostname:
            skipped += 1
            continue

        extracted = EXTRACTOR(hostname)

        features["domain_group"] = (
            extracted.top_domain_under_public_suffix
            or hostname
        )

        features["label"] = row.label

        records.append(features)

    except (ValueError, UnicodeError):

        skipped += 1

    if index % 1000 == 0:

        print(
            f"Processed {index}/{len(df)} URLs"
        )


feature_df = pd.DataFrame(records)

feature_df.to_csv(
    OUTPUT_PATH,
    index=False
)

print("\n===== FEATURE PIPELINE V2 =====")

print("Dataset shape:", feature_df.shape)

print("Skipped URLs:", skipped)

print("\nMissing values:")

print(feature_df.isna().sum().sum())

print("\nBrand token distribution:")

print(
    pd.crosstab(
        feature_df["has_brand_token_match"],
        feature_df["label"]
    )
)

print("\nSaved to:", OUTPUT_PATH)

print("\nFeature engineering V2 completed!")

