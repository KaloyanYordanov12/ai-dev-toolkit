"""tiny-agent-framework: a small, readable ReAct-style agent loop.

Pieces:
- Tool / ToolRegistry: named tools with a callable, description, and JSON-schema
  args (so a real model can call them via tool-use).
- Provider protocol: `act(task, messages, tools, observations) -> action`, where
  an action is {"type":"final","text":...} or {"type":"tool","tool":...,"args":{...}}.
  - ScriptedProvider: deterministic, offline. Drives the loop from a fixed plan
    (each step may be a dict, or a callable of the observations so a final answer
    can be built from real tool outputs). Used for tests and offline demos.
  - AnthropicProvider: drop-in real brain via tool-use (needs anthropic + credits;
    not required to verify this project).
- Agent.run(task): the think -> act -> observe loop with tool dispatch, error
  handling, a step cap, and a structured trace. The trace uses the exact event
  schema of the sibling `agent-trace-visualizer` project, so a run can be rendered
  to an HTML timeline.

The core (loop, registry, dispatch, error handling, trace) is pure standard
library and fully verifiable offline; only the real provider needs API access.
"""
from __future__ import annotations
import argparse
import ast
import json
import operator
import os
from dataclasses import dataclass, field

# ----------------------------- tools ---------------------------------------
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv}
_UN = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def safe_eval(expr: str):
    """Evaluate arithmetic only: numbers, + - * / // % ** and parentheses."""
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            return _BIN[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            return _UN[type(n.op)](ev(n.operand))
        raise ValueError("only arithmetic is allowed")
    return ev(ast.parse(expr, mode="eval").body)


@dataclass
class Tool:
    name: str
    description: str
    func: callable
    schema: dict = field(default_factory=lambda: {"type": "object", "properties": {}})


class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, tool: Tool):
        self._tools[tool.name] = tool
        return self

    def get(self, name: str):
        return self._tools.get(name)

    def __contains__(self, name):
        return name in self._tools

    def specs(self) -> list:
        """Anthropic-style tool specs for real tool-use."""
        return [{"name": t.name, "description": t.description, "input_schema": t.schema}
                for t in self._tools.values()]


def _safe_join(sandbox: str, rel: str) -> str:
    sandbox = os.path.abspath(sandbox)
    p = os.path.abspath(os.path.join(sandbox, rel))
    if not (p == sandbox or p.startswith(sandbox + os.sep)):
        raise ValueError("path escapes sandbox")
    return p


def builtin_tools(sandbox: str = ".") -> ToolRegistry:
    reg = ToolRegistry()

    def calculator(args):
        return str(safe_eval(str(args["expression"])))

    def word_count(args):
        with open(_safe_join(sandbox, args["path"]), "r", encoding="utf-8", errors="ignore") as f:
            return str(len(f.read().split()))

    def read_file(args):
        with open(_safe_join(sandbox, args["path"]), "r", encoding="utf-8", errors="ignore") as f:
            return f.read()[:4000]

    reg.register(Tool("calculator", "Evaluate an arithmetic expression.",
                      calculator, {"type": "object", "properties":
                                   {"expression": {"type": "string"}}, "required": ["expression"]}))
    reg.register(Tool("word_count", "Count whitespace-separated words in a text file.",
                      word_count, {"type": "object", "properties":
                                   {"path": {"type": "string"}}, "required": ["path"]}))
    reg.register(Tool("read_file", "Read up to 4000 chars of a text file.",
                      read_file, {"type": "object", "properties":
                                  {"path": {"type": "string"}}, "required": ["path"]}))
    return reg


# ----------------------------- providers ------------------------------------
class ScriptedProvider:
    """Deterministic, offline. `plan` is a list; each item is an action dict, or
    a callable(observations)->action dict so a final answer can use real outputs."""

    def __init__(self, plan):
        self.plan = list(plan)
        self.i = 0

    def act(self, task, messages, tools, observations):
        if self.i >= len(self.plan):
            return {"type": "final", "text": "(scripted plan exhausted)"}
        item = self.plan[self.i]
        self.i += 1
        return item(observations) if callable(item) else dict(item)


