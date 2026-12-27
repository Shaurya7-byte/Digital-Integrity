import json
import hashlib
import joblib
import sklearn
import numpy as np
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone

from sklearn.metrics import (
    confusion_matrix,
    roc_auc_score,
    average_precision_score
)

from services.feature_pipeline import build_url_features
from services.domain_analysis import analyze_domain
from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

FINAL_DIR = BASE_DIR / "models" / "final"

MODEL_PATH = FINAL_DIR / "phishing_v3.joblib"

REPORT_PATH = DATASET_DIR / "compphish_report_v3.json"

INPUT_PATH = DATASET_DIR / "compphish_filtered.csv"


# Prevent accidental repeated evaluation

if REPORT_PATH.exists():

    raise FileExistsError(
        "CompPhish evaluation already completed."
    )


# Verify frozen model integrity

def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


with open(
    FINAL_DIR / "model_manifest.json",
    encoding="utf-8"
) as file:

    manifest = json.load(file)


assert sha256(MODEL_PATH) == manifest["model_sha256"]


for filename, expected_hash in manifest["code_hashes"].items():

    assert sha256(
        BASE_DIR / filename
    ) == expected_hash, filename


print("Frozen model integrity verified.")


# Load model

package = joblib.load(MODEL_PATH)

assert package["frozen"] is True

assert package["model_version"] == "3.0"

assert package["sklearn_version"] == sklearn.__version__

assert package["threshold"] == manifest["threshold"]

assert package["feature_names"] == manifest["feature_names"]

assert package["decision_policy"] == manifest["decision_policy"]

assert package["positive_class"] == 1


model = package["model"]

features = package["feature_names"]

threshold = package["threshold"]

positive_index = list(
    model.classes_
).index(package["positive_class"])


# Load external dataset

df = pd.read_csv(INPUT_PATH)

assert len(df) == 8211

assert set(df["label"].unique()) == {0, 1}

assert not df["url"].duplicated().any()

assert not df.isna().any().any()


print("\nExternal samples:", len(df))

print("Unique domains:", df["domain_group"].nunique())

print("Threshold:", threshold)


# Extract our own features

feature_records = []

metadata = []

failures = []


for i, row in enumerate(
    df.itertuples(index=False),
    start=1
):

    try:

        extracted = build_url_features(row.url)

        values = [
            extracted[name]
            for name in features
        ]

        if not np.isfinite(
            np.asarray(values, dtype=float)
        ).all():

            raise ValueError("Non-finite features")


        feature_records.append(values)

        metadata.append({

            "url": row.url,

            "label": int(row.label),

            "domain_group": row.domain_group,

            "source": row.source

        })


    except (ValueError, UnicodeError) as error:

        failures.append({

            "url": row.url,

            "label": int(row.label),

            "error": str(error)

        })


    if i % 500 == 0:

        print(f"Processed {i}/{len(df)} URLs")


X = pd.DataFrame(
    feature_records,
    columns=features
)

results = pd.DataFrame(metadata)


failure_df = pd.DataFrame(
    failures,
    columns=["url", "label", "error"]
)

failure_df.to_csv(

    DATASET_DIR / "compphish_feature_failures_v3.csv",

    index=False

)


print("\nValid feature records:", len(X))

print("Feature extraction failures:", len(failures))


if len(failures) > 0:

    print("\nFailure distribution:")

    print(failure_df["label"].value_counts())


assert len(X) + len(failures) == len(df)

assert set(results["label"].unique()) == {0, 1}


# Save extracted features

pd.concat(

    [results, X],

    axis=1

).to_csv(

    DATASET_DIR / "compphish_features_v3.csv",

    index=False

)


# Generate ML predictions

scores = model.predict_proba(X)[:, positive_index]

results["ml_score"] = scores

results["ml_prediction"] = (
    scores >= threshold
).astype(int)


# Generate hybrid decisions

hybrid_predictions = []

risk_levels = []

reasons = []

brand_flags = []

trusted_flags = []


print("\nGenerating hybrid decisions...")


for i, url in enumerate(results["url"]):

    domain = analyze_domain(url)

    decision = make_hybrid_decision(

        ml_score=float(scores[i]),

        domain_analysis=domain,

        threshold=threshold

    )


    risk = decision["risk_level"]


    if risk in ["HIGH", "MEDIUM"]:

        prediction = 1

    elif risk == "LOW":

        prediction = 0

    elif risk == "UNCERTAIN":

        prediction = -1

    else:

        raise ValueError(risk)


    hybrid_predictions.append(prediction)

    risk_levels.append(risk)

    reasons.append(
        json.dumps(decision["detection_reasons"])
    )

    brand_flags.append(
        domain["potential_brand_impersonation"]
    )

    trusted_flags.append(
        domain["is_trusted_domain"]
    )


results["hybrid_prediction"] = hybrid_predictions

results["risk_level"] = risk_levels

results["detection_reasons"] = reasons

results["brand_impersonation"] = brand_flags

results["trusted_domain"] = trusted_flags


# Evaluation function

