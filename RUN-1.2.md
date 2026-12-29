# Digital Integrity

**EDI research prototype** · AI-Powered Digital Fraud, Copyright and Plagiarism Detection & Protection System

This standalone build includes image engine 1.2. Image similarity and Copyright review both check small, unchanged crops. The report shows the matching position. It includes the local MiniLM model and the frozen phishing model. Use it in a new folder. Keep your existing repository and local datasets separate.

## Start on Windows

1. Extract the ZIP. Open the folder containing `run_local.py`, `backend` and `frontend`.
2. Double-click **Start-Digital-Integrity.cmd**. It uses the team's Python 3.15 launcher. On the first run it creates a separate environment named `.venv` here and installs the packages in `requirements.txt`. Internet access is required for setup.
3. Leave the terminal open. The browser should open [Copyright review](http://127.0.0.1:8515/copyright). The [FastAPI docs](http://127.0.0.1:8015/docs) run on a separate local port. Press **Ctrl+C** in the terminal to stop both services.

If you prefer VS Code, open that same folder and use this command in PowerShell instead of double-clicking.

```powershell
py -3.15 run_local.py --start
```

The same command works on later launches. If a package installation was interrupted, run `py -3.15 run_local.py --setup`. The launcher expects a normal local folder. A second run while the app is open will report busy ports. Reuse the open app.

## Try the small crop fix

Select **Image**, then **Small crop demo** and **Create review**. Expect **Partial match** with **Exact crop verified**. Choose **Download evidence PDF**. The second page shows a 128 × 96 rectangle starting at x = 210 and y = 115. See the [experiment and its limits](backend/docs/14_exact_crop.md).

## Create a text evidence report

Select **Text** and **Demo files** selected. Click **Create review** and then **Download evidence PDF**. Twenty shared words cover 25% of the submission and 20% of the reference. Open **Source details (optional)** to review the example notes. Changes to the notes or inputs clear the old result.

Switch to **Image** and run the demo again to see a partial match. The red outlines surround aligned details and approximate the shared area. The `sample_reports` folder contains example reports for all three demos. Each new review has its own ID and time.

Use **Upload files** for your own pair, or **Paste text** for two text excerpts. Read [Copyright review](backend/docs/13_copyright_review.md) for the privacy limits and a short viva explanation.

## Try the robotics example

On **Text similarity**, choose **Paste text** and click **Robot example** followed by **Compare texts**. Expect 0% exact phrase coverage on both sides and a separate cosine near 0.56. Click **Try negation**, then compare again. A higher score can still accompany a reversed claim. Read [Sentence meaning review](backend/docs/12_semantic_review.md) for the explanation, limitations and demo results.

The pretrained model, its license and [conversion notes](backend/models/minilm/NOTICE.md) are bundled in this release. Text comparison runs locally. First-time package installation needs internet access.

## Exact phrase example

On **Text similarity**, select **Paste text**, click **Load example** and then **Compare texts**. The first ten words agree and the next ten differ. Both sides show **50.00%**. Expand the first match to see the phrase in its original context. Download the text report if you need a record. Its excerpts may be sensitive.

To see why the two numbers can differ, delete the second sentence on the left. Compare again. All 10 words on the left appear in the reference. The reference still has 20 words. You should see **100.00%** on the left and **50.00%** on the right.

For the file version, choose **Upload files** and use the numbered samples in `demo_text`.

| Your document | Reference | What to check |
| --- | --- | --- |
| 01_document.txt | 02_reference.txt | Ten of twenty words shared on both sides |
| 01_document.txt | 03_different.txt | No shared five-word phrase |
| 04_sentence.txt | 01_document.txt | 100% document coverage and 50% reference coverage |
| 04_sentence.txt | 05_small_edits.txt | Zero exact coverage and a separate similar-wording suggestion |
| 01_document.txt | 01_document.txt | Same normalized word sequence |

For the image demo, choose **Image similarity** and compare `demo_images/01_original.png` with `02_crop.png`. Expect a partial match.

## What's included

| Tool | Capabilities and limits |
| --- | --- |
| Text similarity | Two pasted texts or two files. Normalized phrase overlap, sentence vocabulary suggestions, word positions and a downloadable TXT report. MiniLM ranks English sentence pairs. No internet source search or OCR. |
| Image similarity | Comparison of two supplied still images using visual structure and local details. Inspect approximate matching regions. |
| Phishing detection | The frozen V3 model, domain checks and TreeSHAP. The model can flag legitimate links, including repository links. A score cannot verify safety. |
| Copyright review | Text or image evidence, source notes and a PDF. The source is unverified. A similarity result cannot establish ownership or infringement. |
| Monitoring | Session preferences only. Scheduling and notifications are unavailable. |

The comparison tools run on your computer using local services. Uploads may use temporary storage. The application keeps no document archive. The URL scanner's optional GitHub and OpenPhish controls contact external services. The repository lookup shares the owner and repository name with GitHub. Use only public URLs without sensitive information.

## Verification

After setup, from the project folder run the backend tests in PowerShell.

```powershell
py -3.15 run_local.py --test
```

The review run on Linux with Python 3.12 passed 96 tests. These comprise 12 copyright review checks, 31 text checks including 13 semantic checks, 26 image checks and 27 website or domain checks. The Streamlit test harness also exercised the local FastAPI server using paste, mixed PDF and DOCX, TXT uploads, image examples, a URL scan and seven review PDFs. It checked that input changes hide the old download. Windows installation and external URL lookups were not verified in this run.

The release includes the frozen URL model and original manifest. Keep the Git attributes to preserve the frozen source bytes. Raw phishing training datasets remain separate. Earlier research notes refer to their respective experimental settings.

Read [Text comparison](backend/docs/11_text_similarity.md) for the algorithm and viva example and [Image comparison](backend/docs/10_image_similarity.md) for image evidence and evaluation limits.
