import pandas as pd

from pathlib import Path

from services.feature_pipeline import build_url_features


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"


# Load original development features

development = pd.read_csv(
    DATASET_DIR / "url_features_v2.csv"
)


# Load external evaluation dataset

external = pd.read_csv(
    DATASET_DIR / "external_evaluation.csv"
)


# Generate external features

records = []

print("Extracting external features...")

for index, row in enumerate(
    external.itertuples(index=False),
    start=1
):

    features = build_url_features(row.url)

    features["label"] = row.label

    records.append(features)

    if index % 500 == 0:

        print(f"Processed {index}/{len(external)}")


external_features = pd.DataFrame(records)


# Save external features for future analysis

external_features.to_csv(
    DATASET_DIR / "external_features.csv",
    index=False
)


# Compare feature distributions

feature_names = [
    column for column in development.columns
    if column not in ["label", "domain_group"]
]

results = []


for feature in feature_names:

    for label in [0, 1]:

        dev_values = development.loc[
            development["label"] == label,
            feature
        ]

        ext_values = external_features.loc[
            external_features["label"] == label,
            feature
        ]

        dev_mean = dev_values.mean()

        ext_mean = ext_values.mean()

        dev_std = dev_values.std()

        ext_std = ext_values.std()

        pooled_std = (
            (dev_std ** 2 + ext_std ** 2) / 2
        ) ** 0.5

        if pooled_std > 0:

            shift = abs(
                dev_mean - ext_mean
            ) / pooled_std

        elif dev_mean == ext_mean:

            shift = 0.0

        else:

            shift = float("inf")

        results.append({

            "Feature": feature,

            "Class": (
                "Legitimate"
                if label == 0
                else "Phishing"
            ),

            "Development Mean": dev_mean,

            "External Mean": ext_mean,

            "Mean Difference": abs(
                dev_mean - ext_mean
            ),

            "Standardized Shift": shift

        })


results_df = pd.DataFrame(results)


results_df = results_df.sort_values(
    "Standardized Shift",
    ascending=False
)


print("\n===== TOP 20 FEATURE SHIFTS =====")

print(
    results_df.head(20)
    .round(4)
    .to_string(index=False)
)


# Important feature comparison

important_features = [
    "uses_https",
    "has_www",
    "url_length",
    "hostname_length",
    "path_length",
    "slash_count",
    "digit_ratio",
    "url_entropy",
    "suspicious_keyword_count",
    "brand_similarity"
]


print("\n===== IMPORTANT FEATURE COMPARISON =====")

print(
    results_df[
        results_df["Feature"].isin(
            important_features
        )
    ].round(4).to_string(index=False)
)


results_df.to_csv(
    DATASET_DIR / "distribution_shift.csv",
    index=False
)


print("\nDistribution shift analysis completed!")