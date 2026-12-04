"""
ReviewScope automated pipeline.

Reads new review files from data/new/, cleans them, labels ONLY reviews that
haven't been labeled before (using prompt v2.1 and Llama 3.2 via Ollama),
runs the guardrails, appends the results, and logs the run.

Usage (from the ReviewScope folder, with the Ollama app running):
    python pipeline.py

New review files must be .xlsx or .csv with these columns:
    brand, product, date, rating, review_text
(The reviews.xlsx template works as-is.)
"""

import hashlib
import json
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

try:
    import ollama
except ImportError:
    sys.exit("The 'ollama' package is missing. Run: pip install ollama pandas openpyxl")

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
MODEL = "llama3.2"
PROMPT_VERSION = "v2.1"
MIN_WORDS = 5

NEW_DIR = Path("data/new")
PROCESSED_DIR = NEW_DIR / "processed"
LABELED_PATH = Path("data/labeled_reviews.csv")             # private (full text)
PUBLIC_PATH = Path("data/labeled_reviews_public.csv")       # public (no text)
LOG_PATH = Path("data/pipeline_log.csv")                    # public (counts only)

REQUIRED_COLUMNS = ["brand", "product", "date", "rating", "review_text"]

# ---------------------------------------------------------------------------
# Prompt v2.1 (same as notebook 03)
# ---------------------------------------------------------------------------
SENTIMENTS = ["positive", "negative", "mixed"]

THEMES = {
    "performance/results": "how well it does its main job: cooking quality, blending power, crushing ice, or skin results such as acne, wrinkles, or visible change",
    "battery/charging": "battery life, charging time, not holding a charge, or not working while plugged in",
    "durability/defects": "stopped working, broke, error lights, parts failing or wearing out (except battery problems)",
    "ease of use": "controls, setup, instructions, or how simple it is to operate",
    "cleaning/maintenance": "how easy or hard it is to clean or maintain",
    "comfort/fit": "how it feels to wear or hold: weight, bulkiness, pressure, fit on the face",
    "design/size": "capacity, size, appearance, color, missing parts or features",
    "portability": "using it while traveling, at work, at the gym, or on the go",
    "noise": "how loud or quiet it is",
    "safety": "any harm or risk to a person: smoke, burns, overheating, chemicals, sharp parts, or skin reactions such as marks, rashes, bumps, or breakouts",
    "value for money": "price, cost, being on sale, or whether it is worth the money",
    "customer service/retailer": "support, returns, warranty, delivery, or receiving a used or damaged unit",
    "other": "general praise or complaints with no specific topic, or a topic not listed",
}
THEME_LINES = "\n".join(f'- "{name}": {desc}' for name, desc in THEMES.items())

SYSTEM_PROMPT = f"""You are analyzing customer reviews of consumer products (kitchen appliances, portable blenders, and beauty devices).

For each review, return ONLY a JSON object with the keys "sentiment", "theme", and "summary".

SENTIMENT (choose one):
- "positive": the reviewer is happy; any complaint is minor, like a small suggestion.
- "negative": the reviewer is mainly unhappy.
- "mixed": the review contains BOTH clear praise AND a clear complaint, for example "works great but the battery dies fast."
Judge what the reviewer describes, not the tone. Sarcasm that sounds positive but describes problems is negative.

THEME (choose exactly one: the main topic the reviewer spends the most words on or that drives their opinion):
{THEME_LINES}

RULES:
- Use ONLY the theme names above, spelled exactly as written.
- SAFETY FIRST: if the reviewer reports any harm or risk to a person (skin marks, rashes, bumps, breakouts, burns, smoke, chemicals, sharp parts), use "safety" even if other topics are mentioned.
- If the battery won't hold a charge or runs out quickly, use "battery/charging" even if the product then stops working.
- If the product stopped working for another reason, use "durability/defects" even if price is also mentioned.
- Use "value for money" ONLY if the review mentions price, cost, a sale, or whether it is worth the money.
- Use "other" for general praise or complaints with no specific topic.

SUMMARY: one short sentence describing what THIS reviewer said, using details from THIS review only.
The earlier example conversations are about other products. Never reuse their wording."""

EXAMPLES = [
    ("The toaster browns bread evenly, but the timer knob snapped off after a month.",
     {"sentiment": "mixed", "theme": "durability/defects",
      "summary": "Toasts evenly, but the timer knob broke after a month."}),
    ("I used this hair dryer for weeks and my frizz is exactly the same as before.",
     {"sentiment": "negative", "theme": "performance/results",
      "summary": "The hair dryer did not reduce frizz after weeks of use."}),
    ("The heating pad got so hot it left a red burn on my arm.",
     {"sentiment": "negative", "theme": "safety",
      "summary": "The heating pad overheated and burned the reviewer's arm."}),
]
EXAMPLE_SUMMARIES = {answer["summary"].strip().lower() for _, answer in EXAMPLES}

