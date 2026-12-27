import pandas as pd
import numpy as np
import joblib
import sklearn

from pathlib import Path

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
    confusion_matrix,
    balanced_accuracy_score
)

from services.feature_pipeline import ADVANCED_FEATURES


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"

MODEL_DIR = BASE_DIR / "models" / "v4"

MODEL_DIR.mkdir(parents=True, exist_ok=True)


# Load development datasets

train = pd.read_csv(DATASET_DIR / "train_v3.csv")

validation = pd.read_csv(DATASET_DIR / "validation_v3.csv")

external = pd.read_csv(
    DATASET_DIR / "compphish_features_v3.csv"
)


# Verify domain separation

assert not set(train["domain_group"]).intersection(
    validation["domain_group"]
)

assert not set(train["domain_group"]).intersection(
    external["domain_group"]
)

assert not set(validation["domain_group"]).intersection(
    external["domain_group"]
)


metadata = [
    "url",
    "domain_group",
    "source",
    "label"
]

all_features = [
    column for column in train.columns
    if column not in metadata
]

assert len(all_features) == 36


# Define controlled feature experiments

bias_features = [
    "has_www",
    "uses_https",
    "path_length",
    "slash_count"
]


configurations = {

    "full_enhanced": [],

    "without_www": [
        "has_www"
    ],

    "without_www_https": [
        "has_www",
        "uses_https"
    ],

    "bias_reduced_enhanced":
        bias_features,

    "bias_reduced_baseline":
        bias_features + ADVANCED_FEATURES

}


# Define evaluation function

def evaluate(y, scores, threshold=0.5):

    predictions = (scores >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y,
        predictions,
        labels=[0, 1]
    ).ravel()

    return {

        "Accuracy":
            accuracy_score(y, predictions),

        "Balanced Accuracy":
            balanced_accuracy_score(y, predictions),

        "Precision":
            precision_score(
                y, predictions, zero_division=0
            ),

        "Recall":
            recall_score(y, predictions),

        "F1":
            f1_score(y, predictions),

        "ROC-AUC":
            roc_auc_score(y, scores),

        "Average Precision":
            average_precision_score(y, scores),

        "FPR":
            fp / (fp + tn),

        "FP": int(fp),

        "FN": int(fn)

    }


records = []

source_records = []


# Train candidate models

for config_name, removed_features in configurations.items():

    feature_names = [

        feature for feature in all_features

        if feature not in removed_features

    ]


    X_train = train[feature_names]

    y_train = train["label"]

    assert np.isfinite(
        X_train.to_numpy(dtype=float)
    ).all()


    algorithms = {

        "random_forest": RandomForestClassifier(
            n_estimators=150,
            random_state=42,
            n_jobs=-1
        ),

        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=100,
            random_state=42
        )

    }


    for algorithm_name, model in algorithms.items():

        model_name = (
            f"{config_name}_{algorithm_name}"
        )

        print("\n" + "=" * 60)

        print("Training:", model_name)

        print("Features:", len(feature_names))


        model.fit(X_train, y_train)


        positive_index = list(
            model.classes_
        ).index(1)


        # Evaluate validation and diagnostic data

        evaluation_sets = {

            "Validation": validation,

            "CompPhish Diagnostic": external

        }


        for dataset_name, data in evaluation_sets.items():

            X = data[feature_names]

            y = data["label"]

            assert np.isfinite(
                X.to_numpy(dtype=float)
            ).all()


            scores = model.predict_proba(
                X
            )[:, positive_index]


            metrics = evaluate(
                y, scores, threshold=0.5
            )


            records.append({

                "Model": model_name,

                "Dataset": dataset_name,

                "Features": len(feature_names),

                "Threshold": 0.5,

                **metrics

            })


            print(

                dataset_name,

                "| Accuracy:",
                round(metrics["Accuracy"], 4),

                "| Recall:",
                round(metrics["Recall"], 4),

                "| FPR:",
                round(metrics["FPR"], 4),

                "| ROC-AUC:",
                round(metrics["ROC-AUC"], 4)

            )


            # Source-wise evaluation

            for source in data["source"].unique():

                mask = (
                    data["source"] == source
                ).to_numpy()

                source_y = y.to_numpy()[mask]

                if len(np.unique(source_y)) != 2:

                    continue


                source_metrics = evaluate(
                    source_y,
                    scores[mask]
                )


                source_records.append({

                    "Model": model_name,

                    "Dataset": dataset_name,

                    "Source": source,

                    "Samples": int(mask.sum()),

                    **source_metrics

                })


        # Save candidate model

        package = {

            "model": model,

            "model_name": model_name,

            "model_version": "4.0-candidate",

            "feature_pipeline_version": "2.0",

            "feature_names": feature_names,

            "removed_features": removed_features,

            "positive_class": 1,

            "threshold": 0.5,

            "sklearn_version": sklearn.__version__,

            "frozen": False

        }


        joblib.dump(

            package,

            MODEL_DIR / f"{model_name}.joblib"

        )


# Save experimental results

results = pd.DataFrame(records)

results.to_csv(

    DATASET_DIR / "model_comparison_v4.csv",

    index=False

)


pd.DataFrame(source_records).to_csv(

    DATASET_DIR / "source_comparison_v4.csv",

    index=False

)


# Display comparison

display_columns = [

    "Model",

    "Features",

    "Accuracy",

    "Balanced Accuracy",

    "Precision",

    "Recall",

    "F1",

    "ROC-AUC",

    "FPR"

]


for dataset_name in results["Dataset"].unique():

    subset = results[
        results["Dataset"] == dataset_name
    ]

    subset = subset.sort_values(
        "ROC-AUC",
        ascending=False
    )

    print(f"\n===== {dataset_name.upper()} =====")

    print(

        subset[display_columns]
        .round(4)
        .to_string(index=False)

    )


print("\nV4 candidate experiments completed!")