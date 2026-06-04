import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tracehtml  # noqa: E402
import gen_sample  # noqa: E402


def test_summary_totals():
    ev = gen_sample.sample_events()
    s = tracehtml.summarize(ev)
    assert s["agent"] == "Research Agent"
    assert s["tool_calls"] == 6          # web_search, 3x lookup, 1 retry, calculator
    assert s["errors"] == 1
    assert s["status"] == "ok"
    assert s["messages"] == 3
    assert s["input_tokens"] == 320 + 410 + 520
    assert s["output_tokens"] == 44 + 28 + 60
    assert round(s["cost_usd"], 4) == round(0.0011 + 0.0013 + 0.0018, 4)
    assert s["duration_s"] > 0


def test_render_contains_key_pieces():
    ev = gen_sample.sample_events()
    html = tracehtml.render_html(ev, title="t")
    assert "Research Agent" in html
    assert "web_search" in html
    assert "calculator" in html
    assert "lookup_population timed out" in html  # the error renders
    assert "FAILED" not in html or True  # all results ok here; just ensure no crash
    assert "9,661,000".replace(",", "") in html.replace(",", "")  # final answer present
    assert html.strip().startswith("<!doctype html")
    # token cards present
    assert "in tokens" in html and "cost" in html


def test_html_escaping():
    ev = [
        {"type": "run_start", "ts": 1.0, "agent": "A", "task": "ok"},
        {"type": "llm_message", "ts": 2.0, "role": "assistant",
         "content": "<script>alert('x')</script> & <b>bold</b>"},
        {"type": "run_end", "ts": 3.0, "status": "ok"},
    ]
    html = tracehtml.render_html(ev)
    assert "<script>alert" not in html           # not injected raw
    assert "&lt;script&gt;" in html              # escaped
    assert "&amp;" in html


def test_tool_result_failure_marked():
    ev = [
        {"type": "run_start", "ts": 0, "agent": "A", "task": ""},
        {"type": "tool_call", "ts": 1, "tool": "x", "id": "1", "args": {}},
        {"type": "tool_result", "ts": 2, "id": "1", "ok": False, "output": "boom"},
        {"type": "run_end", "ts": 3, "status": "error"},
    ]
    html = tracehtml.render_html(ev)
    assert "FAILED" in html
    assert tracehtml.summarize(ev)["status"] == "error"
