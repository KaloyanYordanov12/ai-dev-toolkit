# llm-output-validator  (added during the run as a 7th viable idea)

**What:** Extract, repair, and schema-validate almost-JSON LLM output. Handles
markdown fences, surrounding prose, trailing commas, single quotes, Python
True/False/None, comments, and truncation; then validates/coerces against a
JSON-Schema subset.

**Why useful + impressive:** Every agent or pipeline that asks a model for
structured output eventually gets slightly-broken JSON. This is the reliability
layer that makes tool-use and structured extraction robust. Complements the
tiny-agent-framework. Portfolio: defensive engineering done carefully.

**Tech:** Python standard library. A string state machine for safe repair (does
not corrupt string contents) plus a compact schema validator/coercer.

**Objective "done" (self-verifiable):** pytest over many messy inputs, each with
a known correct parse; schema validation reports the right type/enum/required/
array errors with paths; coercion works; integers are distinguished from bools.

**Red-flag screen:** Pure local, deterministic, no API, no accounts. PASS.
