"""Generate a realistic sample agent-run trace as JSONL.

Deterministic (fixed base timestamp), so the rendered HTML and tests are stable.
Depicts a research agent that plans, calls tools, hits one tool error, recovers,
and answers, with token/cost accounting.
"""
import argparse
import json

BASE = 1_700_000_000.0  # fixed epoch base for determinism


def sample_events():
    t = [BASE]

    def at(step=0.4):
        t[0] += step
        return round(t[0], 2)

    return [
        {"type": "run_start", "ts": at(0), "agent": "Research Agent",
         "task": "Find the population of the 3 largest EU cities and sum them."},
        {"type": "llm_message", "ts": at(), "role": "assistant",
         "content": "I'll search for the largest EU cities, then look up each population, then sum.",
         "input_tokens": 320, "output_tokens": 44, "cost_usd": 0.0011},
        {"type": "tool_call", "ts": at(), "tool": "web_search", "id": "c1",
         "args": {"query": "largest cities in the European Union by population"}},
        {"type": "tool_result", "ts": at(0.8), "id": "c1", "ok": True, "dur_ms": 740,
         "output": "1. Berlin  2. Madrid  3. Rome (by city-proper population)"},
        {"type": "state", "ts": at(), "state": "have_candidates", "note": "Berlin, Madrid, Rome"},
        {"type": "tool_call", "ts": at(), "tool": "lookup_population", "id": "c2",
         "args": {"city": "Berlin"}},
        {"type": "tool_result", "ts": at(0.3), "id": "c2", "ok": True, "dur_ms": 210,
         "output": "Berlin: 3,677,000"},
        {"type": "tool_call", "ts": at(), "tool": "lookup_population", "id": "c3",
         "args": {"city": "Madrid"}},
        {"type": "tool_result", "ts": at(0.3), "id": "c3", "ok": True, "dur_ms": 198,
         "output": "Madrid: 3,223,000"},
        {"type": "tool_call", "ts": at(), "tool": "lookup_population", "id": "c4",
         "args": {"city": "Rome"}},
        {"type": "error", "ts": at(0.5), "message": "lookup_population timed out for Rome",
         "where": "lookup_population#c4"},
        {"type": "llm_message", "ts": at(), "role": "assistant",
         "content": "The Rome lookup failed; I'll retry once with a longer timeout.",
         "input_tokens": 410, "output_tokens": 28, "cost_usd": 0.0013},
        {"type": "tool_call", "ts": at(), "tool": "lookup_population", "id": "c5",
         "args": {"city": "Rome", "timeout_s": 10}},
        {"type": "tool_result", "ts": at(0.6), "id": "c5", "ok": True, "dur_ms": 560,
         "output": "Rome: 2,761,000"},
        {"type": "tool_call", "ts": at(), "tool": "calculator", "id": "c6",
         "args": {"expression": "3677000 + 3223000 + 2761000"}},
        {"type": "tool_result", "ts": at(0.1), "id": "c6", "ok": True, "dur_ms": 5,
         "output": "9661000"},
        {"type": "llm_message", "ts": at(), "role": "assistant",
         "content": "The three largest EU cities (Berlin, Madrid, Rome) sum to about 9,661,000 people.",
         "input_tokens": 520, "output_tokens": 60, "cost_usd": 0.0018},
        {"type": "run_end", "ts": at(), "status": "ok",
         "final": "Berlin + Madrid + Rome = 9,661,000 (city-proper populations)."},
    ]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="sample_trace.jsonl")
    args = ap.parse_args(argv)
    with open(args.output, "w", encoding="utf-8") as f:
        for e in sample_events():
            f.write(json.dumps(e) + "\n")
    print(f"Wrote {args.output} ({len(sample_events())} events).")


if __name__ == "__main__":
    main()
