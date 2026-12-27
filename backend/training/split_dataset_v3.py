import pandas as pd

from pathlib import Path
from sklearn.model_selection import StratifiedGroupKFold


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

RANDOM_STATE = 42


# Load V3 features

df = pd.read_csv(
    DATASET_DIR / "url_features_v3.csv"
)


# Combine source and label for stratification

strata = (
    df["source"].astype(str)
    + "_"
    + df["label"].astype(str)
)

groups = df["domain_group"]


# Create 20 approximately balanced domain folds

splitter = StratifiedGroupKFold(
    n_splits=20,
    shuffle=True,
    random_state=RANDOM_STATE
)


# Assign each URL to a fold

df["fold"] = -1


for fold_number, (_, fold_indices) in enumerate(
    splitter.split(df, strata, groups)
):

    df.loc[
        df.index[fold_indices],
        "fold"
    ] = fold_number


assert (df["fold"] >= 0).all()


# Create training, validation and test sets

train_df = df[
    df["fold"] < 14
].copy()

validation_df = df[
    df["fold"].between(14, 16)
].copy()

test_df = df[
    df["fold"].between(17, 19)
].copy()


# Verify domain separation

train_domains = set(
    train_df["domain_group"]
)

validation_domains = set(
    validation_df["domain_group"]
)

test_domains = set(
    test_df["domain_group"]
)


train_val_overlap = len(
    train_domains & validation_domains
)

train_test_overlap = len(
    train_domains & test_domains
)

val_test_overlap = len(
    validation_domains & test_domains
)


assert train_val_overlap == 0

assert train_test_overlap == 0

assert val_test_overlap == 0


# Verify all samples are preserved

assert (
    len(train_df)
    + len(validation_df)
    + len(test_df)
) == len(df)


# Remove temporary fold column

train_df = train_df.drop(columns=["fold"])

validation_df = validation_df.drop(
    columns=["fold"]
)

test_df = test_df.drop(columns=["fold"])


# Save datasets

train_df.to_csv(
    DATASET_DIR / "train_v3.csv",
    index=False
)

validation_df.to_csv(
    DATASET_DIR / "validation_v3.csv",
    index=False
)

test_df.to_csv(
    DATASET_DIR / "test_v3.csv",
    index=False
)


# Display dataset statistics

datasets = {
    "Training": train_df,
    "Validation": validation_df,
    "Testing": test_df
}


print("\n===== V3 DATASET SPLIT =====")


for name, dataset in datasets.items():

    print(f"\n{name} Set")

    print("Samples:", len(dataset))

    print(
        "Percentage:",
        round(len(dataset) / len(df) * 100, 2)
    )

    print(
        "Unique domains:",
        dataset["domain_group"].nunique()
    )

    print("\nSource-wise class distribution:")

    print(pd.crosstab(
        dataset["source"],
        dataset["label"]
    ))


print("\n===== DOMAIN LEAKAGE CHECK =====")

print(
    "Training-Validation overlap:",
    train_val_overlap
)

print(
    "Training-Test overlap:",
    train_test_overlap
)

print(
    "Validation-Test overlap:",
    val_test_overlap
)


print("\nTotal samples preserved:", len(df))

print("\nV3 dataset splitting completed!")