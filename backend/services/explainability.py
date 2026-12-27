import shap
import json
import joblib
import hashlib
import numpy as np
import pandas as pd
import sklearn

from pathlib import Path
from functools import lru_cache

from services.feature_pipeline import build_url_features


BASE_DIR = Path(__file__).resolve().parents[1]

FINAL_DIR = BASE_DIR / "models" / "final"

MODEL_PATH = FINAL_DIR / "phishing_v3.joblib"


@lru_cache(maxsize=1)
def load_explainer():

    with open(
        FINAL_DIR / "model_manifest.json",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    model_hash = hashlib.sha256(
        MODEL_PATH.read_bytes()
    ).hexdigest()

    if model_hash != manifest["model_sha256"]:

        raise ValueError("Model integrity check failed")

    for filename, expected_hash in manifest["code_hashes"].items():

        actual_hash = hashlib.sha256(
            (BASE_DIR / filename).read_bytes()
        ).hexdigest()

        if actual_hash != expected_hash:

            raise ValueError(f"Code integrity failed: {filename}")

    package = joblib.load(MODEL_PATH)

    if package["sklearn_version"] != sklearn.__version__:

        raise ValueError("Scikit-learn version mismatch")

    model = package["model"]

    explainer = shap.TreeExplainer(
        model,
        model_output="raw",
        feature_perturbation="tree_path_dependent"
    )

    return package, explainer


def explain_url(url, top_n=5):

    package, explainer = load_explainer()

    model = package["model"]

    feature_names = package["feature_names"]

    extracted = build_url_features(url)

    X = pd.DataFrame(
        [[extracted[name] for name in feature_names]],
        columns=feature_names
    )

    explanation = explainer(X)

    values = np.asarray(
        explanation.values
    ).reshape(-1)

    base_value = float(
        np.asarray(
            explanation.base_values
        ).reshape(-1)[0]
    )

    raw_prediction = float(
        model.decision_function(X)[0]
    )

    reconstructed = base_value + values.sum()

    if not np.isclose(
        reconstructed,
        raw_prediction,
        atol=1e-5
    ):

        raise ValueError("SHAP additivity check failed")

    contributions = []

    for name, value, impact in zip(
        feature_names,
        X.iloc[0],
        values
    ):

        contributions.append({

            "feature": name,

            "feature_value": float(value),

            "shap_value": round(float(impact), 6),

            "direction": (

                "Towards Phishing"
                if impact > 0
                else "Towards Legitimate"
                if impact < 0
                else "Neutral"

            )

        })

    contributions.sort(
        key=lambda item: abs(item["shap_value"]),
        reverse=True
    )

    positive_index = list(model.classes_).index(
        package["positive_class"]
    )

    score = model.predict_proba(X)[0, positive_index]

    return {

        "url": url,

        "model_version": package["model_version"],

        "explanation_method": "TreeSHAP",

        "explanation_scale": "Log-odds",

        "ml_score": round(float(score), 6),

        "base_value": round(base_value, 6),

        "raw_prediction": raw_prediction,

        "additivity_verified": True,

        "top_contributions": contributions[:top_n],

        "all_contributions": contributions

    }