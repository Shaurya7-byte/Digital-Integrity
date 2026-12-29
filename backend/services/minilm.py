"""Local inference for sentence-transformers/all-MiniLM-L6-v2 on desktop CPUs.

The converted encoder stores FP16 weights. Matrix operations use FP32.
No model code is downloaded or run. See backend/models/minilm/NOTICE.md.
"""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import Lock
import unicodedata as ud

import numpy as np
from scipy.special import ndtr, softmax
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1] / "models" / "minilm"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHECKSUM = "d25bb67927301e38c7dbae7c35fe8297f3410734df807d4c7b2964affdcb3ee5"
VOCAB_CHECKSUM = "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3"
LOCK = Lock()
LIMIT = 256
BATCH = 8


class ModelUnavailable(Exception):
    pass


def _verify(path, expected):
    digest = sha256()
    with path.open("rb") as stream:
        for piece in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(piece)
    if digest.hexdigest() != expected:
        raise ModelUnavailable("Model files differ from this release.")


@lru_cache(maxsize=1)
def _load():
    try:
        _verify(ROOT / "encoder.npz", CHECKSUM)
        _verify(ROOT / "vocab.txt", VOCAB_CHECKSUM)
        vocab = {word: idx for idx, word in enumerate(
            (ROOT / "vocab.txt").read_text(encoding="utf-8").splitlines())}
        with np.load(ROOT / "encoder.npz", allow_pickle=False) as src:
            weights = {name: src[name].astype(np.float32) for name in src.files}
    except (OSError, ValueError, EOFError) as exc:
        raise ModelUnavailable("Model files could not be opened.") from exc
    return vocab, weights


def _basic_tokens(text):
    """BERT uncased token boundaries for ordinary English prose."""
    pieces = []
    for char in text:
        if char.isspace():
            pieces.append(" ")
        elif ud.category(char).startswith("C") or char == "\ufffd":
            continue
        elif (ud.category(char).startswith("P") or (char.isascii() and not char.isalnum())
              or "\u4e00" <= char <= "\u9fff"):
            pieces.extend((" ", char, " "))
        else:
            pieces.append(char)
    lower = ud.normalize("NFD", "".join(pieces).lower())
    return "".join(c for c in lower if ud.category(c) != "Mn").split()


def wordpieces(text, vocab):
    """Greedy longest-prefix WordPiece. Oversized sentences are skipped, never cut."""
    ids = [vocab["[CLS]"]]
    for word in _basic_tokens(text):
        start, result = 0, []
        while start < len(word) and len(word) <= 100:
            for stop in range(len(word), start, -1):
                part = ("" if start == 0 else "##") + word[start:stop]
                if part in vocab:
                    result.append(vocab[part])
                    start = stop
                    break
            else:
                break
        ids.extend(result if start == len(word) else [vocab["[UNK]"]])
        if len(ids) >= LIMIT:
            return None
    return ids + [vocab["[SEP]"]]


def _forward(batch, weights):
    """Six Transformer blocks, masked mean pooling and L2 normalization."""
    count, length = len(batch), max(map(len, batch))
    ids = np.zeros((count, length), dtype=np.int32)
    for row, sequence in enumerate(batch):
        ids[row, :len(sequence)] = sequence
    valid = ids != 0

    def norm(values, layer):
        centered = values - values.mean(axis=-1, keepdims=True)
        scale = np.sqrt((centered * centered).mean(axis=-1, keepdims=True) + 1e-12)
        return (centered / scale) * weights[layer + ".weight"] + weights[layer + ".bias"]

    def dense(values, layer):
        return values @ weights[layer + ".weight"].T + weights[layer + ".bias"]

    x = (weights["embeddings.word_embeddings.weight"][ids]
         + weights["embeddings.token_type_embeddings.weight"][0]
         + weights["embeddings.position_embeddings.weight"][:length])
    x = norm(x, "embeddings.LayerNorm")
    for index in range(6):
        prefix = f"encoder.layer.{index}."

        def heads(kind):
            projected = dense(x, prefix + "attention.self." + kind)
            return projected.reshape(count, length, 12, 32).transpose(0, 2, 1, 3)

        query, key, value = heads("query"), heads("key"), heads("value")
        logits = (query @ key.swapaxes(-1, -2)) * np.float32(32 ** -0.5)
        logits = np.where(valid[:, None, None, :], logits, -1e4)
        context = (softmax(logits, axis=-1) @ value).transpose(0, 2, 1, 3)
        context = context.reshape(count, length, 384)
        x = norm(x + dense(context, prefix + "attention.output.dense"),
                 prefix + "attention.output.LayerNorm")
        hidden = dense(x, prefix + "intermediate.dense")
        hidden *= ndtr(hidden)  # Gaussian error linear unit (GELU)
        x = norm(x + dense(hidden, prefix + "output.dense"), prefix + "output.LayerNorm")
    pooled = (x * valid[:, :, None]).sum(axis=1) / valid.sum(axis=1, dtype=np.float32)[:, None]
    return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)


def embed(sentences):
    """Return vectors by input index, excluding text beyond the token budget."""
    with LOCK:
        vocab, weights = _load()
        encoded = [wordpieces(s, vocab) for s in sentences]
        order = sorted((i for i, seq in enumerate(encoded) if seq is not None),
                       key=lambda i: len(encoded[i]))
        output = {}
        with threadpool_limits(limits=2, user_api="blas"):
            for start in range(0, len(order), BATCH):
                rows = order[start:start + BATCH]
                vectors = _forward([encoded[i] for i in rows], weights)
                output.update(zip(rows, vectors))
        return output
