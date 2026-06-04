# autobuild

A stack of small, useful, self-contained AI/dev tools, each built and verified
autonomously, each in its own folder under `projects/`.

Theme: practical tooling for someone who builds and runs LLM agent systems.
Every project runs and self-verifies locally. Where a project can use a real
LLM, it does so through a pluggable provider with a deterministic offline mock,
so the whole thing works without any paid API access; a real Anthropic adapter
drops in when credits are available.

See `LOG.md` for the full story (what was built, what was skipped and why) and
`ideas/` for the screened idea specs.

## Projects

| Project | What it is |
|---------|------------|
| [repo-context-packer](projects/repo-context-packer/) | Pack a code repo into one LLM-ready context file (gitignore-aware, ranked, token-budgeted). |
| [agent-trace-visualizer](projects/agent-trace-visualizer/) | Turn an agent run log (JSONL) into a self-contained interactive HTML timeline. |
| [llm-cost-estimator](projects/llm-cost-estimator/) | Estimate tokens, dollar cost, and context-window fill across model price tables. |
| [local-rag-search](projects/local-rag-search/) | Offline semantic-ish search over a folder of docs (TF-IDF + BM25), pluggable answer synthesis. |
| [tiny-agent-framework](projects/tiny-agent-framework/) | A small, clean ReAct agent loop with a tool registry and mock + Anthropic providers. |
| [prompt-linter](projects/prompt-linter/) | Static analyzer that scores prompt templates and flags common issues. |
| [llm-output-validator](projects/llm-output-validator/) | Repair almost-JSON LLM output (fences, trailing commas, single quotes, truncation) and validate it against a schema. |
| [jsonl-dataset-toolkit](projects/jsonl-dataset-toolkit/) | Inspect, validate, dedup, and deterministically split JSONL eval/fine-tune datasets. |
| [architecture-diagrammer](projects/architecture-diagrammer/) | Turn a YAML/JSON system spec into a self-contained SVG architecture diagram. |

Each project folder has its own README with how-to-run and what-it-demonstrates.

## Running

Most projects are pure Python (standard library first; a few use numpy/scikit-learn).
Use any Python 3.11+ with the project's `requirements.txt`. Examples in each README.
