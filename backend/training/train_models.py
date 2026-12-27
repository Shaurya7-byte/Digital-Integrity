import pandas as pd
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold
from sklearn.ensemble import (
    RandomForestClassifier,
    GradientBoostingClassifier
)
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.base import clone

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score
)

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "datasets" / "url_features.csv"
)

advanced_features = [
    "brand_similarity",
    "is_trusted_domain",
    "has_homoglyph_match",
    "has_misleading_subdomain",
    "potential_brand_impersonation"
]

X = df.drop(columns=["label", "domain_group"])
y = df["label"]
groups = df["domain_group"]

feature_sets = {
    "Baseline": X.drop(columns=advanced_features),
    "Enhanced": X
}

# Domain-separated 80:20 approximate split
splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

train_idx, test_idx = next(
    splitter.split(X, y, groups)
)

assert not (
    set(groups.iloc[train_idx])
    & set(groups.iloc[test_idx])
)

print("Training samples:", len(train_idx))
print("Testing samples:", len(test_idx))

models = {
    "Logistic Regression": Pipeline([
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(
            max_iter=2000,
            random_state=42
        ))
    ]),

    "Random Forest": RandomForestClassifier(
        n_estimators=150,
        random_state=42,
        n_jobs=-1
    ),

    "Gradient Boosting": GradientBoostingClassifier(
        n_estimators=100,
        random_state=42
    )
}

results = []

for feature_name, features in feature_sets.items():

    X_train = features.iloc[train_idx]
    X_test = features.iloc[test_idx]

    y_train = y.iloc[train_idx]
    y_test = y.iloc[test_idx]

    for model_name, model in models.items():

        print(f"\nTraining {feature_name} - {model_name}")

        trained_model = clone(model)
        trained_model.fit(X_train, y_train)

        predictions = trained_model.predict(X_test)

        phishing_index = list(
            trained_model.classes_
        ).index(1)

        probabilities = trained_model.predict_proba(
            X_test
        )[:, phishing_index]

        result = {
            "Feature Set": feature_name,
            "Model": model_name,
            "Accuracy": accuracy_score(y_test, predictions),
            "Precision": precision_score(
                y_test, predictions, zero_division=0
            ),
            "Recall": recall_score(
                y_test, predictions, zero_division=0
            ),
            "F1": f1_score(
                y_test, predictions, zero_division=0
            ),
            "ROC-AUC": roc_auc_score(
                y_test, probabilities
            ),
            "Average Precision": average_precision_score(
                y_test, probabilities
            )
        }

        results.append(result)

        print("Accuracy:", round(result["Accuracy"], 4))
        print("F1 Score:", round(result["F1"], 4))

results_df = pd.DataFrame(results)

results_df.to_csv(
    BASE_DIR / "datasets" / "model_comparison.csv",
    index=False
)

print("\nFINAL MODEL COMPARISON")
print(results_df.round(4).to_string(index=False))

print("\nTraining completed successfully!")