import joblib
import numpy as np
import pandas as pd

from pathlib import Path

from sklearn.metrics import (
    confusion_matrix,
    roc_curve,
    roc_auc_score,
    f1_score,
    balanced_accuracy_score
)


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v4"


validation = pd.read_csv(
    DATASET_DIR / "validation_v3.csv"
)

external = pd.read_csv(
    DATASET_DIR / "compphish_features_v3.csv"
)


def evaluate(y, scores, threshold):

    predictions = (scores >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y,
        predictions,
        labels=[0, 1]
    ).ravel()

    return {
        "Accuracy": (tp + tn) / len(y),
        "Recall": tp / (tp + fn),
        "FPR": fp / (fp + tn),
        "Precision": tp / (tp + fp)
        if tp + fp else 0,
        "F1": f1_score(
            y, predictions, zero_division=0
        ),
        "Balanced Accuracy":
            balanced_accuracy_score(y, predictions),
        "FP": int(fp),
        "FN": int(fn)
    }


records = []

matched_fpr_records = []

selected_records = []


model_paths = sorted(
    MODEL_DIR.glob("*.joblib")
)

assert len(model_paths) == 10


for path in model_paths:

    package = joblib.load(path)

    model = package["model"]

    features = package["feature_names"]

    name = package["model_name"]

    positive_index = list(model.classes_).index(1)

    print("\nEvaluating:", name)


    val_y = validation["label"].to_numpy()

    ext_y = external["label"].to_numpy()


    val_scores = model.predict_proba(
        validation[features]
    )[:, positive_index]

    ext_scores = model.predict_proba(
        external[features]
    )[:, positive_index]


    thresholds = sorted(set(

        np.linspace(0.01, 0.99, 99).tolist()

        + [0.59]

    ))


    candidates = []


    # Select thresholds using validation only

    for threshold in thresholds:

        val_metrics = evaluate(
            val_y,
            val_scores,
            threshold
        )

        source_recalls = []

        source_fprs = []


        for source in validation["source"].unique():

            mask = (
                validation["source"] == source
            ).to_numpy()

            metrics = evaluate(

                val_y[mask],

                val_scores[mask],

                threshold

            )

            source_recalls.append(metrics["Recall"])

            source_fprs.append(metrics["FPR"])


        row = {

            "Model": name,

            "Features": len(features),

            "Threshold": threshold,

            **val_metrics,

            "Worst Source Recall":
                min(source_recalls),

            "Worst Source FPR":
                max(source_fprs)

        }

        candidates.append(row)

        records.append(row)


    candidate_df = pd.DataFrame(candidates)


    # Apply original performance targets

    qualified = candidate_df[

        (candidate_df["Recall"] >= 0.95)

        & (candidate_df["FPR"] <= 0.05)

        & (candidate_df["Worst Source Recall"] >= 0.90)

        & (candidate_df["Worst Source FPR"] <= 0.05)

    ]


    target_achieved = not qualified.empty


    if qualified.empty:

        qualified = candidate_df[

            (candidate_df["Recall"] >= 0.95)

            & (candidate_df["FPR"] <= 0.05)

            & (candidate_df["Worst Source Recall"] >= 0.90)

        ]


    if qualified.empty:

        print("No qualifying validation threshold.")

    else:

        best = qualified.sort_values(

            ["Worst Source FPR", "F1", "Recall"],

            ascending=[True, False, False]

        ).iloc[0]


        threshold = float(best["Threshold"])


        external_metrics = evaluate(

            ext_y,

            ext_scores,

            threshold

        )


        selected_records.append({

            "Model": name,

            "Features": len(features),

            "Threshold": threshold,

            "All Validation Targets Met":
                target_achieved,

            "Validation Recall":
                best["Recall"],

            "Validation FPR":
                best["FPR"],

            "Worst Validation Source FPR":
                best["Worst Source FPR"],

            "External Accuracy":
                external_metrics["Accuracy"],

            "External Recall":
                external_metrics["Recall"],

            "External FPR":
                external_metrics["FPR"],

            "External F1":
                external_metrics["F1"],

            "External Balanced Accuracy":
                external_metrics["Balanced Accuracy"],

            "External ROC-AUC":
                roc_auc_score(ext_y, ext_scores)

        })


    # Diagnostic ROC comparison at matched FPR

    fpr, tpr, roc_thresholds = roc_curve(

        ext_y,

        ext_scores,

        drop_intermediate=False

    )


    for target_fpr in [0.05, 0.10, 0.20]:

        eligible = np.flatnonzero(

            fpr <= target_fpr

        )

        best_index = eligible[
            np.argmax(tpr[eligible])
        ]


        matched_fpr_records.append({

            "Model": name,

            "Features": len(features),

            "Target FPR": target_fpr,

            "Actual FPR":
                float(fpr[best_index]),

            "Maximum Recall":
                float(tpr[best_index]),

            "ROC-AUC":
                roc_auc_score(ext_y, ext_scores)

        })


# Save results

pd.DataFrame(records).to_csv(

    DATASET_DIR / "threshold_results_v4.csv",

    index=False

)


selected_df = pd.DataFrame(selected_records)

matched_df = pd.DataFrame(matched_fpr_records)


selected_df.to_csv(

    DATASET_DIR / "selected_operating_points_v4.csv",

    index=False

)

matched_df.to_csv(

    DATASET_DIR / "matched_fpr_comparison_v4.csv",

    index=False

)


print("\n===== VALIDATION-SELECTED OPERATING POINTS =====")


if selected_df.empty:

    print("No models satisfied selection constraints.")

else:

    print(

        selected_df.sort_values(

            "External Balanced Accuracy",

            ascending=False

        ).round(4).to_string(index=False)

    )


for target in [0.05, 0.10, 0.20]:

    print(f"\n===== EXTERNAL FPR <= {target:.0%} =====")

    subset = matched_df[

        matched_df["Target FPR"] == target

    ]

    print(

        subset.sort_values(

            "Maximum Recall",

            ascending=False

        ).round(4).to_string(index=False)

    )


print("\nOperating point comparison completed!")