# ReviewScope

**LLM-powered pipeline and AI agent that labels real Shark and Ninja customer reviews, detects rising complaints, and visualizes insights in Power BI.**

> 🚧 **Status:** In progress. Data collection, LLM labeling, prompt engineering (three versions), accuracy checks, the automated pipeline, the Power BI dashboard, and the AI agent are complete.

---

## Overview

### Aim
ReviewScope turns large amounts of unstructured customer reviews into clear, structured insights that a product team can act on. It uses a large language model (LLM) to read real Shark and Ninja product reviews, label each one by sentiment and main theme, detect complaints that are rising over time, and present the results in a Power BI dashboard and through an AI agent that answers questions in plain English.

### The problem
Consumer product companies receive thousands of reviews across many products. Reviews contain valuable feedback about quality, design, and customer experience, but they are free text, so they are hard to count, compare, or track. Product teams don't have time to read every review, so important signals, like a new defect starting to appear, can be missed or noticed too late.

### How it helps
- **Saves time:** The LLM reads and labels every review automatically.
- **Turns opinions into numbers:** Free-text reviews become countable data (sentiment, theme) that can be compared across products and brands.
- **Finds problems early:** Trend detection shows when a complaint is increasing recently.
- **Supports decisions:** The dashboard shows which issues to prioritize, and the agent lets non-technical users ask questions without writing code.
- **Runs at no cost:** A free, open-source LLM runs locally, so there is no API cost and data stays private.

---

## Features

| Feature | Description | Status |
|---|---|---|
| Data collection | 145 real reviews from 3 products across 2 brands | ✅ Done |
| Data cleaning | Remove duplicates, blanks, and very short reviews with pandas | ✅ Done |
| LLM labeling | Llama 3.2 labels sentiment, theme, and a short summary for each review | ✅ Done |
| Prompt engineering | Structured prompt with a fixed theme list, definitions, rules, chat-turn examples, and JSON output, with three documented versions | ✅ Done (final: v2.1) |
| Guardrails | Automatic checks for copied or leaked summaries (with automatic retry) and a keyword safety flag for human review | ✅ Done |
| Accuracy check | Hand-checked sample of 21 reviews to measure labeling accuracy for each prompt version | ✅ Done |
| Automated pipeline | `pipeline.py` cleans and labels only new reviews, runs guardrails, and logs every run | ✅ Done |
| Power BI dashboard | Top complaints, sentiment by product, a complaint heatmap, complaints by year, and a product filter | ✅ Done |
| AI agent | `agent.py` decides which tools to call (count complaints, check trends, fetch examples, list safety flags), then writes a short report checked by guardrails | ✅ Done |

---

## Tech Stack

- **Python** with **pandas** for data processing
- **Ollama** to run the LLM locally
- **Llama 3.2 (3B)** as the open-source LLM
- **Power BI Desktop** for visualization
- **VS Code** and **Jupyter Notebook** for development
- **Git** and **GitHub** for version control

---

## Project Structure

```
ReviewScope/
├── data/
│   ├── raw/                         # Collected reviews (kept private, not on GitHub)
│   ├── new/                         # New review files for the automated pipeline
│   ├── labeled_reviews_public.csv   # LLM labels without full review text
│   └── pipeline_log.csv             # One row per pipeline run (counts only)
├── prompts/
│   └── prompt_versions.md           # Every prompt version, what changed, and its accuracy
├── images/
│   └── dashboard.png                # Power BI dashboard screenshot
├── 01_label_reviews.ipynb           # Cleaning and labeling with prompt v1
├── 02_prompt_v2.ipynb               # Prompt v2 and v1-vs-v2 comparison
├── 03_prompt_v2_1.ipynb             # Prompt v2.1 (final), guardrails, and v2-vs-v2.1 comparison
├── pipeline.py                      # Automated pipeline: clean, label new reviews, guardrails, log
├── agent.py                         # AI agent with tool calling and report guardrails
└── README.md
```

---

## Data

### Products analyzed

