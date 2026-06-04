# repo-context-packer

Pack a whole code repository into a single, well-structured, LLM-ready context
file: a file tree plus the contents of the files that matter, gitignore-aware,
binary-skipping, importance-ranked, and truncated to a token budget so it fits a
model's context window.

This is the unglamorous tool behind every "here is my repo, help me with X"
prompt. It is what you paste (or pipe) into an LLM when you want it to actually
understand a codebase.

## Why it is useful

- One command turns a repo into a clean prompt context, instead of copy-pasting
  files by hand.
- Token-budget aware: it will not silently overflow a context window. It ranks
  the most relevant files first (README and manifests, then source, then config,
  tests last) and truncates/omits once the budget is hit, listing what it left out.
- Respects `.gitignore` plus a sensible default-ignore set (`.git`,
  `node_modules`, `__pycache__`, build dirs, etc.) and skips binaries.

## How to run

```bash
# Print to stdout
python packer.py /path/to/repo

# Write a file, cap the whole document at 60k tokens, exclude a folder
python packer.py /path/to/repo -o context.md -b 60000 --ignore "assets/*"
```

Options: `-o/--output`, `-b/--budget` (default 120000), `--max-file-tokens`
(per-file cap, default 30000), `--ignore PATTERN` (repeatable, gitignore syntax).

Pure Python standard library. If `tiktoken` is installed it is used for exact
token counts; otherwise a documented `chars/4` heuristic is used (the output
header says which).

## How it was verified

- `pytest` (see `tests/`): a fixture repo asserts gitignore exclusion (including
  negation), default-dir pruning (`node_modules`), binary skipping (by extension
  and by null bytes), correct ranking (README first, tests after source), token
  budget respected, deterministic output, and correct Markdown (code fences,
  file tree, omitted section).
- Smoke run on a real repo (the `agent_central` app): packed 14 files into
  ~36.7k tokens under a 40k budget with the asset folder excluded.

## What it demonstrates

Practical LLM-context engineering: tokenization, context-window budgeting,
relevance ranking, and faithful repo traversal (a correct gitignore matcher) in
a small, dependency-free, tested tool.
