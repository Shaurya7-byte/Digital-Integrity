import numpy as np
import pandas as pd

from pathlib import Path

from services.explainability import load_explainer


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "datasets"


# Load frozen model and SHAP explainer

package, explainer = load_explainer()

model = package["model"]

feature_names = package["feature_names"]

threshold = package["threshold"]


# Load external features and predictions

df = pd.read_csv(
    DATASET_DIR / "compphish_features_v3.csv"
)

predictions = pd.read_csv(
    DATASET_DIR / "compphish_predictions_v3.csv"
)


# Verify alignment

assert len(df) == len(predictions)

assert df["url"].equals(predictions["url"])

assert df["label"].equals(predictions["label"])

assert not df["url"].duplicated().any()


X = df[feature_names]

y = df["label"].to_numpy()

ml_predictions = predictions["ml_prediction"].to_numpy()

hybrid_predictions = predictions["hybrid_prediction"].to_numpy()


assert np.isfinite(X.to_numpy(dtype=float)).all()


# Verify saved predictions

positive_index = list(model.classes_).index(
    package["positive_class"]
)

scores = model.predict_proba(X)[:, positive_index]

assert np.allclose(
    scores,
    predictions["ml_score"].to_numpy()
)

assert np.array_equal(
    (scores >= threshold).astype(int),
    ml_predictions
)


print("Model and dataset alignment verified.")

print("Samples:", len(X))

print("Features:", len(feature_names))


# Calculate SHAP values in batches

BATCH_SIZE = 500

all_values = []


for start in range(0, len(X), BATCH_SIZE):

    end = min(start + BATCH_SIZE, len(X))

    batch = X.iloc[start:end]

    explanation = explainer(batch)

    values = np.asarray(explanation.values)

    base_values = np.asarray(
        explanation.base_values
    ).reshape(-1)

    raw_predictions = model.decision_function(batch)

    assert values.shape == (
        len(batch),
        len(feature_names)
    )

    reconstructed = (
        base_values + values.sum(axis=1)
    )

    assert np.allclose(
        reconstructed,
        raw_predictions,
        atol=1e-5
    )

    all_values.append(values)

    print(f"SHAP processed {end}/{len(X)}")


shap_values = np.vstack(all_values)

print("\nAll SHAP additivity checks passed.")


# Global feature importance

importance = pd.DataFrame({

    "Feature": feature_names,

    "Mean Absolute SHAP":
        np.abs(shap_values).mean(axis=0),

    "Mean Signed SHAP":
        shap_values.mean(axis=0)

})


importance = importance.sort_values(

    "Mean Absolute SHAP",

    ascending=False

).reset_index(drop=True)


importance["Rank"] = importance.index + 1

importance["Importance Share"] = (

    importance["Mean Absolute SHAP"]
    / importance["Mean Absolute SHAP"].sum()

)


importance.to_csv(

    DATASET_DIR / "shap_global_importance_v3.csv",

    index=False

)


# Define prediction groups

groups = {

    "True Positive":
        (y == 1) & (ml_predictions == 1),

    "True Negative":
        (y == 0) & (ml_predictions == 0),

    "False Positive":
        (y == 0) & (ml_predictions == 1),

    "False Negative":
        (y == 1) & (ml_predictions == 0)

}


group_records = []


for group_name, mask in groups.items():

    count = int(mask.sum())

    print(f"\n{group_name}: {count}")

    if count == 0:

        continue

    group_shap = shap_values[mask]

    mean_absolute = np.abs(group_shap).mean(axis=0)

    mean_signed = group_shap.mean(axis=0)

    feature_means = X.loc[mask].mean()


    for i, feature in enumerate(feature_names):

        group_records.append({

            "Group": group_name,

            "Samples": count,

            "Feature": feature,

            "Mean Feature Value":
                float(feature_means[feature]),

            "Mean Absolute SHAP":
                float(mean_absolute[i]),

            "Mean Signed SHAP":
                float(mean_signed[i])

        })


group_df = pd.DataFrame(group_records)


group_df.to_csv(

    DATASET_DIR / "shap_failure_analysis_v3.csv",

    index=False

)


# Identify dominant features in ML errors

error_mask = ml_predictions != y

error_indices = np.flatnonzero(error_mask)

error_records = []


for index in error_indices:

    values = shap_values[index]

    top_index = int(
        np.argmax(np.abs(values))
    )

    error_records.append({

        "URL": df.iloc[index]["url"],

        "Actual Label": int(y[index]),

        "ML Prediction":
            int(ml_predictions[index]),

        "ML Score": float(scores[index]),

        "Dominant Feature":
            feature_names[top_index],

        "Dominant SHAP":
            float(values[top_index])

    })


error_df = pd.DataFrame(error_records)


error_df.to_csv(

    DATASET_DIR / "shap_error_details_v3.csv",

    index=False

)


# Analyze incorrect hybrid overrides

override_mask = (

    (y == 0)

    & (ml_predictions == 0)

    & (hybrid_predictions == 1)

)


overrides = predictions.loc[override_mask].copy()


overrides.to_csv(

    DATASET_DIR / "hybrid_false_overrides_v3.csv",

    index=False

)


# Save all SHAP values

shap_df = pd.DataFrame(

    shap_values,

    columns=feature_names

)


shap_df.insert(0, "label", y)

shap_df.insert(0, "url", df["url"])


shap_df.to_csv(

    DATASET_DIR / "shap_values_compphish_v3.csv",

    index=False

)


# Display results

print("\n===== GLOBAL TOP 15 FEATURES =====")

print(
    importance.head(15).round(4).to_string(index=False)
)


print("\n===== TOP FALSE POSITIVE DRIVERS =====")

fp = group_df[
    group_df["Group"] == "False Positive"
]

print(

    fp.sort_values(

        "Mean Signed SHAP",

        ascending=False

    ).head(10).round(4).to_string(index=False)

)


print("\n===== TOP FALSE NEGATIVE DRIVERS =====")

fn = group_df[
    group_df["Group"] == "False Negative"
]

print(

    fn.sort_values(

        "Mean Signed SHAP",

        ascending=True

    ).head(10).round(4).to_string(index=False)

)


print("\n===== DOMINANT FEATURES IN ML ERRORS =====")

print(
    error_df["Dominant Feature"].value_counts().head(10)
)


print("\n===== INCORRECT HYBRID OVERRIDES =====")

print("Total:", len(overrides))


print("\n===== FEATURE DEPENDENCY =====")

for selected_features in [

    ["has_www", "uses_https"],

    ["has_www", "uses_https", "path_length", "slash_count"],

    [
        "brand_similarity",
        "is_trusted_domain",
        "has_homoglyph_match",
        "has_misleading_subdomain",
        "potential_brand_impersonation",
        "has_brand_token_match"
    ]

]:

    share = importance.loc[

        importance["Feature"].isin(selected_features),

        "Importance Share"

    ].sum()

    print(
        selected_features,
        f": {share * 100:.2f}%"
    )


print("\nGlobal SHAP analysis completed!")