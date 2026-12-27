# 04 · Experimental results

**Main finding.** At the fixed threshold of 0.59, V3 ML correctly classified 4,656 of 4,846 internal URLs and 6,657 of 8,211 external URLs. The largest practical concern was false alerts on unfamiliar legitimate URLs.

All results below are from the reported project runs. Percentages are rounded. ROC-AUC and average precision use a 0–1 scale. Earlier versions and exploratory reruns used different conditions.

## 1. What counts as success?

An alert predicts phishing. TP and TN count correct phishing and legitimate decisions. FP counts legitimate URLs that triggered an alert. FN counts phishing URLs classified as low risk. U counts abstentions. In the historical hybrid policy, medium and high both count as alerts.

| Metric | Calculation | Question |
|---|---|---|
| Overall correct rate | (TP + TN) / all rows | How many inputs got the right decision? |
| Coverage | (all rows − U) / all rows | How often did the system decide? |
| Decided accuracy | (TP + TN) / (all rows − U) | Among decisions, how many were right? |
| Precision | TP / (TP + FP) | How many alerts were right? |
| Alert recall | TP / all phishing rows | How many phishing URLs triggered alerts? |
| Alert FPR | FP / all legitimate rows | How many legitimate URLs triggered alerts? |
| Alert F1 | 2 × precision × recall / (precision + recall) | How do precision and alert recall balance? |

An abstention receives no credit as a correct decision. It stays in the denominator for its true class. Here all abstentions on the test and external sets occurred on legitimate rows.

## 2. How the experiments evolved

### V1 and V2 exposed the source problem

On the first 20,000 URLs, 16,000 were used for training and 4,000 for evaluation. In V1, the 30-feature Gradient Boosting model achieved 99.85% accuracy. Removing HTTPS reduced accuracy to 94.02%, removing WWW alone gave 99.72%, and removing both gave 94.18%. The early 16-case check yielded only 11 expected matches for the full models and 12 for reduced variants.

| V2 Gradient Boosting | Features | Internal accuracy | Internal F1 | URL-Phish accuracy | URL-Phish FP / FN |
|---|---:|---:|---:|---:|---:|
| Baseline | 30 | 99.85% | 99.82% | 51.92% | 2,398 / 6 |
| Enhanced | 36 | 99.88% | 99.85% | 51.92% | 2,398 / 6 |
| Reduced baseline | 28 | 94.18% | 92.83% | 52.12% | 2,357 / 37 |
| Reduced enhanced | 34 | 94.02% | 92.63% | 52.16% | 2,355 / 37 |

The balanced external set had 2,500 legitimate URLs. The V2 enhanced model flagged 2,398 of them, a 95.92% FPR. It caught nearly every phishing URL by alerting on nearly everything. The team then expanded development to two sources. V2 and V3 external scores use different datasets, so their difference cannot measure the gain from retraining.

### V3 model selection

Twelve candidates trained on 22,375 examples. The table shows validation accuracy for 4,779 rows at 0.50. Reduced enhanced omits WWW and HTTPS. The 32-feature version also omits slash count and path length.

| Inputs | Features | Logistic Regression | Random Forest | Gradient Boosting |
|---|---:|---:|---:|---:|
| Full baseline | 30 | 88.91% | 96.55% | 96.30% |
| Full enhanced | 36 | 88.93% | 96.42% | 96.34% |
| Reduced enhanced | 34 | 85.33% | 93.76% | 88.28% |
| Further reduced enhanced | 32 | 85.25% | 93.07% | 87.74% |

The baseline Random Forest led on accuracy at 0.50. The enhanced Gradient Boosting model led on validation ROC-AUC at 0.9931. The final choice also considered how many phishing cases were caught and how often each source produced false positives.

The team evaluated 91 thresholds per model, or 1,092 configurations. **None met all four targets.** The fallback kept overall recall at least 95%, overall FPR at most 5% and minimum source recall at least 90%, then prioritized the smallest worst-source FPR. The selected 36-feature model at 0.59 had 95.00% recall, 2.52% FPR, 94.89% minimum source recall and 7.33% worst-source FPR.

Raising its threshold from 0.50 to 0.59 reduced validation false alerts from 93 to 66 and increased missed phishing URLs from 82 to 108. This choice traded 27 fewer false alarms for 26 additional misses.

### Validation ablation at the same 0.59 threshold

| Approach | TP | TN | FP | FN | Overall correct | Recall | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline ML | 2,046 | 2,554 | 65 | 114 | 96.25% | 94.72% | 2.48% |
| Baseline hybrid | 2,047 | 2,554 | 65 | 113 | 96.28% | 94.77% | 2.48% |
| Enhanced ML | 2,052 | 2,553 | 66 | 108 | 96.36% | 95.00% | 2.52% |
| Enhanced hybrid | 2,053 | 2,553 | 66 | 107 | 96.38% | 95.05% | 2.52% |

All validation cases received a decision. Six extra domain features corresponded to six more detected phishing cases and one more false alert for ML. Switching on the rules added one correct detection. Such small changes do not establish a reliable improvement.

## 3. Frozen V3 evaluation

