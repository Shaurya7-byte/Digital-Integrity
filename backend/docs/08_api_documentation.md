# 08 · Phishing analysis API

**Audience** — backend developer, frontend teammate and demo presenter. These instructions assume the existing EDI backend, its Python environment, dependencies, model and manifest are already installed. If you used the included Windows launcher, the API is already running on [port 8015](http://127.0.0.1:8015/docs). Skip the manual startup instructions and use port 8015 for these requests.

## Start locally on Windows

In the VS Code terminal, select the environment that runs the project. From the `EDI-PROJECT` root, run the following in PowerShell. If the terminal already ends in `backend>`, skip the first command.

```powershell
Set-Location .\backend
Get-Location
Test-Path .\main.py
Test-Path .\models\final\phishing_v3.joblib
Test-Path .\models\final\model_manifest.json
py -m uvicorn main:app --reload
```

Each path check should print `True`. If using an activated virtual environment, use its `python` instead of `py` when they point to different interpreters. Keep Uvicorn running. Open the local [Swagger UI](http://127.0.0.1:8000/docs) in a browser. The on-disk `backend/docs/` directory holds these notes. The browser route `/docs` opens FastAPI's interactive interface.

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Project welcome message |
| GET | `/health` | Basic service status. Expected body is `{"status":"working"}`. |
| GET | `/hello` | Simple development route |
| POST | `/api/v1/phishing/analyze` | Submit one URL and read the analysis |

A working health route verifies that the server responds. Run a valid analysis request to check the model path too.

## Make one request

In Swagger, expand the POST route, click **Try it out**, replace the example body with the JSON below and click **Execute**. Keep the URL on one line and send the body as `application/json`. Treat the sample URL as text.

```json
{
  "url": "https://g00gle.example/login"
}
```

Alternatively, open a **second PowerShell terminal** and run this request against the local server.

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod -Uri "$base/health"
$body = @{ url = "https://g00gle.example/login" } | ConvertTo-Json
$result = Invoke-RestMethod -Uri "$base/api/v1/phishing/analyze" -Method Post -ContentType "application/json" -Body $body
$result | ConvertTo-Json -Depth 10
```

## Successful response

The following example comes from the recorded V3 service output. JSON number formatting can vary. The same response fields appear in the reported FastAPI example.

```json
{
  "submitted_url": "https://g00gle.example/login",
  "analysis_status": "success",
  "model_details": {
    "model_name": "full_enhanced_gradient_boosting",
    "model_version": "3.0",
    "features_used": 36,
    "threshold": 0.59,
    "decision_policy": "separate_indicators_v1"
  },
  "ml_prediction": {
    "classification": "Phishing",
    "phishing_score": 0.998445,
    "score_percentage": 99.84,
    "is_calibrated_probability": false
  },
  "domain_intelligence": {
    "decoded_hostname": "g00gle.example",
    "registered_domain": "g00gle.example",
    "domain_skeleton": "google",
    "closest_brand": "google",
    "brand_similarity": 100,
    "is_trusted_domain": false,
    "has_homoglyph_match": true,
    "has_misleading_subdomain": false,
    "has_brand_token_match": true,
    "potential_brand_impersonation": true,
    "matched_brands": [
      "google"
    ],
    "detection_reasons": [
      "Lookalike character substitution detected for google.",
      "google appears in an unrecognized registered domain.",
      "Domain resembles google with 100.0% similarity."
    ]
  },
  "explainability": {
    "method": "TreeSHAP",
    "scale": "Log-odds",
    "base_value": -0.338721,
    "raw_prediction": 6.464422557907903,
    "additivity_verified": true,
    "top_contributions": [
      {
        "feature": "has_www",
        "feature_value": 0,
        "shap_value": 2.434519,
        "direction": "Towards Phishing"
      },
      {
        "feature": "path_length",
        "feature_value": 6,
        "shap_value": 1.281716,
        "direction": "Towards Phishing"
      },
      {
        "feature": "potential_brand_impersonation",
        "feature_value": 1,
        "shap_value": 1.065572,
        "direction": "Towards Phishing"
      },
      {
        "feature": "suspicious_keyword_count",
        "feature_value": 1,
        "shap_value": 1.043657,
        "direction": "Towards Phishing"
      },
      {
        "feature": "digit_ratio",
        "feature_value": 0.07142857142857142,
        "shap_value": 0.62272,
        "direction": "Towards Phishing"
      }
    ]
  },
  "assessment": "Multiple Risk Indicators",
  "domain_warnings": [
    "Lookalike character substitution detected for google.",
    "google appears in an unrecognized registered domain.",
    "Domain resembles google with 100.0% similarity."
  ],
  "recommendation": "Avoid entering sensitive information. Verify the registered domain independently.",
  "disclaimer": "This is a research prototype. Predictions and warnings do not guarantee that a website is safe or malicious."
}
```

## Frontend field guide

| Read this key | How to use it |
|---|---|
| `analysis_status` | A successful analysis means the request completed. It says nothing about the safety of the URL. |
| `assessment` | Main summary for the user. Preserve conflicting indicators. |
| `ml_prediction.classification` | Display the server's ML class. Do not derive the class from a rounded score. |
| `ml_prediction.phishing_score` and `score_percentage` | The model score is on a 0–1 scale. The percentage is already scaled. Label it “Model score” and show the calibration flag. |
| `domain_intelligence.registered_domain` | Highlight the domain being compared. `closest_brand` alone is only the nearest name in the list. |
| `domain_intelligence.potential_brand_impersonation` | Use this flag to identify a possible brand warning. A similarity value alone cannot establish impersonation. |
| `domain_warnings` | Display as text. The list can contain an informational message even when no impersonation matches. Its length is not a risk score. |
| `explainability.top_contributions` | Optional details. Show feature, observed value, signed impact and direction. Impacts are in log-odds. |
| `recommendation` and `disclaimer` | Show both beside the result. Render all submitted URLs as inert text. |
| `model_details` | Record version, threshold and decision policy for reproducible demos. |

The earlier V2 path `prediction.verdict` does not describe this response. The current fields are `assessment`, `ml_prediction`, `domain_intelligence` and `explainability`. A frontend on another port may need its own origin permitted in the backend's CORS configuration.

## Recorded service examples

| Input string | Score | ML class | API assessment |
|---|---:|---|---|
| `https://www.google.com` | 0.018397 | Legitimate | No Strong Risk Indicators |
| `https://accounts.google.com` | 0.707463 | Phishing | Conflicting Indicators |
| `https://g00gle.example/login` | 0.998445 | Phishing | Multiple Risk Indicators |
| `https://paypa1.example/verify-account` | 0.998760 | Phishing | Multiple Risk Indicators |
| `https://example.org/about` | 0.963464 | Phishing | ML Phishing Alert |

These are recorded examples, not a complete enumeration of all possible assessments. The last row is a useful demonstration of a false positive on a control URL.

## Input and error handling

Send a JSON object with one string field, `url`. Use a complete HTTP or HTTPS URL with a hostname. The project validator checks the URL format. Avoid whitespace, control characters and invalid ports. A recognised format does not establish that a URL is safe.

| Symptom | Likely cause | What to check |
|---|---|---|
| 400 Bad Request | The application rejects a URL string such as `ftp://example.com` or `invalid-url`. | Include a supported scheme and hostname. Inspect `detail`. |
| 422 validation error | Missing `url`, incompatible field type or malformed JSON, including an unescaped newline. | Use the exact request body above. Inspect `detail` for the field and error type. |
| 500 server error | Unexpected backend exception. | Check local logs, model files, feature ordering and dependencies. Do not classify a failed request as legitimate. |
| ASGI cannot import main | Wrong directory or import failure. | Check `Get-Location`, `Test-Path .\main.py`, then `py -c "from main import app"` to reveal the traceback. |
| Connection refused | Server stopped or wrong port. | Verify the address printed by Uvicorn in the first terminal. |

## Verification before review

From the backend folder, run the test files available in the project.

```powershell
Get-ChildItem .\tests -Filter "test*.py"
py -m unittest discover -s tests -p "test_domain_analysis.py" -v
py -m unittest discover -s tests -p "test_phishing_api.py" -v
```

The shared domain suite reported 12 passing tests. The service transcript recorded five successful analyses and two rejected strings. It does not establish the HTTP status of each failure. For the API suite, confirm that tests were discovered and save the actual output before quoting a pass count.

- [ ] Confirm health and a valid POST return HTTP 200.
- [ ] Check the official account example shows a conflict while retaining the ML class.
- [ ] Confirm the reserved lookalike returns domain reasons and a verified explanation.
- [ ] Check invalid-scheme and missing-field responses, including their HTTP status.
- [ ] Confirm the UI handles errors without showing an earlier URL's result.

---

[Guide](01_research_gaps.md) · [Previous](07_limitations_and_future_scope.md) · [Next](09_viva_preparation.md)
