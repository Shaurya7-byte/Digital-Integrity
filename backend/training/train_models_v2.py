import pandas as pd
import joblib
import sklearn

from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold
from sklearn.ensemble import GradientBoostingClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score
)

from services.feature_pipeline import ADVANCED_FEATURES


BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_DIR = BASE_DIR / "models"

MODEL_DIR.mkdir(exist_ok=True)


# Load V2 dataset

df = pd.read_csv(
    BASE_DIR / "datasets" / "url_features_v2.csv"
)

X = df.drop(columns=["label", "domain_group"])

y = df["label"]

groups = df["domain_group"]


# Define feature configurations

baseline = X.drop(columns=ADVANCED_FEATURES)

feature_sets = {
    "baseline": baseline,

    "enhanced": X,

    "reduced_baseline": baseline.drop(
        columns=["uses_https", "has_www"]
    ),

    "reduced_enhanced": X.drop(
        columns=["uses_https", "has_www"]
    )
}


# Domain-aware dataset splitting

splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

train_idx, test_idx = next(
    splitter.split(X, y, groups)
)

assert set(groups.iloc[train_idx]).isdisjoint(
    set(groups.iloc[test_idx])
)

print("Training samples:", len(train_idx))
print("Evaluation samples:", len(test_idx))


results = []


# Train and save models

for name, features in feature_sets.items():

    print(f"\nTraining {name}...")

    X_train = features.iloc[train_idx]
    X_test = features.iloc[test_idx]

    y_train = y.iloc[train_idx]
    y_test = y.iloc[test_idx]

    model = GradientBoostingClassifier(
        n_estimators=100,
        random_state=42
    )

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    phishing_index = list(
        model.classes_
    ).index(1)

    scores = model.predict_proba(
        X_test
    )[:, phishing_index]

    metrics = {
        "Model": name,
        "Features": features.shape[1],

        "Accuracy": accuracy_score(
            y_test, predictions
        ),

        "Precision": precision_score(
            y_test, predictions,
            zero_division=0
        ),

        "Recall": recall_score(
            y_test, predictions,
            zero_division=0
        ),

        "F1": f1_score(
            y_test, predictions,
            zero_division=0
        ),

        "ROC-AUC": roc_auc_score(
            y_test, scores
        ),

        "Average Precision": average_precision_score(
            y_test, scores
        )
    }

    results.append(metrics)


    # Package model with metadata

    model_package = {
        "model": model,
        "model_name": name,
        "model_version": "2.0",
        "feature_pipeline_version": "2.0",
        "feature_names": list(features.columns),
        "threshold": 0.5,
        "positive_class": 1,
        "sklearn_version": sklearn.__version__,
        "evaluation_metrics": metrics
    }

    model_path = MODEL_DIR / f"{name}_v2.joblib"

    joblib.dump(
        model_package,
        model_path
    )

    print("Model saved:", model_path.name)


# Save evaluation results

results_df = pd.DataFrame(results)

results_df.to_csv(
    BASE_DIR / "datasets" / "model_comparison_v2.csv",
    index=False
)

print("\n===== MODEL V2 COMPARISON =====")

print(
    results_df.round(4).to_string(index=False)
)

print("\nAll models trained and saved successfully!")