# jsonl-dataset-toolkit

Inspect, validate, deduplicate, and split JSONL datasets, the everyday hygiene
for LLM eval and fine-tune data. Pure standard library, deterministic, no LLM.

## Why it is useful

JSONL is how eval sets and fine-tune data are stored, and those files rot:
malformed lines, missing fields, silent duplicates that inflate your numbers, and
ad-hoc train/test splits that leak. This is the small, reliable toolkit that keeps
a dataset honest before you train or evaluate on it.

## Commands

```bash
# Statistics: count, field coverage, type distribution, duplicates, text length
python jsonltool.py stats data.jsonl --text-field prompt

# Validate: every line a well-formed object, optionally requiring fields (exit 1 if not)
python jsonltool.py validate data.jsonl --require prompt,completion

# Deduplicate (by full record, or by a key field)
python jsonltool.py dedup data.jsonl -o clean.jsonl
python jsonltool.py dedup data.jsonl --key id -o clean.jsonl

# Deterministic train/test split (stable across runs/machines, no leakage)
python jsonltool.py split data.jsonl --ratio 0.8 --out-prefix data
```

## How it was verified

- `pytest` (see `tests/`): load reports malformed lines and non-object lines with
  their line numbers; stats computes record count, 100% field coverage, exact
  duplicate count, and char/token length stats; dedup removes full-record dupes
  and by-key dupes correctly; the split is deterministic across runs, correctly
  sized (80/20 of 100), disjoint (no train/test leakage), and covers every record;
  required-field validation and JSONL round-trip read/write hold.
- Demo run reports stats and dedups a small dataset (with a planted duplicate and
  a malformed line).

## What it demonstrates

Practical data engineering for LLM workflows: dataset profiling, integrity
checks, dedup, and a leakage-free deterministic split, the unglamorous steps that
keep evals and fine-tunes trustworthy.