def evaluate(data, prediction_column):

    y = data["label"].to_numpy()

    predictions = data[prediction_column].to_numpy()

    decided = predictions != -1


    tn, fp, fn, tp = confusion_matrix(

        y[decided],

        predictions[decided],

        labels=[0, 1]

    ).ravel()


    total_phishing = np.sum(y == 1)

    total_legitimate = np.sum(y == 0)


    precision = (

        tp / (tp + fp)

        if tp + fp else 0

    )


    recall = tp / total_phishing

    fpr = fp / total_legitimate


    correct_legitimate_rate = (
        tn / total_legitimate
    )


    balanced_correct_rate = (

        recall + correct_legitimate_rate

    ) / 2


    f1 = (

        2 * precision * recall
        / (precision + recall)

        if precision + recall else 0

    )


    return {

        "Overall Correct Rate":
            float(np.mean(predictions == y)),

        "Decided Accuracy":
            float((tp + tn) / decided.sum())
            if decided.any() else None,

        "Coverage":
            float(decided.mean()),

        "Precision":
            float(precision),

        "Alert Recall":
            float(recall),

        "Alert FPR":
            float(fpr),

        "Alert F1":
            float(f1),

        "Balanced Correct Rate":
            float(balanced_correct_rate),

        "TP": int(tp),

        "TN": int(tn),

        "FP": int(fp),

        "FN": int(fn),

        "Uncertain Legitimate":
            int(np.sum((predictions == -1) & (y == 0))),

        "Uncertain Phishing":
            int(np.sum((predictions == -1) & (y == 1)))

    }


# Compare ML and Hybrid

comparison = [

    {

        "Approach": "ML Only",

        **evaluate(results, "ml_prediction")

    },

    {

        "Approach": "Hybrid",

        **evaluate(results, "hybrid_prediction")

    }

]


comparison_df = pd.DataFrame(comparison)


# Underlying ML ranking metrics

roc_auc = roc_auc_score(

    results["label"],

    results["ml_score"]

)

average_precision = average_precision_score(

    results["label"],

    results["ml_score"]

)


# Identify incorrect and uncertain predictions

incorrect = results[

    results["hybrid_prediction"] != results["label"]

].copy()


changed = results[

    results["ml_prediction"] != results["hybrid_prediction"]

].copy()


# Compare internal and external performance

internal = pd.read_csv(

    DATASET_DIR / "final_test_comparison_v3.csv"

)

internal_hybrid = internal[

    internal["Approach"] == "Hybrid"

].iloc[0]


external_hybrid = comparison[1]


metric_names = [

    "Overall Correct Rate",

    "Coverage",

    "Precision",

    "Alert Recall",

    "Alert FPR",

    "Alert F1"

]


comparison_records = []


for metric in metric_names:

    internal_value = float(internal_hybrid[metric])

    external_value = float(external_hybrid[metric])


    comparison_records.append({

        "Metric": metric,

        "Internal Test": internal_value,

        "CompPhish": external_value,

        "Difference": external_value - internal_value

    })


generalization_df = pd.DataFrame(
    comparison_records
)


# Save results

results.to_csv(

    DATASET_DIR / "compphish_predictions_v3.csv",

    index=False

)

comparison_df.to_csv(

    DATASET_DIR / "compphish_comparison_v3.csv",

    index=False

)

incorrect.to_csv(

    DATASET_DIR / "compphish_errors_v3.csv",

    index=False

)

changed.to_csv(

    DATASET_DIR / "compphish_changed_v3.csv",

    index=False

)

generalization_df.to_csv(

    DATASET_DIR / "internal_vs_compphish_v3.csv",

    index=False

)


# Save evaluation report

report = {

    "dataset": "CompPhish V4",

    "model_version": "3.0",

    "model_sha256": manifest["model_sha256"],

    "dataset_sha256": sha256(INPUT_PATH),

    "threshold": threshold,

    "decision_policy": manifest["decision_policy"],

    "input_samples": len(df),

    "evaluated_samples": len(results),

    "feature_failures": len(failures),

    "feature_extraction_coverage":
        len(results) / len(df),

    "unique_evaluated_domains":
        int(results["domain_group"].nunique()),

    "underlying_ml_roc_auc": float(roc_auc),

    "underlying_ml_average_precision":
        float(average_precision),

    "comparison": comparison,

    "internal_vs_external": comparison_records,

    "evaluated_at":
        datetime.now(timezone.utc).isoformat()

}


with open(
    REPORT_PATH, "x", encoding="utf-8"
) as file:

    json.dump(

        report,

        file,

        indent=4,

        allow_nan=False

    )


# Display final results

print("\n===== COMPPHISH EXTERNAL EVALUATION =====")

print(
    comparison_df.round(4).to_string(index=False)
)


print("\n===== ML RANKING PERFORMANCE =====")

print("ROC-AUC:", round(roc_auc, 4))

print("Average Precision:", round(average_precision, 4))


print("\n===== INTERNAL VS EXTERNAL PERFORMANCE =====")

print(
    generalization_df.round(4).to_string(index=False)
)


print("\n===== RISK DISTRIBUTION =====")

print(
    pd.crosstab(
        results["risk_level"],
        results["label"]
    )
)


print("\n===== HYBRID DECISION CHANGES =====")

print("Changed predictions:", len(changed))

print(

    changed.groupby([

        "label",

        "ml_prediction",

        "hybrid_prediction"

    ]).size()

)


print("\n===== PERFORMANCE TARGETS =====")

print(

    "Recall >= 95%:",

    "ACHIEVED"

    if external_hybrid["Alert Recall"] >= 0.95

    else "NOT ACHIEVED"

)

print(

    "FPR <= 5%:",

    "ACHIEVED"

    if external_hybrid["Alert FPR"] <= 0.05

    else "NOT ACHIEVED"

)


print("\nReport saved:", REPORT_PATH)

print("\nCompPhish external evaluation completed!")