class AnthropicProvider:
    """Real brain via Anthropic tool-use. Needs anthropic + credits (not required
    to verify this project; the ScriptedProvider covers verification)."""

    def __init__(self, model="claude-haiku-4", system="You are a careful tool-using agent."):
        import anthropic
        self.client = anthropic.Anthropic()
        self.model = model
        self.system = system

    def act(self, task, messages, tools, observations):
        resp = self.client.messages.create(
            model=self.model, max_tokens=600, system=self.system,
            messages=messages, tools=tools.specs())
        for block in resp.content:
            if getattr(block, "type", None) == "tool_use":
                return {"type": "tool", "tool": block.name, "args": block.input}
        text = "".join(getattr(b, "text", "") for b in resp.content)
        return {"type": "final", "text": text}


# ----------------------------- agent ----------------------------------------
@dataclass
class AgentResult:
    answer: str
    trace: list
    steps: int
    ok: bool


class Agent:
    def __init__(self, provider, tools: ToolRegistry,
                 system="You are a careful agent. Use tools, then answer.",
                 max_steps: int = 8):
        self.provider = provider
        self.tools = tools
        self.system = system
        self.max_steps = max_steps

    def run(self, task: str) -> AgentResult:
        trace = []
        clk = [1000.0]

        def now():
            clk[0] += 0.5
            return round(clk[0], 2)

        def emit(ev):
            ev["ts"] = now()
            trace.append(ev)

        emit({"type": "run_start", "agent": "tiny-agent", "task": task})
        messages = [{"role": "user", "content": task}]
        observations = []
        for step in range(self.max_steps):
            action = self.provider.act(task, messages, self.tools, observations)
            if action.get("type") == "final":
                emit({"type": "llm_message", "role": "assistant", "content": action.get("text", "")})
                emit({"type": "run_end", "status": "ok", "final": action.get("text", "")})
                return AgentResult(action.get("text", ""), trace, step + 1, True)
            name = action.get("tool", "")
            args = action.get("args", {})
            cid = f"c{step + 1}"
            emit({"type": "tool_call", "tool": name, "id": cid, "args": args})
            messages.append({"role": "assistant", "content": f"[calling {name} {json.dumps(args)}]"})
            tool = self.tools.get(name)
            if tool is None:
                out = f"ERROR: unknown tool {name!r}"
                emit({"type": "error", "message": out, "where": name})
                emit({"type": "tool_result", "id": cid, "ok": False, "output": out})
            else:
                try:
                    out = str(tool.func(args))
                    emit({"type": "tool_result", "id": cid, "ok": True, "output": out})
                except Exception as e:
                    out = f"{type(e).__name__}: {e}"
                    emit({"type": "error", "message": out, "where": name})
                    emit({"type": "tool_result", "id": cid, "ok": False, "output": out})
            observations.append(out)
            messages.append({"role": "user", "content": f"[observation] {out}"})
        emit({"type": "run_end", "status": "error", "final": "max steps reached"})
        return AgentResult(None, trace, self.max_steps, False)


# ----------------------------- demo -----------------------------------------
def demo(sandbox: str):
    with open(os.path.join(sandbox, "note.txt"), "w", encoding="utf-8") as f:
        f.write("the quick brown fox jumps over the lazy dog\n")  # 9 words
    tools = builtin_tools(sandbox)
    plan = [
        {"type": "tool", "tool": "calculator", "args": {"expression": "880 *% 12.5"}},  # bad -> error
        {"type": "tool", "tool": "calculator", "args": {"expression": "880 * 12.5 / 100"}},
        {"type": "tool", "tool": "word_count", "args": {"path": "note.txt"}},
        lambda obs: {"type": "final", "text":
                     f"12.5% of 880 is {obs[1]}, and note.txt has {obs[2]} words. "
                     f"(Recovered from one calculator error along the way.)"},
    ]
    agent = Agent(ScriptedProvider(plan), tools)
    return agent.run("What is 12.5% of 880, and how many words are in note.txt?")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the tiny agent demo (offline, scripted brain).")
    ap.add_argument("--trace-out", help="write the run trace as JSONL (render with agent-trace-visualizer)")
    args = ap.parse_args(argv)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        res = demo(d)
    print("ANSWER:", res.answer)
    print(f"steps={res.steps} ok={res.ok} trace_events={len(res.trace)}")
    if args.trace_out:
        with open(args.trace_out, "w", encoding="utf-8") as f:
            for ev in res.trace:
                f.write(json.dumps(ev) + "\n")
        print(f"wrote trace to {args.trace_out}")


if __name__ == "__main__":
    main()
