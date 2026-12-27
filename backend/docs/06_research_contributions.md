# 06 · What the team contributed

## A short answer for the review

> We built a service that can examine a URL before anyone opens the page. We tested it on domains kept out of training and then on a different dataset. The model made many more false alerts on the second test. We used TreeSHAP to investigate those mistakes. We also measured what happened when brand rules changed a decision. That evidence led us to show the model prediction and domain warnings separately.

## Evidence behind each claim

| Contribution | Evidence to show the reviewer | Boundary of the claim |
|---|---|---|
| A common URL analysis pipeline | One input string, 30 structural and lexical features, six domain features and a FastAPI response. | Page content, message intent and redirects are outside scope. |
| Evaluation across domain groups and sources | 32,000 rows, 25,738 groups and zero reported cross-split domain overlap. An additional 8,211 URLs remained after external filtering. | Similar campaigns can span domains. The filtered sample differs from everyday traffic. |
| An error investigation | On CompPhish, WWW ranked first in absolute contribution for 1,478 of 1,554 ML errors. Removing it alone did not improve Gradient Boosting. | Explanations describe this fitted model. They do not prove what caused a website to be malicious. |
| A controlled rule comparison | Keep the model and threshold fixed. Record every change after turning on rule overrides. | The external result was mixed. The rules recovered five phishing cases and introduced 25 new false alerts. |
| A change to the interface | `separate_indicators_v1` preserves the model classification, domain reasons, explanation and recommendation. | User comprehension and the end-to-end value of this display have yet to be evaluated. |

## Why the rule comparison matters

Consider two different questions. Does the model score a URL highly? Does the hostname resemble a known brand? A common name can occur in a legitimate domain. An official domain can also receive a high ML score. A single combined label hides that disagreement.

The historical hybrid responded to one false alert on the internal test by abstaining. It still got the same 4,656 cases correct as ML. On the external test it got 6,637 correct, compared with 6,657 for ML. The interface now exposes the evidence so that users can see a conflict. The underlying model still uses six domain features.

## A fair comparison with past work

- **PhishCatcher** examines web spoofing in a browser. The EDI service can examine text before page load, at the cost of losing page-level evidence.
- **D-Fence** handles entire emails. Our URL component could support a future mail workflow. A URL alone cannot determine the intent of a message.
- **Cross-dataset research** already examines poor transfer. The contribution here is a documented measurement on this pipeline and a decision about how to present conflicting evidence.

Use the [literature comparison](01_research_gaps.md) for citations and the [experiment tables](04_experimental_results.md) for the underlying counts.

## Claims to avoid

| Avoid saying | Defensible alternative |
|---|---|
| “We beat the research papers.” | “We evaluated a different input and task. A direct ranking would require matched evaluation conditions.” |
| “Our system is 99.88% accurate.” | “That was an early V2 internal result. Frozen V3 ML achieved 96.08% internally and 81.07% externally.” |
| “Our hybrid makes the model more accurate.” | “The external rules detected five additional cases but reduced overall correct decisions by 20.” |
| “Our detector catches all phishing.” | “All 37 designed suspicious cases triggered alerts. The external ML test still missed 306 phishing URLs.” |
| “This is the first such system.” | “We used established methods and documented what their combination achieved on our evaluation sets.” |

## What to show in a two-minute review

1. **First 30 seconds** — Explain the URL-only scope and name the two papers from the review.
2. **Next 30 seconds** — Compare one reserved lookalike with an official account URL. Point to the registered domain and ML score.
3. **Next 40 seconds** — Show the internal and external results. Explain one false alert with SHAP.
4. **Final 20 seconds** — Describe the rule trade-off and the planned fresh-data test.

Each team member should be able to trace the same example from the frontend request through validation, feature extraction, scoring, explanation and display.

---

[Guide](01_research_gaps.md) · [Previous](05_explainable_ai.md) · [Next](07_limitations_and_future_scope.md)
