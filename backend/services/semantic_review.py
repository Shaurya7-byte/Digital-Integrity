"""Rank sentence pairs for human inspection. Never override exact phrase counts."""
import re
import unicodedata

import numpy as np

from . import minilm
from .text_similarity import passage

MAX_SENTENCES = 100
NEGATION = re.compile(r"\b(?:no|not|nothing|neither|never|nor|without|cannot|nobody|none)\b|n['’]t\b", re.I)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
END = re.compile(r"[?!।。！？]|(?<!\d)\.|\.(?!\d)|\n\s*\n")


def caution_notes(first, second):
    notes = []
    if bool(NEGATION.search(first)) != bool(NEGATION.search(second)):
        notes.append("Negation differs. One sentence may deny what the other says.")
    if sorted(NUMBER.findall(first)) != sorted(NUMBER.findall(second)):
        notes.append("The numbers differ. Check the values and units before interpreting this pair.")
    return notes


def _extract(side, label, warnings):
    """Preserve hyphens, case and sentence punctuation in the model input."""
    result, seen = [], set()
    start, excluded = 0, 0
    n = len(side.tokens)
    for end in range(1, n + 1):
        last = side.offsets[end - 1][1]
        following = side.offsets[end][0] if end < n else len(side.text)
        gap = side.text[last:following]
        if end != n and not END.search(gap):
            continue
        stop = last + len(re.match(r"[.?!।。！？]*", gap).group())
        sentence = side.text[side.offsets[start][0]:stop]
        letters = [c for c in sentence if c.isalpha()]
        mostly_latin = letters and sum("LATIN" in unicodedata.name(c, "") for c in letters) >= .85 * len(letters)
        if 5 <= end - start <= 80 and mostly_latin and len(sentence) <= 700:
            key = " ".join(sentence.casefold().split())
            if key not in seen:
                if len(result) >= MAX_SENTENCES:
                    warnings.append(f"{label} — only the first {MAX_SENTENCES} distinct eligible sentences were checked for meaning.")
                    break
                seen.add(key)
                excerpt = passage(side, start, end)
                excerpt["text"] = sentence
                result.append(excerpt)
        else:
            excluded += 1
        start = end
    if excluded:
        warnings.append(f"{label} — skipped {excluded} segments outside the English text or length limits for meaning review.")
    return result


def semantic_review(left, right, enabled=True):
    report = {"model": minilm.MODEL, "status": "off", "pairs": [], "warnings": [],
              "document_sentences": 0, "reference_sentences": 0}
    if not enabled:
        return report
    a = _extract(left, "Document", report["warnings"])
    b = _extract(right, "Reference", report["warnings"])
    if not a or not b:
        report["status"] = "insufficient"
        return report
    try:
        # Temporarily deduplicate within this comparison. Never cache submitted text.
        inputs = list(dict.fromkeys(part["text"] for part in a+b))
        vectors = {inputs[i]: v for i, v in minilm.embed(inputs).items()}
    except minilm.ModelUnavailable:
        report["status"] = "unavailable"
        report["warnings"].append("MiniLM could not load. Extract the complete release again. Phrase coverage still works.")
        return report
    if len(vectors) != len(inputs):
        report["warnings"].append("Some sentences exceeded the model's 256-token limit and were omitted.")
    a = [item for item in a if item["text"] in vectors]
    b = [item for item in b if item["text"] in vectors]
    report.update(document_sentences=len(a), reference_sentences=len(b))
    if not a or not b:
        report["status"] = "insufficient"
        return report
    left_vectors = np.stack([vectors[item["text"]] for item in a])
    right_vectors = np.stack([vectors[item["text"]] for item in b])
    scores = np.clip(left_vectors @ right_vectors.T, -1, 1)
    report["status"] = "ready"
    # Rank the closest reference for each sentence. Prefer to surface rewordings
    # when some of the strongest pairs are verbatim duplicates.
    ranked = []
    for i, row in enumerate(scores):
        j = int(np.argmax(row))
        first, second = a[i]["text"], b[j]["text"]
        equal = " ".join(first.casefold().split()) == " ".join(second.casefold().split())
        ranked.append({"document": a[i], "reference": b[j], "cosine": round(float(row[j]), 4),
                       "same_text": equal, "cautions": caution_notes(first, second)})
    ranked.sort(key=lambda p: -p["cosine"])
    report["pairs"] = ranked[:1] + [p for p in ranked[1:] if not p["same_text"]][:3]
    return report
