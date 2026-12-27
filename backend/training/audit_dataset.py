import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "datasets" / "url_features.csv"
)

print("===== DATASET AUDIT =====")

print("\nDataset shape:")
print(df.shape)

print("\nClass distribution:")
print(df["label"].value_counts())

print("\nMissing values:")
print(df.isnull().sum().sum())

print("\nDuplicate feature records:")
print(df.drop(columns=["domain_group"]).duplicated().sum())

print("\nUnique domains:")
print(df["domain_group"].nunique())

# Check correlation between features and label
numeric_df = df.select_dtypes(include="number")

correlations = (
    numeric_df.corr()["label"]
    .drop("label")
    .sort_values(key=abs, ascending=False)
)

print("\nTop 10 features correlated with label:")
print(correlations.head(10))

# Compare feature averages for both classes
selected_features = [
    "url_length",
    "uses_https",
    "has_www",
    "subdomain_count",
    "suspicious_keyword_count",
    "brand_similarity",
    "has_homoglyph_match",
    "has_misleading_subdomain",
    "potential_brand_impersonation"
]

print("\nFeature comparison by class:")
print(
    df.groupby("label")[selected_features]
    .mean()
    .T
    .round(4)
)

# Check how frequently advanced features occur
print("\nAdvanced feature distribution:")

for feature in [
    "has_homoglyph_match",
    "has_misleading_subdomain",
    "potential_brand_impersonation"
]:
    print(f"\n{feature}:")
    print(pd.crosstab(df[feature], df["label"]))

print("\nDataset audit completed!")