# Digital Integrity

**AI-Powered Digital Fraud, Copyright and Plagiarism Detection & Protection System**

Digital Integrity is an EDI research prototype. Its working URL scanner checks public links for phishing signals. It shows the model's prediction, the registered domain and the features that influenced the result. When those signals disagree, the interface explains the conflict.

[Run locally](#run-locally) · [Try the scanner](#try-the-scanner) · [Evaluation](#evaluation) · [API guide](backend/docs/08_api_documentation.md)

## What works

| Tool | Current capability |
| --- | --- |
| Website scanner | Analyse one URL with the local FastAPI service and inspect the V3 prediction, domain checks and TreeSHAP explanation. |
| Text similarity | Select a document and a comparison method. Matching and reports are pending. |
| Image similarity | Preview two images side by side. Similarity scoring is pending. |
| Copyright review | Prepare text or an image for review. The system cannot establish ownership or infringement. |
| Message review and monitoring | Preview a message or save preferences for the current session. Message classification, scheduled scans and alerts are pending. |

## Run locally

Open two PowerShell terminals at the repository root. Use the team's working Python environment for the backend. The repository includes the [frozen model and manifest](backend/models/final/). Raw training datasets are excluded and are unnecessary for a URL scan.

**Environment setup.** The frontend uses Streamlit and Pillow. The backend uses FastAPI, Uvicorn, Pydantic, tldextract, pandas, NumPy, scikit-learn, joblib and SHAP. The tests also use HTTPX. This first release does not pin all dependency versions. For a fresh backend environment, match the training team's scikit-learn and Python versions before loading the model. Only load model files from a trusted source.

**Terminal 1 · Start the API**

```powershell
Set-Location .\backend
py -m uvicorn main:app --reload
```

Check [service health](http://127.0.0.1:8000/health) and open the [interactive API docs](http://127.0.0.1:8000/docs). Keep the API running.

**Terminal 2 · Start the dashboard**

```powershell
py -m streamlit run .\frontend\digital_integrity.py
```

Open [Digital Integrity](http://localhost:8501) or the local URL printed by Streamlit. The dashboard calls the backend at `127.0.0.1:8000`. If using an activated virtual environment, use its `python` command in place of `py`.

## Try the scanner

Choose an example on the dashboard and select **Scan URL**. These are recorded results for the frozen V3 model. The lookalike uses the reserved `.example` suffix. Treat all inputs as text.

| Example | URL | Model score | Assessment |
| --- | --- | ---: | --- |
| Official site | `https://www.google.com` | 0.018 | No Strong Risk Indicators |
| Lookalike | `https://g00gle.example/login` | 0.998 | Multiple Risk Indicators |
| Mixed signals | `https://accounts.google.com` | 0.707 | Conflicting Indicators |

The third case shows a false positive. The model flags the URL, while the domain check recognises `google.com`. Expand **Why did the model give this score?** to see how the absence of `www` and a keyword match raised the score.

> The score is uncalibrated. A score of 0.998 does not establish a 99.8% probability of fraud. Verify sensitive links independently. Keep passwords, access tokens, private links and reset URLs out of the scanner.

### Call the API directly

With the backend running, use PowerShell to submit a synthetic test URL.

```powershell
$body = @{ url = "https://g00gle.example/login" } | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/phishing/analyze" -ContentType "application/json" -Body $body
$result.assessment
$result.ml_prediction
$result.explainability.top_contributions
```

## How a scan works

```mermaid
flowchart TD
  A[Streamlit dashboard] --> B[FastAPI URL validation]
  B --> C[URL and domain feature extraction]
  C --> D[Gradient Boosting classifier]
  C --> E[Domain and brand checks]
  D --> F[TreeSHAP explanation]
  D --> G[Assessment]
  E --> G
  F --> H[Scan result]
  G --> H
```

The V3 classifier uses **36 features** and a **0.59 decision threshold**. Domain checks look for character substitutions, misleading subdomains and brand names in unrecognised domains. The API reports the model label and domain evidence separately. TreeSHAP contributions are measured in log-odds. Positive values push the model towards phishing.

## Evaluation

The team split 32,000 URLs from PhiUSIIL and URL-Phish by registered domain. Training used 22,375 URLs, validation used 4,779 and the held-out test used 4,846. The three splits shared no registered domains. The external evaluation used 8,211 CompPhish URLs after removing duplicates and previously seen domains.

**How well does the model handle unfamiliar URLs?** The table reports the frozen V3 classifier at the same threshold on both datasets.

| Dataset | URLs | Accuracy | Precision | Recall | False positive rate | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Internal held-out test](backend/datasets/final_test_report_v3.json) | 4,846 | 96.08% | 96.28% | 95.15% | 3.13% | 95.71% |
| [External CompPhish](backend/datasets/compphish_report_v3.json) | 8,211 | 81.07% | 60.34% | 86.12% | 20.78% | 70.96% |

The classifier flagged 1,248 of 6,006 legitimate external URLs. This makes false alerts on unfamiliar domains a priority for further work. The [experiments](backend/docs/04_experimental_results.md) also cover an earlier hybrid policy. The live interface presents separate indicators and preserves conflicts for review.

## Tests

From the repository root, run the domain and API tests in the backend environment.

```powershell
Set-Location .\backend
py -m unittest discover -s tests -p "test_*.py" -v
```

The recorded project run passed 27 tests. They cover domain checks, input validation, API responses, model settings and explanations.

## Explore the project

| Area | Files |
| --- | --- |
| Application | [Streamlit frontend](frontend/digital_integrity.py) · [FastAPI entry point](backend/main.py) · [Services](backend/services/) |
| Research | [Research gaps](backend/docs/01_research_gaps.md) · [Methodology](backend/docs/02_system_methodology.md) · [Dataset analysis](backend/docs/03_dataset_analysis.md) |
| Experiments | [Training scripts](backend/training/) · [Explainability](backend/docs/05_explainable_ai.md) · [Research contributions](backend/docs/06_research_contributions.md) |
| Review | [Limitations and future work](backend/docs/07_limitations_and_future_scope.md) · [API documentation](backend/docs/08_api_documentation.md) · [Viva preparation](backend/docs/09_viva_preparation.md) |
