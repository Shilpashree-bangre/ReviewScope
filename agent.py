"""
ReviewScope agent.

Ask a question in plain English. The LLM decides which tools to call,
reads the results, and writes a short report based only on the data.

Usage (from the ReviewScope folder, with the Ollama app running):
    python agent.py "What is the biggest problem with the Ninja blender?"
    python agent.py            (interactive mode: type questions, 'quit' to stop)
"""

import json
import re
import sys
from datetime import date

import pandas as pd

try:
    import ollama
except ImportError:
    sys.exit("The 'ollama' package is missing. Run: pip install ollama pandas")

MODEL = "llama3.2"
DATA_PATH = "data/labeled_reviews.csv"
MAX_STEPS = 9  # maximum model turns per question, so the agent can't loop forever

# ---------------------------------------------------------------------------
# Load the labeled reviews
# ---------------------------------------------------------------------------
try:
    DF = pd.read_csv(DATA_PATH)
except FileNotFoundError:
    sys.exit(f"Can't find {DATA_PATH}. Run the pipeline or notebooks first.")
DF["date"] = pd.to_datetime(DF["date"], errors="coerce")
COMPLAINTS = DF[DF["sentiment"].isin(["negative", "mixed"])]
PRODUCTS = sorted(DF["product"].dropna().unique())
THEMES = sorted(DF["theme"].dropna().unique())


def match_product(name):
    """Turn 'blender' or 'ninja blast' into the exact product name, or None for all."""
    if not name or str(name).strip().lower() in ("all", "any", "none", ""):
        return None
    n = str(name).lower()
    aliases = {"blast": "Ninja Portable Blender", "cryo": "Shark CryoGlow Face Mask",
               "mask": "Shark CryoGlow Face Mask", "fryer": "Ninja Air Fryer"}
    for p in PRODUCTS:
        if n in p.lower() or p.lower() in n:
            return p
    for key, p in aliases.items():
        if key in n:
            return p
    for word in n.split():
        for p in PRODUCTS:
            if len(word) > 3 and word in p.lower():
                return p
    return "UNKNOWN"


def match_theme(name):
    if not name:
        return None
    n = str(name).lower()
    for t in THEMES:
        if n in t or t in n or n.split("/")[0] in t:
            return t
    return "UNKNOWN"


# ---------------------------------------------------------------------------
# Tools the agent can use
# ---------------------------------------------------------------------------
def count_complaints(product=None):
    """Count negative and mixed reviews by theme."""
    p = match_product(product)
    if p == "UNKNOWN":
        return {"error": f"Unknown product '{product}'. Products: {PRODUCTS}"}
    data = COMPLAINTS if p is None else COMPLAINTS[COMPLAINTS["product"] == p]
    counts = data["theme"].value_counts()
    total_reviews = int(len(DF) if p is None else (DF["product"] == p).sum())
    total = int(len(data))
    return {
        "product": p or "all products",
        "complaint_share": f"{total} of {total_reviews} reviews ({round(100 * total / total_reviews) if total_reviews else 0}%) are negative or mixed",
        "complaints_by_theme": {k: f"{int(v)} ({round(100 * v / total) if total else 0}% of complaints)"
                                for k, v in counts.items()},
        "top_theme": counts.index[0] if len(counts) else None,
    }


