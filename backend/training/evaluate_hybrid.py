import pandas as pd

from pathlib import Path

from services.prediction_service import predict_url


BASE_DIR = Path(__file__).resolve().parents[1]


test_cases = [
    ("https://www.google.com", 0),
    ("https://google.com", 0),
    ("https://accounts.google.com", 0),
    ("https://github.com/login", 0),
    ("https://www.amazon.in", 0),
    ("https://www.microsoft.com", 0),
    ("https://www.paypal.com", 0),
    ("https://support.apple.com", 0),

    ("https://g00gle.example", 1),
    ("https://paypa1.example", 1),
    ("https://gооgle.example", 1),
    ("https://google.login.example", 1),
    ("https://paypal.verify.example", 1),
    ("https://secure-account.example", 1),
    ("https://www.google-verify.example", 1),
    ("https://192.0.2.10/login", 1)
]


model_names = [
    "baseline",
    "enhanced",
    "reduced_baseline",
    "reduced_enhanced"
]


results = []


for model_name in model_names:

    print(f"\nEvaluating {model_name}...")

    for url, expected in test_cases:

        result = predict_url(
            url,
            model_name=model_name
        )

        prediction = result["prediction"]

        ml_prediction = int(
            prediction["ml_prediction"] == "Phishing"
        )

        risk_level = prediction["risk_level"]

        # Keep uncertain predictions separate

        if risk_level == "UNCERTAIN":

            hybrid_prediction = None

        elif risk_level in ["HIGH", "MEDIUM"]:

            hybrid_prediction = 1

        else:

            hybrid_prediction = 0

        results.append({
            "URL": url,
            "Model": model_name,
            "Expected": expected,
            "ML Score": prediction["ml_score"],
            "ML Prediction": ml_prediction,
            "Hybrid Prediction": hybrid_prediction,
            "Hybrid Verdict": prediction["verdict"],
            "ML Correct": ml_prediction == expected,
            "Hybrid Correct": (
                hybrid_prediction == expected
                if hybrid_prediction is not None
                else None
            )
        })


results_df = pd.DataFrame(results)


print("\n===== DETAILED HYBRID RESULTS =====")

print(
    results_df[
        [
            "URL",
            "Model",
            "Expected",
            "ML Prediction",
            "Hybrid Verdict"
        ]
    ].to_string(index=False)
)


summary = []


for model_name in model_names:

    data = results_df[
        results_df["Model"] == model_name
    ]

    decided = data[
        data["Hybrid Prediction"].notna()
    ]

    uncertain = data[
        data["Hybrid Prediction"].isna()
    ]

    ml_fp = (
        (data["Expected"] == 0)
        & (data["ML Prediction"] == 1)
    ).sum()

    ml_fn = (
        (data["Expected"] == 1)
        & (data["ML Prediction"] == 0)
    ).sum()

    hybrid_fp = (
        (decided["Expected"] == 0)
        & (decided["Hybrid Prediction"] == 1)
    ).sum()

    hybrid_fn = (
        (decided["Expected"] == 1)
        & (decided["Hybrid Prediction"] == 0)
    ).sum()

    hybrid_correct = (
        decided["Expected"]
        == decided["Hybrid Prediction"]
    ).sum()

    summary.append({
        "Model": model_name,

        "ML Accuracy (%)":
            data["ML Correct"].mean() * 100,

        "Hybrid Decided Accuracy (%)":
            hybrid_correct / len(decided) * 100
            if len(decided) else float("nan"),

        "Hybrid Coverage (%)":
            len(decided) / len(data) * 100,

        "Hybrid Overall Correct (%)":
            hybrid_correct / len(data) * 100,

        "ML FP": ml_fp,
        "ML FN": ml_fn,
        "Hybrid FP": hybrid_fp,
        "Hybrid FN": hybrid_fn,

        "Uncertain": len(uncertain),

        "Uncertain Legitimate":
            (uncertain["Expected"] == 0).sum(),

        "Uncertain Suspicious":
            (uncertain["Expected"] == 1).sum()
    })


summary_df = pd.DataFrame(summary)


print("\n===== ML VS HYBRID COMPARISON =====")

print(
    summary_df.round(2).to_string(index=False)
)


results_df.to_csv(
    BASE_DIR / "datasets" / "hybrid_results.csv",
    index=False
)

summary_df.to_csv(
    BASE_DIR / "datasets" / "hybrid_comparison.csv",
    index=False
)


print("\nHybrid evaluation completed!")