# Guardrail word lists
EXAMPLE_WORDS = "toaster|hair dryer|heating pad|frizz"
SAFETY_WORDS = r"smok|burn|rash|bump|breakout|raised mark|chemical|pfas|sharp|overheat"


# ---------------------------------------------------------------------------
# Step 1: load new files
# ---------------------------------------------------------------------------
def load_new_files():
    """Read every .xlsx/.csv file in data/new/. Returns (DataFrame, list of files)."""
    NEW_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in NEW_DIR.iterdir()
                   if p.is_file() and p.suffix.lower() in (".xlsx", ".csv")
                   and not p.name.startswith("~$"))  # skip Excel lock files
    frames = []
    for path in files:
        if path.suffix.lower() == ".xlsx":
            df = pd.read_excel(path, sheet_name=0)
        else:
            df = pd.read_csv(path)
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            print(f"  ⚠ Skipping {path.name}: missing columns {missing}")
            continue
        df = df[REQUIRED_COLUMNS].copy()
        df["source_file"] = path.name
        frames.append(df)
        print(f"  Read {len(df)} rows from {path.name}")
    if not frames:
        return pd.DataFrame(columns=REQUIRED_COLUMNS + ["source_file"]), []
    return pd.concat(frames, ignore_index=True), files


# ---------------------------------------------------------------------------
# Step 2: clean (same rules as notebook 01)
# ---------------------------------------------------------------------------
def make_id(row):
    key = f"{row['brand']}|{row['product']}|{row['review_text']}"
    return hashlib.md5(key.encode("utf-8")).hexdigest()[:10]


def clean(df):
    stats = {}
    df = df.copy()
    df["review_text"] = df["review_text"].astype(str).str.strip()
    df.loc[df["review_text"].isin(["", "nan"]), "review_text"] = pd.NA

    before = len(df)
    df = df.dropna(subset=["review_text"])
    stats["blank_removed"] = before - len(df)

    before = len(df)
    df = df.drop_duplicates(subset=["brand", "product", "review_text"])
    stats["duplicates_removed"] = before - len(df)

    df["word_count"] = df["review_text"].str.split().str.len()
    before = len(df)
    df = df[df["word_count"] >= MIN_WORDS]
    stats["short_removed"] = before - len(df)

    df["review_id"] = df.apply(make_id, axis=1)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    return df.reset_index(drop=True), stats


# ---------------------------------------------------------------------------
# Step 3: label with the LLM
# ---------------------------------------------------------------------------
def build_messages(review_text, use_examples=True):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if use_examples:
        for ex_review, ex_answer in EXAMPLES:
            messages.append({"role": "user", "content": f"Review: {ex_review}"})
            messages.append({"role": "assistant", "content": json.dumps(ex_answer)})
    messages.append({"role": "user", "content": f"Review: {review_text}"})
    return messages


def call_llm(review_text, use_examples=True):
    resp = ollama.chat(
        model=MODEL,
        messages=build_messages(review_text, use_examples),
        format="json",
        options={"temperature": 0},
    )
    return json.loads(resp["message"]["content"])


def label_review(text, retries=2):
    last_error = None
    for _ in range(retries + 1):
        try:
            out = call_llm(text)
            sentiment = str(out.get("sentiment", "")).strip().lower()
            theme = str(out.get("theme", "")).strip().lower()
            summary = str(out.get("summary", "")).strip()
            return {
                "sentiment": sentiment,
                "theme": theme,
                "summary": summary,
                "valid_label": sentiment in SENTIMENTS and theme in THEMES,
                "copied_example": summary.lower() in EXAMPLE_SUMMARIES,
                "error": None,
            }
        except Exception as e:  # keep going if one review fails
            last_error = str(e)
    return {"sentiment": None, "theme": None, "summary": None,
            "valid_label": False, "copied_example": False, "error": last_error}


# ---------------------------------------------------------------------------
# Step 4: guardrails
# ---------------------------------------------------------------------------
def leaks_example(summary, review_text):
    s = pd.Series([summary or ""])
    r = pd.Series([review_text or ""])
    return bool(s.str.contains(EXAMPLE_WORDS, case=False).iloc[0]
                and not r.str.contains(EXAMPLE_WORDS, case=False).iloc[0])


def apply_guardrails(df):
    """Retry copied or leaked summaries without examples, then flag safety reviews."""
    df = df.copy()
    df["summary_fallback"] = False
    df["example_leak"] = [leaks_example(s, t) for s, t in zip(df["summary"], df["review_text"])]

    needs_retry = df["copied_example"] | df["example_leak"]
    for idx in df.index[needs_retry]:
        try:
            out = call_llm(df.at[idx, "review_text"], use_examples=False)
            df.at[idx, "summary"] = str(out.get("summary", "")).strip()
            df.at[idx, "summary_fallback"] = True
        except Exception as e:
            df.at[idx, "error"] = f"fallback failed: {e}"

    df["copied_example"] = df["summary"].fillna("").str.lower().isin(EXAMPLE_SUMMARIES)
    df["example_leak"] = [leaks_example(s, t) for s, t in zip(df["summary"], df["review_text"])]
    df["safety_flag"] = df["review_text"].str.contains(SAFETY_WORDS, case=False, na=False)
    return df