def check_trend(product, theme):
    """Compare how common a complaint theme is in the last 12 months vs. earlier."""
    p, t = match_product(product), match_theme(theme)
    if p in (None, "UNKNOWN") or t in (None, "UNKNOWN"):
        return {"error": f"Need a valid product and theme. Products: {PRODUCTS}. Themes: {THEMES}"}
    reviews = DF[(DF["product"] == p) & DF["date"].notna()]
    cutoff = pd.Timestamp(date.today()) - pd.DateOffset(months=12)
    recent, earlier = reviews[reviews["date"] >= cutoff], reviews[reviews["date"] < cutoff]

    def share(part):
        hits = part[(part["theme"] == t) & part["sentiment"].isin(["negative", "mixed"])]
        return int(len(hits)), int(len(part)), (round(100 * len(hits) / len(part)) if len(part) else None)

    r_hits, r_total, r_pct = share(recent)
    e_hits, e_total, e_pct = share(earlier)
    if r_pct is None or e_pct is None:
        direction = "not enough data to compare"
    elif r_total < 5:
        direction = "too few recent reviews to judge"
    elif r_pct >= 2 * max(e_pct, 1):
        direction = "rising"
    elif r_pct <= e_pct / 2:
        direction = "falling"
    else:
        direction = "about the same"
    return {
        "product": p, "theme": t,
        "last_12_months": f"{r_hits} of {r_total} reviews ({r_pct}%)" if r_pct is not None else "no reviews",
        "earlier": f"{e_hits} of {e_total} reviews ({e_pct}%)" if e_pct is not None else "no reviews",
        "trend": direction,
        "note": "Dates are approximate (converted from '1 year ago' style dates).",
    }


def get_examples(product, theme, n=3):
    """Return short summaries of example complaints for a product and theme."""
    p, t = match_product(product), match_theme(theme)
    if p in (None, "UNKNOWN") or t in (None, "UNKNOWN"):
        return {"error": f"Need a valid product and theme. Products: {PRODUCTS}. Themes: {THEMES}"}
    rows = COMPLAINTS[(COMPLAINTS["product"] == p) & (COMPLAINTS["theme"] == t)].head(int(n or 3))
    return {
        "product": p, "theme": t,
        "examples": [{"rating": None if pd.isna(r["rating"]) else int(r["rating"]),
                      "summary": r["summary"]} for _, r in rows.iterrows()],
    }


SAFETY_TYPES = [  # most serious first
    ("skin reaction", r"rash|bump|breakout|raised mark"),
    ("smoke", r"smok"),
    ("chemicals", r"chemical|pfas"),
    ("sharp parts", r"sharp"),
    ("overheating", r"overheat"),
    ("burns (may be burnt food, check)", r"burn"),
]


def safety_type(text):
    for label, pattern in SAFETY_TYPES:
        if pd.Series([text]).str.contains(pattern, case=False, na=False).iloc[0]:
            return label
    return "other"


def list_safety_flags(product=None):
    """List reviews flagged by the keyword safety check, grouped by issue type, for human review."""
    p = match_product(product)
    if p == "UNKNOWN":
        return {"error": f"Unknown product '{product}'. Products: {PRODUCTS}"}
    data = DF[DF["safety_flag"] == True].copy()
    if p:
        data = data[data["product"] == p]
    data["issue_type"] = data["review_text"].apply(safety_type)
    order = {label: i for i, (label, _) in enumerate(SAFETY_TYPES)}
    data["priority"] = data["issue_type"].map(order).fillna(len(order))
    data = data.sort_values("priority")
    by_type = {}
    for (issue, prod), group in data.groupby(["issue_type", "product"], sort=False):
        by_type.setdefault(issue, {})[prod] = int(len(group))
    return {
        "product": p or "all products",
        "flagged_for_human_review": int(len(data)),
        "issues_by_type": by_type,
        "most_serious_examples": [{"issue_type": r["issue_type"], "product": r["product"],
                                   "summary": r["summary"]} for _, r in data.head(5).iterrows()],
        "note": "Keyword check casts a wide net on purpose; a person must confirm each flag. "
                "'burns' flags are often burnt food, not injuries.",
    }


