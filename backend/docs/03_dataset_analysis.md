# 03 · Where the URLs came from

**Project convention** — 0 means legitimate and 1 means phishing. Establish the label meaning before combining sources. A reversed label would turn a correct prediction into an apparent error.

## Source register

| Published source | Total | Legitimate | Phishing | Raw labels | Use in this project |
|---|---:|---:|---:|---|---|
| [PhiUSIIL, UCI](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset), Prasad and Chandra | 235,795 | 134,850 | 100,945 | 1 legitimate, 0 phishing | Reverse once with `1 - label`. Use 20,000 URLs in development. |
| [URL-Phish V2, Mendeley Data](https://doi.org/10.17632/65z9twcx3r.2), Dam Minh and Tran Cong | 116,600 | 100,000 | 16,600 | 0 legitimate, 1 phishing | First a V2 transfer check. Later a source of 12,000 V3 development rows. |
| [CompPhish V4, Mendeley Data](https://doi.org/10.17632/fmbs4kp9wz.4), Goenka | 15,358 | 8,154 | 7,204 | 0 legitimate, 1 phishing | Filtered external evaluation of V3. Later reused for diagnosis. |

Dataset version numbers belong to the publishers. They are separate from the EDI model versions. The published counts and labels match the project descriptions. Exact local file versions require the original download records or hashes.

## Preparing comparable inputs

The sources supply different columns. PhiUSIIL includes page information, URL-Phish supplies precomputed URL statistics, and CompPhish offers associated HTML. The project derives its own features from the URL text so that the API can obtain the same inputs at prediction time. Class labels, source names, domain groups and raw strings stay outside the numeric model inputs.

1. Check missing fields and label values, normalize labels once and identify duplicate URLs or conflicting labels.
2. Parse valid HTTP or HTTPS URLs. Group normalized hosts by registrable domain when available, with the host as a fallback. Keep the original string for feature extraction.
3. Keep all rows from each domain group together when splitting. For example, `www.example.org` and `shop.example.org` share `example.org`.
4. Learn only from training rows. Use validation rows for model and threshold selection. Freeze the choice before opening the held-out results.

### Early data audit

The 20,000 PhiUSIIL examples comprised 11,458 legitimate and 8,542 phishing URLs across 15,979 domains. The audit found 3,812 repeated feature records. Distinct strings can produce the same numeric measurements. These are different from duplicated URL strings.

Only 11 phishing rows had a misleading subdomain indicator and 48 had a potential impersonation flag. The homoglyph detector fired zero times. V2 added a brand token feature, present on 55 phishing rows and zero legitimate rows. These small counts limit what a model can learn about lookalikes.

### URL-Phish filtering

The publisher describes unique URLs. The local audit still counted 1,369 duplicate URL entries, with zero conflicting URLs and zero invalid rows. Preserve both observations and check the original download and normalization when reproducing the work.

| Step | Records remaining |
|---|---:|
| Input | 116,600 |
| Remove 1,369 duplicate entries | 115,231 |
| Remove 22,833 rows sharing domains with the earlier pool | 92,398 |
| Eligible legitimate and phishing rows | 85,921 + 6,477 |
| Balanced V2 evaluation subset | 2,500 + 2,500 |

The earlier comparison pool contained 175,509 domain groups. The V2 evaluation subset contained 4,353 groups with zero reported overlap. Once URL-Phish contributed training examples to V3, it ceased to be a new external source for V3.

## V3 development set and split

The final table has 32,000 rows and 40 columns. There are 36 ML inputs and four metadata fields for the URL, label, source and domain group. The build reported zero duplicate URLs, failed extractions or missing values.

| Partition | PhiUSIIL legit / phish | URL-Phish legit / phish | All legit / phish | Rows | Groups |
|---|---:|---:|---:|---:|---:|
| Train | 8,021 / 5,954 | 4,200 / 4,200 | 12,221 / 10,154 | 22,375 | 18,123 |
| Validation | 1,719 / 1,260 | 900 / 900 | 2,619 / 2,160 | 4,779 | 3,869 |
| Test | 1,718 / 1,328 | 900 / 900 | 2,618 / 2,228 | 4,846 | 3,746 |
| **Total** | **11,458 / 8,542** | **6,000 / 6,000** | **17,458 / 14,542** | **32,000** | **25,738** |

The reported grouped split approximates 70% / 15% / 15%, preserving source and class proportions as far as the groups allow. All three pairwise domain intersections were empty. The internal test therefore contains new domains from two familiar sources. Shared hosting, copied templates or related campaigns can still connect different domains.

### Why source matters

| Feature | PhiUSIIL legitimate | URL-Phish legitimate | PhiUSIIL phishing | URL-Phish phishing |
|---|---:|---:|---:|---:|
| HTTPS present | 100.00% | 33.38% | 49.11% | 81.25% |
| Mean path length | 0.00 | 4.10 | 8.98 | 13.34 |

The association between HTTPS and the class reverses across the two collections. A model may learn how a dataset was assembled. The external evaluation tests how well those learned patterns travel.

## CompPhish screening

The spreadsheet contained `serial_number`, `url` and `label`. Two rows with the same URL can carry different serial numbers. That explains how a full-row audit can report zero duplicates while URL deduplication removes seven.

| Stage | Legitimate | Phishing | Total |
|---|---:|---:|---:|
| Original | 8,154 | 7,204 | 15,358 |
| After URL deduplication | 8,154 | 7,197 | 15,351 |
| Removed for domain overlap | 2,148 | 4,992 | 7,140 |
| **External evaluation** | **6,006** | **2,205** | **8,211** |

The screening run processed 350,006 prior records representing 259,167 domain groups. The retained set had 7,268 distinct domain groups, zero detected URL or domain overlap, zero conflicting label records and zero feature failures.

**Selection matters.** Overlap filtering removed 69.36% of the deduplicated phishing rows and 26.34% of legitimate rows. Legitimate URLs make up 73.15% of the retained set. A classifier predicting legitimate every time would reach 73.15% accuracy while detecting zero phishing cases. Report recall, false positive rate and precision alongside accuracy. The evaluation describes this filtered population.

---

[Guide](01_research_gaps.md) · [Previous](02_system_methodology.md) · [Next](04_experimental_results.md)
