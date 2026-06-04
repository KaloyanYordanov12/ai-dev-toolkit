# prompt-linter

**What:** A static analyzer for prompt templates. Point it at .txt/.md/.j2 prompt
files (or pass a string) and it reports issues with severities and a score:
unfilled or malformed template placeholders, prompt-injection-prone patterns,
missing output-format/stop guidance, contradictory or vague instructions
(heuristic), excessive length / few-shot bloat, hardcoded secrets/PII patterns,
and politeness/filler that wastes tokens. Outputs a readable report (and JSON).

**Why useful + impressive:** A lint step for prompts is a real dev-tool gap. Useful
for Kolio's pipelines and a clean portfolio piece (rules engine + clear reporting).

**Tech:** Python standard library (re, argparse, json, dataclasses). Pure rules; no
LLM. Extensible rule set.

**Objective "done" (self-verifiable):** A set of fixture prompts (one clean, several
with planted issues); pytest asserts each planted issue is detected at the right
severity and the clean prompt scores high. CLI prints a report for a sample.

**Red-flag screen:** Pure local rules, deterministic, no API, no accounts. PASS.
