# Sentence meaning review

## A one-minute demonstration

In **Text similarity**, click **Robot example** and **Compare texts**. The shared phrase coverage is zero on each side. The closest sentence pair still has a cosine near 0.56. Read both sentences and decide which details agree.

Next click **Try negation** and **Compare texts**. Adding “does not” reverses the claim, yet the cosine rises to about 0.80. The warning asks you to examine that disagreement. This is a useful reminder to read the evidence even for a high score.

| Compare the first robotics sentence with | Observed cosine | Interpretation |
| --- | ---: | --- |
| Itself | 1.0000 | Same sentence |
| The reformulation about high-frequency sound waves | 0.5635 | Related idea with different wording |
| The sentence denying sensor use | 0.8017 | Related topic, conflicting claims |
| The library sentence | −0.0044 | Unrelated example |

Run the same tests through **Upload files** using 06 in demo_text as the first document and 07, 08 and 09 as references. Small numerical differences may occur. These are examples, not a validation dataset.

## How it works

- Five-word phrase coverage and TF-IDF suggestions still work independently. The two percentages count text positions. A semantic score never changes those counts.
- The English [all-MiniLM-L6-v2 model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) converts each sentence into a vector of 384 numbers. The local CPU code uses the supplied vocabulary, six Transformer layers, a masked average of token representations and length normalization.
- The dot product of two unit vectors gives cosine similarity, ranging from −1 to 1. It measures closeness in the model's representation. Even a weak or irrelevant pair will be closest when there is no better candidate.
- For each document sentence, the system retrieves the closest reference sentence. It shows the top pair followed by up to three more pairs that differ in wording. The result includes inclusive word positions and excerpts. It is a retrieval aid without a numerical decision threshold.
- If a negation cue occurs in only one sentence, the app flags it. A change in the list of digit strings also triggers a note. Neither heuristic understands logic. Antonyms, scope, changed units and differences expressed without digits can still be missed. A warning may also appear on a perfectly good paraphrase.

The cosine is neither a document-wide grade nor proof of plagiarism. Cited text, standard definitions and common topics can all generate high scores. No other document or website is searched.

## Limits and controls

The model targets English. A Latin-script check removes mostly non-Latin segments but cannot identify a language. Text is split on common sentence boundaries and blank lines. Abbreviations, tables and PDF extraction can alter those boundaries. Each side contributes up to 100 distinct sentences of 5 to 80 words and at most 700 characters each. Inputs beyond 256 model tokens are skipped, with a warning. Longer papers may need to be divided into sections. The full inputs still count for exact phrase coverage within the normal document limits.

Uncheck **Compare sentence meaning** to use the older checks alone. Both existing text API routes accept the optional boolean field `semantic`, enabled by default. In the result, inspect `semantic.status` before using `semantic.pairs`. The four states are `ready`, `off`, `insufficient` and `unavailable`. Missing or altered model assets disable this check while leaving phrase comparison available.

## Verification and next experiment

For a conversion check, the included model was compared to the official FP32 ONNX model on 18 English sentences. The largest observed absolute difference between corresponding pairwise cosines was below 0.00031. This checks the numerical implementation on those inputs. It cannot tell us how often the model retrieves a correct paraphrase.

For a research comparison, independently label unseen source passages for verbatim reuse, genuine paraphrase, topic-only similarity, contradiction and unrelated text. Include properly cited examples. Keep each source and every rewrite together in a single split. Compare exact phrases, TF-IDF and MiniLM on the same queries. Measure recall at the same number of returned candidates and the fraction of contradictory pairs a reader would see. Report exclusions and inspect negations separately. Use separate development data for any threshold, then freeze it before evaluating held-out sources.
