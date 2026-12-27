# 02 · How the URL detector works

**Two paths share the same feature definitions.** Training learns from labelled URLs. The API applies a fixed model to one new URL at a time. Sending a request does not retrain it.

## From a request to an explanation

```text
POST  /api/v1/phishing/analyze
   |
   +-- Check the JSON body and validate the URL
   |
   +-- Parse the URL and identify the registered domain
   |      |
   |      +-- 30 URL measurements + 6 domain features --> V3 model
   |      |                                               |    |
   |      |                                           ML score TreeSHAP
   |      +-- Domain matches and reasons                   |    |
   |                        |                              |    |
   +------------------------+------------------------------+----+
                            |
                  Assessment and advice
```

The computation uses the submitted text and configured domain information. It needs no page download, page source, DNS result, screenshot or email. A URL-only check cannot see what a page actually does.

## Where to look in the backend

| Component | Role in the reported design |
|---|---|
| `main.py` | FastAPI routes and Pydantic request schema. The POST handler passes the URL to the final service. |
| `services/final_prediction_service.py` | Validates the input and assembles the ML output, domain warnings, explanation and advice. |
| `services/url_features.py` | Parses components and measures lengths, counts, ratios, entropy and flags. |
| `services/domain_analysis.py` | Examines the registered domain and subdomains, then compares them with configured brand names. |
| `services/feature_pipeline.py` | Combines measurements into the model input. Use the saved feature order when scoring. |
| `services/explainability.py` | Loads the model and explainer, obtains the raw prediction and ranks feature contributions. |
| `services/hybrid_engine.py` | Applies the earlier experimental policy in the evaluation reports. |
| `services/prediction_service.py` | Earlier V2 service. Its response keys differ from the current API. |

## Feature dictionary

The rows below group the inputs by meaning. Use the trained schema for column order. Each field contributes one numeric value. Boolean checks are encoded as 0 or 1.

| Group | Count | Inputs |
|---|---:|---|
| Component lengths | 5 | `url_length`, `hostname_length`, `domain_length`, `path_length`, `query_length` |
| Character counts | 10 | `dot_count`, `hyphen_count`, `underscore_count`, `at_count`, `question_count`, `ampersand_count`, `equal_count`, `slash_count`, `percent_count`, `digit_count` |
| Character ratios | 3 | `digit_ratio`, `alpha_ratio`, `host_digit_ratio` |
| Character diversity | 2 | `url_entropy`, `host_entropy` |
| Scheme and host | 5 | `uses_https`, `has_ip_address`, `subdomain_count`, `is_shortener`, `has_www` |
| Other patterns | 5 | `suspicious_keyword_count`, `has_double_slash_in_path`, `has_userinfo`, `has_unicode_hostname`, `has_punycode` |
| Brand and domain checks | 6 | `brand_similarity`, `is_trusted_domain`, `has_homoglyph_match`, `has_misleading_subdomain`, `potential_brand_impersonation`, `has_brand_token_match` |

Entropy describes the distribution of characters. A large value can also occur in a legitimate tracking link. A keyword match can occur in an official account page. These are observations for the model, and each needs context.

### Follow one test URL

For `https://g00gle.example/login`, the hostname is `g00gle.example`, the domain label is `g00gle` and the path is `/login`. Two digits in 28 characters give a digit ratio of 0.07143. The path has six characters, including the slash.

The project uses suffix parsing with special handling for test names like `.example`. It distinguishes a subdomain from the registered domain. The comparison step decodes internationalized names, normalizes text and maps selected lookalike characters. The simplified form of `g00gle` becomes `google`. The resulting 100 similarity score measures resemblance. The registered domain still differs from the configured official domain. The comparison never changes the URL being analysed.

The reported design uses a small curated brand list and a similarity check based on character edits. Recognition depends on that list. A brand appearing in an unrelated name may also match. Several warnings can describe the same spelling change, so counting them as independent votes would overstate the evidence.

## Model and decision policies

Gradient Boosting builds a sequence of trees. Later trees correct patterns of error left by earlier trees. The model produces a score for the phishing class. V3 classifies a score **at or above 0.59** as phishing. The score is uncalibrated.

| ML alert | Impersonation indication | Recognized official domain | Historical hybrid result |
|---|---|---|---|
| Yes | Yes | — | High, alert |
| Yes | No | Yes | Uncertain, abstain |
| Yes | No | No | Medium, alert |
| No | Yes | — | Medium, alert |
| No | No | — | Low, no alert |

The frozen evaluation used `hybrid_v1`. The API advertises `separate_indicators_v1` and preserves the ML classification alongside domain findings. The six domain features still feed the model, so the two outputs share evidence. A change to the presentation policy does not establish a new accuracy figure.

## Frozen model record

| Field | Recorded value |
|---|---|
| Model | `full_enhanced_gradient_boosting` · V3.0 · 36 features |
| Model file | `models/final/phishing_v3.joblib` |
| Configuration | `models/final/model_manifest.json` |
| Freeze time in UTC | `2026-12-24T08:55:57.836748+00:00` |
| SHA-256 | `6c42828a5ef481934867157463c6e99d2c1ab2772182185e345661786d7042e4` |

From the backend directory, compare the local hash with the recorded value.

```powershell
Get-FileHash .\models\final\phishing_v3.joblib -Algorithm SHA256
Get-Content .\models\final\model_manifest.json
```

The evaluation logs report successful integrity checks. A matching hash checks equality with the recorded bytes. It cannot validate labels, establish authorship or show that every later API change went through the same evaluation. Preserve the original reports when testing a new version.

---

[Guide](01_research_gaps.md) · [Next](03_dataset_analysis.md)
