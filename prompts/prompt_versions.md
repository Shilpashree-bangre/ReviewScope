# Prompt Versions

This file records each version of the labeling prompt, what changed, and how accurate it was. Accuracy is measured on the same 21 hand-checked reviews (7 per product) so versions can be compared fairly.

Model: Llama 3.2 (3B) via Ollama, temperature 0, JSON output.

---

## Version 1

### Prompt

```
You are analyzing customer reviews of home appliances.
Read the review and return ONLY JSON with these keys:
- "sentiment": one of ["positive", "negative", "mixed"]
- "theme": the MAIN topic of the review, one of ["cooking performance",
  "cleaning performance", "durability/defects", "ease of use", "noise",
  "battery", "design/size", "value for money", "customer service", "other"]
- "summary": one short sentence describing the review

Review: {review}
```

### Design choices

- A role sets the context.
- A fixed theme list keeps labels consistent and countable.
- JSON output turns each answer directly into table columns.

### Results (21 hand-checked reviews)

| Product | Sentiment correct | Theme correct |
|---|---|---|
| Ninja Air Fryer | 6/7 | 5/7 |
| Ninja Portable Blender | 7/7 | 5/7 |
| Shark CryoGlow Face Mask | 6/7 | 1/7 |
| **Total** | **19/21 (90%)** | **11/21 (52%)** |

Across all 144 reviews: 3 invalid labels (themes not on the list).

### Problems found

1. **The theme list didn't fit all products.** It was written for kitchen appliances. CryoGlow reviews about skin results had no matching theme and were forced into "design/size," "value for money," or "other." A blender was labeled "cooking performance."
2. **Mixed reviews were under-detected.** Both sentiment errors should have been "mixed." Of 27 three-star reviews, 17 were labeled negative.
3. **The model invented themes** ("blending performance," "portability/travel," "battery life"). These showed exactly which themes were missing.
4. **"value for money" was overused,** including for reviews that never mentioned price.
5. **Smoke complaints had no theme,** so one was labeled "noise."

---

## Version 2

### Changes from v1

| Change | Reason |
|---|---|
| "cooking performance" → **performance/results** (covers cooking, blending, and skin results) | One theme now fits every product |
| Added **battery/charging, comfort/fit, portability, safety, customer service/retailer** | Covers the gaps v1 exposed |
| Added **cleaning/maintenance** in place of "cleaning performance" | Clearer meaning |
| A short **definition for every theme** | Reduces guessing by a small model |
| An explicit **definition of "mixed"** | v1 labeled most mixed reviews as negative |
| **Rules:** "value for money" only when price is mentioned; "durability/defects" if the product stopped working | Fixes specific v1 errors |
| **Three invented examples** (few-shot prompting) | Shows the expected format and judgment; invented so the accuracy check stays fair |
| Prompt says it covers kitchen appliances, blenders, and beauty devices | v1 said "home appliances" only |

### Results (21 hand-checked reviews)

| Product | Sentiment correct | Theme correct |
|---|---|---|
| Ninja Air Fryer | 6/7 | 6/7 |
| Ninja Portable Blender | 7/7 | 6/7 |
| Shark CryoGlow Face Mask | 7/7 | 5/7 |
| **Total** | **20/21 (95%)** | **17/21 (81%)** |

Across all 144 reviews: 0 invalid labels (v1 had 3). Reviews labeled "mixed" increased from 11 to 23.

### Notes

- **Theme accuracy improved from 52% to 81%,** mainly because CryoGlow reviews now fit "performance/results" (CryoGlow went from 1/7 to 5/7).
- **v2 fixed 8 theme labels but broke 2** that v1 had right, so prompt changes need to be measured, not assumed.
- **The "durability/defects" rule had a side effect:** battery failures such as "won't hold a charge" may now be labeled durability/defects, so battery complaints are likely undercounted.
- **Single-theme limitation:** each review gets one main theme, so secondary issues (such as noise mentioned alongside other topics) are not counted. A future version could return a list of all issues mentioned in each review.
- **Caveat:** v2 was designed after seeing the v1 errors on these same 21 reviews, so the improvement on this sample may be slightly optimistic. The overall checks across all 144 reviews (invalid labels, rating vs. sentiment) give a second, independent signal.

