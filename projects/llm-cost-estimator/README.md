# llm-cost-estimator

Estimate token counts, dollar cost, and context-window fill for LLM prompts,
for one model or compared across many. Pure local math, so it runs anywhere and
is fully deterministic, no API calls.

## Why it is useful

Before you run a pipeline thousands of times, you want to know what it costs and
whether the prompt even fits the context window. This answers both in one
command, and the `--compare` view ranks every model by cost for the same
workload (with per-day and per-month projections), which is exactly the decision
you make when choosing a model for an agent.

## How to run

```bash
# One model, scaled to 500 calls/day
python cost.py --model claude-sonnet-4 --in-tokens 12000 --out-tokens 800 --calls-per-day 500

# Estimate tokens from an actual prompt file
python cost.py --model gpt-4o --in-file prompt.txt --out-tokens 600

# Compare every model for a workload
python cost.py --in-tokens 12000 --out-tokens 800 --calls-per-day 500 --compare

# List the price table / get JSON
python cost.py --list
python cost.py --in-tokens 5000 --json
```

Token counts use `tiktoken` if installed, else a documented blended heuristic
(the output says which). Prices are approximate and dated in `MODELS`; edit them
to keep current. The value here is the math, the context-fit check, and the
cross-model comparison, none of which depend on prices being perfectly current.

## How it was verified

- `pytest` (see `tests/`): exact dollar math from the price table (1M+1M tokens
  on a $3/$15 model = $18.00, and linear scaling), context fit/overflow logic
  with exact percentages, per-day and per-month scaling, the compare list being
  complete and sorted ascending by cost, unknown-model error handling, and the
  token heuristic landing in a sane range.
- Demo run prints a correct cross-model comparison table.

## What it demonstrates

Fluency with the model/pricing landscape and the practical concerns of running
LLMs at scale (cost projection, context budgeting, model selection) in a small,
deterministic, well-tested tool.
