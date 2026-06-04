# llm-cost-estimator

**What:** A CLI/library that estimates token counts, dollar cost, and context-window
fill for prompts across a table of current model prices (Claude, GPT, etc.). Feed
it text or files plus an expected output size; it reports input/output tokens,
cost per call, cost at N calls/day, and how much of each model's context window
the prompt uses. Flags when a prompt will not fit.

**Why useful + impressive:** Kolio runs LLM pipelines where cost and context limits
matter (Deal Hunter, Agent Central). A quick, scriptable budgeter is real utility.
Portfolio: shows fluency with the model landscape and pricing.

**Tech:** Python standard library. A dated, clearly-labeled price/context table.
Token estimate via a documented heuristic, refined by tiktoken if installed.

**Objective "done" (self-verifiable):** Deterministic. pytest asserts known inputs
produce expected token counts (within the heuristic's stated tolerance) and exact
dollar math from the price table; context-fit logic returns correct fits/overflows.

**Red-flag screen:** No live API needed (estimation is local math); prices are public
and hardcoded with a date. PASS.
