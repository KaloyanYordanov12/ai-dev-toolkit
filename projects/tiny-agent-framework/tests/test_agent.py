import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent as A  # noqa: E402


def test_safe_eval_arithmetic_only():
    assert A.safe_eval("880 * 12.5 / 100") == 110.0
    assert A.safe_eval("2 ** 10 + 1") == 1025
    for bad in ["__import__('os')", "open('x')", "a + 1", "1; 2"]:
        try:
            A.safe_eval(bad)
            assert False, f"should reject {bad!r}"
        except Exception:
            pass


def test_calculator_and_wordcount_tools():
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "n.txt"), "w", encoding="utf-8") as f:
            f.write("one two three four five\n")
        reg = A.builtin_tools(d)
        assert reg.get("calculator").func({"expression": "3*7"}) == "21"
        assert reg.get("word_count").func({"path": "n.txt"}) == "5"
        # sandbox escape blocked
        try:
            reg.get("read_file").func({"path": "../../etc/passwd"})
            assert False
        except ValueError:
            pass


def test_full_loop_with_error_recovery():
    with tempfile.TemporaryDirectory() as d:
        res = A.demo(d)
        assert res.ok is True
        assert "110" in res.answer            # 12.5% of 880
        assert "9 words" in res.answer        # note.txt has 9 words
        types = [e["type"] for e in res.trace]
        assert types[0] == "run_start"
        assert types[-1] == "run_end"
        assert "error" in types               # the first bad calculator call
        # exactly one failed tool_result and the rest ok
        fails = [e for e in res.trace if e["type"] == "tool_result" and not e["ok"]]
        oks = [e for e in res.trace if e["type"] == "tool_result" and e["ok"]]
        assert len(fails) == 1 and len(oks) == 2


def test_unknown_tool_is_handled_not_crash():
    reg = A.builtin_tools(".")
    plan = [{"type": "tool", "tool": "nope", "args": {}},
            lambda obs: {"type": "final", "text": f"saw: {obs[0]}"}]
    res = A.Agent(A.ScriptedProvider(plan), reg).run("x")
    assert res.ok is True
    assert "unknown tool" in res.answer
    assert any(e["type"] == "error" for e in res.trace)


def test_max_steps_guard():
    reg = A.builtin_tools(".")
    # a plan that never finalizes: keep calling a tool
    plan = [{"type": "tool", "tool": "calculator", "args": {"expression": "1+1"}}] * 50
    res = A.Agent(A.ScriptedProvider(plan), reg, max_steps=3).run("loop")
    assert res.ok is False
    assert res.steps == 3
    assert res.trace[-1]["type"] == "run_end" and res.trace[-1]["status"] == "error"


def test_trace_schema_matches_visualizer():
    # every event has type + ts; types are within the visualizer's known set
    known = {"run_start", "llm_message", "tool_call", "tool_result", "state", "error", "run_end"}
    with tempfile.TemporaryDirectory() as d:
        res = A.demo(d)
    for e in res.trace:
        assert "ts" in e and "type" in e and e["type"] in known