TOOLS = {
    "count_complaints": count_complaints,
    "check_trend": check_trend,
    "get_examples": get_examples,
    "list_safety_flags": list_safety_flags,
}

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "count_complaints",
        "description": "Count negative and mixed reviews by complaint theme. Use this first to find the biggest problems.",
        "parameters": {"type": "object", "properties": {
            "product": {"type": "string", "description": f"One of {PRODUCTS}, or 'all'"}}}}},
    {"type": "function", "function": {
        "name": "check_trend",
        "description": "Check whether a complaint theme is rising, falling, or about the same for a product (last 12 months vs. earlier).",
        "parameters": {"type": "object", "properties": {
            "product": {"type": "string", "description": f"One of {PRODUCTS}"},
            "theme": {"type": "string", "description": f"One of {THEMES}"}},
            "required": ["product", "theme"]}}},
    {"type": "function", "function": {
        "name": "get_examples",
        "description": "Get short summaries of real customer complaints for a product and theme, to use as evidence.",
        "parameters": {"type": "object", "properties": {
            "product": {"type": "string", "description": f"One of {PRODUCTS}"},
            "theme": {"type": "string", "description": f"One of {THEMES}"},
            "n": {"type": "integer", "description": "How many examples (default 3)"}},
            "required": ["product", "theme"]}}},
    {"type": "function", "function": {
        "name": "list_safety_flags",
        "description": "List reviews flagged for possible safety issues (smoke, burns, skin reactions), for human review.",
        "parameters": {"type": "object", "properties": {
            "product": {"type": "string", "description": f"One of {PRODUCTS}, or 'all'"}}}}},
]

SYSTEM_PROMPT = f"""You are ReviewScope, an analyst that helps a product team understand customer reviews.

You have tools that query a dataset of {len(DF)} labeled Best Buy reviews for: {', '.join(PRODUCTS)}.

How to work:
1. Call count_complaints to find the top complaint theme.
2. Call check_trend for that product and theme.
3. Call get_examples for that product and theme.
4. Only then write a short report (under 150 words) with: the main finding with numbers, the trend, 2 example complaints copied exactly from get_examples, and one recommendation for SharkNinja's product team.
5. Use only numbers and examples that the tools returned, exactly as written. Never invent numbers or quotes, and never calculate new percentages.
6. End with one line: "Note: based on a sample of Best Buy reviews; dates are approximate."

If the question is about SAFETY: call list_safety_flags instead. Report the types of safety issues found with their counts and products (most serious first), give 2 examples copied exactly from most_serious_examples, and say that each flag needs a person to confirm it because some are false alarms (like burnt food). Do not discuss other complaint themes, and do not mention trends.
"""


