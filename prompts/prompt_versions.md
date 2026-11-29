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
