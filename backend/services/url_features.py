import math
import ipaddress
import tldextract
from collections import Counter
from urllib.parse import urlparse

EXTRACTOR = tldextract.TLDExtract(
    suffix_list_urls=(),
    extra_suffixes=["example", "test"]
)

SUSPICIOUS_KEYWORDS = {
    "login", "verify", "update", "secure",
    "account", "banking", "confirm",
    "signin", "password", "free",
    "bonus", "wallet", "suspend",
    "auth", "recover", "unlock",
    "billing", "claim"
}

SHORTENER_DOMAINS = {
    "bit.ly", "tinyurl.com", "t.co",
    "goo.gl", "ow.ly", "is.gd",
    "buff.ly", "cutt.ly", "rb.gy"
}
def has_ip_address(hostname):
    try:
        ipaddress.ip_address(hostname)
        return 1
    except ValueError:
        return 0
    
def shannon_entropy(text):
    if not text:
        return 0.0
    
    counts = Counter(text)
    length = len(text)

    entropy = -sum(
        (count / length) * math.log2(count / length)
        for count in counts.values()
    )
    return entropy

def find_suspicious_keywords(url):
    url = url.lower()

    return sorted(
        word for word in SUSPICIOUS_KEYWORDS
        if word in url
    )

def extract_url_features(url):

    parsed = urlparse(url)

    hostname = parsed.hostname or ""
    path = parsed.path or ""
    query = parsed.query or ""

    extracted = EXTRACTOR(hostname)

    subdomain = extracted.subdomain
    domain = extracted.domain
    registered_domain = (
        extracted.top_domain_under_public_suffix
    )

    keywords = find_suspicious_keywords(url)

    digit_count = sum(c.isdigit() for c in url)
    alpha_count = sum(c.isalpha() for c in url)

    url_length = max(len(url), 1)
    host_length = max(len(hostname), 1)

    features = {

        # Length-based features
        "url_length": len(url),
        "hostname_length": len(hostname),
        "domain_length": len(domain),
        "path_length": len(path),
        "query_length": len(query),

        # Character-based features
        "dot_count": url.count("."),
        "hyphen_count": url.count("-"),
        "underscore_count": url.count("_"),
        "at_count": url.count("@"),
        "question_count": url.count("?"),
        "ampersand_count": url.count("&"),
        "equal_count": url.count("="),
        "slash_count": url.count("/"),
        "percent_count": url.count("%"),
        "digit_count": digit_count,

        # Statistical features
        "digit_ratio": digit_count / url_length,
        "alpha_ratio": alpha_count / url_length,

        "host_digit_ratio": (
            sum(c.isdigit() for c in hostname)
            / host_length
        ),

        "url_entropy": shannon_entropy(url),
        "host_entropy": shannon_entropy(hostname),

        # Domain and protocol features
        "uses_https": int(parsed.scheme == "https"),
        "has_ip_address": has_ip_address(hostname),

        "subdomain_count": len([
            part for part in subdomain.split(".")
            if part
        ]),

        "is_shortener": int(
            registered_domain in SHORTENER_DOMAINS
        ),

        "has_www": int(
            subdomain == "www"
            or subdomain.startswith("www.")
        ),

        # Suspicious structure features
        "suspicious_keyword_count": len(keywords),

        "has_double_slash_in_path": int(
            "//" in path
        ),

        "has_userinfo": int(
            parsed.username is not None
        ),

        # Deceptive domain indicators
        "has_unicode_hostname": int(
            any(ord(c) > 127 for c in hostname)
        ),

        "has_punycode": int(
            any(
                part.startswith("xn--")
                for part in hostname.split(".")
            )
        )
    }
    return features