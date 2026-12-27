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

from services.domain_analysis import analyze_domain

from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v3"


# Load selected model configuration

selection = pd.read_csv(
    DATASET_DIR / "selected_model_v3.csv"
).iloc[0]

model_name = selection["Model"]

threshold = float(selection["Threshold"])


# Load trained model

package = joblib.load(
    MODEL_DIR / f"{model_name}.joblib"
)

model = package["model"]

features = package["feature_names"]


# Load validation data only

df = pd.read_csv(
    DATASET_DIR / "validation_v3.csv"
)


# Generate ML scores

positive_index = list(
    model.classes_
).index(package["positive_class"])

scores = model.predict_proba(
    df[features]
)[:, positive_index]


# Generate ML predictions

ml_predictions = (
    scores >= threshold
).astype(int)


results = []


# Evaluate hybrid decisions

for i, row in enumerate(
    df.itertuples(index=False)
):

    domain_result = analyze_domain(row.url)

    hybrid_result = make_hybrid_decision(

        ml_score=float(scores[i]),

        domain_analysis=domain_result,

        threshold=threshold

    )


    risk_level = hybrid_result["risk_level"]


    # Convert hybrid risk levels
    # into evaluation categories

    if risk_level in ["HIGH", "MEDIUM"]:

        hybrid_prediction = 1

    elif risk_level == "LOW":

        hybrid_prediction = 0

    elif risk_level == "UNCERTAIN":

        hybrid_prediction = -1

    else:

        raise ValueError(
            f"Unknown risk level: {risk_level}"
        )


    results.append({

        "url": row.url,

        "source": row.source,

        "label": row.label,

        "ml_score": float(scores[i]),

        "ml_prediction": int(ml_predictions[i]),

        "hybrid_prediction": hybrid_prediction,

        "risk_level": risk_level,

        "brand_impersonation":
            domain_result["potential_brand_impersonation"],

        "trusted_domain":
            domain_result["is_trusted_domain"]

    })


    if (i + 1) % 500 == 0:

        print(
            f"Processed {i + 1}/{len(df)} URLs"
        )


results_df = pd.DataFrame(results)


# Evaluation function

def evaluate(data, prediction_column):

    y_true = data["label"].to_numpy()

    predictions = data[
        prediction_column
    ].to_numpy()


    # Exclude uncertain cases from
    # decided-only classification metrics

    decided = predictions != -1

    decided_y = y_true[decided]

    decided_predictions = predictions[decided]


    tn, fp, fn, tp = confusion_matrix(

        decided_y,

        decided_predictions,

        labels=[0, 1]

    ).ravel()


    uncertain_legit = int(
        np.sum(
            (predictions == -1)
            & (y_true == 0)
        )
    )

    uncertain_phish = int(
        np.sum(
            (predictions == -1)
            & (y_true == 1)
        )
    )


    total_legit = int(
        np.sum(y_true == 0)
    )

    total_phish = int(
        np.sum(y_true == 1)
    )


    return {

        "Decided Accuracy":
            accuracy_score(
                decided_y,
                decided_predictions
            ) if decided.any() else np.nan,

        "Coverage":
            float(np.mean(decided)),

        "Overall Correct Rate":
            float(np.mean(predictions == y_true)),

        "Precision":
            precision_score(
                decided_y,
                decided_predictions,
                zero_division=0
            ),

        "Decided Recall":
            recall_score(
                decided_y,
                decided_predictions,
                zero_division=0
            ),

        "Decided F1":
            f1_score(
                decided_y,
                decided_predictions,
                zero_division=0
            ),

        "Alert Recall":
            tp / total_phish,

        "Alert FPR":
            fp / total_legit,

        "FP": int(fp),

        "FN": int(fn),

        "Uncertain":
            int(np.sum(~decided)),

        "Uncertain Legitimate":
            uncertain_legit,

        "Uncertain Phishing":
            uncertain_phish

    }


# Compare ML and hybrid approaches

comparison = []

source_comparison = []


approaches = {

    "ML Only": "ml_prediction",

    "Hybrid": "hybrid_prediction"

}


for name, column in approaches.items():

    metrics = evaluate(
        results_df,
        column
    )

    comparison.append({

        "Approach": name,

        **metrics

    })


    for source, group in results_df.groupby(
        "source"
    ):

        source_comparison.append({

            "Approach": name,

            "Source": source,

            **evaluate(group, column)

        })


comparison_df = pd.DataFrame(comparison)

source_df = pd.DataFrame(source_comparison)


# Analyze changes caused by hybrid rules

changed = results_df[

    results_df["ml_prediction"]

    != results_df["hybrid_prediction"]

].copy()


# Save all results

results_df.to_csv(

    DATASET_DIR / "hybrid_results_v3.csv",

    index=False

)

comparison_df.to_csv(

    DATASET_DIR / "hybrid_comparison_v3.csv",

    index=False

)

source_df.to_csv(

    DATASET_DIR / "hybrid_source_comparison_v3.csv",

    index=False

)

changed.to_csv(

    DATASET_DIR / "hybrid_changed_predictions_v3.csv",

    index=False

)


# Print results

print("\n===== SELECTED MODEL =====")

print("Model:", model_name)

print("Threshold:", threshold)


print("\n===== OVERALL HYBRID COMPARISON =====")

print(
    comparison_df.round(4).to_string(index=False)
)


print("\n===== SOURCE-WISE HYBRID COMPARISON =====")

print(
    source_df.round(4).to_string(index=False)
)


print("\n===== HYBRID DECISION CHANGES =====")

print("Changed predictions:", len(changed))


if not changed.empty:

    print(

        changed.groupby([

            "label",

            "ml_prediction",

            "hybrid_prediction"

        ]).size().to_string()

    )


print("\n===== RISK LEVEL DISTRIBUTION =====")

print(
    pd.crosstab(
        results_df["risk_level"],
        results_df["label"]
    )
)


print("\nV3 hybrid evaluation completed!")