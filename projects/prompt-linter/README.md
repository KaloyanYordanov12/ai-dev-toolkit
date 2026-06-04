# prompt-linter

A linter for prompt templates. Point it at prompt files (or pass text) and it
runs a set of rules, reports findings with severities and line numbers, and gives
a 0-100 score. Pure standard library, deterministic, no LLM, and it exits non-zero
when it finds an error, so it drops straight into CI.

## Why it is useful

Prompts are code, but they usually ship unreviewed. This catches the cheap,
embarrassing mistakes before they reach a model or a client: a left-in `TODO` or
`<YOUR_API_KEY>` placeholder, an unbalanced `{brace}` that breaks templating, a
hardcoded secret or email, an accidental "ignore previous instructions" line, a
prompt with no output-format guidance, token-wasting filler, and vague directives.

## Rules

`leftover_placeholder`, `unbalanced_braces` (error), `injection_phrase`,
`no_output_format`, `long_prompt` / `excessive_length`, `secret_or_pii` (error),
`token_filler`, `vague_instruction`. Score starts at 100 and loses 18 per error,
8 per warning, 2 per info.

## How to run

```bash
python lint.py examples/good_prompt.txt examples/messy_prompt.txt
python lint.py --text "Please summarize this. TODO: examples. {topic"
python lint.py prompts/*.md --json        # machine-readable; exit 1 if any errors
```

Example output: the checked-in `examples/good_prompt.txt` scores 100/100;
`examples/messy_prompt.txt` scores 18/100 and flags the secrets, the TODO, the
injection line, and the unfilled placeholder with correct line numbers.

## How it was verified

- `pytest` (see `tests/`): a clean prompt scores >= 85 with no errors; each rule
  fires on a crafted example at the right severity (placeholders, unbalanced
  braces as error, injection phrase, secret as error that tanks the score,
  missing output format, filler); line numbers are reported correctly; and the
  score stays within 0-100.
- Demo run lints two example files (clean and messy) with the expected results.

## What it demonstrates

Treating prompts as artifacts worth linting: a clean, extensible rules engine
with severities, scoring, accurate locations, and CI-friendly output, plus
practical knowledge of how prompts actually go wrong.