---

## Version 2.1 (final)

### Problem found in v2
A follow-up check found that **6 of 144 v2 summaries were copied word for word from the prompt's examples**, and 3 of them described things the reviewer never said. The most serious case: a review reporting that the CryoGlow "left permanent raised marks on my face" was summarized as "No visible improvement in wrinkles after six weeks" and given the theme performance/results. The examples were too similar to real reviews (a smoking air fryer, a face mask with no results), so the small model copied them.

### Changes from v2

| Change | Reason |
|---|---|
| Examples moved from inside the prompt into **separate chat turns** (user/assistant messages) | Models treat chat turns as past answers rather than text to reuse |
| Examples use **products not in the dataset** (a toaster, a hair dryer, a heating pad) | Nothing similar to copy |
| **"Safety first" rule:** any harm or risk to a person is always "safety" | The skin-injury review was hidden under performance/results |
| **Battery rule:** a battery that won't hold a charge is "battery/charging," not "durability/defects" | v2 undercounted battery complaints |
| Instruction to describe only "this" review and never reuse example wording | Directly targets copying |

### Guardrails added in code
Prompt changes alone can't guarantee a small model follows every rule, so three checks run after labeling:

1. **Copy check:** flags any summary identical to an example summary. Result: 0.
2. **Example-leak check:** flags any summary that mentions an example product (toaster, hair dryer, heating pad) that the review never mentions. Result: 2 flagged; both were automatically relabeled without examples, leaving 0.
3. **Safety flag:** a keyword check marks reviews mentioning smoke, burns, rashes, bumps, breakouts, chemicals, sharp parts, or overheating **for human review**, whatever theme the LLM chose. Result: 14 reviews flagged; the LLM labeled 3 of them as safety. For safety issues, catching every possible case and having a person confirm is better than relying on the LLM alone.

### Results (21 hand-checked reviews)

| Product | Sentiment correct | Theme correct |
|---|---|---|
| Ninja Air Fryer | 6/7 | 5/7 |
| Ninja Portable Blender | 7/7 | 6/7 |
| Shark CryoGlow Face Mask | 7/7 | 3/7 |
| **Total** | **20/21 (95%)** | **14/21 (67%)** |

### v2 vs. v2.1

| | v2 | v2.1 |
|---|---|---|
| Sentiment accuracy (21 checked) | 20/21 (95%) | 20/21 (95%) |
| Theme accuracy (21 checked) | 17/21 (81%) | 14/21 (67%) |
| Summaries copied from examples (all 144) | 6, of which 3 were false | 0 (2 partial leaks caught and fixed automatically) |
| Skin-injury review | Wrong theme, false summary | Safety, accurate summary |
| Blender battery complaints | 6 | 13 (matches what was seen while collecting the data) |
| 5-star reviews labeled positive | 41/41 | 41/41 |

### Decision: v2.1 is the final version
- **Summaries are what a product team reads.** A version that invents summaries, including hiding a skin injury, is not usable even with a higher theme score.
- **The theme difference is 3 reviews out of 21,** which is not conclusive for a sample this small. Across all 144 reviews, v2.1's theme counts (battery, noise) better match what was observed in the data.
- **Most v2.1 theme errors come from one rule:** "value for money" is used for reviews that don't mention price (3 of the 7 errors).

### Next steps
- Add more chat-turn examples targeting the "value for money" rule and the difference between "stopped working" and "not worth the price."
- Return a list of all issues mentioned in each review, not just one main theme, so secondary issues (noise, skin reactions) are counted.
- Re-test with a larger hand-checked sample, and a fresh sample that was not used to design the prompt.
