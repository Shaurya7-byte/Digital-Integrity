import re
import unicodedata
import idna

from urllib.parse import urlparse
from rapidfuzz.distance import Levenshtein
from services.url_features import EXTRACTOR


TRUSTED_BRANDS = {
    "google": {"google.com"},
    "amazon": {"amazon.com", "amazon.in"},
    "paypal": {"paypal.com"},
    "microsoft": {"microsoft.com", "live.com"},
    "apple": {"apple.com", "icloud.com"},
    "facebook": {"facebook.com"},
    "instagram": {"instagram.com"},
    "netflix": {"netflix.com"},
    "github": {"github.com"},
    "whatsapp": {"whatsapp.com"}
}


HOMOGLYPH_MAP = str.maketrans({
    "а": "a",
    "е": "e",
    "о": "o",
    "р": "p",
    "с": "c",
    "х": "x",
    "і": "i",
    "ѕ": "s",
    "у": "y",
    "ј": "j",
    "ӏ": "l",
    "α": "a",
    "ο": "o",
    "ρ": "p",
    "0": "o",
    "1": "l",
    "3": "e",
    "5": "s"
})


def decode_hostname(hostname):

    try:
        return idna.decode(hostname, uts46=True)

    except idna.IDNAError:
        return hostname


def normalize_text(text):

    return unicodedata.normalize(
        "NFKC", text
    ).casefold()


def create_skeleton(text):

    return normalize_text(text).translate(
        HOMOGLYPH_MAP
    )


def calculate_similarity(text1, text2):

    return round(
        Levenshtein.normalized_similarity(
            text1, text2
        ) * 100,
        2
    )


def extract_tokens(text):

    return [
        token for token in re.split(r"[-_.]+", text)
        if token
    ]


def analyze_domain(url):

    parsed = urlparse(url)

    hostname = parsed.hostname or ""

    decoded_hostname = decode_hostname(hostname)

    extracted = EXTRACTOR(decoded_hostname)

    domain = normalize_text(extracted.domain)

    subdomain = normalize_text(extracted.subdomain)

    registered_domain = normalize_text(
        extracted.top_domain_under_public_suffix
    )

    skeleton = create_skeleton(domain)

    domain_tokens = extract_tokens(domain)

    skeleton_tokens = extract_tokens(skeleton)

    subdomain_tokens = extract_tokens(subdomain)

    subdomain_skeleton_tokens = extract_tokens(
        create_skeleton(subdomain)
    )

    best_brand = None
    best_similarity = 0.0

    trusted_domain = False
    homoglyph_match = False
    misleading_subdomain = False
    brand_token_match = False

    matched_brands = set()
    reasons = []

    for brand, official_domains in TRUSTED_BRANDS.items():

        is_official = registered_domain in official_domains

        if is_official:
            trusted_domain = True

        similarity = max(
            calculate_similarity(domain, brand),
            calculate_similarity(skeleton, brand)
        )

        if similarity > best_similarity:

            best_similarity = similarity
            best_brand = brand

        if not is_official:

            if skeleton == brand and domain != brand:

                homoglyph_match = True
                matched_brands.add(brand)

                reasons.append(
                    f"Lookalike character substitution "
                    f"detected for {brand}."
                )

            if (
                brand in subdomain_tokens
                or brand in subdomain_skeleton_tokens
            ):

                misleading_subdomain = True
                matched_brands.add(brand)

                reasons.append(
                    f"{brand} appears in a subdomain "
                    f"outside its recognized official domains."
                )

            if (
                brand in domain_tokens
                or brand in skeleton_tokens
            ):

                brand_token_match = True
                matched_brands.add(brand)

                reasons.append(
                    f"{brand} appears in an unrecognized "
                    f"registered domain."
                )

    similarity_warning = (
        best_similarity >= 80
        and not trusted_domain
    )

    if similarity_warning:

        matched_brands.add(best_brand)

        reasons.append(
            f"Domain resembles {best_brand} "
            f"with {best_similarity}% similarity."
        )

    potential_impersonation = (
        similarity_warning
        or homoglyph_match
        or misleading_subdomain
        or brand_token_match
    )

    if trusted_domain:

        reasons.append(
            "Registered domain matches a recognized "
            "official domain. This alone does not "
            "guarantee safety."
        )

    if not reasons:

        reasons.append(
            "No configured brand impersonation "
            "indicators detected."
        )

    return {
        "decoded_hostname": decoded_hostname,
        "registered_domain": registered_domain,
        "domain_skeleton": skeleton,
        "closest_brand": best_brand,
        "brand_similarity": best_similarity,
        "is_trusted_domain": trusted_domain,
        "has_homoglyph_match": homoglyph_match,
        "has_misleading_subdomain": misleading_subdomain,
        "has_brand_token_match": brand_token_match,
        "potential_brand_impersonation": potential_impersonation,
        "matched_brands": sorted(matched_brands),
        "detection_reasons": reasons
    }