# ---------------------------------------------------------------------------
# The agent loop: think → call a tool → read the result → repeat → answer
# ---------------------------------------------------------------------------
def get(obj, key, default=None):
    """Read a field from either a dict or an ollama response object."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def question_product(question):
    """Return the product named in the question, or None if it names none."""
    q = question.lower()
    for word in ["fryer", "blender", "blast", "cryo", "mask", "shark", "ninja"]:
        if word in q:
            p = match_product(word if word not in ("shark", "ninja") else None)
            return p if p not in (None, "UNKNOWN") else None
    return None


def run_tool(name, args, question=""):
    func = TOOLS.get(name)
    if name == "list_safety_flags" and question and question_product(question) is None:
        args = {**(args if isinstance(args, dict) else {}), "product": "all"}
    if func is None:
        return {"error": f"Unknown tool '{name}'. Available: {list(TOOLS)}"}
    args = args if isinstance(args, dict) else {}
    allowed = func.__code__.co_varnames[:func.__code__.co_argcount]
    clean = {k: v for k, v in args.items() if k in allowed}
    try:
        return func(**clean)
    except Exception as e:
        return {"error": str(e)}


def text_tool_call(content):
    """Small models sometimes write a tool call as text instead of using tool_calls."""
    try:
        start, end = content.index("{"), content.rindex("}") + 1
        data = json.loads(content[start:end])
        name = data.get("name") or data.get("function")
        if name in TOOLS:
            return name, data.get("parameters") or data.get("arguments") or {}
    except (ValueError, json.JSONDecodeError, AttributeError):
        pass
    return None


def check_report(report, called, evidence):
    """Guardrails: return a correction message if the report breaks a rule, else None."""
    if "count_complaints" in called and "check_trend" not in called:
        return ("You haven't checked the trend yet. Call check_trend for the top product and theme "
                "before writing the report.")
    if "count_complaints" in called and "get_examples" not in called:
        return ("You haven't fetched real examples yet. Call get_examples for the top product and theme "
                "before writing the report. Do not invent examples.")
    if "check_trend" not in called and re.search(r"\btrend|rising|increas|decreas|getting worse", report, re.I):
        return ("Your report mentions a trend, but you haven't called check_trend. Either call check_trend "
                "or remove any claim about trends.")
    if "list_safety_flags" in called and not re.search(r"confirm|human review|person", report, re.I):
        return ("Say clearly that each safety flag needs a person to confirm it, because some are false alarms.")
    quotes = re.findall(r'["“]([^"”]{12,})["”]', report)
    invented = [q for q in quotes
                if not any(q.strip(" .").lower() in e.lower() for e in evidence)
                and "based on a sample" not in q.lower()]
    if invented:
        return ("These quotes do not appear in the tool results: " + " | ".join(invented[:3]) +
                ". Rewrite the report using only the example summaries returned by get_examples, word for word.")
    return None


def ask(question, verbose=True):
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question}]
    called, evidence, corrections = set(), [], 0
    for step in range(1, MAX_STEPS + 1):
        resp = ollama.chat(model=MODEL, messages=messages, tools=TOOL_SCHEMAS,
                           options={"temperature": 0})
        msg = get(resp, "message")
        content = get(msg, "content", "") or ""
        tool_calls = get(msg, "tool_calls") or []

        calls = []
        for tc in tool_calls:
            fn = get(tc, "function")
            calls.append((get(fn, "name"), get(fn, "arguments") or {}))
        if not calls:
            parsed = text_tool_call(content)
            if parsed:
                calls = [parsed]

        if not calls:
            problem = check_report(content, called, evidence)
            if problem and corrections < 3:
                corrections += 1
                if verbose:
                    print(f"  🛡️ Guardrail: {problem.split('.')[0]}.")
                messages.append({"role": "assistant", "content": content})
                messages.append({"role": "user", "content": problem})
                continue
            if problem:
                content += "\n\n⚠ Guardrail warning: this report could not be fully verified against the data."
            if "based on a sample" not in content.lower():
                content += "\n\nNote: based on a sample of Best Buy reviews; dates are approximate."
            return content.strip()

        messages.append(msg if tool_calls else {"role": "assistant", "content": content})
        for name, args in calls:
            result = run_tool(name, args, question)
            called.add(name)
            evidence.append(json.dumps(result))  # any value a tool returned counts as real
            for ex in result.get("examples", []) if isinstance(result, dict) else []:
                evidence.append(str(ex.get("summary", "")))
            for rv in result.get("most_serious_examples", []) if isinstance(result, dict) else []:
                evidence.append(str(rv.get("summary", "")))
            if verbose:
                print(f"  🔧 Step {step}: {name}({json.dumps(args)})")
            messages.append({"role": "tool", "content": json.dumps(result),
                             "tool_name": name, "name": name})

    # Out of steps: ask for a final answer with what it has
    messages.append({"role": "user", "content": "Write the report now using only the tool results above."})
    resp = ollama.chat(model=MODEL, messages=messages, options={"temperature": 0})
    return (get(get(resp, "message"), "content", "") or "").strip()


def main():
    try:
        ollama.list()
    except Exception:
        sys.exit("Can't reach Ollama. Open the Ollama app and try again.")

    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        print(f"\n❓ {question}\n")
        print("\n📋 Report:\n" + ask(question))
        return

    print("ReviewScope agent. Ask a question about the reviews, or type 'quit'.")
    while True:
        question = input("\n❓ ").strip()
        if question.lower() in ("quit", "exit", "q"):
            break
        if question:
            print("\n📋 Report:\n" + ask(question))


if __name__ == "__main__":
    main()
