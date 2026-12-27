import pandas as pd

from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score
)

from services.prediction_service import load_model
from services.feature_pipeline import build_url_features
from services.domain_analysis import analyze_domain
from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"


df = pd.read_csv(
    DATASET_DIR / "external_evaluation.csv"
)


MODEL_NAMES = [
    "baseline",
    "enhanced",
    "reduced_baseline",
    "reduced_enhanced"
]


# Extract features only once

feature_records = []
domain_records = []
valid_indices = []
failed_records = []

print("Extracting independent URL features...")

for index, row in enumerate(
    df.itertuples(index=False)
):

    try:

        features = build_url_features(row.url)

        domain_result = analyze_domain(row.url)

        feature_records.append(features)
        domain_records.append(domain_result)
        valid_indices.append(index)

    except (ValueError, UnicodeError) as error:

        failed_records.append({
            "index": index,
            "label": row.label,
            "error": str(error)
        })

    if (index + 1) % 500 == 0:

        print(
            f"Processed {index + 1}/{len(df)}"
        )


feature_df = pd.DataFrame(feature_records)

valid_df = df.iloc[
    valid_indices
].reset_index(drop=True)

y_true = valid_df["label"]


print("\nValid samples:", len(valid_df))

print("Failed samples:", len(failed_records))


if len(valid_df) == 0:

    raise ValueError("No valid evaluation samples")


all_results = []
summary = []


# Evaluate each frozen model

for model_name in MODEL_NAMES:

    print(f"\nEvaluating {model_name}...")

    package = load_model(model_name)

    model = package["model"]

    threshold = package["threshold"]

    X = feature_df[package["feature_names"]]

    positive_index = list(
        model.classes_
    ).index(package["positive_class"])

    scores = model.predict_proba(
        X
    )[:, positive_index]

    ml_predictions = (
        scores >= threshold
    ).astype(int)

    hybrid_predictions = []
    risk_levels = []


    # Apply hybrid decision engine

    for index, score in enumerate(scores):

        decision = make_hybrid_decision(
            ml_score=float(score),
            domain_analysis=domain_records[index],
            threshold=threshold
        )

        risk = decision["risk_level"]

        risk_levels.append(risk)

        if risk == "UNCERTAIN":

            hybrid_predictions.append(-1)

        elif risk in ["HIGH", "MEDIUM"]:

            hybrid_predictions.append(1)

        else:

            hybrid_predictions.append(0)


    # Store detailed predictions

    result = valid_df.copy()

    result["Model"] = model_name
    result["ML Score"] = scores
    result["ML Prediction"] = ml_predictions

    result["Hybrid Prediction"] = (
        hybrid_predictions
    )

    result["Risk Level"] = risk_levels

    all_results.append(result)


    # Separate definitive and uncertain decisions

    decided = result[
        result["Hybrid Prediction"] != -1
    ]

    uncertain = result[
        result["Hybrid Prediction"] == -1
    ]

    hybrid_correct = (
        decided["label"]
        == decided["Hybrid Prediction"]
    ).sum()


    # ML false positives and false negatives

    ml_fp = (
        (result["label"] == 0)
        & (result["ML Prediction"] == 1)
    ).sum()

    ml_fn = (
        (result["label"] == 1)
        & (result["ML Prediction"] == 0)
    ).sum()


    # Hybrid false positives and false negatives

    hybrid_fp = (
        (decided["label"] == 0)
        & (decided["Hybrid Prediction"] == 1)
    ).sum()

    hybrid_fn = (
        (decided["label"] == 1)
        & (decided["Hybrid Prediction"] == 0)
    ).sum()

    hybrid_tp = (
        (decided["label"] == 1)
        & (decided["Hybrid Prediction"] == 1)
    ).sum()

    hybrid_tn = (
        (decided["label"] == 0)
        & (decided["Hybrid Prediction"] == 0)
    ).sum()


    # Count uncertain cases separately

    uncertain_legitimate = (
        uncertain["label"] == 0
    ).sum()

    uncertain_phishing = (
        uncertain["label"] == 1
    ).sum()


    # Record evaluation metrics

    summary.append({

        "Model": model_name,

        "ML Accuracy": accuracy_score(
            y_true, ml_predictions
        ),

        "ML Precision": precision_score(
            y_true, ml_predictions,
            zero_division=0
        ),

        "ML Recall": recall_score(
            y_true, ml_predictions,
            zero_division=0
        ),

        "ML F1": f1_score(
            y_true, ml_predictions,
            zero_division=0
        ),

        "ML ROC-AUC": roc_auc_score(
            y_true, scores
        ),

        "ML Average Precision":
            average_precision_score(
                y_true, scores
            ),

        "Hybrid Decided Accuracy":
            hybrid_correct / len(decided)
            if len(decided) else float("nan"),

        "Hybrid Coverage":
            len(decided) / len(result),

        "Hybrid Overall Correct":
            hybrid_correct / len(result),

        "Hybrid Alert Recall":
            hybrid_tp / (result["label"] == 1).sum(),

        "Hybrid Alert Precision":
            hybrid_tp / (hybrid_tp + hybrid_fp)
            if hybrid_tp + hybrid_fp else 0,

        "ML FP": ml_fp,
        "ML FN": ml_fn,

        "Hybrid TP": hybrid_tp,
        "Hybrid TN": hybrid_tn,
        "Hybrid FP": hybrid_fp,
        "Hybrid FN": hybrid_fn,

        "Uncertain": len(uncertain),

        "Uncertain Legitimate":
            uncertain_legitimate,

        "Uncertain Phishing":
            uncertain_phishing
    })


# Combine and save results

summary_df = pd.DataFrame(summary)

results_df = pd.concat(
    all_results,
    ignore_index=True
)
summary_df = pd.DataFrame(summary)
summary_df.to_csv(
    DATASET_DIR / "external_comparison.csv",
    index=False
)

results_df.to_csv(
    DATASET_DIR / "external_results.csv",
    index=False
)

pd.DataFrame(
    failed_records,
    columns=["index", "label", "error"]
).to_csv(
    DATASET_DIR / "external_failures.csv",
    index=False
)


# Display results

print("\n===== INDEPENDENT ML PERFORMANCE =====")

print(
    summary_df[
        [
            "Model",
            "ML Accuracy",
            "ML Precision",
            "ML Recall",
            "ML F1",
            "ML ROC-AUC",
            "ML Average Precision"
        ]
    ].round(4).to_string(index=False)
)


print("\n===== INDEPENDENT HYBRID PERFORMANCE =====")

print(
    summary_df[
        [
            "Model",
            "Hybrid Decided Accuracy",
            "Hybrid Coverage",
            "Hybrid Overall Correct",
            "Hybrid Alert Recall",
            "Hybrid Alert Precision"
        ]
    ].round(4).to_string(index=False)
)


print("\n===== ERROR AND UNCERTAINTY ANALYSIS =====")

print(
    summary_df[
        [
            "Model",
            "ML FP",
            "ML FN",
            "Hybrid FP",
            "Hybrid FN",
            "Uncertain",
            "Uncertain Legitimate",
            "Uncertain Phishing"
        ]
    ].to_string(index=False)
)


print("\nIndependent evaluation completed!")