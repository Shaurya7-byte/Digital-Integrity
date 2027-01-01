# Digital Integrity

Digital Integrity is a local Python app for checking suspicious links and comparing documents or images. It shows **why a URL triggered a warning**, **which words two documents share** and **where a crop fits inside a larger image**. Reviewers can save the text or image evidence as a PDF.

[Run locally](#run-locally) · [Try the demos](#try-the-demos) · [Architecture](#architecture) · [Evaluation](#evaluation) · [API example](#api-example)

![Digital Integrity dashboard with the URL scanner and three document tools](dashboard.png)

**Sample reports** — [Shared text](sample_reports/Text-Example.pdf) · [Image comparison](sample_reports/Image-Example.pdf) · [Exact crop](sample_reports/Small-Crop-Review.pdf)

## Run locally

Use Python 3.12 and Git for the commands below. The first launch creates a project-specific `.venv` and downloads the packages in [requirements.txt](requirements.txt). The trained URL model and MiniLM weights are bundled with the project.

```bash
git clone https://github.com/Shaurya7-byte/Digital-Integrity.git
cd Digital-Integrity
python run_local.py --start
```

Use `python3` if that is your Python 3.12 command. On Windows, you can use `py -3.12 run_local.py --start`. The included [Windows shortcut](Start-Digital-Integrity.cmd) specifically invokes `py -3.15`.

Open [the dashboard](http://127.0.0.1:8515/) or [the interactive API docs](http://127.0.0.1:8015/docs). Leave the terminal open and press **Ctrl+C** to stop both services.

<details>
<summary>Setup and troubleshooting</summary>

- Run commands from the directory that contains [run_local.py](run_local.py). An existing checkout only needs the launch command.
- If installation stops partway through, run `python run_local.py --setup` and then start the app again.
- If port 8015 or 8515 is busy, check whether the previous session is still running.
- For a local server without a browser, run `python run_local.py --start --no-browser`.

</details>

## Try the demos

### Why did our own GitHub link trigger a warning?

Paste `https://github.com/Shaurya7-byte/Digital-Integrity` into **Dashboard → Check a website** and select **Scan URL**.

The model scored the host alone at **0.2526**. Including the repository path raised the score to **0.9736**, above the **0.59** alert threshold. The domain check still recognised GitHub. The app shows both findings so a reviewer can check the specific page. The scanner analyses the address without opening the destination.

<details>
<summary>See the full link and host scores side by side</summary>

![URL review showing the recognised GitHub domain and the model warning for the full link](url-review.png)

The score is a model output. It cannot tell you the probability that the page is fraudulent. To see a different result, select **Lookalike → Scan URL** and inspect the brand warning for the built-in example.

</details>

### Which words do the two PDFs share?

Open **Copyright review → Text → Demo files → Create review**. The same 20 words appear at positions 39–58 in the [submission](demo_documents/Robot-Submission.pdf) and 43–62 in the [reference](demo_documents/Robot-Reference.pdf). They cover **25% of 80 words** in one file and **20% of 100 words** in the other.

<details>
<summary>See both highlighted passages and try a paraphrase</summary>

![Text review highlighting the shared 20-word passage in the submission and reference](text-review.png)

Under **Text similarity**, choose **Paste text → Robot example → Compare texts**. Then select **Try negation** and compare again. Two sentences can have similar vocabulary and opposite meanings. The interface keeps exact phrase coverage and sentence similarity separate.

</details>

### Where does the small crop appear?

Open **Copyright review → Image → Small crop demo → Create review**. The app finds a **128 × 96** crop at **x = 210, y = 115** in the larger image. Select **Download evidence PDF** to inspect the marked region on page two.

<details>
<summary>See the matching rectangle and how the app found it</summary>

![Image review showing the small submitted crop and its verified location in the reference](image-review.png)

The small crop had only five aligned points. The usual geometric check requires 15. We kept that threshold and added a fallback that compares every RGB pixel at candidate locations. [Read the experiment](backend/docs/14_exact_crop.md).

</details>

## Architecture

The [Streamlit interface](frontend/digital_integrity.py) sends requests to a [FastAPI backend](backend/main.py) on the same computer. The report generator reuses the text and image comparison services.

```mermaid
flowchart TD
    UI["Streamlit"] --> API["FastAPI"]
    API --> URL["URL analysis"]
    API --> TXT["Text comparison"]
    API --> IMG["Image comparison"]
    URL --> R["Model score and domain checks"]
    TXT --> E["Matched passages or regions"]
    IMG --> E
    E --> PDF["PDF with source notes"]
```

| Component | Implementation |
| --- | --- |
| [URL screening](backend/services/final_prediction_service.py) | Gradient Boosting uses 36 features. TreeSHAP explains the score. Separate checks identify possible brand impersonation. |
| [Text comparison](backend/docs/11_text_similarity.md) | Five-word windows locate shared phrases. TF-IDF suggests similar wording. [MiniLM](backend/docs/12_semantic_review.md) ranks English sentence pairs. |
| [Image comparison](backend/docs/10_image_similarity.md) | Perceptual hashing compares overall structure. SIFT and RANSAC locate aligned details. A pixel check can verify an unchanged crop. |
| [Copyright review](backend/docs/13_copyright_review.md) | ReportLab exports a PDF containing source notes, file fingerprints and comparison evidence. |

## Evaluation

### URL classifier

These are the **ML Only** results for the same V3 model at a fixed threshold of 0.59. The internal test used domains held out from training and validation. CompPhish was a separate external dataset.

| Test set | URLs | Accuracy | Precision | Recall | False positive rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Internal](backend/datasets/final_test_report_v3.json) | 4,846 | 96.08% | 96.28% | 95.15% | 3.13% |
| [CompPhish](backend/datasets/compphish_report_v3.json) | 8,211 | 81.07% | 60.34% | 86.12% | 20.78% |

On CompPhish, **1,248 of 6,006 legitimate URLs** triggered a warning. The higher false positive rate is one reason the app also shows the registered domain and the features behind each score. [Experimental results](backend/docs/04_experimental_results.md) cover the model selection process and earlier decision rules. The repository includes the aggregate reports and [model manifest](backend/models/final/model_manifest.json). The raw training and evaluation datasets are separate.

### Image comparison

We tested three crop sizes on each of 24 generated images. The earlier image engine found **24 of 72** crops. Version 1.2 found **72 of 72** and raised **0 alerts on 72 unrelated pairs**. These were unchanged, unscaled crops from synthetic images. Performance on real photos, compressed copies and other edits can differ.

## API example

With the app running, open [FastAPI docs](http://127.0.0.1:8015/docs), expand **POST** `/api/v1/text/compare`, select **Try it out**, paste the request below and click **Execute**.

```json
{
  "document": "The robot stops when the path is blocked.",
  "reference": "The robot stops when the path is blocked. It waits until the route is clear again.",
  "semantic": false
}
```

The response contains one eight-word passage. `document.coverage_percent` is `100.0` and `reference.coverage_percent` is `50.0`. You can also check [GET /health](http://127.0.0.1:8015/health).

## Tests

After setup, run the [backend tests](backend/tests/) from the project root.

```bash
python run_local.py --test
```

The v1.2 build passed 96 backend tests on Linux with Python 3.12. These tests check software behaviour. The evaluation tables above measure model performance on specific datasets.

To repeat the synthetic crop experiment, use the project environment.

- Windows PowerShell — `.\.venv\Scripts\python.exe .\backend\training\evaluate_small_crops.py`
- Linux — `.venv/bin/python backend/training/evaluate_small_crops.py`

## Scope and privacy

- Compare two supplied files or passages. The app does not search the web for source material. Scanned PDFs need OCR before comparison.
- Check quotations, attribution and permission yourself. A match alone cannot establish plagiarism, authorship or copyright infringement.
- Use public URLs without passwords or reset tokens. Optional GitHub and OpenPhish controls make external requests. The GitHub lookup sends the owner and repository name to GitHub.
- Uploads may use temporary storage. Check reports for filenames, excerpts and private notes before sharing.
- In v1.2, monitoring saves preferences and the message screen is a preview. This demo covers URL checks, text and image comparisons, and PDF review.

## Project team

A five-member Engineering Design and Innovation project at Vishwakarma Institute of Technology, Pune.

**Team lead and backend contributor** — [Saurya Garg](https://github.com/Shaurya7-byte) coordinated integration, connected Streamlit to FastAPI, worked on URL features and model comparisons, and investigated false alerts using TreeSHAP.

**Team members** — Mehek Pathan, Sohail Ansari, Rahul Pandey and Gamhira Sah.

[Research methodology](backend/docs/02_system_methodology.md) · [Model explanations](backend/docs/05_explainable_ai.md) · [MiniLM attribution and licence](backend/models/minilm/NOTICE.md)
