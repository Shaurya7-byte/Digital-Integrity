import json
import joblib
import hashlib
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

from services.domain_analysis import analyze_domain
from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

FINAL_DIR = BASE_DIR / "models" / "final"

MODEL_PATH = FINAL_DIR / "phishing_v3.joblib"

MANIFEST_PATH = FINAL_DIR / "model_manifest.json"

REPORT_PATH = DATASET_DIR / "final_test_report_v3.json"


# Prevent accidental repeated test evaluation

if REPORT_PATH.exists():

    raise FileExistsError(
        "Final test evaluation already exists."
    )


# Calculate file hash

def calculate_sha256(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536), b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# Load frozen manifest

with open(
    MANIFEST_PATH, "r", encoding="utf-8"
) as file:

    manifest = json.load(file)


# Verify model integrity

if calculate_sha256(MODEL_PATH) != manifest["model_sha256"]:

    raise ValueError(
        "Frozen model integrity check failed."
    )


# Verify source code integrity

for filename, expected_hash in manifest["code_hashes"].items():

    actual_hash = calculate_sha256(
        BASE_DIR / filename
    )

    if actual_hash != expected_hash:

        raise ValueError(
            f"Frozen source code modified: {filename}"
        )


print("Model and source code integrity verified.")


# Load frozen model

package = joblib.load(MODEL_PATH)

assert package["frozen"] is True

assert package["model_version"] == "3.0"

assert package["sklearn_version"] == sklearn.__version__

assert package["feature_pipeline_version"] == "2.0"

assert package["decision_policy"] == manifest["decision_policy"]

assert package["threshold"] == manifest["threshold"]

assert package["feature_names"] == manifest["feature_names"]

assert package["positive_class"] == 1


model = package["model"]

features = package["feature_names"]

threshold = package["threshold"]


# Load datasets

train_df = pd.read_csv(
    DATASET_DIR / "train_v3.csv"
)

validation_df = pd.read_csv(
    DATASET_DIR / "validation_v3.csv"
)

test_df = pd.read_csv(
    DATASET_DIR / "test_v3.csv"
)


# Verify dataset sizes

assert len(train_df) == manifest["training_samples"]

assert len(validation_df) == manifest["validation_samples"]

assert len(test_df) == manifest["reserved_test_samples"]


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


assert not train_domains.intersection(test_domains)

assert not validation_domains.intersection(test_domains)

assert not train_domains.intersection(validation_domains)


# Verify exact URL separation

assert not set(train_df["url"]).intersection(test_df["url"])

assert not set(validation_df["url"]).intersection(test_df["url"])


print("Dataset separation verified.")

print("Test samples:", len(test_df))

print("Unique test domains:", len(test_domains))


# Verify test features

assert not test_df[features].isna().any().any()

assert np.isfinite(
    test_df[features].to_numpy(dtype=float)
).all()

assert set(test_df["label"].unique()) == {0, 1}


# Generate ML predictions

positive_index = list(
    model.classes_
).index(package["positive_class"])


scores = model.predict_proba(

    test_df[features]

)[:, positive_index]


ml_predictions = (
    scores >= threshold
).astype(int)


# Generate hybrid predictions

results = []


for i, row in enumerate(
    test_df.itertuples(index=False)
):

    domain_result = analyze_domain(row.url)

    decision = make_hybrid_decision(

        ml_score=float(scores[i]),

        domain_analysis=domain_result,

        threshold=threshold

    )


    risk_level = decision["risk_level"]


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

        "domain_group": row.domain_group,

        "label": row.label,

        "ml_score": float(scores[i]),

        "ml_prediction": int(ml_predictions[i]),

        "hybrid_prediction": hybrid_prediction,

        "risk_level": risk_level,

        "brand_impersonation":
            domain_result["potential_brand_impersonation"],

        "trusted_domain":
            domain_result["is_trusted_domain"],

        "detection_reasons": json.dumps(
            decision["detection_reasons"]
        )

    })


    if (i + 1) % 500 == 0:

        print(
            f"Processed {i + 1}/{len(test_df)} URLs"
        )


results_df = pd.DataFrame(results)


# Evaluation function

def evaluate(data, prediction_column):

    y = data["label"].to_numpy()

    predictions = data[
        prediction_column
    ].to_numpy()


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


    precision = (
        tp / (tp + fp)
        if tp + fp else 0
    )

    alert_recall = tp / np.sum(y == 1)

    alert_fpr = fp / np.sum(y == 0)


    alert_f1 = (

        2 * precision * alert_recall
        / (precision + alert_recall)

        if precision + alert_recall else 0

    )


    return {

        "Overall Correct Rate":
            float(np.mean(predictions == y)),

        "Decided Accuracy":
            float((tp + tn) / np.sum(decided))
            if decided.any() else None,

        "Coverage":
            float(np.mean(decided)),

        "Precision":
            float(precision),

        "Alert Recall":
            float(alert_recall),

        "Alert FPR":
            float(alert_fpr),

        "Alert F1":
            float(alert_f1),

        "TP": int(tp),

        "TN": int(tn),

        "FP": int(fp),

        "FN": int(fn),

        "Uncertain Legitimate":
            uncertain_legit,

        "Uncertain Phishing":
            uncertain_phish

    }


