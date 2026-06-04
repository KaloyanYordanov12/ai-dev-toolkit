# agent-trace-visualizer

**What:** A tool that ingests an agent run log (JSONL of events: messages, tool
calls, tool results, state changes, token usage, errors) and renders a single
self-contained HTML file: an interactive timeline / tree of the run, with
durations, token and cost totals, tool-call inspection, and error highlighting.

**Why useful + impressive:** Directly on-theme with Kolio's "Agent Central"
observability work. Debugging agent runs is painful; a clean visual trace is
genuinely useful and demos extremely well (it is a screenshot you can show a
client). No server needed; the HTML is portable.

**Tech:** Python standard library (json, html, argparse) generating one HTML file
with inline CSS/JS. A schema for the trace JSONL. A sample-trace generator.

**Objective "done" (self-verifiable):** Generate a realistic sample trace, render
to HTML, open it headless in Chrome and screenshot it; verify visually that the
timeline, tool calls, totals, and an error all render correctly. pytest checks the
HTML contains the expected structure/values for a known trace.

**Red-flag screen:** Pure local, no LLM, no accounts, screenshot-verifiable by me. PASS.
