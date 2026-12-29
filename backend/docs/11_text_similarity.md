# Text similarity · phrase and vocabulary checks

See [Sentence meaning review](12_semantic_review.md) for the additional MiniLM comparison.

## What the user can check

Given a student submission and a reference, which phrases occur in both? How much of each text do they cover? Reviewers can inspect both excerpts and their word positions. Only the two supplied inputs are compared. Shared phrases may be proper quotations, common wording, headings, templates or references. A person needs to inspect attribution and context.

## Explain it in a review

> We compare two texts and highlight where their wording overlaps. We use a moving window of five words. When several windows cover the same word, we count that position only once. A separate vocabulary check suggests lightly edited sentences for review. The tool helps a reader inspect sources and citations.

### Worked example

The sample starts with “The campus library stores research papers in a digital archive.” These ten words create six windows of five words. The first is “The campus library stores research”. The second is “campus library stores research papers”. They overlap by four words. The coverage calculation counts all ten positions once.

If the document contains 20 words and ten positions match, its coverage is 100 × 10 / 20 = 50%. If the reference contains only those ten words, its coverage is 100%. Changing the order of the inputs swaps these two measures. A 100% result can also come from repeated or rearranged phrases. The interface says “Same word sequence” only when both normalized token lists agree.

### Follow the code

| File or function | Role |
| --- | --- |
| `frontend/text_tool.py` | Collects both inputs, sends them to the local service and builds the report from its response. |
| `backend/text_routes.py` | Validates the request and connects the two API routes to the same comparison engine. |
| `backend/services/document_text.py` | Extracts UTF-8 text, selectable PDF text or Word body text. |
| `tokenize` in `backend/services/text_similarity.py` | Applies Unicode NFKC normalization and case folding, keeps accents and combining marks, and records word positions. |
| `exact_matches` | Indexes five-word windows, marks the covered positions in each text, then selects aligned examples. |
| `wording_examples` | Compares sentence vocabulary and adjacent word pairs using TF-IDF and cosine similarity. |
| `backend/tests/test_text_similarity.py` | Tests the API, examples, count limits and edge cases. A seeded test checks the coverage algorithm against a direct pairwise calculation. |

## Interpretation and limits

**Exact coverage.** Consecutive words must match in order after normalization. Punctuation and line breaks act as word separators, so a match can span a sentence or page boundary. Distinct occurrences of the same phrase count at each actual position. For repeated reference text the interface chooses one alignment to illustrate a match and extends it while it agrees. It may show overlapping examples. The totals include every matching position regardless of example selection. At most 30 examples are displayed. A long excerpt is shortened and its inclusive word positions are retained.

**Similar wording.** Term frequency measures how often a word or adjacent word pair occurs. Inverse document frequency gives less weight to features common among the eligible sentences in this comparison. Cosine measures the alignment of the two weighted vectors. This tool fits the vocabulary to the supplied sentence pair collection each time, so changing surrounding text can change a score. It shows up to five suggestions without reusing a sentence index. It considers the first 400 eligible sentences per side, with 6 to 80 words each. A candidate must score at least 0.50 and have no exact five-word window in common with its paired sentence. This check adds nothing to coverage. It may suggest sentences with opposing meanings. It can miss synonyms, paraphrases and translations.

**Boundaries.** Five words and 0.50 are prototype choices. They have not been validated on a representative research corpus. Text inside quotations and bibliographies is included. The prototype reads up to 20,000 words and 120,000 input characters per side. There is no automatic citation assessment, OCR or search for additional sources. Scanned PDF pages require a text layer. Extraction order in multi-column PDFs can differ from reading order. Word headers, footnotes, images and embedded objects are outside the body comparison.

## API

Use the interactive docs at [local FastAPI](http://127.0.0.1:8015/docs). No API key is needed for local comparison.

- `POST /api/v1/text/compare` accepts JSON with string fields `document` and `reference`.
- `POST /api/v1/text/compare-files` accepts multipart fields `document` and `reference`. Each is a UTF-8 TXT, DOCX or selectable-text PDF up to 5 MiB. PDFs may contain up to 40 pages.
- Both routes return per-side coverage, counts, word-indexed examples, lexical suggestions and extraction warnings. Invalid files or insufficient readable text normally return HTTP 400. Missing request fields return HTTP 422.

For a small API exercise, enter the following JSON in the pasted-text route.

```json
{
  "document": "The campus library stores research papers in a digital archive.",
  "reference": "The campus library stores research papers in a digital archive. Only faculty members can approve requests for restricted document access."
}
```

Expected counts are 10/10 and 10/20.

## A research question worth testing

How often can sentence vocabulary matching recover lightly edited passages beyond exact phrase matching, and how many unrelated same-topic pairs does it add to the review queue?

Build a labelled set containing exact reuse, small edits, genuine paraphrases, cited quotations, same-topic independent writing and unrelated writing. Annotate the shared words and whether attribution is adequate as separate questions. Keep every version of a source in the same split. Freeze settings on development sources, then measure word-level precision and recall and sentence-level review errors on unseen sources. Report exact coverage and sentence leads separately. Include MiniLM in the retrieval comparison. These demo outcomes are functional checks. They cannot establish research superiority.
