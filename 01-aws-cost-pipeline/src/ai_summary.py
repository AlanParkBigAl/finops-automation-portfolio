import argparse
import json
import os
import re
import sqlite3
import sys

DEFAULT_MODEL = "claude-sonnet-5-5"

PROMPT = """You are helping a FinOps team read AWS cost data.
Write a plain-English summary (120 words maximum, 2 short paragraphs) of the facts below.

Rules:
- Use ONLY numbers that appear in the facts. Do not calculate, round, or combine numbers.
- Write dollar amounts and percentages exactly as given.
- Describe what the data shows. Do NOT speculate about causes or what anyone did.
- Mention if some recent days are still estimates.
- State the recent average daily cost, the baseline average daily cost, and the recent change percentage.

Facts (JSON):
{facts}
"""


def build_facts(db_path: str, recent_days: int = 3, baseline_days: int = 14, top_n: int = 5) -> dict:
    """Aggregate the SQLite cost data. Nothing here is raw billing rows."""
    conn = sqlite3.connect(db_path)
    try:
        daily = conn.execute(
            "SELECT date, SUM(cost), MAX(estimated) FROM daily_costs GROUP BY date ORDER BY date"
        ).fetchall()
        services = conn.execute(
            "SELECT service, SUM(cost) FROM daily_costs GROUP BY service ORDER BY SUM(cost) DESC"
        ).fetchall()
    finally:
        conn.close()
    if len(daily) <= recent_days:
        raise ValueError("not enough days of data to compare")

    grand = sum(s[1] for s in services)
    recent = daily[-recent_days:]
    baseline = daily[-(recent_days + baseline_days):-recent_days]
    avg_recent = sum(d[1] for d in recent) / len(recent)
    avg_base = sum(d[1] for d in baseline) / len(baseline) if baseline else 0.0

    return {
        "period_start": daily[0][0],
        "period_end": daily[-1][0],
        "total_usd": round(grand, 2),
        "top_services": [
            {"service": s, "total_usd": round(t, 2),
             "share_pct": round(100 * t / grand, 1) if grand else 0.0}
            for s, t in services[:top_n]
        ],
        "avg_daily_usd_baseline": round(avg_base, 2),
        "avg_daily_usd_recent": round(avg_recent, 2),
        "recent_change_pct": round(100 * (avg_recent - avg_base) / avg_base, 1) if avg_base else None,
        "recent_days_compared": recent_days,
        "estimated_days_in_period": sum(1 for d in daily if d[2]),
        "credits_excluded": True,
    }


def build_prompt(facts: dict) -> str:
    return PROMPT.format(facts=json.dumps(facts, indent=2))


def _numbers(obj) -> list[float]:
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in _numbers(v)]
    if isinstance(obj, list):
        return [n for v in obj for n in _numbers(v)]
    return []


def check_numbers(summary: str, facts: dict) -> list[str]:
    """Return every $ amount or percentage in the summary that is not in the facts."""
    allowed = [abs(x) for x in _numbers(facts)]
    found = [(m, "$") for m in re.findall(r"\$([\d,]+(?:\.\d+)?)", summary)]
    found += [(m, "%") for m in re.findall(r"[-−]?(\d+(?:\.\d+)?)\s?%", summary)]
    unexpected = []
    for text, unit in found:
        value = float(text.replace(",", ""))
        tol = 0.005 if unit == "$" else 0.05
        if not any(abs(value - a) <= tol for a in allowed):
            unexpected.append(f"{unit}{text}" if unit == "$" else f"{text}%")
    return unexpected


def anthropic_complete(prompt: str) -> str:
    import anthropic  # imported here so tests don't need an API key
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    resp = client.messages.create(
        model=os.environ.get("FINOPS_LLM_MODEL", DEFAULT_MODEL),
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason != "end_turn":
        print(f"WARNING: stop_reason={resp.stop_reason}", file=sys.stderr)
    return "".join(b.text for b in resp.content if b.type == "text")


def looks_complete(summary: str, facts: dict) -> list[str]:
    """Cheap structural checks the number check can't do."""
    problems = []
    if not summary.rstrip().endswith((".", "!", "?")):
        problems.append("summary does not end with a full stop (possibly truncated)")
    if facts.get("recent_change_pct") is not None and f"{facts['recent_change_pct']}%" not in summary:
        problems.append("recent change percentage not mentioned")
    return problems


def summarise(facts: dict, complete=anthropic_complete) -> tuple[str, list[str]]:
    summary = complete(build_prompt(facts)).strip()
    return summary, check_numbers(summary, facts)


def main(argv=None, complete=anthropic_complete) -> int:
    p = argparse.ArgumentParser(description="LLM plain-English summary of cost data, number-checked")
    p.add_argument("--db", default="output/costs.db")
    p.add_argument("--out", default="output")
    p.add_argument("--save-docs", action="store_true",
                   help="Also save prompt, input and output to docs/ as a documented sample")
    args = p.parse_args(argv)

    facts = build_facts(args.db)
    summary, bad = summarise(facts, complete)

    os.makedirs(args.out, exist_ok=True)
    header = "" if not bad else f"> UNVERIFIED: numbers not in the data: {', '.join(bad)}\n\n"
    with open(f"{args.out}/ai_summary.md", "w", encoding="utf-8") as f:
        f.write(header + summary + "\n")

    if args.save_docs:
        os.makedirs("docs", exist_ok=True)
        with open("docs/ai_prompt.txt", "w", encoding="utf-8") as f:
            f.write(PROMPT)
        with open("docs/ai_input_sample.json", "w", encoding="utf-8") as f:
            json.dump(facts, f, indent=2)
        with open("docs/ai_summary_sample.md", "w", encoding="utf-8") as f:
            f.write(header + summary + "\n")

    print(summary)
    if bad:
        print(f"\nWARNING: unverified numbers in the summary: {', '.join(bad)}", file=sys.stderr)
        return 1
    print("\nNumber check passed: every figure appears in the input data.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

