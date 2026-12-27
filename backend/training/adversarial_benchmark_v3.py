import json
import hashlib
import joblib
import pandas as pd

from pathlib import Path

from services.feature_pipeline import build_url_features
from services.domain_analysis import analyze_domain
from services.hybrid_engine import make_hybrid_decision


BASE_DIR = Path(__file__).resolve().parents[1]

FINAL_DIR = BASE_DIR / "models" / "final"

DATASET_DIR = BASE_DIR / "datasets"

MODEL_PATH = FINAL_DIR / "phishing_v3.joblib"


# Load frozen manifest

with open(
    FINAL_DIR / "model_manifest.json",
    encoding="utf-8"
) as file:

    manifest = json.load(file)


# Verify frozen files

def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


assert sha256(MODEL_PATH) == manifest["model_sha256"]


for filename, expected_hash in manifest["code_hashes"].items():

    assert sha256(
        BASE_DIR / filename
    ) == expected_hash, filename


# Load frozen model

package = joblib.load(MODEL_PATH)

model = package["model"]

features = package["feature_names"]

threshold = package["threshold"]

positive_index = list(
    model.classes_
).index(package["positive_class"])


# Generate encoded Unicode hostname

unicode_domain = "g\u043e\u043egle"

punycode_domain = unicode_domain.encode(
    "idna"
).decode("ascii")


# Benchmark cases
# 0 = expected low-risk control
# 1 = expected suspicious-pattern alert
# These are scenario expectations,
# not verified real-world phishing labels.

cases = {

    "Character Substitution": (1, [

        "https://g00gle.example",
        "https://paypa1.example",
        "https://micr0soft.example",
        "https://netf1ix.example",
        "https://app1e.example"

    ]),

    "Unicode Homoglyph": (1, [

        "https://g\u043e\u043egle.example",
        "https://p\u0430ypal.example",
        "https://\u0430pple.example",
        "https://micr\u043esoft.example",
        "https://f\u0430cebook.example"

    ]),

    "Typographical Similarity": (1, [

        "https://gooogle.example",
        "https://paypall.example",
        "https://amazonn.example",
        "https://netflx.example",
        "https://microsft.example"

    ]),

    "Misleading Subdomain": (1, [

        "https://google.login.example",
        "https://paypal.secure.example",
        "https://amazon.verify.example",
        "https://apple.account.example",
        "https://microsoft.support.example"

    ]),

    "Brand Token": (1, [

        "https://google-verify.example",
        "https://paypal-account.example",
        "https://amazon-login.example",
        "https://apple-support.example",
        "https://netflix-update.example"

    ]),

    "Punycode": (1, [

        f"https://{punycode_domain}.example",
        f"https://{punycode_domain}.example/login"

    ]),

    "Userinfo Deception": (1, [

        "https://google.com@unknown.example/login",
        "https://paypal.com@unknown.example/verify",
        "https://amazon.in@unknown.example/account",
        "https://apple.com@unknown.example/support",
        "https://microsoft.com@unknown.example"

    ]),

    "IP Based": (1, [

        "http://192.0.2.10/login",
        "https://192.0.2.20/verify",
        "http://198.51.100.10/account",
        "https://203.0.113.10/password",
        "http://192.0.2.30/secure"

    ]),

    "Official Domains": (0, [

        "https://google.com",
        "https://www.google.com",
        "https://www.amazon.in",
        "https://www.paypal.com",
        "https://www.microsoft.com",
        "https://www.apple.com",
        "https://www.netflix.com",
        "https://github.com",
        "https://www.instagram.com",
        "https://www.whatsapp.com"

    ]),

    "Official Login and Support": (0, [

        "https://accounts.google.com",
        "https://support.apple.com",
        "https://github.com/login",
        "https://www.paypal.com/signin",
        "https://support.microsoft.com",
        "https://www.amazon.in/gp/help/customer/display.html",
        "https://www.netflix.com/login",
        "https://www.instagram.com/accounts/login/",
        "https://www.facebook.com/login/",
        "https://web.whatsapp.com"

    ]),

    "Non-brand Controls": (0, [

        "https://example.com",
        "https://example.org/about",
        "https://www.example.net",
        "https://example.com/contact",
        "https://example.org/products?id=123"

    ])

}