| Product name (in data) | Full product | Model | Source | Reviews |
|---|---|---|---|---|
| Ninja Air Fryer | Ninja Air Fryer Pro XL 6-in-1, 6.5 QT | AF181 | Best Buy (SKU 6570528) | 49 (48 after removing a duplicate) |
| Ninja Portable Blender | Ninja Blast 18 oz. Portable Blender | BC151 (reviews span all colors) | Best Buy (SKU 13157050) | 54 |
| Shark CryoGlow Face Mask | Shark CryoGlow Under-Eye Cooling + LED Anti-Aging & Skin Clearing Face Mask | FW312 (reviews span all colors) | Best Buy (SKU 6593586) | 42 |

**Total:** 145 reviews across 3 products and 2 brands, collected manually from Best Buy in November 2026, covering every star rating from 1 to 5. After cleaning, 144 unique reviews remain. A December 2026 batch of 16 new Ninja Air Fryer reviews was added through the automated pipeline, for 160 labeled reviews in total.

### Data fields

| Column | Description |
|---|---|
| brand | Ninja or Shark |
| product | Short product name |
| date | Review date (approximate, see notes) |
| rating | Star rating from 1 to 5 |
| review_text | Review title and text combined, copied exactly as written |

### Data notes
- Review dates were shown as relative times ("1 year ago") and converted to approximate dates.
- SharkNinja brand responses, off-topic reviews about other products, and personal names in review text were removed.
- Review text is kept exactly as written, including typos, to reflect real-world messy data.
- Raw review text is not published in this repository because the reviews belong to their authors.

### Data quality observations
Collecting real data surfaced several issues that the pipeline needs to handle:
- **Off-topic reviews:** Some reviews on a product page were about a different product.
- **Duplicates:** The same review appeared under two rating filters (removed by the cleaning step).
- **Rating vs. text mismatches:** Some reviews have high ratings with negative text, or the reverse.
- **Sarcasm:** Some reviews sound positive word by word but are clearly negative.
- **Reviewer types:** Most reviews are marked "Incentivized," and some come from Best Buy's Tech Insider Network or Best Buy employees, so they may lean positive.

---

## Results

### How accuracy is measured
21 reviews (7 per product) were randomly sampled and checked by hand. Each prompt version is tested on the same 21 reviews so the versions can be compared fairly. Full prompt text and details are in [prompts/prompt_versions.md](prompts/prompt_versions.md).

### Prompt v1

| Product | Sentiment correct | Theme correct |
|---|---|---|
| Ninja Air Fryer | 6/7 | 5/7 |
| Ninja Portable Blender | 7/7 | 5/7 |
| Shark CryoGlow Face Mask | 6/7 | 1/7 |
| **Total** | **19/21 (90%)** | **11/21 (52%)** |

**What v1 got right:**
- Sentiment was highly accurate. All 1–2 star reviews were labeled negative, and 40 of 41 five-star reviews were labeled positive.
- It correctly identified sarcasm: a review calling the blender a "polite suggestion blender" was labeled negative despite its positive-sounding words.

**What v1 got wrong:**
- **The theme list didn't fit all products.** It was written for kitchen appliances, so CryoGlow reviews about skin results were forced into themes like "design/size" or "value for money" (1 of 7 correct).
- **Mixed reviews were under-detected.** Both sentiment errors were reviews with clear praise and a clear complaint that should have been labeled mixed. Most 3-star reviews were labeled negative.
- **The model invented themes** not on the list ("blending performance," "portability/travel," "battery life"), which showed exactly which themes were missing.

### Prompt v2

Prompt v2 added a theme list that fits all products, definitions for every theme and for "mixed," rules for common mistakes, and three invented examples.

| | v1 | v2 |
|---|---|---|
| Sentiment accuracy | 19/21 (90%) | 20/21 (95%) |
| Theme accuracy | 11/21 (52%) | 17/21 (81%) |
| Invalid labels (all 144 reviews) | 3 | 0 |
| Reviews labeled "mixed" | 11 | 23 |

**Key observations:**
- CryoGlow theme accuracy went from 1/7 to 5/7, because skin-results reviews now fit "performance/results."
- v2 fixed 8 theme labels but broke 2 that v1 had right, which is why every prompt change is measured.
- Each review gets one main theme, so secondary issues (such as noise or skin reactions mentioned alongside other topics) can be hidden.

### Prompt v2.1 (final)

