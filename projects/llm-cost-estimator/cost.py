"""llm-cost-estimator: estimate tokens, dollar cost, and context-window fill for
LLM prompts across a table of model prices.

Estimation is pure local math (no API calls), so it runs anywhere and is fully
deterministic. Token counts use `tiktoken` if installed, else a documented
heuristic (~4 chars/token). Prices are approximate and dated; edit MODELS to
update them. The tool's value is the math, fit checks, and cross-model compare,
none of which depend on the prices being perfectly current.
"""
from __future__ import annotations
import argparse
import json
import os

# Approximate public list prices in USD per 1,000,000 tokens, and context window
# in tokens. As of 2026-01; verify/update before relying on exact figures.
MODELS = {
    "claude-opus-4":       {"in": 15.0, "out": 75.0, "ctx": 200_000},
    "claude-sonnet-4":     {"in": 3.0,  "out": 15.0, "ctx": 200_000},
    "claude-haiku-4":      {"in": 0.80, "out": 4.0,  "ctx": 200_000},
    "claude-3-5-sonnet":   {"in": 3.0,  "out": 15.0, "ctx": 200_000},
    "claude-3-5-haiku":    {"in": 0.80, "out": 4.0,  "ctx": 200_000},
    "gpt-4o":              {"in": 2.50, "out": 10.0, "ctx": 128_000},
    "gpt-4o-mini":         {"in": 0.15, "out": 0.60, "ctx": 128_000},
    "gpt-4.1":             {"in": 2.0,  "out": 8.0,  "ctx": 1_000_000},
    "gpt-4.1-mini":        {"in": 0.40, "out": 1.60, "ctx": 1_000_000},
}
PRICES_AS_OF = "2026-01 (approximate list prices; edit MODELS to update)"

try:
    import tiktoken  # type: ignore
    _ENC = tiktoken.get_encoding("cl100k_base")

    def est_tokens(text: str) -> int:
        return len(_ENC.encode(text, disallowed_special=()))
    TOKENIZER = "tiktoken/cl100k_base"
except Exception:
    def est_tokens(text: str) -> int:
        # Blend of chars/4 and words/0.75; close enough for budgeting.
        if not text:
            return 0
        by_chars = len(text) / 4
        by_words = len(text.split()) / 0.75
        return max(1, round((by_chars + by_words) / 2))
    TOKENIZER = "heuristic (chars/4 blended with words)"


def estimate(model: str, in_tokens: int, out_tokens: int) -> dict:
    if model not in MODELS:
        raise KeyError(f"unknown model {model!r}; known: {', '.join(MODELS)}")
    m = MODELS[model]
    in_cost = in_tokens / 1_000_000 * m["in"]
    out_cost = out_tokens / 1_000_000 * m["out"]
    total = in_cost + out_cost
    ctx_used = in_tokens + out_tokens
    return {
        "model": model,
        "input_tokens": in_tokens,
        "output_tokens": out_tokens,
        "input_cost": round(in_cost, 6),
        "output_cost": round(out_cost, 6),
        "cost_per_call": round(total, 6),
        "context_window": m["ctx"],
        "context_used": ctx_used,
        "context_used_pct": round(100 * ctx_used / m["ctx"], 2),
        "fits": ctx_used <= m["ctx"],
    }


def with_scale(est: dict, calls_per_day: int) -> dict:
    out = dict(est)
    out["calls_per_day"] = calls_per_day
    out["cost_per_day"] = round(est["cost_per_call"] * calls_per_day, 4)
    out["cost_per_month"] = round(est["cost_per_call"] * calls_per_day * 30, 2)
    return out


def compare(in_tokens: int, out_tokens: int) -> list:
    rows = [estimate(m, in_tokens, out_tokens) for m in MODELS]
    rows.sort(key=lambda r: r["cost_per_call"])
    return rows


def _fmt_report(est: dict) -> str:
    fit = "fits" if est["fits"] else "DOES NOT FIT"
    lines = [
        f"Model:            {est['model']}",
        f"Input tokens:     {est['input_tokens']:,}",
        f"Output tokens:    {est['output_tokens']:,}",
        f"Input cost:       ${est['input_cost']:.6f}",
        f"Output cost:      ${est['output_cost']:.6f}",
        f"Cost per call:    ${est['cost_per_call']:.6f}",
        f"Context window:   {est['context_window']:,} tokens",
        f"Context used:     {est['context_used']:,} ({est['context_used_pct']}%) -> {fit}",
    ]
    if "cost_per_day" in est:
        lines += [
            f"At {est['calls_per_day']:,}/day:    ${est['cost_per_day']:.4f}/day, "
            f"${est['cost_per_month']:.2f}/month",
        ]
    return "\n".join(lines)


def _fmt_compare(rows: list, calls_per_day: int | None) -> str:
    head = f"{'model':<18} {'in$':>9} {'out$':>9} {'call$':>10} {'ctx%':>7} {'fit':>4}"
    if calls_per_day:
        head += f" {'/day':>10} {'/month':>11}"
    out = [head, "-" * len(head)]
    for r in rows:
        line = (f"{r['model']:<18} {r['input_cost']:>9.5f} {r['output_cost']:>9.5f} "
                f"{r['cost_per_call']:>10.5f} {r['context_used_pct']:>6.1f}% "
                f"{('y' if r['fits'] else 'NO'):>4}")
        if calls_per_day:
            d = r["cost_per_call"] * calls_per_day
            line += f" {d:>10.3f} {d*30:>11.2f}"
        out.append(line)
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Estimate LLM token cost and context fit.")
    ap.add_argument("--model", default="claude-sonnet-4")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--in-file", help="file whose contents are the input prompt")
    src.add_argument("--in-text", help="inline input prompt text")
    src.add_argument("--in-tokens", type=int, help="input token count directly")
    ap.add_argument("--out-tokens", type=int, default=500, help="expected output tokens")
    ap.add_argument("--calls-per-day", type=int, help="scale cost to N calls/day")
    ap.add_argument("--compare", action="store_true", help="compare all models")
    ap.add_argument("--list", action="store_true", help="list the price table")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    if args.list:
        print(f"Prices: {PRICES_AS_OF}\nTokenizer: {TOKENIZER}\n")
        print(f"{'model':<18} {'in $/Mtok':>10} {'out $/Mtok':>11} {'context':>12}")
        for name, m in MODELS.items():
            print(f"{name:<18} {m['in']:>10.2f} {m['out']:>11.2f} {m['ctx']:>12,}")
        return

    if args.in_tokens is not None:
        in_tokens = args.in_tokens
    elif args.in_file:
        with open(args.in_file, "r", encoding="utf-8", errors="replace") as f:
            in_tokens = est_tokens(f.read())
    elif args.in_text:
        in_tokens = est_tokens(args.in_text)
    else:
        in_tokens = 4000  # demo default

    if args.compare:
        rows = compare(in_tokens, args.out_tokens)
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            print(f"Workload: {in_tokens:,} in / {args.out_tokens:,} out tokens. "
                  f"Tokenizer: {TOKENIZER}. {PRICES_AS_OF}\n")
            print(_fmt_compare(rows, args.calls_per_day))
        return

    est = estimate(args.model, in_tokens, args.out_tokens)
    if args.calls_per_day:
        est = with_scale(est, args.calls_per_day)
    if args.json:
        print(json.dumps(est, indent=2))
    else:
        print(_fmt_report(est))


if __name__ == "__main__":
    main()