results = []


# Evaluate all benchmark cases

for category, (expected, urls) in cases.items():

    for url in urls:

        extracted = build_url_features(url)

        X = pd.DataFrame(
            [extracted],
            columns=features
        )

        score = float(
            model.predict_proba(X)[0, positive_index]
        )

        ml_prediction = int(
            score >= threshold
        )

        domain = analyze_domain(url)

        decision = make_hybrid_decision(

            ml_score=score,

            domain_analysis=domain,

            threshold=threshold

        )

        risk = decision["risk_level"]

        if risk in ["HIGH", "MEDIUM"]:

            hybrid_prediction = 1

        elif risk == "LOW":

            hybrid_prediction = 0

        elif risk == "UNCERTAIN":

            hybrid_prediction = -1

        else:

            raise ValueError(risk)


        results.append({

            "Category": category,

            "URL": url,

            "Expected": expected,

            "ML Score": score,

            "ML Prediction": ml_prediction,

            "Hybrid Prediction": hybrid_prediction,

            "Risk Level": risk,

            "Brand Impersonation":
                domain["potential_brand_impersonation"],

            "Trusted Domain":
                domain["is_trusted_domain"],

            "ML Expected Match":
                int(ml_prediction == expected),

            "Hybrid Expected Match":
                int(hybrid_prediction == expected),

            "Reasons": json.dumps(
                decision["detection_reasons"]
            )

        })


df = pd.DataFrame(results)


# Category-wise summary

summary = df.groupby("Category").agg(

    Cases=("URL", "count"),

    ML_Matches=("ML Expected Match", "sum"),

    Hybrid_Matches=("Hybrid Expected Match", "sum"),

    Uncertain=(

        "Hybrid Prediction",

        lambda x: (x == -1).sum()

    )

).reset_index()


summary["ML Match Rate"] = (

    summary["ML_Matches"] / summary["Cases"]

)

summary["Hybrid Match Rate"] = (

    summary["Hybrid_Matches"] / summary["Cases"]

)


# Collect failed expectations

failures = df[

    df["Hybrid Expected Match"] == 0

].copy()


# Save results

df.to_csv(

    DATASET_DIR / "adversarial_results_v3.csv",

    index=False,

    encoding="utf-8-sig"

)

summary.to_csv(

    DATASET_DIR / "adversarial_summary_v3.csv",

    index=False

)

failures.to_csv(

    DATASET_DIR / "adversarial_failures_v3.csv",

    index=False,

    encoding="utf-8-sig"

)


# Display benchmark results

print("\n===== ADVERSARIAL BENCHMARK =====")

print("Total cases:", len(df))

print("Suspicious scenarios:", sum(df["Expected"] == 1))

print("Control scenarios:", sum(df["Expected"] == 0))


print("\n===== OVERALL COMPARISON =====")

print(

    "ML Expected Match Rate:",

    round(df["ML Expected Match"].mean(), 4)

)

print(

    "Hybrid Expected Match Rate:",

    round(df["Hybrid Expected Match"].mean(), 4)

)

print(

    "Uncertain Cases:",

    sum(df["Hybrid Prediction"] == -1)

)


print("\n===== CATEGORY-WISE RESULTS =====")

print(
    summary.round(4).to_string(index=False)
)


print("\n===== RISK DISTRIBUTION =====")

print(
    pd.crosstab(
        df["Risk Level"],
        df["Expected"]
    )
)


print("\n===== FAILED EXPECTATIONS =====")

print(

    failures[[

        "Category",

        "URL",

        "Expected",

        "ML Prediction",

        "Hybrid Prediction",

        "Risk Level"

    ]].to_string(index=False)

)


print("\nAdversarial benchmark completed!")