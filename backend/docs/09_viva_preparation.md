# 09 · Viva preparation

**Start here if you have five minutes.** Read the opening aloud, practise the three demo inputs and answer questions 1, 7, 12 and 17 without looking.

## A 45-second opening

> Our module checks a URL before the user opens the page. It extracts 36 features, applies a Gradient Boosting model and explains the score using TreeSHAP. We kept domains separate across training, validation and testing. The model achieved 96.08% accuracy on our internal test and 81.07% on a filtered external dataset. We investigated why performance dropped. One important finding was the model's dependence on WWW. We also found that automatic brand rules created extra false alerts. Our API therefore shows the model prediction and domain warnings separately, so a user can see when they disagree.

## Three inputs for a live demo

Use the [API guide](08_api_documentation.md). Submit each URL as text in Swagger. Do not open the submitted addresses. Scores below come from the recorded V3 examples.

| Input | Point to these fields | What to say |
|---|---|---|
| `https://www.google.com` | Score 0.018397, recognized domain | “The model gives a low score. The domain matches an entry in our list. We still cannot guarantee the page is safe.” |
| `https://g00gle.example/login` | Score 0.998445, skeleton google, lookalike flag | “Two zeroes resemble the letter o. The name looks similar, but the registered domain is different. This is a synthetic test case.” |
| `https://accounts.google.com` | Score 0.707463, Conflicting Indicators | “The model flags the URL. The domain check recognizes it. The explanation shows that the missing WWW and a keyword pushed the score up.” |

## Likely faculty questions

### Research and scope

**1. What have you done differently from the papers?**

PhishCatcher examines a login page in a browser. D-Fence examines an email. We examine a URL string, measure errors on unfamiliar domains and a different collection, and expose disagreements between model and domain evidence. We did not run the papers on our test set, so we cannot claim higher accuracy.

**2. Which research gap have you actually addressed?**

We partly addressed robustness and broader evaluation. We tested 62 designed scenarios and evaluated a frozen model on a separate collection. Cross-channel protection and testing over future time periods remain open.

**3. Why use only a URL?**

The user can submit it before visiting a page. The trade-off is that we cannot inspect forms, scripts, redirects, or what an email says.

**4. Is your method completely new?**

The algorithms are established. Our contribution is the evaluation of this particular pipeline, the analysis of errors and the decision to show conflicting evidence separately.

### Data and training

**5. What is a feature? Give an example.**

A feature is a measurable property of an input. Our lookalike example has two digits in 28 characters. Its digit ratio is about 0.0714. We combine 30 URL features and six domain features.

**6. Why change the labels?**

PhiUSIIL originally uses 1 for legitimate. Our other sources use 1 for phishing. We reversed the PhiUSIIL labels once so every source has the same meaning.

**7. Why split by domain?**

Two pages on the same domain may share many patterns. Putting one in training and another in testing can make the evaluation easier. We kept domain groups together and found zero overlap across the three partitions.

**8. What is the difference between validation and testing?**

Training fits the model. Validation helps us choose the model and threshold. Testing measures the frozen choice. We used 22,375 training, 4,779 validation and 4,846 test URLs.

**9. Why Gradient Boosting if Random Forest had better validation accuracy?**

Random Forest led at the default threshold. We compared detection and false alerts across sources at multiple thresholds. The selected Gradient Boosting model met three constraints and had the lowest worst-source FPR among the candidates meeting those three.

**10. What is Gradient Boosting?**

It builds trees one after another. Each new tree helps correct the current model's errors. The model combines their contributions into a score.

**11. Why 0.59?**

The team compared 1,092 model and threshold combinations on validation data. Raising the selected model's threshold from 0.50 to 0.59 reduced false alerts from 93 to 66 and increased missed phishing cases from 82 to 108. No setting met every target.

### Results and limitations

**12. Why did performance fall on CompPhish?**

The URL collections have different patterns. For example, all legitimate PhiUSIIL examples in development used HTTPS, compared with about one third of legitimate URL-Phish examples. SHAP also showed strong dependence on WWW. These findings suggest the model learned collection-specific patterns. They do not fully explain every error.

**13. Explain false positives and false negatives.**

A false positive is a legitimate link that triggers an alert. A false negative is a phishing link the model misses. On CompPhish the ML model produced 1,248 false positives and 306 false negatives.

**14. What is the difference between precision and recall?**

Precision asks how many alerts were correct. Recall asks how many actual phishing URLs we caught. On CompPhish, 1,899 of 3,147 ML alerts were correct, or 60.34% precision. We caught 1,899 of 2,205 phishing URLs, or 86.12% recall.

**15. Why do both internal versions have 96.08% overall correct?**

Both got 4,656 cases right. The historical hybrid moved one false alert to uncertain. An uncertain decision earns no credit as a correct prediction.

**16. Did every target pass?**

No. The internal hybrid's overall FPR was 3.09%, but its URL-Phish FPR was 9%, above the 5% source target. On the external sample, both the overall recall and FPR targets failed.

**17. Why display domain warnings separately?**

On external data, the rules caught five extra phishing URLs but changed 25 correct legitimate predictions into false alerts. One old false alert became uncertain. The new display keeps the original ML result visible and explains the domain evidence alongside it.

**18. Does 99.84% mean that the link has a 99.84% chance of being malicious?**

No. The number is a scaled ML score. We have not shown that predictions at that level match observed frequencies. The API marks the score as uncalibrated.

**19. What does TreeSHAP explain?**

It shows how much each feature moves the model's raw output from its starting value. The starting value plus all 36 contributions should reconstruct the raw output. We show the five largest contributions for readability.

**20. If WWW is so influential, why keep it?**

We tried removing it. At the default threshold the external Gradient Boosting false positive rate rose from 29.10% to 39.81%. A feature can be influential even when removing it alone does not solve the underlying data problem.

**21. Does catching all 37 suspicious examples mean 100% detection?**

Only on those selected scenarios. Across all 62 scenarios, the model matched 52 expectations. The much larger external test had missed phishing URLs.

**22. What would you do next?**

I would diversify legitimate examples, measure errors by source, freeze the next candidate and evaluate it on a fresh collection. We have already used CompPhish to guide experiments, so the next final evaluation needs new data.

### Backend and teamwork

**23. What do FastAPI, Pydantic and Uvicorn do?**

Uvicorn runs the application. FastAPI routes requests to Python functions. Pydantic checks the request body against the expected fields and types. Our application also checks whether the string meets its URL rules.

**24. How does the frontend use the result?**

It sends one URL in JSON. It displays the assessment, score, registered domain, warnings and recommendation. A user can expand the explanation. A failed request should show an error without reusing an old prediction.

**25. What must every teammate know?**

Each person should explain the input, their module's output, one successful example and one limitation. The team should distinguish the phishing results from any separate copyright or plagiarism results.

## Quick revision in Hinglish

- **Precision** — Jitne alerts diye, unmein kitne sahi the?
- **Recall** — Jitne actual phishing URLs the, unmein se kitne pakde?
- **FPR** — Jitne genuine URLs the, unmein se kitno ko galat flag kiya?
- **Threshold** — Kis score se model phishing label dena shuru karta hai?
- **SHAP** — Kaunse features ne model ka score upar ya neeche kiya?
- **Main finding** — Naye source par false alerts badhe. Isliye humne errors analyse kiye aur model ka result aur domain warnings alag dikhaye.

If a reviewer asks for evidence, open [the reported counts and rates](04_experimental_results.md). For the paper comparison, open [research gaps and sources](01_research_gaps.md).

---

[Guide](01_research_gaps.md) · [Previous](08_api_documentation.md)
