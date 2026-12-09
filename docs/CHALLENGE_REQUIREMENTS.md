# Adaptive Intelligence Challenge: requirements

Source: https://hackculture.io/hackathons/adaptive-intelligence-challenge, read 2026-12-07 with a
browser (the page is JavaScript-rendered). Raw page text: `docs/vendor/challenge-page.txt`.
Content below is summarized, not quoted. The FAQ answers did not expand in the browser and were not read.

## Dates
- Challenge: 19 Nov - 21 Dec 2026. Individual participation, online.
- **Final submission window: 10 Dec 6:00 PM - 17 Dec 2026 11:59 PM** on HackCulture. Submissions cannot be edited afterwards.
- Judging 18-19 Dec, top 10 on 19 Dec, winners on 21 Dec.

## What must be submitted
- Idea description, **Kaggle link, Hugging Face link**, project repository, supporting resources.
- The final model must be released with **open weights on both Kaggle and Hugging Face**.
- A model card, documentation and enough detail to reproduce the results.

## Judging criteria
1. Measurable performance improvement over a baseline.
2. Quality and originality of the adapted training dataset.
3. Real-world applicability and impact.
4. Technical implementation and use of **Adaptive Data, AutoScientist and Visualize** (all three are named).
5. Open release quality (model card, documentation, reproducibility) and submission on Kaggle and Hugging Face.

## Platform features as the page describes them
- **Adaptive Data:** Forge (raw documents to training data), Blueprint (tone, safety and policy rules), Expand (242 languages and localizations). Invent a Dataset is offered for people with no dataset ("No dataset yet?"), so **Invent is optional**.
- **AutoScientist:** set the outcome; it co-optimizes data and training recipe.
- **Visualize:** ask plain-language questions about the data and get insights linked to the exact rows. This is an app feature; it is not in the SDK or the API docs.
- **Export and release:** publish open weights to Hugging Face and Kaggle.

## Credits
- 1,000 credits on sign-up plus 250 (page says "1,000 + 250"). No additional credits are provided.
- Weekly challenges (separate from the final submission) reward credit/token usage plus a LinkedIn post.

## Consequences for ThreadMind
- Required Adaption activities: Adaptive Data with Blueprint (and Expand where it helps), AutoScientist training, Visualize with saved evidence (screenshots + the questions asked and answers linked to rows).
- Invent is not mandatory. The seed data is generated locally to hold the JSON contract.
- "Open weights" is not defined on the page. A LoRA adapter alone may not satisfy it, so the plan publishes **merged full weights** and also the adapter, and labels each clearly. This is UNVERIFIED with the organizers; ask in the AMA on 16 Dec or via support@hackculture.in.
