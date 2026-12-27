import joblib
import numpy as np
import pandas as pd

from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v3"


# Load validation dataset only

val_df = pd.read_csv(
    DATASET_DIR / "validation_v3.csv"
)

y_true = val_df["label"].to_numpy()


# Define optimization targets

MIN_RECALL = 0.95

MAX_FPR = 0.05

MIN_SOURCE_RECALL = 0.90

MAX_SOURCE_FPR = 0.05


# Candidate thresholds

thresholds = np.arange(
    0.05, 0.951, 0.01
).round(2)


# Calculate classification metrics

def calculate_metrics(y, predictions):

    tn, fp, fn, tp = confusion_matrix(
        y,
        predictions,
        labels=[0, 1]
    ).ravel()

    return {

        "Accuracy": accuracy_score(
            y, predictions
        ),

        "Precision": precision_score(
            y, predictions,
            zero_division=0
        ),

        "Recall": recall_score(
            y, predictions,
            zero_division=0
        ),

        "F1": f1_score(
            y, predictions,
            zero_division=0
        ),

        "FPR": fp / (fp + tn),

        "FP": int(fp),

        "FN": int(fn)

    }


results = []


model_paths = sorted(
    MODEL_DIR.glob("*.joblib")
)


if len(model_paths) != 12:

    raise ValueError(
        f"Expected 12 models, found {len(model_paths)}"
    )


# Evaluate all models

for model_path in model_paths:

    print(f"Optimizing {model_path.stem}...")

    package = joblib.load(model_path)

    model = package["model"]

    features = package["feature_names"]


    positive_index = list(
        model.classes_
    ).index(package["positive_class"])


    scores = model.predict_proba(
        val_df[features]
    )[:, positive_index]


    # Evaluate every threshold

    for threshold in thresholds:

        predictions = (
            scores >= threshold
        ).astype(int)


        metrics = calculate_metrics(
            y_true,
            predictions
        )


        source_recalls = []

        source_fprs = []


        # Source-wise constraints

        for source in val_df["source"].unique():

            mask = (
                val_df["source"] == source
            ).to_numpy()


            source_metrics = calculate_metrics(
                y_true[mask],
                predictions[mask]
            )


            source_recalls.append(
                source_metrics["Recall"]
            )

            source_fprs.append(
                source_metrics["FPR"]
            )


        worst_source_recall = min(
            source_recalls
        )

        worst_source_fpr = max(
            source_fprs
        )


        meets_targets = (

            metrics["Recall"] >= MIN_RECALL

            and metrics["FPR"] <= MAX_FPR

            and worst_source_recall
            >= MIN_SOURCE_RECALL

            and worst_source_fpr
            <= MAX_SOURCE_FPR

        )


        results.append({

            "Model": model_path.stem,

            "Threshold": float(threshold),

            **metrics,

            "Worst Source Recall":
                worst_source_recall,

            "Worst Source FPR":
                worst_source_fpr,

            "Meets Targets":
                meets_targets

        })


# Combine all experiments

results_df = pd.DataFrame(results)


results_df.to_csv(
    DATASET_DIR / "threshold_results_v3.csv",
    index=False
)


# Find configurations satisfying targets

qualified = results_df[
    results_df["Meets Targets"]
].copy()


qualified = qualified.sort_values(

    ["F1", "Worst Source FPR", "Recall"],

    ascending=[False, True, False]

)


display_columns = [

    "Model",

    "Threshold",

    "Accuracy",

    "Recall",

    "F1",

    "FPR",

    "Worst Source Recall",

    "Worst Source FPR"

]


print("\n===== THRESHOLD OPTIMIZATION =====")

print("Models evaluated:", len(model_paths))

print("Thresholds per model:", len(thresholds))

print("Total experiments:", len(results_df))

print("Qualified configurations:", len(qualified))


# Best qualifying threshold per model

if not qualified.empty:

    best_per_model = qualified.drop_duplicates(
        subset="Model"
    )


    print("\n===== QUALIFIED MODELS =====")

    print(
        best_per_model[display_columns]
        .round(4)
        .to_string(index=False)
    )


    best_per_model.to_csv(
        DATASET_DIR / "optimized_models_v3.csv",
        index=False
    )


else:

    print("\nNo configuration meets all targets.")


# Highest F1 configurations regardless of targets

best_unrestricted = results_df.sort_values(
    "F1",
    ascending=False
).drop_duplicates(
    subset="Model"
)


print("\n===== BEST UNRESTRICTED MODELS =====")

print(
    best_unrestricted[
        display_columns + ["Meets Targets"]
    ].round(4).to_string(index=False)
)


# Preserve original threshold performance

default_results = results_df[
    results_df["Threshold"] == 0.5
].copy()


default_results.to_csv(
    DATASET_DIR / "default_threshold_v3.csv",
    index=False
)


print("\nThreshold optimization completed!")