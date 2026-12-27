import pandas as pd

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"


# Load all threshold experiments

df = pd.read_csv(
    DATASET_DIR / "threshold_results_v3.csv"
)


# Preserve three performance constraints

candidates = df[

    (df["Recall"] >= 0.95)

    & (df["FPR"] <= 0.05)

    & (df["Worst Source Recall"] >= 0.90)

].copy()


print("===== CONSTRAINED MODEL SELECTION =====")

print("Total experiments:", len(df))

print("Eligible configurations:", len(candidates))


if candidates.empty:

    raise ValueError(
        "No configuration satisfies the minimum constraints."
    )


# Minimize worst-source false positives

candidates = candidates.sort_values(

    [
        "Worst Source FPR",
        "F1",
        "Recall"
    ],

    ascending=[
        True,
        False,
        False
    ]

)


display_columns = [

    "Model",

    "Threshold",

    "Accuracy",

    "Precision",

    "Recall",

    "F1",

    "FPR",

    "Worst Source Recall",

    "Worst Source FPR",

    "FP",

    "FN"

]


# Top configurations

print("\n===== TOP 10 CONFIGURATIONS =====")

print(
    candidates[display_columns]
    .head(10)
    .round(4)
    .to_string(index=False)
)


# Best threshold for each model

best_per_model = candidates.drop_duplicates(
    subset="Model"
)


print("\n===== BEST CONFIGURATION PER MODEL =====")

print(
    best_per_model[display_columns]
    .round(4)
    .to_string(index=False)
)


# Select best candidate

best = candidates.iloc[0]


print("\n===== SELECTED V3 CANDIDATE =====")

for column in display_columns:

    print(f"{column}: {best[column]}")


print(
    "\nOriginal FPR target achieved:",
    best["Worst Source FPR"] <= 0.05
)


# Save selection results

candidates.to_csv(
    DATASET_DIR / "constrained_candidates_v3.csv",
    index=False
)


candidates.head(1).to_csv(
    DATASET_DIR / "selected_model_v3.csv",
    index=False
)


print("\nV3 candidate selection completed!")