A follow-up check found that **6 of 144 v2 summaries were copied word for word from the prompt's examples**, and 3 described things the reviewer never said. In the most serious case, a review reporting that the CryoGlow "left permanent raised marks on my face" was summarized as "No visible improvement in wrinkles."

v2.1 moved the examples into separate chat turns, used example products that are not in the dataset, and added a "safety first" rule and a battery rule.

| | v1 | v2 | v2.1 (final) |
|---|---|---|---|
| Sentiment accuracy (21 checked) | 19/21 (90%) | 20/21 (95%) | 20/21 (95%) |
| Theme accuracy (21 checked) | 11/21 (52%) | 17/21 (81%) | 14/21 (67%) |
| Invalid labels (all 144) | 3 | 0 | 0 |
| Summaries copied from examples (all 144) | n/a | 6 (3 false) | 0 |
| Blender battery complaints found | 9 | 6 | 13 |

**Why v2.1 is the final version, despite a lower theme score than v2:** summaries are what a product team reads, and v2 invented some of them, including hiding a skin injury. The theme difference is 3 reviews out of 21, which isn't conclusive for a sample this small, and v2.1's theme counts across all 144 reviews better match what was observed while collecting the data. Most v2.1 theme errors come from one rule ("value for money" used without any mention of price), which is the first planned improvement.

### Guardrails
Prompts alone can't guarantee a small model follows every rule, so the code adds three checks:

1. **Copy check:** flags summaries identical to an example. Result: 0.
2. **Example-leak check:** flags summaries that mention an example product the review never mentions. Result: 2 caught and automatically relabeled without examples, leaving 0.
3. **Safety flag:** marks any review mentioning smoke, burns, rashes, bumps, breakouts, chemicals, sharp parts, or overheating for human review. Result: 14 flagged, of which the LLM labeled only 3 as safety, so the keyword flag is a necessary safety net, not an extra.

## Dashboard

![ReviewScope Power BI dashboard](images/dashboard.png)

The Power BI dashboard is built from the labeled reviews (160 reviews, prompt v2.1) and has a product filter that updates every chart.

| Chart | What it shows |
|---|---|
| Top complaint themes | The most common themes in negative and mixed reviews |
| Sentiment by product | The share of positive, mixed, and negative reviews for each product |
| Complaint themes by product | A heatmap of which complaints belong to which product |
| Complaints by year | Negative and mixed reviews per year, by product |

### Key findings

1. **Battery is the Ninja Blast portable blender's biggest problem.** 13 of its 33 negative or mixed reviews (39%) are about battery or charging, the strongest single signal in the dataset. Battery complaints also appear in 4-star reviews, which suggests a real product weakness rather than a few unhappy customers.
2. **The blender is the only product with more negative than positive reviews** in the sample (44% negative vs. 39% positive).
3. **CryoGlow complaints are mostly about results** (8 of 17 negative or mixed reviews). Reviewers often praise its build quality but doubt its effectiveness. Reviews describing skin reactions are flagged separately by the safety check.
4. **Air fryer complaints are spread across several themes** (durability/defects 5, performance/results 4, noise 3), with no single dominant issue.

### Reading the dashboard correctly

- **The sample is not representative of all customers.** Low-rated reviews were collected on purpose so there would be complaints to analyze. For example, about 84% of the CryoGlow's Best Buy reviews are 5 stars, compared with about 43% in this sample. The percentages describe this sample, not the full customer base.
- **Dates are approximate.** Best Buy shows relative dates ("1 year ago"), which were converted to exact dates. Many reviews therefore share the same converted date, which caused an artificial spike when the chart was grouped by quarter. The chart uses years instead, which is honest at that level of detail.

## AI Agent

`agent.py` answers questions in plain English. The LLM decides which tools to call, reads the results, and writes a short report based only on the data.

```bash
python agent.py "What is the biggest problem with the Ninja blender, and is it getting worse?"
python agent.py            # interactive mode
```

### Tools the agent can use

| Tool | What it does |
|---|---|
| `count_complaints` | Counts negative and mixed reviews by theme, with percentages calculated in code |
| `check_trend` | Compares a theme in the last 12 months with earlier reviews: rising, falling, or about the same |
| `get_examples` | Returns real complaint summaries to use as evidence |
| `list_safety_flags` | Lists reviews flagged by the safety check, grouped by issue type, most serious first |

