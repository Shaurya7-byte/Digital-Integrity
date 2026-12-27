# 05 · Explaining a score with TreeSHAP

**Start with a mistake.** The model scored `https://accounts.google.com` at 0.707463. The absence of WWW and a keyword match pushed the score above the 0.59 threshold. The domain check recognized the registered domain. Seeing both results explains why the API reports a conflict.

## Read one explanation

SHAP stands for SHapley Additive exPlanations. TreeSHAP attributes the output of a tree model to its input features. Positive values push this model toward phishing. Negative values push it toward legitimate. The magnitudes below use **log-odds**.

| Feature on the account URL | Observed value | Contribution |
|---|---:|---:|
| `has_www` | 0 | +2.467764 |
| `suspicious_keyword_count` | 1 | +1.120536 |
| `uses_https` | 1 | −0.677423 |
| `url_entropy` | 3.810081 | −0.442186 |
| `path_length` | 0 | −0.398741 |

The model starts with a base value of −0.338721. The five displayed contributions sum to +2.069950. The remaining 31 together contribute approximately −0.848137, giving a raw prediction near +0.883092.

```text
raw prediction = base value + sum of all 36 contributions
model score    = 1 / (1 + exp(−raw prediction))
               = 1 / (1 + exp(−0.883092))
               ≈ 0.707463
```

The top five alone cannot reconstruct the complete score. The reported checks on all 8,211 external records passed. Additivity verifies that the explanation reconstructs the model output. It does not verify the ground truth. The API's 70.75% display is a scaled model score. It does not establish that 70.75% of similar URLs are malicious.

## Compare two other cases

| URL string | Score | What mattered |
|---|---:|---|
| `https://www.google.com` | 0.018397 | WWW contributed −1.385189 and HTTPS −1.303323. The model and domain check were consistent. |
| `https://g00gle.example/login` | 0.998445 | Missing WWW contributed +2.434519, path length +1.281716 and potential impersonation +1.065572. A character substitution also triggered a domain warning. |

The second example is a reserved test name. It shows intended behaviour on a constructed input. It provides no evidence about a live site.

## Global external audit

For each feature, average the absolute SHAP values over all external rows. Divide that average by the sum of all 36 averages for the importance share. An absolute value measures strength in either direction. A signed average preserves direction and can cancel opposite effects.

| Feature | Mean absolute SHAP | Share |
|---|---:|---:|
| WWW | 1.9784 | 37.89% |
| Digit ratio | 0.6148 | 11.77% |
| Path length | 0.4444 | 8.51% |
| URL entropy | 0.3718 | 7.12% |
| URL length | 0.3622 | 6.94% |
| HTTPS | 0.2451 | 4.69% |
| Slash count | 0.1764 | 3.38% |

The reported combined share of WWW, HTTPS, path length and slash count was 54.47%. The six domain features together contributed 0.45%. A small global share can coexist with a large contribution for a rare example.

### What did the errors reveal?

- **1,248 false positives.** The signed mean for WWW was +2.1789. Only about 6.65% of these rows contained WWW.
- **306 false negatives.** URL entropy averaged −0.4254, digit ratio −0.2953 and path length −0.2616 in signed contributions.
- **1,554 total ML errors.** WWW was the largest absolute contribution on 1,478 errors, or 95.11%. This statistic measures how often it ranked first. It differs from its 37.89% share across all rows.

A large contribution does not establish causation. Retraining without WWW alone raised the external Gradient Boosting FPR from 29.10% to 39.81% at the same default threshold. Other correlated fields can carry similar information. [See the ablations](04_experimental_results.md).

**Method reference** — [SHAP TreeExplainer documentation](https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html) explains raw output, tree-path-dependent background data and how feature dependence affects attributions.

---

[Guide](01_research_gaps.md) · [Previous](04_experimental_results.md) · [Next](06_research_contributions.md)