# Compare ML and Hybrid

approaches = {

    "ML Only": "ml_prediction",

    "Hybrid": "hybrid_prediction"

}


comparison = []

source_comparison = []


for name, column in approaches.items():

    comparison.append({

        "Approach": name,

        **evaluate(results_df, column)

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


# Evaluate underlying ML ranking performance

roc_auc = roc_auc_score(

    results_df["label"],

    results_df["ml_score"]

)

average_precision = average_precision_score(

    results_df["label"],

    results_df["ml_score"]

)


# Collect incorrect and uncertain predictions

failures = results_df[

    results_df["hybrid_prediction"]

    != results_df["label"]

].copy()


# Compare validation and test results

validation_metrics = manifest["validation_metrics"]

test_metrics = comparison_df[

    comparison_df["Approach"] == "Hybrid"

].iloc[0].to_dict()


metric_names = [

    "Overall Correct Rate",

    "Coverage",

    "Precision",

    "Alert Recall",

    "Alert FPR"

]


validation_test = []


for metric in metric_names:

    validation_value = float(
        validation_metrics[metric]
    )

    test_value = float(
        test_metrics[metric]
    )


    validation_test.append({

        "Metric": metric,

        "Validation": validation_value,

        "Test": test_value,

        "Difference": test_value - validation_value

    })


validation_test_df = pd.DataFrame(
    validation_test
)


# Check original performance targets

hybrid_sources = source_df[

    source_df["Approach"] == "Hybrid"

]


worst_source_recall = float(
    hybrid_sources["Alert Recall"].min()
)

worst_source_fpr = float(
    hybrid_sources["Alert FPR"].max()
)


targets = {

    "Overall Recall >= 95%":
        bool(test_metrics["Alert Recall"] >= 0.95),

    "Overall FPR <= 5%":
        bool(test_metrics["Alert FPR"] <= 0.05),

    "Worst Source Recall >= 90%":
        bool(worst_source_recall >= 0.90),

    "Worst Source FPR <= 5%":
        bool(worst_source_fpr <= 0.05)

}


# Save detailed results

results_df.to_csv(

    DATASET_DIR / "final_test_predictions_v3.csv",

    index=False

)

comparison_df.to_csv(

    DATASET_DIR / "final_test_comparison_v3.csv",

    index=False

)

source_df.to_csv(

    DATASET_DIR / "final_test_sources_v3.csv",

    index=False

)

failures.to_csv(

    DATASET_DIR / "final_test_failures_v3.csv",

    index=False

)

validation_test_df.to_csv(

    DATASET_DIR / "validation_vs_test_v3.csv",

    index=False

)


# Create final test report

report = {

    "model_name": manifest["model_name"],

    "model_version": manifest["model_version"],

    "model_sha256": manifest["model_sha256"],

    "threshold": threshold,

    "decision_policy": manifest["decision_policy"],

    "test_samples": len(test_df),

    "unique_test_domains": len(test_domains),

    "test_dataset_sha256":
        calculate_sha256(DATASET_DIR / "test_v3.csv"),

    "underlying_ml_roc_auc": float(roc_auc),

    "underlying_ml_average_precision":
        float(average_precision),

    "overall_results": comparison,

    "source_results": source_comparison,

    "validation_vs_test": validation_test,

    "worst_source_recall": worst_source_recall,

    "worst_source_fpr": worst_source_fpr,

    "performance_targets": targets,

    "evaluated_at": datetime.now(
        timezone.utc
    ).isoformat()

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


# Display results

print("\n===== FINAL HELD-OUT TEST RESULTS =====")

print(
    comparison_df.round(4).to_string(index=False)
)


print("\n===== SOURCE-WISE TEST RESULTS =====")

print(
    source_df.round(4).to_string(index=False)
)


print("\n===== ML RANKING PERFORMANCE =====")

print("ROC-AUC:", round(roc_auc, 4))

print(
    "Average Precision:",
    round(average_precision, 4)
)


print("\n===== VALIDATION VS TEST =====")

print(
    validation_test_df.round(4).to_string(index=False)
)


print("\n===== PERFORMANCE TARGETS =====")

for target, achieved in targets.items():

    print(
        target,
        ":",
        "ACHIEVED" if achieved else "NOT ACHIEVED"
    )


print("\n===== RISK LEVEL DISTRIBUTION =====")

print(
    pd.crosstab(
        results_df["risk_level"],
        results_df["label"]
    )
)


print("\nFinal test report saved:", REPORT_PATH)

print("\nV3 held-out test evaluation completed!")