# Copyright review

The review compares a submission with one reference. It brings the comparison evidence and the reviewer's account of the source together in a PDF. It cannot identify the original creator, verify permission or determine copyright infringement.

## Run a classroom demonstration

1. Open **Copyright review** and keep **Text** and **Demo files** selected.
2. Expand **Source details (optional)** to see the sample title, creator and notes. These describe a classroom example. You can leave the fields blank for your own files.
3. Choose **Create review**. Read the shared wording on screen. Choose **Download evidence PDF**.
4. In the report, compare submission words 39–58 with reference words 43–62. Twenty words match in both. The submission has 80 words, so its coverage is 20 / 80 = 25%. The reference has 100 words, so its coverage is 20 / 100 = 20%.
5. Switch to **Image** and choose **Create review**. In the demo, the submission is a cropped version of the reference. Inspect the approximate red outlines on the second page. A score near 0.697 measures evidence for a visual match. It cannot say that 69.7% was copied.

6. Select **Small crop demo** and choose **Create review**. The [pixel check](14_exact_crop.md) verifies the exact 128 × 96 region in this example.

## How to read a report

| Evidence | How to use it |
| --- | --- |
| Shared wording | Inspect the passages, quotation marks, attribution and context. The calculation counts word positions in matching sequences of at least five words, once per position. The PDF shows up to three passages. |
| Closest sentence pair | MiniLM compares English sentence representations. A pair can share vocabulary while making opposite claims. Read the sentences and any warnings. |
| Visual match | Check the actual objects and the marked areas. A logo or template may be common to several works. Low-detail inputs may require manual review. |
| Source notes | The reviewer supplies the title, credited creator, public link, attribution, permission record and notes. These fields only document the review and influence the follow-up checklist. They never change the comparison. |
| File fingerprints | SHA-256 values identify the exact bytes processed. Pasted text is encoded as UTF-8. A fingerprint cannot establish who created a file or when it was first published. |
| Review ID and time | Use these to distinguish reports. The time comes from the local clock in UTC. The ID does not link to a server archive. |

## Inputs and privacy

Use only material you are authorised to compare. Text accepts pasted content, UTF-8 TXT, selectable-text PDF up to 40 pages or DOCX body text. Limits are 5 MiB per document, 120,000 characters and 5 to 20,000 words on each side. There is no optical character recognition. Non-English text can have phrase matches even when the meaning comparison skips it. The PDF displays unsupported characters as Unicode codes in square brackets.

Two still images can be JPEG, PNG or WebP. Each image must be at most 10 MiB and 24 megapixels, with both sides at least 32 pixels. Avoid private filenames and source links containing secrets.

The local API processes the supplied files. Frameworks may use temporary storage. The page keeps the result in session memory until the inputs change or the user leaves the page. The dashboard history shows the action and time only. Downloaded reports contain filenames, excerpts or reduced images and reviewer notes. Check these before sharing. The source link is recorded as text. The review never visits the link or searches the web.

## Code walkthrough

The Streamlit page in `frontend/copyright_tool.py` sends both files to `POST /api/v1/copyright/review` as multipart form data. The [local API docs](http://127.0.0.1:8015/docs) let you try it directly.

| Field | Value |
| --- | --- |
| `kind` | `text` or `image` |
| `submission` | File being checked |
| `reference` | Source file for comparison |
| `source_details` | Optional JSON string. Defaults to `{}`. |

Example source details

```json
{"title":"Obstacle detection with sound","creator":"EDI demo team","url":"","credit":"Not checked","permission":"Unknown","notes":"Classroom example."}
```

The route in `backend/review_routes.py` validates the input and calls the same [text](11_text_similarity.md), [semantic](12_semantic_review.md) or [image](10_image_similarity.md) functions as the other tools. The renderer in `backend/services/review_pdf.py` builds the PDF from the same record. The API returns `record` and `pdf_base64`. The frontend decodes the PDF and checks the input fingerprints against the selected files before offering a download.

## Short viva answer

> Our review compares two files and shows where they match. We keep the creator, credit and permission notes separate from the match score. A person can check the highlighted text or image regions and inspect the source before drawing a conclusion.
