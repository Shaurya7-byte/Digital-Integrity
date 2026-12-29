"""Compare two supplied documents locally. The percentages measure word coverage."""
from dataclasses import dataclass
import re
import unicodedata as ud

from sklearn.feature_extraction.text import TfidfVectorizer

from .document_text import Document, DocumentError, MAX_CHARS

WINDOW = 5
MAX_WORDS = 20_000
MAX_EXAMPLES = 30
MAX_SENTENCES = 400
NEAR_THRESHOLD = 0.50


@dataclass
class Words:
    text: str
    tokens: list[str]
    offsets: list[tuple[int, int]]


def tokenize(text: str) -> Words:
    # Keep accents and combining marks attached, including Devanagari matras.
    if len(text) > MAX_CHARS:
        raise DocumentError("Use an excerpt with at most 120,000 characters.")
    if any(ud.category(c) in ("Cc", "Cs") and c not in "\r\n\t\f" for c in text):
        raise DocumentError("Remove binary or control characters and try again.")
    text = ud.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "")
    tokens, offsets = [], []
    start = None
    for i, char in enumerate(text + " "):
        if char.isalnum() or (start is not None and ud.category(char).startswith("M")):
            if start is None:
                start = i
        elif start is not None:
            offsets.append((start, i))
            tokens.append(text[start:i].casefold())
            start = None
            if len(tokens) > MAX_WORDS:
                raise DocumentError("Use at most 20,000 words on each side.")
    if len(tokens) < WINDOW:
        raise DocumentError(f"Enter at least {WINDOW} readable words on each side.")
    return Words(text, tokens, offsets)


def windows(words):
    for i in range(len(words.tokens) - WINDOW + 1):
        yield i, tuple(words.tokens[i:i + WINDOW])


def passage(words, start, end):
    """1-based inclusive word positions plus limited context, all plain text."""
    offsets, text = words.offsets, words.text
    a, b = offsets[start][0], offsets[end - 1][1]
    snippet = text[a:b]
    return {
        "start_word": start + 1, "end_word": end,
        "before": text[offsets[max(0, start - 6)][0]:a][-120:],
        "text": snippet if len(snippet) <= 700 else snippet[:450] + " … " + snippet[-220:],
        "shortened": len(snippet) > 700,
        "after": text[b:offsets[min(len(offsets), end + 6) - 1][1]][:120],
    }


def exact_matches(left, right):
    # Find every shared five-word sequence. Mark each covered word once.
    # A separate pointer chooses a continuous example when the phrase repeats.
    first_position = {}
    for j, key in windows(right):
        first_position.setdefault(key, j)
    right_keys = list(key for _, key in windows(right))
    shared = set()
    covered_a = bytearray(len(left.tokens))
    covered_b = bytearray(len(right.tokens))
    spans = []
    for i, key in windows(left):
        if key not in first_position:
            continue
        covered_a[i:i + WINDOW] = b"\x01" * WINDOW
        shared.add(key)
        if spans and spans[-1][2] == i + WINDOW - 1:
            start, other, end = spans[-1]
            next_j = other + i - start
            if next_j < len(right_keys) and right_keys[next_j] == key:
                spans[-1] = (start, other, end + 1)
                continue
        spans.append((i, first_position[key], i + WINDOW))
    for j, key in enumerate(right_keys):
        if key in shared:
            covered_b[j:j + WINDOW] = b"\x01" * WINDOW
    # All windows contribute to totals even when the examples are capped.
    examples = []
    for i, j, end in sorted(spans, key=lambda s: s[0] - s[2])[:MAX_EXAMPLES]:
        examples.append({"word_count": end - i,
                         "document": passage(left, i, end),
                         "reference": passage(right, j, j + end - i)})
    return sum(covered_a), sum(covered_b), len(spans), examples


def sentence_ranges(words):
    # A blank line also ends a sentence. Single line wraps are common in PDFs.
    start = 0
    result = []
    for end in range(1, len(words.tokens) + 1):
        if end < len(words.tokens):
            gap = words.text[words.offsets[end - 1][1]:words.offsets[end][0]]
            if not re.search(r"[.?!।。！？]|\n\s*\n", gap):
                continue
        if 6 <= end - start <= 80:
            result.append((start, end))
        start = end
    return result


def wording_examples(left, right, warnings):
    """Secondary lexical leads, kept out of exact coverage and conclusions."""
    a, b = sentence_ranges(left), sentence_ranges(right)
    if not a or not b:
        return []
    if max(len(a), len(b)) > MAX_SENTENCES:
        warnings.append("Similar wording checks use the first 400 eligible sentences on each side. Phrase coverage still uses both full texts.")
    a, b = a[:MAX_SENTENCES], b[:MAX_SENTENCES]
    segments = [doc.tokens[i:j] for doc, rows in ((left, a), (right, b)) for i, j in rows]
    vectorizer = TfidfVectorizer(lowercase=False, tokenizer=str.split, token_pattern=None,
                                 ngram_range=(1, 2), sublinear_tf=True, norm="l2")
    vectors = vectorizer.fit_transform(" ".join(s) for s in segments)
    matrix = (vectors[:len(a)] @ vectors[len(a):].T).tocoo()
    # Do not show pairs already explained by a shared exact phrase.
    keys = [{tuple(s[i:i+WINDOW]) for i in range(len(s)-WINDOW+1)} for s in segments]
    candidates = []
    for i, j, score in zip(matrix.row, matrix.col, matrix.data):
        if score >= NEAR_THRESHOLD and keys[i].isdisjoint(keys[len(a)+j]):
            candidates.append((float(score), int(i), int(j)))
    output, used_a, used_b = [], set(), set()
    for score, i, j in sorted(candidates, key=lambda r: (-r[0], r[1], r[2])):
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        output.append({"cosine": round(min(score, 1.0), 4),
                       "document": passage(left, *a[i]), "reference": passage(right, *b[j])})
        if len(output) == 5:
            break
    return output


def compare_documents(document: Document, reference: Document, semantic: bool = True):
    from .semantic_review import semantic_review
    sides, warnings = [], []
    for label, source in (("Your document", document), ("Reference", reference)):
        try:
            sides.append(tokenize(source.text))
        except DocumentError as error:
            raise DocumentError(f"{label} — {error}") from None
        warnings.extend(f"{label} — {msg}" for msg in source.warnings)
    left, right = sides
    count_a, count_b, span_count, examples = exact_matches(left, right)
    same = left.tokens == right.tokens
    leads = [] if same else wording_examples(left, right, warnings)
    if span_count > MAX_EXAMPLES:
        warnings.append(f"The {MAX_EXAMPLES} longest examples are shown. Both coverage values include all matches.")

    def summary(side, kind, matched):
        total = len(side.tokens)
        return {"format": kind, "word_count": total, "matched_words": matched,
                "coverage_percent": round(100 * matched / total, 2)}

    return {
        "analysis_status": "success", "engine": "word_overlap_v1",
        "minimum_phrase_words": WINDOW, "same_word_sequence": same,
        "document": summary(left, document.kind, count_a),
        "reference": summary(right, reference.kind, count_b),
        "passage_count": span_count, "passages": examples,
        "similar_wording": leads, "warnings": warnings,
        "semantic": semantic_review(left, right, semantic),
        "interpretation": "Coverage counts words in shared phrases. Common wording and cited quotations also count. Review the source and citations before drawing conclusions."
    }
