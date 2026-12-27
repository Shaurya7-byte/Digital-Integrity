import pandas as pd
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold
from sklearn.ensemble import GradientBoostingClassifier

from services.url_features import extract_url_features
from services.domain_analysis import analyze_domain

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

feature_sets = {
    "Baseline": baseline,

    "Enhanced": X,

    "Reduced Baseline": baseline.drop(
        columns=["uses_https", "has_www"]
    ),

    "Reduced Enhanced": X.drop(
        columns=["uses_https", "has_www"]
    )
}

splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

train_idx, _ = next(
    splitter.split(X, y, groups)
)

models = {}

for name, features in feature_sets.items():

    print(f"Training {name}...")

    model = GradientBoostingClassifier(
        n_estimators=100,
        random_state=42
    )

    model.fit(
        features.iloc[train_idx],
        y.iloc[train_idx]
    )

    models[name] = model


# Controlled URL test cases
test_cases = [
    ("https://www.google.com", 0, "Official domain"),
    ("https://google.com", 0, "Without WWW"),
    ("https://accounts.google.com", 0, "Official login"),
    ("https://github.com/login", 0, "Login keyword"),
    ("https://www.amazon.in", 0, "Official domain"),
    ("https://www.microsoft.com", 0, "Official domain"),
    ("https://www.paypal.com", 0, "Official domain"),
    ("https://support.apple.com", 0, "Support subdomain"),

    ("https://g00gle.example", 1, "Character substitution"),
    ("https://paypa1.example", 1, "Character substitution"),
    ("https://gооgle.example", 1, "Unicode homoglyph"),
    ("https://google.login.example", 1, "Misleading subdomain"),
    ("https://paypal.verify.example", 1, "Misleading subdomain"),
    ("https://secure-account.example", 1, "Suspicious keywords"),
    ("https://www.google-verify.example", 1, "Brand impersonation"),
    ("https://192.0.2.10/login", 1, "IP-based URL")
]

results = []

for url, expected, category in test_cases:

    features = extract_url_features(url)
    domain = analyze_domain(url)

    for feature in advanced_features:
        features[feature] = float(domain[feature])

    feature_df = pd.DataFrame([features])

    for name, model in models.items():

        model_input = feature_df[
            list(feature_sets[name].columns)
        ]

        prediction = int(
            model.predict(model_input)[0]
        )

        phishing_index = list(
            model.classes_
        ).index(1)

        score = model.predict_proba(
            model_input
        )[0][phishing_index]

        results.append({
            "URL": url,
            "Category": category,
            "Model": name,
            "Expected": expected,
            "Prediction": prediction,
            "Phishing Score": round(score, 4),
            "Correct": prediction == expected
        })

results_df = pd.DataFrame(results)

results_df.to_csv(
    BASE_DIR / "datasets" / "robustness_results.csv",
    index=False
)

print("\n===== ROBUSTNESS TEST RESULTS =====")

print(
    results_df.pivot(
        index="URL",
        columns="Model",
        values="Prediction"
    ).to_string()
)

print("\n===== MODEL COMPARISON =====")

summary = results_df.groupby("Model").agg(
    Correct=("Correct", "sum"),
    Total=("Correct", "count")
)

summary["Pass Rate (%)"] = (
    summary["Correct"] / summary["Total"] * 100
)

print(summary.round(2))

print("\n===== FAILED TEST CASES =====")

print(
    results_df[~results_df["Correct"]][
        ["URL", "Category", "Model", "Expected", "Prediction"]
    ].to_string(index=False)
)

print("\nRobustness testing completed!")