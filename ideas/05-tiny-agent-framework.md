# tiny-agent-framework

**What:** A small, readable ReAct-style agent loop: a tool registry, a typed
provider interface, a deterministic MockProvider (scripted reasoning/tool calls
for tests and offline demos) and an AnthropicProvider (real tool-use, drop-in when
credits exist), plus a few safe local tools (calculator, datetime, file search in
a sandbox dir, word-count). Run a task, watch the think/act/observe loop, get a
final answer and a structured trace.

**Why useful + impressive:** This is Kolio's core business (he builds agent systems).
A clean, dependency-light agent core that he can read in one sitting and reuse is
both useful and the strongest portfolio signal. It also emits traces compatible
with the agent-trace-visualizer project (the stack composes).

**Tech:** Python standard library for the core; anthropic only for the real provider.
Tools are plain functions with JSON-schema-ish signatures.

**Objective "done" (self-verifiable):** With the MockProvider, a scripted multi-step
task (e.g. "what is 12.5% of 880, and how many words in note.txt") runs the full
think/act/observe loop and returns the correct final answer deterministically.
pytest asserts the loop, tool dispatch, error handling, and trace shape. Real
provider path is unit-tested with a stubbed client (no network).

**Red-flag screen:** Fully verifiable offline via the mock; the real provider needs
credits but is not required for "done." No accounts, no Kolio input. PASS.