The local reports are `datasets/final_test_report_v3.json` and `datasets/compphish_report_v3.json`. Hybrid means the experimental `hybrid_v1` policy. The current API returns separate indicators.

| Evaluation | TP | TN | FP | FN | U | Total |
|---|---:|---:|---:|---:|---:|---:|
| Internal ML | 2,120 | 2,536 | 82 | 108 | 0 | 4,846 |
| Internal hybrid | 2,120 | 2,536 | 81 | 108 | 1 | 4,846 |
| CompPhish ML | 1,899 | 4,758 | 1,248 | 306 | 0 | 8,211 |
| CompPhish hybrid | 1,904 | 4,733 | 1,272 | 301 | 1 | 8,211 |

| Evaluation | Correct | Decided accuracy | Coverage | Precision | Recall | FPR | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Internal ML | 96.08% | 96.08% | 100.00% | 96.28% | 95.15% | 3.13% | 95.71% |
| Internal hybrid | 96.08% | 96.10% | 99.98% | 96.32% | 95.15% | 3.09% | 95.73% |
| CompPhish ML | 81.07% | 81.07% | 100.00% | 60.34% | 86.12% | 20.78% | 70.96% |
| CompPhish hybrid | 80.83% | 80.84% | 99.99% | 59.95% | 86.35% | 21.18% | 70.77% |

The ML ranking metrics were ROC-AUC 0.9926 and average precision 0.9904 internally, versus 0.9010 and 0.7704 externally. Ranking quality and classification at one threshold answer different questions.

### Why the pooled number hides a problem

| Internal hybrid slice | Correct | Alert recall | Alert FPR |
|---|---:|---:|---:|
| PhiUSIIL | 97.64% | 94.58% | 0 / 1,718 = 0.00% |
| URL-Phish | 93.44% | 96.00% | 81 / 900 = 9.00% |
| Overall | 96.08% | 95.15% | 81 / 2,618 = 3.09% |

The internal hybrid achieved three targets. Overall recall reached 95%, overall FPR stayed below 5%, and each source reached 90% recall. The worst-source FPR exceeded 5%. Both overall targets failed on CompPhish.

### What changed on CompPhish?

The rules changed 31 outcomes. Five missed phishing URLs became alerts. Twenty-five correct legitimate decisions became false alerts. One existing false alert became uncertain. The net result was 24 more false alerts and 20 fewer correct decisions. This motivated showing the domain evidence separately.

## 4. Designed scenarios

The 62-case benchmark used expected behaviour, rather than independently confirmed live threats. Its 37 suspicious scenarios covered brand tokens, character substitutions, IP addresses, misleading subdomains, Punycode, spelling similarity, Unicode lookalikes and user information in URLs.

| Scenario group | Cases | ML expected matches | Hybrid expected matches | Hybrid abstentions |
|---|---:|---:|---:|---:|
| Suspicious patterns | 37 | 37 | 37 | 0 |
| Official domains | 10 | 10 | 10 | 0 |
| Official login and support | 10 | 3 | 3 | 7 |
| Non-brand controls | 5 | 2 | 2 | 0 |
| **Total** | **62** | **52** | **52** | **7** |

Both approaches matched 83.87% of expectations. The hybrid turned seven wrong alerts into abstentions. They still failed the expected low-risk outcome.

## 5. V4 diagnostic experiments

After studying CompPhish errors, the team tested ten variants. Reusing the same collection makes these exploratory comparisons. The frozen model remains V3.

| Feature set | RF accuracy | RF FPR | GB accuracy | GB recall | GB FPR | GB ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Full enhanced, 36 | 75.65% | 29.37% | 76.01% | 89.93% | 29.10% | 0.9010 |
| Without WWW, 35 | 72.10% | 33.12% | 67.26% | 86.53% | 39.81% | 0.8633 |
| Without WWW and HTTPS, 34 | 76.09% | 26.97% | 78.52% | 82.13% | 22.81% | 0.8805 |
| Further reduced enhanced, 32 | 75.28% | 27.96% | 70.25% | 85.40% | 35.31% | 0.8653 |
| Further reduced baseline, 26 | 74.79% | 29.04% | 70.50% | 85.49% | 35.00% | 0.8631 |

RF means Random Forest. GB means Gradient Boosting. These are CompPhish metrics at the default 0.50 operating point. The 76.01% full GB result and 81.07% frozen result use different thresholds.

| Candidate with a validation-selected threshold | Threshold | External accuracy | External recall | External FPR |
|---|---:|---:|---:|---:|
| Full enhanced GB | 0.59 | 81.07% | 86.12% | 20.78% |
| Full enhanced RF | 0.58 | 79.04% | 86.94% | 23.86% |
| Without WWW RF | 0.47 | 71.09% | 87.71% | 35.01% |

None met every original validation target. An exploratory sweep on CompPhish found at most 55.83% recall among tested variants at FPR ≤ 5% (34-feature GB). Full GB reached 53.51% under that constraint, 74.01% at FPR ≤ 10% and 85.85% at FPR ≤ 20%. These figures use external labels to explore possible thresholds. A future model needs fresh data for its final evaluation.

---

[Guide](01_research_gaps.md) · [Previous](03_dataset_analysis.md) · [Next](05_explainable_ai.md)