The agent prints each tool it chooses (for example, `🔧 Step 1: count_complaints(...)`), so its reasoning is visible.

### Report guardrails

The first test run showed why an agent needs checks in code, not just instructions. Asked about the blender, it called one tool, then **invented customer quotes**, miscalculated a percentage, and addressed its recommendation to Best Buy instead of SharkNinja. The agent now enforces:

1. **Required steps:** a complaint report is sent back until the agent has checked the trend and fetched real examples.
2. **Quote check:** every quoted phrase must appear in what the tools returned; invented quotes are rejected and rewritten.
3. **No trend claims without data:** mentioning a trend without calling `check_trend` sends the report back.
4. **Safety reports must say flags need human confirmation.**
5. **No model math:** tools return percentages, so the model doesn't calculate.
6. **A step limit** so the agent can't loop forever, and a caveat line added to every report.

A 🛡️ line appears in the output whenever a guardrail steps in.

### Test results

| Question | Result |
|---|---|
| Biggest problem with the Ninja blender, and is it getting worse? | Guardrails made it check the trend and fetch examples. Found battery/charging (13 complaints) and that it is **about the same** recently (20%) as earlier (25%): a long-standing design issue, not a new defect. All examples were real. |
| What are customers complaining about for the CryoGlow? | performance/results (47% of its complaints), with real examples about no visible results. A too-strict quote check was found and fixed. |
| Are there any safety concerns? | Listed skin reactions (CryoGlow), chemicals, sharp parts, and burns by product, with real examples and a note that each flag needs human confirmation. It omitted the air fryer smoke category, a remaining limitation of the small model. |

---

## Setup

```bash
# 1. Install Ollama from https://ollama.com, then download the model
ollama pull llama3.2

# 2. Install Python packages
pip install ollama pandas openpyxl
```

The notebooks (`01_label_reviews.ipynb`, `02_prompt_v2.ipynb`, `03_prompt_v2_1.ipynb`) document how the prompt was developed and tested.

### Running the automated pipeline

1. Put one or more new review files (`.xlsx` or `.csv`) in `data/new/`, with the columns `brand`, `product`, `date`, `rating`, `review_text`.
2. Make sure the Ollama app is running.
3. Run:

```bash
python pipeline.py
```

The pipeline:
1. **Loads** every new file in `data/new/`.
2. **Cleans** the reviews (blanks, duplicates, reviews under 5 words) and gives each one a stable ID.
3. **Labels only reviews it hasn't seen before,** using prompt v2.1, so old reviews are never relabeled.
4. **Runs the guardrails:** retries any copied or leaked summary without examples, and flags possible safety issues for human review, printing them at the end.
5. **Saves and logs:** appends to `data/labeled_reviews.csv`, updates the public file, moves processed files to `data/new/processed/`, and adds a row to `data/pipeline_log.csv`.

It can be scheduled (for example, weekly with Windows Task Scheduler) so new reviews are labeled without anyone running it by hand.

### Pipeline test results

| Test | Result |
|---|---|
| Re-running on the original 145 reviews | 144 recognized as already labeled, 0 relabeled |
| 16 new five-star Ninja Air Fryer reviews (December 2026) | 16 labeled in about 3 minutes; 0 invalid labels, 0 copied summaries, 0 errors |
| Safety flags on the new batch | 2, both false alarms about burnt food ("burning" fries), dismissed on review |

The safety flag is designed to over-flag: checking a few harmless reviews is better than missing a real injury. A smarter version that separates food burns from skin burns is a planned improvement. Usage instructions for the automated pipeline will be added when it is complete.

---

## Roadmap

- [x] Set up repository and tools
- [x] Collect and document review data
- [x] Clean data and label reviews with the LLM
- [x] Measure labeling accuracy and refine the prompt (v1 → v2)
- [x] Fix copied summaries with prompt v2.1 and add guardrails
- [x] Build the automated pipeline
- [x] Build the Power BI dashboard
- [x] Build the AI agent
- [ ] Add findings, limitations, and next steps

---

## Author

**Shilpa** · [GitHub](https://github.com/Shilpashree-bangre)
