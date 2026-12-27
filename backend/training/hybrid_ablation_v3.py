import joblib
import numpy as np
import pandas as pd

from pathlib import Path

from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    roc_auc_score
)

from services.domain_analysis import analyze_domain

from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v3"


# Load validation dataset

df = pd.read_csv(
    DATASET_DIR / "validation_v3.csv"
)

y_true = df["label"].to_numpy()


# Use a common threshold for controlled comparison

THRESHOLD = 0.59


# Load baseline and enhanced models

model_names = {

    "Baseline": "full_baseline_gradient_boosting",

    "Enhanced": "full_enhanced_gradient_boosting"

}


# Calculate domain intelligence once

print("Extracting domain intelligence...")

domain_results = []

for i, url in enumerate(df["url"]):

    domain_results.append(
        analyze_domain(url)
    )

    if (i + 1) % 1000 == 0:

        print(f"Processed {i + 1}/{len(df)}")


# Evaluation function

def evaluate(y, predictions):

    decided = predictions != -1

    tn, fp, fn, tp = confusion_matrix(

        y[decided],

        predictions[decided],

        labels=[0, 1]

    ).ravel()


    uncertain_legit = int(
        np.sum(
            (predictions == -1) & (y == 0)
        )
    )

    uncertain_phish = int(
        np.sum(
            (predictions == -1) & (y == 1)
        )
    )


    return {

        "Overall Correct Rate":
            np.mean(predictions == y),

        "Coverage":
            np.mean(decided),

        "Precision":
            tp / (tp + fp) if tp + fp else 0,

        "Alert Recall":
            tp / np.sum(y == 1),

        "Alert FPR":
            fp / np.sum(y == 0),

        "Decided F1":
            f1_score(
                y[decided],
                predictions[decided],
                zero_division=0
            ),

        "TP": int(tp),

        "TN": int(tn),

        "FP": int(fp),

        "FN": int(fn),

        "Uncertain Legitimate":
            uncertain_legit,

        "Uncertain Phishing":
            uncertain_phish

    }


results = []

source_results = []

prediction_df = df[
    ["url", "source", "label"]
].copy()


# Evaluate both model configurations

for name, model_name in model_names.items():

    print(f"\nEvaluating {name} model...")


    package = joblib.load(

        MODEL_DIR / f"{model_name}.joblib"

    )


    model = package["model"]

    features = package["feature_names"]


    positive_index = list(
        model.classes_
    ).index(package["positive_class"])


    scores = model.predict_proba(

        df[features]

    )[:, positive_index]


    ml_predictions = (
        scores >= THRESHOLD
    ).astype(int)


    hybrid_predictions = []


    for score, domain_result in zip(
        scores, domain_results
    ):

        decision = make_hybrid_decision(

            ml_score=float(score),

            domain_analysis=domain_result,

            threshold=THRESHOLD

        )


        risk = decision["risk_level"]


        if risk in ["HIGH", "MEDIUM"]:

            hybrid_predictions.append(1)

        elif risk == "LOW":

            hybrid_predictions.append(0)

        elif risk == "UNCERTAIN":

            hybrid_predictions.append(-1)

        else:

            raise ValueError(
                f"Unknown risk level: {risk}"
            )


    hybrid_predictions = np.array(
        hybrid_predictions
    )


    prediction_df[f"{name}_score"] = scores

    prediction_df[f"{name}_ML"] = ml_predictions

    prediction_df[f"{name}_Hybrid"] = hybrid_predictions


    approaches = {

        f"{name} ML": ml_predictions,

        f"{name} Hybrid": hybrid_predictions

    }


    for approach, predictions in approaches.items():

        results.append({

            "Approach": approach,

            "Features": len(features),

            "Threshold": THRESHOLD,

            "Underlying ML ROC-AUC":
                roc_auc_score(y_true, scores),

            **evaluate(y_true, predictions)

        })


        # Source-wise evaluation

        for source in df["source"].unique():

            mask = (
                df["source"] == source
            ).to_numpy()


            source_results.append({

                "Approach": approach,

                "Source": source,

                **evaluate(
                    y_true[mask],
                    predictions[mask]
                )

            })


# Save results

results_df = pd.DataFrame(results)

source_df = pd.DataFrame(source_results)


results_df.to_csv(

    DATASET_DIR / "hybrid_ablation_v3.csv",

    index=False

)


source_df.to_csv(

    DATASET_DIR / "hybrid_ablation_sources_v3.csv",

    index=False

)


prediction_df.to_csv(

    DATASET_DIR / "hybrid_ablation_predictions_v3.csv",

    index=False

)


# Display comparison

print("\n===== HYBRID COMPONENT ABLATION =====")

print(
    results_df.round(4).to_string(index=False)
)


print("\n===== SOURCE-WISE ABLATION =====")

print(
    source_df.round(4).to_string(index=False)
)


print("\nHybrid component ablation completed!")