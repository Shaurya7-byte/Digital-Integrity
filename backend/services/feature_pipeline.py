from services.url_features import extract_url_features
from services.domain_analysis import analyze_domain


ADVANCED_FEATURES = [
    "brand_similarity",
    "is_trusted_domain",
    "has_homoglyph_match",
    "has_misleading_subdomain",
    "potential_brand_impersonation",
    "has_brand_token_match"
]


def build_url_features(url):

    features = extract_url_features(url)

    domain = analyze_domain(url)

    for feature in ADVANCED_FEATURES:

        features[feature] = float(domain[feature])

    return features