# ---------------------------------------------------------------------------
# Step 5: save results and log the run
# ---------------------------------------------------------------------------
def save_results(new_labeled, existing):
    combined = pd.concat([existing, new_labeled], ignore_index=True) if len(existing) else new_labeled
    combined.to_csv(LABELED_PATH, index=False, encoding="utf-8-sig")
    combined.drop(columns=["review_text"]).to_csv(PUBLIC_PATH, index=False, encoding="utf-8-sig")
    return combined


def log_run(entry):
    log = pd.DataFrame([entry])
    if LOG_PATH.exists():
        log = pd.concat([pd.read_csv(LOG_PATH), log], ignore_index=True)
    log.to_csv(LOG_PATH, index=False, encoding="utf-8-sig")


def move_processed(files):
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for path in files:
        shutil.move(str(path), str(PROCESSED_DIR / f"{stamp}_{path.name}"))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def check_ollama():
    try:
        models = ollama.list()
    except Exception:
        sys.exit("Can't reach Ollama. Open the Ollama app and try again.")
    names = [getattr(m, "model", None) or m.get("model", "") for m in models.get("models", [])] \
        if isinstance(models, dict) else [m.model for m in models.models]
    if not any(n.startswith(MODEL) for n in names):
        sys.exit(f"Model '{MODEL}' not found. Run: ollama pull {MODEL}")


def main():
    started = datetime.now()
    print(f"ReviewScope pipeline — {started:%Y-%m-%d %H:%M}")
    check_ollama()

    print("\n1. Loading new review files from data/new/")
    raw, files = load_new_files()
    if raw.empty:
        print("  No new files found. Nothing to do.")
        return

    print("\n2. Cleaning")
    df, stats = clean(raw)
    print(f"  Blank removed: {stats['blank_removed']}, duplicates removed: "
          f"{stats['duplicates_removed']}, short removed: {stats['short_removed']}")

    existing = pd.read_csv(LABELED_PATH) if LABELED_PATH.exists() else pd.DataFrame()
    seen = set(existing["review_id"]) if len(existing) else set()
    new = df[~df["review_id"].isin(seen)].reset_index(drop=True)
    already = len(df) - len(new)
    print(f"  Already labeled (skipped): {already}")
    print(f"  New reviews to label:      {len(new)}")

    if new.empty:
        move_processed(files)
        log_run({"run_at": started.isoformat(timespec="seconds"), "files": len(files),
                 "rows_read": len(raw), "already_labeled": already, "new_labeled": 0,
                 "invalid_labels": 0, "fallback_summaries": 0, "safety_flags": 0,
                 "errors": 0, "prompt_version": PROMPT_VERSION, "seconds": 0})
        print("\nNothing new to label. Files moved to data/new/processed/.")
        return

    print(f"\n3. Labeling with {MODEL} (prompt {PROMPT_VERSION})")
    t0 = time.time()
    results = []
    for i, text in enumerate(new["review_text"], 1):
        results.append(label_review(text))
        if i % 10 == 0 or i == len(new):
            print(f"  {i}/{len(new)} labeled ({time.time() - t0:.0f}s)")
    labeled = pd.concat([new, pd.DataFrame(results)], axis=1)

    print("\n4. Running guardrails")
    labeled = apply_guardrails(labeled)
    labeled["prompt_version"] = PROMPT_VERSION
    labeled["model"] = MODEL
    labeled["labeled_at"] = started.isoformat(timespec="seconds")
    labeled = labeled.drop(columns=["source_file"])

    print("\n5. Saving")
    combined = save_results(labeled, existing)
    move_processed(files)

    entry = {
        "run_at": started.isoformat(timespec="seconds"),
        "files": len(files),
        "rows_read": len(raw),
        "already_labeled": already,
        "new_labeled": len(labeled),
        "invalid_labels": int((~labeled["valid_label"]).sum()),
        "fallback_summaries": int(labeled["summary_fallback"].sum()),
        "safety_flags": int(labeled["safety_flag"].sum()),
        "errors": int(labeled["error"].notna().sum()),
        "prompt_version": PROMPT_VERSION,
        "seconds": round(time.time() - t0),
    }
    log_run(entry)

    print(f"\nDone. {entry['new_labeled']} new reviews labeled; {len(combined)} total.")
    print(f"  Invalid labels: {entry['invalid_labels']} | Fallback summaries: "
          f"{entry['fallback_summaries']} | Safety flags: {entry['safety_flags']} | "
          f"Errors: {entry['errors']}")
    if entry["safety_flags"]:
        print("\n  ⚠ Reviews flagged for safety review:")
        for _, r in labeled[labeled["safety_flag"]].iterrows():
            print(f"    - [{r['product']}] {r['summary']}")
    print("\nResults: data/labeled_reviews.csv | Run log: data/pipeline_log.csv")


if __name__ == "__main__":
    main()
