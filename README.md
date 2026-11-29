
# ReviewScope

**LLM-powered pipeline and AI agent that labels real Shark and Ninja customer reviews, detects rising complaints, and visualizes insights in Power BI.**

> 🚧 **Status:** In progress. Data collection is complete. LLM labeling, automation, dashboard, and agent are being built.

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
| Data cleaning | Remove duplicates, blanks, and very short reviews with pandas | 🔄 In progress |
| LLM labeling | Llama 3.2 labels sentiment, theme, and a short summary for each review | 🔄 In progress |
| Prompt engineering | Structured prompt with a fixed theme list and JSON output, with documented versions | 🔄 In progress |
| Accuracy check | Hand-checked sample to measure labeling accuracy | ⏳ Planned |
| Automated pipeline | One script that cleans and labels only new reviews, schedulable weekly | ⏳ Planned |
| Power BI dashboard | Top complaints, sentiment by brand, themes by product, trends over time | ⏳ Planned |
| AI agent | Uses tools to count complaints, check trends, and find examples, then writes a short report | ⏳ Planned |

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
│   ├── raw/                 # Collected reviews (kept private, not on GitHub)
│   ├── new/                 # New review files for the automated pipeline
│   └── labeled_reviews.csv  # LLM output (coming soon)
├── prompts/
│   └── prompt_versions.md   # Prompt versions and what changed (coming soon)
├── images/
│   └── dashboard.png        # Power BI dashboard screenshot (coming soon)
├── pipeline.py              # Automated cleaning and labeling (coming soon)
├── agent.py                 # AI agent (coming soon)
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

**Total:** 145 reviews across 3 products and 2 brands, collected manually from Best Buy in November 2026, covering every star rating from 1 to 5.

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
- **Duplicates:** The same review appeared under two rating filters.
- **Rating vs. text mismatches:** Some reviews have high ratings with negative text, or the reverse.
- **Sarcasm:** Some reviews sound positive word by word but are clearly negative.
- **Reviewer types:** Most reviews are marked "Incentivized," and some come from Best Buy's Tech Insider Network or Best Buy employees, so they may lean positive.

---
---

## Results

### Prompt v1 accuracy

21 reviews (7 per product) were randomly sampled and checked by hand.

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
## Setup

```bash
# 1. Install Ollama from https://ollama.com, then download the model
ollama pull llama3.2

# 2. Install Python packages
pip install ollama pandas openpyxl
```

Usage instructions will be added as the pipeline is completed.

---

## Roadmap

- [x] Set up repository and tools
- [x] Collect and document review data
- [x] Clean data and label reviews with the LLM
- [ ] Measure labeling accuracy and refine the prompt
- [ ] Build the automated pipeline
- [ ] Build the Power BI dashboard
- [ ] Build the AI agent
- [ ] Add findings, limitations, and next steps

---

## Author

**Shilpa** · [GitHub](https://github.com/Shilpashree-bangre)