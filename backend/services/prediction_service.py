import joblib
import pandas as pd
import sklearn

from pathlib import Path
from functools import lru_cache

from services.feature_pipeline import build_url_features
from services.domain_analysis import analyze_domain
from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_DIR = BASE_DIR / "models"


AVAILABLE_MODELS = {
    "baseline": "baseline_v2.joblib",
    "enhanced": "enhanced_v2.joblib",
    "reduced_baseline": "reduced_baseline_v2.joblib",
    "reduced_enhanced": "reduced_enhanced_v2.joblib"
}


@lru_cache(maxsize=4)
def load_model(model_name):

    if model_name not in AVAILABLE_MODELS:
        raise ValueError("Unknown model configuration")

    model_path = MODEL_DIR / AVAILABLE_MODELS[model_name]

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model not found: {model_path.name}"
        )

    package = joblib.load(model_path)

    if package["feature_pipeline_version"] != "2.0":
        raise ValueError("Feature pipeline version mismatch")

    if package["sklearn_version"] != sklearn.__version__:
        raise ValueError("Scikit-learn version mismatch")

    return package


def predict_url(url, model_name="enhanced"):

    package = load_model(model_name)

    model = package["model"]

    feature_names = package["feature_names"]

    features = build_url_features(url)

    missing_features = [
        name for name in feature_names
        if name not in features
    ]

    if missing_features:
        raise ValueError(
            f"Missing features: {missing_features}"
        )

    model_input = pd.DataFrame(
        [[features[name] for name in feature_names]],
        columns=feature_names
    )

    positive_class = package["positive_class"]

    phishing_index = list(
        model.classes_
    ).index(positive_class)

    ml_score = float(
        model.predict_proba(model_input)[0][phishing_index]
    )

    domain_result = analyze_domain(url)

    hybrid_result = make_hybrid_decision(
        ml_score=ml_score,
        domain_analysis=domain_result,
        threshold=package["threshold"]
    )

    return {
        "submitted_url": url,

        "model_details": {
            "name": package["model_name"],
            "version": package["model_version"],
            "features_used": len(feature_names),
            "threshold": package["threshold"]
        },

        "domain_analysis": domain_result,

        "prediction": hybrid_result
    }