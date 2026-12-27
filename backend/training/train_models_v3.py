import time
import joblib
import pandas as pd
import sklearn

from pathlib import Path

from sklearn.base import clone

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from sklearn.linear_model import LogisticRegression

from sklearn.ensemble import (
    RandomForestClassifier,
    GradientBoostingClassifier
)

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix
)

from services.feature_pipeline import ADVANCED_FEATURES


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v3"

MODEL_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42


# Load training and validation datasets

train_df = pd.read_csv(
    DATASET_DIR / "train_v3.csv"
)

val_df = pd.read_csv(
    DATASET_DIR / "validation_v3.csv"
)


# Separate metadata from ML features

metadata_columns = [
    "url",
    "domain_group",
    "source",
    "label"
]

X_train = train_df.drop(
    columns=metadata_columns
)

X_val = val_df.drop(
    columns=metadata_columns
)

y_train = train_df["label"]

y_val = val_df["label"]


# Verify feature consistency

assert list(X_train.columns) == list(X_val.columns)

assert not X_train.isna().any().any()

assert not X_val.isna().any().any()

assert not (
    set(train_df["domain_group"])
    & set(val_df["domain_group"])
)


# Define feature configurations

all_features = list(X_train.columns)

baseline_features = [
    feature for feature in all_features
    if feature not in ADVANCED_FEATURES
]

reduced_features = [
    feature for feature in all_features
    if feature not in [
        "uses_https",
        "has_www"
    ]
]

bias_reduced_features = [
    feature for feature in reduced_features
    if feature not in [
        "slash_count",
        "path_length"
    ]
]


feature_sets = {

    "full_baseline": baseline_features,

    "full_enhanced": all_features,

    "reduced_enhanced": reduced_features,

    "bias_reduced_enhanced": bias_reduced_features

}


# Define machine learning algorithms

algorithms = {

    "logistic_regression": Pipeline([

        ("scaler", StandardScaler()),

        ("model", LogisticRegression(
            max_iter=2000,
            random_state=RANDOM_STATE
        ))

    ]),

    "random_forest": RandomForestClassifier(
        n_estimators=150,
        random_state=RANDOM_STATE,
        n_jobs=-1
    ),

    "gradient_boosting": GradientBoostingClassifier(
        n_estimators=100,
        random_state=RANDOM_STATE
    )

}


# Evaluation function

def calculate_metrics(y_true, scores, threshold=0.5):

    predictions = (scores >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_true,
        predictions,
        labels=[0, 1]
    ).ravel()

    return {

        "Accuracy": accuracy_score(
            y_true, predictions
        ),

        "Precision": precision_score(
            y_true, predictions,
            zero_division=0
        ),

        "Recall": recall_score(
            y_true, predictions,
            zero_division=0
        ),

        "F1": f1_score(
            y_true, predictions,
            zero_division=0
        ),

        "ROC-AUC": roc_auc_score(
            y_true, scores
        ),

        "Average Precision": average_precision_score(
            y_true, scores
        ),

        "False Positive Rate": (
            fp / (fp + tn)
            if fp + tn > 0 else 0
        ),

        "False Positives": int(fp),

        "False Negatives": int(fn)

    }


results = []

source_results = []

experiment = 0

total_experiments = (
    len(feature_sets) * len(algorithms)
)


# Train and evaluate all configurations

for feature_name, features in feature_sets.items():

    for algorithm_name, algorithm in algorithms.items():

        experiment += 1

        model_name = (
            f"{feature_name}_{algorithm_name}"
        )

        print(
            f"\n[{experiment}/{total_experiments}] "
            f"Training {model_name}"
        )

        start_time = time.perf_counter()

        model = clone(algorithm)

        model.fit(
            X_train[features],
            y_train
        )

        training_time = (
            time.perf_counter() - start_time
        )


        # Get phishing probability scores

        positive_index = list(
            model.classes_
        ).index(1)

        scores = model.predict_proba(
            X_val[features]
        )[:, positive_index]


        # Overall validation performance

        metrics = calculate_metrics(
            y_val,
            scores
        )

        results.append({

            "Model": model_name,

            "Feature Set": feature_name,

            "Algorithm": algorithm_name,

            "Features": len(features),

            **metrics,

            "Training Time": training_time

        })


        # Evaluate each dataset source separately

        for source in val_df["source"].unique():

            mask = val_df["source"] == source

            source_metrics = calculate_metrics(
                y_val[mask],
                scores[mask.to_numpy()]
            )

            source_results.append({

                "Model": model_name,

                "Source": source,

                **source_metrics

            })


        # Save trained model package

        package = {

            "model": model,

            "model_name": model_name,

            "model_version": "3.0",

            "feature_pipeline_version": "2.0",

            "feature_names": features,

            "threshold": 0.5,

            "positive_class": 1,

            "sklearn_version": sklearn.__version__,

            "validation_metrics": metrics

        }

        joblib.dump(
            package,
            MODEL_DIR / f"{model_name}.joblib"
        )

        print(
            f"Accuracy: {metrics['Accuracy']:.4f}"
        )

        print(
            f"F1: {metrics['F1']:.4f}"
        )

        print(
            "False Positive Rate: "
            f"{metrics['False Positive Rate']:.4f}"
        )

        print(
            f"Training time: {training_time:.2f}s"
        )


# Combine results

results_df = pd.DataFrame(results)

source_df = pd.DataFrame(source_results)


# Sort by validation ROC-AUC

results_df = results_df.sort_values(
    "ROC-AUC",
    ascending=False
)


# Save comparison reports

results_df.to_csv(
    DATASET_DIR / "model_comparison_v3.csv",
    index=False
)

source_df.to_csv(
    DATASET_DIR / "source_comparison_v3.csv",
    index=False
)


# Print overall comparison

print("\n===== V3 VALIDATION PERFORMANCE =====")

print(
    results_df[[
        "Model",
        "Features",
        "Accuracy",
        "Precision",
        "Recall",
        "F1",
        "ROC-AUC",
        "False Positive Rate"
    ]].round(4).to_string(index=False)
)


# Print source-wise comparison

print("\n===== SOURCE-WISE PERFORMANCE =====")

print(
    source_df[[
        "Model",
        "Source",
        "Accuracy",
        "Recall",
        "F1",
        "ROC-AUC",
        "False Positive Rate"
    ]].round(4).to_string(index=False)
)


print("\nTotal models trained:", len(results_df))

print("\nV3 model training completed!")