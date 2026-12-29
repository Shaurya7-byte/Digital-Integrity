def make_hybrid_decision(
    ml_score,
    domain_analysis,
    threshold=0.5
):

    if not 0 <= ml_score <= 1:
        raise ValueError("Invalid ML score")

    if not 0 < threshold < 1:
        raise ValueError("Invalid threshold")

    ml_phishing = ml_score >= threshold

    impersonation = domain_analysis[
        "potential_brand_impersonation"
    ]

    trusted_domain = domain_analysis[
        "is_trusted_domain"
    ]

    reasons = list(
        domain_analysis["detection_reasons"]
    )

    if ml_phishing:
        reasons.append(
            "ML model detected suspicious URL patterns."
        )
    else:
        reasons.append(
            "ML model did not classify the URL as phishing."
        )

    # Hybrid decision logic

    if ml_phishing and impersonation:

        risk_level = "HIGH"
        verdict = "High Risk"

        recommendation = (
            "Avoid entering sensitive information "
            "and verify the website independently."
        )

    elif impersonation:

        risk_level = "MEDIUM"
        verdict = "Suspicious"

        recommendation = (
            "Potential brand impersonation detected. "
            "Verify the registered domain."
        )

    elif ml_phishing and trusted_domain:

        risk_level = "UNCERTAIN"
        verdict = "Uncertain"

        reasons.append(
            "ML prediction conflicts with recognized "
            "official domain information."
        )

        recommendation = (
            "Additional verification is required."
        )

    elif ml_phishing:

        risk_level = "MEDIUM"
        verdict = "Suspicious"

        recommendation = (
            "Verify the website before proceeding."
        )

    else:

        risk_level = "LOW"
        verdict = "Low Risk"

        recommendation = (
            "No strong indicators detected by the "
            "current system. Remain cautious."
        )

    return {
        "verdict": verdict,
        "risk_level": risk_level,
        "ml_score": round(float(ml_score), 4),
        "ml_prediction": (
            "Phishing" if ml_phishing else "Legitimate"
        ),
        "brand_impersonation": impersonation,
        "recognized_official_domain": trusted_domain,
        "detection_reasons": reasons,
        "recommendation": recommendation
    }