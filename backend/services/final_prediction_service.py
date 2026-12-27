import math

from urllib.parse import urlparse

from services.explainability import explain_url
from services.explainability import load_explainer
from services.domain_analysis import analyze_domain


def validate_url(url):

    if not isinstance(url, str):

        raise ValueError("URL must be a string")

    url = url.strip()

    if not url or len(url) > 8192:

        raise ValueError("Invalid URL length")

    if any(char.isspace() for char in url):

        raise ValueError("URL cannot contain whitespace")

    if any(ord(char) < 32 or ord(char) == 127 for char in url):

        raise ValueError("Invalid control characters")

    try:

        parsed = urlparse(url)

        if parsed.scheme not in ["http", "https"]:

            raise ValueError("Only HTTP and HTTPS URLs are supported")

        if not parsed.hostname:

            raise ValueError("Invalid hostname")

        # Validate port
        _ = parsed.port

    except ValueError as error:

        raise ValueError(f"Invalid URL: {error}") from error

    return url


def analyze_phishing_url(url):

    # Validate input

    url = validate_url(url)


    # Load frozen model configuration

    package, _ = load_explainer()

    threshold = float(package["threshold"])


    # Generate ML prediction and SHAP explanation

    explanation = explain_url(
        url,
        top_n=5
    )


    # Recover the unrounded ML score from raw log-odds

    raw = explanation["raw_prediction"]

    if raw >= 0:

        score = 1 / (1 + math.exp(-raw))

    else:

        exp_raw = math.exp(raw)

        score = exp_raw / (1 + exp_raw)


    ml_phishing = score >= threshold


    # Domain intelligence

    domain = analyze_domain(url)

    impersonation = domain["potential_brand_impersonation"]

    recognized_domain = domain["is_trusted_domain"]


    # Keep domain warnings separate from ML classification

    warnings = list(domain["detection_reasons"])


    # Generate user-facing assessment

    if ml_phishing and impersonation:

        assessment = "Multiple Risk Indicators"

        recommendation = (
            "Avoid entering sensitive information. "
            "Verify the registered domain independently."
        )

    elif ml_phishing and recognized_domain:

        assessment = "Conflicting Indicators"

        recommendation = (
            "The ML model flagged this URL, but its domain "
            "matches a recognized official domain. "
            "Additional verification is recommended."
        )

    elif ml_phishing:

        assessment = "ML Phishing Alert"

        recommendation = (
            "Verify the website before sharing "
            "personal or financial information."
        )

    elif impersonation:

        assessment = "Domain Impersonation Warning"

        recommendation = (
            "The ML model did not flag this URL, "
            "but possible brand impersonation was detected."
        )

    else:

        assessment = "No Strong Risk Indicators"

        recommendation = (
            "No strong risk indicators were detected "
            "by the current system. Remain cautious."
        )


    # Final structured response

    return {

        "submitted_url": url,

        "analysis_status": "success",

        "model_details": {

            "model_name": package["model_name"],

            "model_version": package["model_version"],

            "features_used": len(package["feature_names"]),

            "threshold": threshold,

            "decision_policy": "separate_indicators_v1"

        },

        "ml_prediction": {

            "classification": (
                "Phishing"
                if ml_phishing
                else "Legitimate"
            ),

            "phishing_score": round(score, 6),

            "score_percentage": round(score * 100, 2),

            "is_calibrated_probability": False

        },

        "domain_intelligence": domain,

        "explainability": {

            "method": explanation["explanation_method"],

            "scale": explanation["explanation_scale"],

            "base_value": explanation["base_value"],

            "raw_prediction": explanation["raw_prediction"],

            "additivity_verified":
                explanation["additivity_verified"],

            "top_contributions":
                explanation["top_contributions"]

        },

        "assessment": assessment,

        "domain_warnings": warnings,

        "recommendation": recommendation,

        "disclaimer": (
            "This is a research prototype. "
            "Predictions and warnings do not guarantee "
            "that a website is safe or malicious."
        )

    }