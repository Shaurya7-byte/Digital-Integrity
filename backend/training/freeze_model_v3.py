import json
import joblib
import hashlib
import sklearn
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v3"

FINAL_DIR = BASE_DIR / "models" / "final"

FINAL_DIR.mkdir(parents=True, exist_ok=True)


# Load selected configuration

selection = pd.read_csv(
    DATASET_DIR / "selected_model_v3.csv"
).iloc[0]

model_name = selection["Model"]

threshold = float(selection["Threshold"])


# Load selected trained model

package = joblib.load(
    MODEL_DIR / f"{model_name}.joblib"
)


# Verify compatibility

assert package["model_version"] == "3.0"

assert package["feature_pipeline_version"] == "2.0"

assert package["sklearn_version"] == sklearn.__version__

assert len(package["feature_names"]) == 36

assert package["positive_class"] == 1

assert model_name == "full_enhanced_gradient_boosting"

assert threshold == 0.59


# Load hybrid validation results

comparison = pd.read_csv(
    DATASET_DIR / "hybrid_comparison_v3.csv"
)

hybrid_metrics = comparison[
    comparison["Approach"] == "Hybrid"
].iloc[0].to_dict()


# File integrity verification

def calculate_sha256(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(65536), b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# Track feature extraction and decision logic

tracked_files = [

    "services/url_features.py",

    "services/domain_analysis.py",

    "services/feature_pipeline.py",

    "services/hybrid_engine.py"

]


code_hashes = {

    name: calculate_sha256(BASE_DIR / name)

    for name in tracked_files

}


# Prevent accidental overwrite

model_path = FINAL_DIR / "phishing_v3.joblib"

manifest_path = FINAL_DIR / "model_manifest.json"


if model_path.exists() or manifest_path.exists():

    raise FileExistsError(
        "Frozen model already exists. "
        "Do not overwrite the frozen version."
    )


# Update final model metadata

package["threshold"] = threshold

package["decision_policy"] = "hybrid_v1"

package["frozen"] = True

package["frozen_at"] = datetime.now(
    timezone.utc
).isoformat()

package["code_hashes"] = code_hashes


# Save frozen model

joblib.dump(package, model_path)


# Create model manifest

manifest = {

    "model_name": model_name,

    "model_version": "3.0",

    "feature_pipeline_version": "2.0",

    "decision_policy": "hybrid_v1",

    "threshold": threshold,

    "feature_count": len(
        package["feature_names"]
    ),

    "feature_names": package["feature_names"],

    "positive_class": 1,

    "sklearn_version": sklearn.__version__,

    "training_samples": 22375,

    "validation_samples": 4779,

    "reserved_test_samples": 4846,

    "validation_metrics": hybrid_metrics,

    "original_worst_source_fpr_target": 0.05,

    "original_target_achieved": False,

    "frozen_at": package["frozen_at"],

    "model_sha256": calculate_sha256(
        model_path
    ),

    "code_hashes": code_hashes,

    "test_evaluation_completed": False

}


# Save manifest

with open(
    manifest_path, "w", encoding="utf-8"
) as file:

    json.dump(
        manifest,
        file,
        indent=4,
        allow_nan=False
    )


# Display final configuration

print("\n===== FINAL FROZEN MODEL =====")

print("Model:", model_name)

print("Version:", manifest["model_version"])

print("Features:", manifest["feature_count"])

print("Threshold:", threshold)

print("Decision Policy:", manifest["decision_policy"])

print("Frozen At:", manifest["frozen_at"])

print("Model SHA256:", manifest["model_sha256"])

print("\nModel saved:", model_path)

print("Manifest saved:", manifest_path)

print("\nV3 model freezing completed!")