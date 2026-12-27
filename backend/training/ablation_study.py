import pandas as pd
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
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

baseline = X.drop(columns=advanced_features)

experiments = {
    "A - Baseline": baseline,

    "B - Without HTTPS": baseline.drop(
        columns=["uses_https"]
    ),

    "C - Without WWW": baseline.drop(
        columns=["has_www"]
    ),

    "D - Without HTTPS and WWW": baseline.drop(
        columns=["uses_https", "has_www"]
    ),

    "E - Enhanced without HTTPS and WWW": X.drop(
        columns=["uses_https", "has_www"]
    )
}

splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

train_idx, test_idx = next(
    splitter.split(X, y, groups)
)

results = []

for name, features in experiments.items():

    print(f"\nRunning {name}")

    model = GradientBoostingClassifier(
        n_estimators=100,
        random_state=42
    )

    model.fit(
        features.iloc[train_idx],
        y.iloc[train_idx]
    )

    predictions = model.predict(
        features.iloc[test_idx]
    )

    y_test = y.iloc[test_idx]

    results.append({
        "Experiment": name,
        "Features": features.shape[1],
        "Accuracy": accuracy_score(
            y_test, predictions
        ),
        "Precision": precision_score(
            y_test, predictions, zero_division=0
        ),
        "Recall": recall_score(
            y_test, predictions, zero_division=0
        ),
        "F1": f1_score(
            y_test, predictions, zero_division=0
        )
    })

results_df = pd.DataFrame(results)

results_df.to_csv(
    BASE_DIR / "datasets" / "ablation_results.csv",
    index=False
)

print("\n===== ABLATION STUDY RESULTS =====")
print(results_df.round(4).to_string(index=False))

print("\nAblation study completed!")