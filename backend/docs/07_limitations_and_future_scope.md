# 07 · Limitations and future scope

**Current use** — A research prototype for inspecting URL strings and explaining a model score. A low score cannot confirm that a website is safe. A high score cannot establish fraud.

## What still fails?

| Limitation | Observation | Why it matters |
|---|---|---|
| New sources | Frozen ML FPR rose from 3.13% internally to 20.78% externally. The ML model missed 306 of the 2,205 external phishing URLs. | Frequent false alarms can reduce trust, and genuine threats can still receive low scores. |
| Source imbalance | The internal hybrid reported 0% FPR on PhiUSIIL and 9% on URL-Phish. | An aggregate rate can hide a failure for one source. |
| Formatting shortcuts | WWW was the largest absolute contributor in 95.11% of external ML errors. | A legitimate page can have a long path, no WWW or an account-related keyword. |
| Limited domain knowledge | Curated brands and lookalike mappings cover a subset of names and scripts. | A benign name may resemble a brand. A new brand may have no match at all. |
| Filtered external data | Domain filtering removed about 69% of available phishing records and 26% of legitimate records after deduplication. | The remaining cases represent a selected population. |
| No page or email context | The input is the URL text. | An unchanged URL can serve different content over time. A deceptive email may have no link. |
| Score interpretation | The API marks its ML score as uncalibrated. | A score displayed as 99.84% cannot be presented as a measured chance of fraud. |
| Scope of testing | There were 62 designed scenarios and no prospective time-based study. | Small selected tests cannot establish coverage of future attacks. |

## Proposed next study

**Question.** Can a wider range of legitimate URLs reduce false alarms without losing phishing recall on unfamiliar sources?

1. **Define the comparison first.** Retain frozen V3 ML at 0.59 as the baseline. Choose a primary measure such as recall at a fixed false positive budget. Record the original targets before training.
2. **Improve development data.** Include labelled legitimate account pages, help pages, paths, query strings, links without WWW and internationalized domains. Record source, collection time, label provenance and duplicates. Audit ambiguous labels.
3. **Separate the data.** Keep related domains together. Hold out an unused source or a later collection period for final evaluation. CompPhish has informed the V4 experiments and now serves as a diagnostic set.
4. **Change one thing at a time.** Compare data expansion, model changes and rule policy changes separately. Select the threshold on validation data only. Evaluate calibration on separate data if the UI needs a probability.
5. **Freeze and compare.** Record code, environment, feature order, file hashes and model settings. Score the baseline and new candidate on the same fresh URLs. Report paired changes, abstentions and confidence intervals that account for clustering by domain.
6. **Report failed targets.** If a target remains out of reach, show the recall versus false positive trade-off. Keep the untouched evaluation for reporting rather than repeatedly choosing new thresholds on it.

| Original target | Internal hybrid | External hybrid |
|---|---:|---:|
| Overall recall ≥ 95% | 95.15%, met | 86.35%, missed |
| Overall FPR ≤ 5% | 3.09%, met | 21.18%, missed |
| Lowest source recall ≥ 90% | 94.58%, met | One external collection, reported above |
| Highest source FPR ≤ 5% | 9.00%, missed | One external collection, reported above |

## Engineering and broader EDI work

- Test whether users understand a conflicting result and whether they can identify the registered domain. Compare the separate display with the earlier combined verdict in a controlled study.
- Avoid unnecessary storage of full URLs. Query strings and paths may contain personal data. Use invented inputs for classroom demonstrations.
- Benchmark API response time including SHAP and compare warm and cold requests before making speed claims.
- Evaluate future email or page-context modules separately. Give plagiarism and copyright modules their own labels, test data and success criteria.

**Evidence to preserve** — model and manifest, dataset versions and hashes, split identities, threshold-selection table, final test reports, API examples, automated test summaries and exact dependency versions. Keep a new run in a separate location so earlier results remain traceable.

---

[Guide](01_research_gaps.md) · [Previous](06_research_contributions.md) · [Next](08_api_documentation.md)
