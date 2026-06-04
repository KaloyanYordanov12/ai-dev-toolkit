# llm-output-validator

Turn almost-JSON LLM output into valid, schema-checked data. It extracts the
JSON from a model response, repairs the common breakages, parses it, and
optionally validates and coerces it against a small JSON-Schema subset.

This is the reliability layer between "the model returned something JSON-ish" and
your code actually using it, the thing every agent with structured output or
tool-use needs.

## What it repairs

- ` ```json ` fences and prose around the JSON ("Sure! Here is...")
- trailing commas
- single-quoted strings and keys (apostrophes inside double-quoted strings are
  preserved)
- Python literals `True` / `False` / `None`
- `//` line and `/* */` block comments
- truncated output (missing closing brackets / an unterminated final string)

## How to run

```bash
# Repair a model response to clean JSON
cat messy_response.txt | python validator.py

# Repair AND validate against a schema (exit 1 if invalid), with type coercion
python validator.py --in resp.txt --schema schema.json --coerce
```

As a library:

```python
import validator
obj = validator.loads_lenient(model_text)                  # dict/list or ValueError
res = validator.process(model_text, schema, do_coerce=True) # {data, valid, errors}
```

## How it was verified

- `pytest` (see `tests/`): clean JSON round-trips; fenced+prose, trailing commas,
  single quotes, Python literals, comments, and a truncated object are each
  repaired to the correct value; an apostrophe inside a double-quoted string is
  preserved; pure prose with no JSON raises; schema validation passes valid data
  and reports type, enum, array-item, and missing-required errors with paths;
  coercion turns `"42"` into `42`; and integers are correctly distinguished from
  booleans.
- Demo run repairs a response combining a prose wrapper, a code fence, a comment,
  single quotes, a Python `True`, and trailing commas into clean JSON.

## What it demonstrates

Defensive engineering around LLM output: a careful string-state-machine repair
(that does not corrupt string contents), truncation recovery, and a compact
schema validator with coercion, all deterministic and dependency-free.
