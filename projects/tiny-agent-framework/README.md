# tiny-agent-framework

A small, readable ReAct-style agent loop you can understand in one sitting and
reuse: a tool registry, a pluggable provider (the "brain"), the think -> act ->
observe loop with real tool dispatch, error handling, a step cap, and a
structured run trace.

## Why it is useful

Building agent systems is the core work. Most agent frameworks are large and
opaque; this is the opposite, a dependency-light core that makes the moving parts
obvious: how tools are registered and described to a model, how the loop dispatches
calls and feeds observations back, how errors are caught and recovered from, and
how a run is traced. It is a clean starting point or teaching reference.

It also composes with the sibling [agent-trace-visualizer](../agent-trace-visualizer/):
the agent emits a trace in exactly that project's schema, so any run renders to an
interactive HTML timeline.

## Providers (the brain is pluggable)

- **ScriptedProvider** (default, offline, deterministic): drives the loop from a
  fixed plan. Each step is an action, or a callable of the observations so the
  final answer is built from real tool outputs. This is what tests and the demo
  use, so the whole framework runs and self-verifies with no API access.
- **AnthropicProvider**: a real brain via Anthropic tool-use. Drop-in; needs
  `anthropic` and API credits. Not required to verify the framework.

## How to run

```bash
python agent.py                              # run the offline demo
python agent.py --trace-out run.jsonl        # also save the trace...
# ...then render it:
python ../agent-trace-visualizer/tracehtml.py run.jsonl -o run.html
```

The demo asks "What is 12.5% of 880, and how many words are in note.txt?". The
scripted brain makes a deliberate calculator error first, recovers, calls
`word_count`, and answers, exercising the full loop including error recovery.
A rendered trace is checked in as `agent_trace.html`.

## How it was verified

- `pytest` (see `tests/`): the safe calculator accepts arithmetic and rejects
  names/imports/multiple statements; built-in tools work and the file tools block
  sandbox escape; the full demo loop returns the correct answer ("110", "9 words")
  with exactly one failed and two successful tool results and an error event;
  unknown tools are handled without crashing; the step cap ends a non-terminating
  plan with an error; and every trace event matches the visualizer's schema.
- The demo run was rendered through the visualizer and screenshot-verified (the
  error, retry, recovery, and final answer all show on the timeline).

## What it demonstrates

Agent architecture from first principles: tool-use plumbing, a clean provider
abstraction (mock vs real), a robust loop with error recovery and bounds, and
trace-based observability, with the framework fully testable offline.
