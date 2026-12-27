# 01 · What does this project investigate?

**EDI Project | AI-Powered Digital Fraud, Copyright and Plagiarism Detection & Protection System**  
Phishing URL module · V3 research notes · 25 December 2026

> Can we flag a suspicious URL before opening the page, explain the score and measure what goes wrong when links come from a different collection?

A short example explains the problem. The classifier scored `https://accounts.google.com` at 0.707463, above its 0.59 threshold. The domain check recognized `google.com`. A user needs to see that disagreement. The API calls it **Conflicting Indicators**. It gives no guarantee about the page.

## Reading guide

| For this question | Open |
|---|---|
| What did the team build and how does it work? | [02 · System methodology](02_system_methodology.md) |
| Where did the URLs come from? | [03 · Dataset analysis](03_dataset_analysis.md) |
| What do the results establish? | [04 · Experimental results](04_experimental_results.md) |
| Why did a particular link receive a high score? | [05 · Explainable AI](05_explainable_ai.md) |
| What can we defend as our contribution? | [06 · Research contributions](06_research_contributions.md) |
| What remains unresolved? | [07 · Limitations and future scope](07_limitations_and_future_scope.md) |
| How do we run the demo and connect the frontend? | [08 · API documentation](08_api_documentation.md) |
| How should we answer faculty questions? | [09 · Viva preparation](09_viva_preparation.md) |

## Comparison with the team's literature review

The team's review by Sohail discusses two different tasks. Compare the input, decision and evaluation method before comparing scores.

| Study | What the authors studied | What the EDI module does differently |
|---|---|---|
| Ahmed et al., PhishCatcher [1] | A Chrome extension uses Random Forest and web features to identify spoofed login pages. The authors report 98.5% accuracy in trials with 400 phishing and 400 legitimate URLs. | The FastAPI service scores a submitted URL string before opening any page. It measures performance on unseen domain groups and a separate collection. It loses evidence about forms and page content. |
| Lee et al., D-Fence [2] | A meta-classifier combines email structure, text and URL predictions to classify a message. | The unit of analysis is one URL. The response explains the model score and lists domain checks separately. A deceptive message with no link is outside scope. |
| Rashid et al. [3], additional context | The authors study transfer across phishing URL datasets and use unsupervised domain adaptation. | EDI measures the transfer gap of a fixed supervised model and investigates errors using feature removal and TreeSHAP. It does not implement domain adaptation. |

**Fair conclusion.** These studies use different inputs, labels and test populations. Their published results cannot rank the EDI model against them. Cross-dataset testing already exists in the literature. Our contribution is the specific evaluation and the design decision it informed.

## Which gaps did we address?

| Concern raised in the review | Project evidence | Status |
|---|---|---|
| Robustness to lookalike characters and deceptive subdomains | Domain checks plus 62 designed scenarios. All 37 suspicious cases triggered alerts. Ten controls failed to receive the expected low-risk result. | Partly addressed. Small selected cases cannot certify robustness. |
| Larger and longitudinal evaluation | 32,000 development URLs and 8,211 filtered external URLs. The same frozen ML model scored 96.08% internally and 81.07% externally. | Cross-source testing completed. No prospective time-based evaluation. |
| Cross-channel integration | A URL endpoint can accept a link extracted by another component. | Open. Email analysis and browser page inspection are outside this module. |

## Questions our experiments can answer

1. **Does the classifier transfer to unfamiliar sources?** Compare internal and external errors at the same threshold. False alerts increased sharply.
2. **Do additional brand checks improve decisions?** Compare the same model with and without automatic rule overrides. The external trade-off was five extra detections and 25 new false alerts.
3. **What drives wrong predictions?** Inspect the largest contributions on errors, then train variants without the suspected features. Removing `has_www` alone did not fix the problem.

## Sources and evidence boundary

1. M. Ahmed et al. (2023). [PhishCatcher](https://doi.org/10.1109/ACCESS.2023.3287226). IEEE Access 11, 61249–61263. [University record](https://research.lancaster-university.uk/en/publications/phishcatcher-client-side-defense-against-web-spoofing-attacks-usi/).
2. J. Lee et al. (2021). [D-Fence](https://doi.org/10.1109/EuroSP51992.2021.00045). IEEE European Symposium on Security and Privacy. See Figure 1 for the architecture.
3. F. Rashid, B. Doyle, S. C. Han and S. Seneviratne (2024). [Phishing URL detection generalisation using Unsupervised Domain Adaptation](https://doi.org/10.1016/j.comnet.2024.110398). Computer Networks 245, 110398.

Project evidence comes from the team's literature review, console reports, service examples and FastAPI response. The following chapters document those runs. The model, source repository and raw datasets were unavailable for an independent rerun. The numeric checks use reported counts. These results apply only to the phishing URL module.
