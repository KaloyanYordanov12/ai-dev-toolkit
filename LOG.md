# AUTOBUILD LOG

An autonomous run: research useful, solo-buildable AI projects, then build,
verify, README, and commit them one at a time. No human in the loop.

## Environment (probed at start, governs everything)

- OS Windows; Python 3.13 (agentcentral venv, reused as runner) and 3.14 system.
- git, node v22, npm available. Network works (PyPI reachable, pip installs OK).
- Libraries already available: anthropic, fastapi, uvicorn, numpy, scikit-learn,
  networkx, rich, jinja2, Pillow, pytest, requests, httpx, transformers,
  sentence-transformers, chromadb.
- **HARD CONSTRAINT: no usable live LLM inference.** The Anthropic API key is
  present but returns "credit balance is too low" on every call, and there is no
  local model (no ollama). Topping up credits needs Kolio (money/account), which
  trips RULE 1. So I cannot build anything whose verification depends on real LLM
  output.

### Consequence / strategy
- Favor genuinely useful tools that run and self-verify 100% locally (no LLM at
  runtime): dev tools, data tools, retrieval, observability, analysis, visual.
- For agent/LLM-architecture pieces (which show off the real skill), build a
  deterministic **mock provider** so the whole system is runnable and verifiable
  by me offline, plus a real **Anthropic adapter** that is a drop-in the moment
  credits exist. The deliverable (architecture, orchestration, parsing, UI) is
  fully built and verified; only live inference is gated, and that needs no
  wiring from Kolio beyond adding credit.
- Self-verify every project objectively (tests, deterministic runs, screenshots).

## Idea pool (screened against the NEEDS-KOLIO red flags)

See `ideas/` for one spec per idea. Greenlit, ranked best-first:

1. repo-context-packer  - pack a code repo into one LLM-ready context file. PASS.
2. agent-trace-visualizer - render an agent run log (JSONL) to an interactive HTML timeline. PASS.
3. llm-cost-estimator - token + dollar + context-window estimator across model price tables. PASS.
4. local-rag-search - offline TF-IDF/BM25 retrieval over a doc folder (+ pluggable synth). PASS.
5. tiny-agent-framework - clean ReAct agent loop, tool registry, mock + Anthropic providers. PASS.
6. prompt-linter - static analyzer/scorer for prompt templates. PASS.

Dropped before building: none yet (LLM-dependent-only ideas were never greenlit;
see ideas/ for the screen).

## Progress

(Updated after each project.)

| # | Project | Status | What it does |
|---|---------|--------|--------------|
| 1 | repo-context-packer | BUILT | Packs a repo into one LLM-ready context file: gitignore-aware walk, binary skip, importance ranking, token-budget truncation, Markdown tree + contents. 4 pytest cases pass; smoke-run on a real repo (14 files, 36.7k tokens under a 40k budget). Run: `python packer.py <repo> -o ctx.md -b 60000`. |
| 2 | agent-trace-visualizer | BUILT | Renders an agent run log (JSONL of llm/tool/state/error events) into one self-contained interactive HTML timeline: color-coded events, expandable tool args/output, error highlighting, summary cards (duration/tokens/cost/calls/errors). 4 pytest cases pass; rendered sample screenshot-verified. Run: `python gen_sample.py && python tracehtml.py sample_trace.jsonl -o trace.html`. |
| 3 | llm-cost-estimator | BUILT | Estimates tokens, $ cost, and context-window fill for prompts; one model or `--compare` across all (per-call/day/month, sorted, fit check). Pure local math. 6 pytest cases pass; demo compare table verified. Run: `python cost.py --in-tokens 12000 --out-tokens 800 --compare --calls-per-day 500`. |
| 4 | local-rag-search | BUILT | Offline RAG retrieval over a doc folder: paragraph chunking, pure-stdlib BM25 (+ optional sklearn TF-IDF), highlighted cited snippets, pluggable synthesis (extractive mock default, Anthropic drop-in). 6 pytest cases pass; demo search verified. Run: `python rag.py <folder> "query" -k 5 --answer`. |
| 5 | tiny-agent-framework | BUILT | A clean ReAct agent loop: tool registry, pluggable providers (deterministic ScriptedProvider offline + Anthropic drop-in), think/act/observe loop with tool dispatch, error recovery, step cap, structured trace. Emits the SAME trace schema as project 2, so they compose (verified: agent run rendered to HTML timeline). 6 pytest cases pass. Run: `python agent.py --trace-out run.jsonl`. |
| 6 | prompt-linter | BUILT | Static analyzer/scorer for prompt templates: flags leftover placeholders, unbalanced braces, injection phrases, missing output format, secrets/PII, filler, vague instructions; 0-100 score, line numbers, CI exit code. 9 pytest cases pass; demo lints clean (100) vs messy (18) prompts. Run: `python lint.py examples/*.txt`. |
| 7 | llm-output-validator | BUILT | Repairs almost-JSON LLM output (```json fences, prose, trailing commas, single quotes, Python literals, comments, truncation) via a safe string state machine, then validates/coerces against a JSON-Schema subset. 12 pytest cases pass; demo repairs a messy response. Run: `cat resp.txt \| python validator.py --schema s.json`. |
| 8 | jsonl-dataset-toolkit | BUILT | Inspect/validate/dedup/split JSONL datasets for LLM eval and fine-tune: stats (count, field coverage, type distribution, duplicates, text/token lengths), well-formedness + required-field validation, dedup (full or by key), and a deterministic leakage-free train/test split. 6 pytest cases pass; demo verified. Run: `python jsonltool.py stats data.jsonl --text-field prompt`. |
| 9 | architecture-diagrammer | BUILT | Turns a YAML/JSON system spec into a self-contained SVG architecture diagram: nodes coloured by type, arrowed edges, legend, automatic longest-path (cycle-safe) left-to-right layout. 5 pytest cases pass; sample render screenshot-verified. Run: `python archdiagram.py examples/deal_hunter.yaml -o diagram.html`. |

## Run summary

9 projects built, each self-contained, tested, README'd, and committed; zero left
waiting on Kolio. The whole stack runs and self-verifies with no paid API access
(the central constraint found at start: the Anthropic key has no credit). Where an
LLM adds value (RAG synthesis, the agent brain) it sits behind a pluggable provider
with a deterministic offline mock and a real Anthropic drop-in, so nothing is
blocked and everything is verifiable now.

Range covered: a dev tool (repo-context-packer), an observability/visual piece
(agent-trace-visualizer), a data/cost tool (llm-cost-estimator), a RAG retriever
(local-rag-search), an agent framework (tiny-agent-framework), a prompt dev tool
(prompt-linter), a reliability/parsing tool (llm-output-validator), a data-engineering
tool (jsonl-dataset-toolkit), and a spec-to-visual diagram generator
(architecture-diagrammer). Two compose: tiny-agent-framework emits traces that
agent-trace-visualizer renders.

Automated tests across the stack: 4 + 4 + 6 + 6 + 6 + 9 + 12 + 6 + 5 = 58, all passing.

Dropped mid-build: none. The red-flag screen kept LLM-dependent-only and
account/infra/hardware ideas out from the start (see ideas/DROPPED-candidates.md),
so the run never stalled.
