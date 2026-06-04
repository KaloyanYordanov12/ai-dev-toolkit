# agent-trace-visualizer

Turn an agent run log (JSONL) into a single self-contained, interactive HTML
timeline you can open in any browser or hand to a client. No server, no build
step, no external assets.

It is the "flight recorder" view of an agent run: what it thought, which tools
it called with what arguments, what came back, where it errored, and the totals
(duration, tokens, cost, tool calls, errors).

## Why it is useful

Debugging and demoing LLM agents is painful without a trace view. This gives you
a clean, color-coded timeline (LLM messages, tool calls, tool results, state
changes, errors), expandable tool args/outputs, an error row highlighted in red,
and a summary header. Drop your agent's events to JSONL and you get an artifact
that makes a run legible at a glance, useful for debugging and for client demos.

## Trace format

One JSON object per line; each has a `type` and `ts` (epoch seconds). Types:
`run_start`, `llm_message`, `tool_call`, `tool_result`, `state`, `error`,
`run_end`. Full field list is documented at the top of `tracehtml.py`. The
[tiny-agent-framework](../tiny-agent-framework/) project emits traces in exactly
this shape, so the two compose.

## How to run

```bash
python gen_sample.py                                  # writes sample_trace.jsonl
python tracehtml.py sample_trace.jsonl -o trace.html  # render
# open trace.html in a browser
```

A rendered example is checked in as `sample_trace.html`.

## How it was verified

- `pytest` (see `tests/`): asserts the summary totals (duration, tokens, cost,
  tool-call count, error count, status) for a known trace, that the HTML contains
  the agent name, tool names, the error, and the final answer, that a failed tool
  result is marked FAILED, and that user content is HTML-escaped (no injection).
- Rendered the sample and screenshotted it headless to confirm the timeline,
  cards, color coding, expandable sections, and the highlighted error row all
  display correctly.

## What it demonstrates

Agent observability (directly adjacent to a multi-agent dashboard like Agent
Central): a clean event schema, summarization, and dependency-free HTML
generation with correct escaping, producing a portable, shareable run trace.
