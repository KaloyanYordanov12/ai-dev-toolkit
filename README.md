# ai-dev-toolkit

Nine small, self-contained developer tools for working with LLMs and agents.

These were researched, built, tested, and committed autonomously by Claude Code
in a single unattended session: pick the ideas that could be finished start to
finish with no human in the loop, then build them one at a time, each verified
before moving on. `LOG.md` is the record of that run (what was built, what was
screened out, and why), and `ideas/` holds the original specs.

Everything here runs and self-verifies locally. There is no required paid API
access: where a tool can use a real LLM (the agent brain, RAG answer synthesis)
it goes through a pluggable provider with a deterministic offline mock, and a real
Anthropic adapter drops in when an API key with credit is available. The build
session itself had no usable LLM credit, which is exactly why the whole stack is
designed to work and be tested without one.

**Status:** 9 tools, each with its own README and tests. 58 automated tests, all
passing.

## The tools

Each tool lives in its own folder under `projects/` and is mostly pure Python
standard library (a couple use scikit-learn or PyYAML). Run the commands from
inside that tool's folder.

| Tool | What it does | Run |
|------|--------------|-----|
| [repo-context-packer](projects/repo-context-packer/) | Pack a code repo into one LLM-ready context file (gitignore-aware, importance-ranked, token-budgeted). | `python packer.py <repo> -o ctx.md -b 60000` |
| [agent-trace-visualizer](projects/agent-trace-visualizer/) | Render an agent run log (JSONL) into a self-contained interactive HTML timeline. | `python gen_sample.py && python tracehtml.py sample_trace.jsonl -o trace.html` |
| [llm-cost-estimator](projects/llm-cost-estimator/) | Estimate tokens, dollar cost, and context-window fit, and compare models. | `python cost.py --in-tokens 12000 --out-tokens 800 --compare` |
| [local-rag-search](projects/local-rag-search/) | Offline retrieval over a folder of docs (BM25, optional TF-IDF) with cited, highlighted snippets. | `python rag.py <folder> "your query" -k 5` |
| [tiny-agent-framework](projects/tiny-agent-framework/) | A small, readable ReAct agent loop: tool registry, mock and Anthropic providers, traced runs. | `python agent.py --trace-out run.jsonl` |
| [prompt-linter](projects/prompt-linter/) | Static analyzer that scores prompt templates and flags issues (secrets, injection, placeholders). | `python lint.py examples/*.txt` |
| [llm-output-validator](projects/llm-output-validator/) | Repair almost-JSON LLM output (fences, trailing commas, truncation) and validate against a schema. | `python validator.py --in resp.txt --schema schema.json` |
| [jsonl-dataset-toolkit](projects/jsonl-dataset-toolkit/) | Inspect, validate, dedup, and deterministically split JSONL eval/fine-tune datasets. | `python jsonltool.py stats data.jsonl --text-field prompt` |
| [architecture-diagrammer](projects/architecture-diagrammer/) | Turn a YAML/JSON system spec into a self-contained SVG architecture diagram. | `python archdiagram.py examples/deal_hunter.yaml -o diagram.html` |

Two of them compose: `tiny-agent-framework` emits traces in the schema that
`agent-trace-visualizer` renders.

## Running and testing

Use any Python 3.11+. Each tool has a `requirements.txt` (most need nothing
beyond the standard library). To run the full test suite:

```bash
cd projects
python -m pytest -q
```

See each tool's own README for what it does in detail, how to run it, and how it
was verified.
