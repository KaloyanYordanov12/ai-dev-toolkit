"""agent-trace-visualizer: turn an agent run log (JSONL) into one self-contained
interactive HTML timeline.

Trace format: one JSON object per line, each with a "type" and a "ts" (epoch
seconds, float). Supported event types and their fields:

  {"type":"run_start", "ts":..., "agent":"...", "task":"..."}
  {"type":"llm_message","ts":...,"role":"assistant|user|system","content":"...",
       "input_tokens":int?, "output_tokens":int?, "cost_usd":float?}
  {"type":"tool_call",  "ts":...,"tool":"...","id":"...","args":{...}}
  {"type":"tool_result","ts":...,"id":"...","ok":bool,"output":"...","dur_ms":int?}
  {"type":"state",      "ts":...,"state":"...","note":"..."?}
  {"type":"error",      "ts":...,"message":"...","where":"..."?}
  {"type":"run_end",    "ts":...,"status":"ok|error","final":"..."?}

Pure standard library. Output is a single HTML file (inline CSS, native
<details> expansion, no external assets), so it is portable and works offline.
"""
from __future__ import annotations
import argparse
import html
import json


def load_trace(path: str) -> list:
    events = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    events.sort(key=lambda e: e.get("ts", 0))
    return events


def summarize(events: list) -> dict:
    if not events:
        return {"agent": "?", "task": "", "duration_s": 0.0, "input_tokens": 0,
                "output_tokens": 0, "cost_usd": 0.0, "tool_calls": 0,
                "errors": 0, "messages": 0, "status": "?"}
    ts = [e.get("ts", 0) for e in events]
    s = {
        "agent": "?", "task": "",
        "duration_s": round(max(ts) - min(ts), 2),
        "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
        "tool_calls": 0, "errors": 0, "messages": 0, "status": "?",
    }
    for e in events:
        t = e.get("type")
        if t == "run_start":
            s["agent"] = e.get("agent", "?")
            s["task"] = e.get("task", "")
        elif t == "llm_message":
            s["messages"] += 1
            s["input_tokens"] += int(e.get("input_tokens", 0) or 0)
            s["output_tokens"] += int(e.get("output_tokens", 0) or 0)
            s["cost_usd"] += float(e.get("cost_usd", 0) or 0)
        elif t == "tool_call":
            s["tool_calls"] += 1
        elif t == "error":
            s["errors"] += 1
        elif t == "run_end":
            s["status"] = e.get("status", "?")
    s["cost_usd"] = round(s["cost_usd"], 6)
    return s


_CSS = """
:root{--bg:#0e1014;--panel:#171a21;--line:#2a2f3a;--text:#dfe3ec;--mut:#8b93a4;
--blue:#5cb6ff;--green:#3ec98a;--amber:#ffb454;--red:#ff6b6b;--violet:#c79bff;}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font-family:'JetBrains Mono',Consolas,monospace;font-size:13px;line-height:1.5}
.wrap{max-width:960px;margin:0 auto;padding:24px}
h1{font-size:18px;margin:0 0 2px}.task{color:var(--mut);margin:0 0 18px}
.cards{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:22px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;
padding:10px 14px;min-width:110px}.card .k{color:var(--mut);font-size:11px}
.card .v{font-size:18px;font-weight:700;margin-top:2px}
.tl{position:relative;border-left:2px solid var(--line);margin-left:8px;padding-left:0}
.ev{position:relative;margin:0 0 10px 0;padding:0 0 0 22px}
.ev::before{content:'';position:absolute;left:-7px;top:6px;width:10px;height:10px;
border-radius:50%;background:var(--mut);border:2px solid var(--bg)}
.ev.tool_call::before{background:var(--blue)}.ev.tool_result::before{background:var(--green)}
.ev.error::before{background:var(--red)}.ev.llm_message::before{background:var(--violet)}
.ev.state::before{background:var(--amber)}.ev.run_start::before,.ev.run_end::before{background:#fff}
.row{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px 12px}
.ev.error .row{border-color:var(--red)}
.t{color:var(--mut);font-size:11px;float:right}
.lbl{font-weight:700}.lbl .tag{font-size:10px;padding:1px 6px;border-radius:4px;
margin-right:7px;background:#222733;color:var(--mut)}
.ev.tool_call .tag{color:var(--blue)}.ev.tool_result .tag{color:var(--green)}
.ev.error .tag{color:var(--red)}.ev.llm_message .tag{color:var(--violet)}
.ev.state .tag{color:var(--amber)}
details{margin-top:6px}summary{cursor:pointer;color:var(--mut)}
pre{background:#0b0d11;border:1px solid var(--line);border-radius:6px;padding:8px;
overflow:auto;margin:6px 0 0;white-space:pre-wrap;word-break:break-word;color:#cdd3df}
.meta{color:var(--mut);font-size:11px;margin-left:8px}
.ok{color:var(--green)}.bad{color:var(--red)}
"""


def _esc(x) -> str:
    return html.escape(str(x))


def render_html(events: list, title: str = "Agent run") -> str:
    s = summarize(events)
    t0 = min((e.get("ts", 0) for e in events), default=0)
    cards = [
        ("duration", f'{s["duration_s"]}s'),
        ("messages", s["messages"]),
        ("tool calls", s["tool_calls"]),
        ("in tokens", f'{s["input_tokens"]:,}'),
        ("out tokens", f'{s["output_tokens"]:,}'),
        ("cost", f'${s["cost_usd"]:.4f}'),
        ("errors", s["errors"]),
        ("status", s["status"]),
    ]
    card_html = "".join(
        f'<div class="card"><div class="k">{_esc(k)}</div><div class="v">{_esc(v)}</div></div>'
        for k, v in cards)

    rows = []
    for e in events:
        typ = e.get("type", "event")
        off = round(e.get("ts", 0) - t0, 2)
        tag = typ.replace("_", " ")
        body = ""
        if typ == "run_start":
            label = f'{_esc(e.get("agent","agent"))}'
            body = f'<div class="meta">task: {_esc(e.get("task",""))}</div>'
        elif typ == "llm_message":
            label = f'{_esc(e.get("role","assistant"))}'
            meta = []
            if e.get("input_tokens"): meta.append(f'in {e["input_tokens"]}')
            if e.get("output_tokens"): meta.append(f'out {e["output_tokens"]}')
            if e.get("cost_usd"): meta.append(f'${float(e["cost_usd"]):.4f}')
            m = f'<span class="meta">{_esc(" / ".join(meta))}</span>' if meta else ""
            label += m
            body = f'<pre>{_esc(e.get("content",""))}</pre>'
        elif typ == "tool_call":
            label = f'{_esc(e.get("tool","tool"))}<span class="meta">#{_esc(e.get("id",""))}</span>'
            args = json.dumps(e.get("args", {}), indent=2, ensure_ascii=False)
            body = f'<details><summary>args</summary><pre>{_esc(args)}</pre></details>'
        elif typ == "tool_result":
            ok = e.get("ok", True)
            dur = f' <span class="meta">{e["dur_ms"]}ms</span>' if e.get("dur_ms") else ""
            label = (f'result #{_esc(e.get("id",""))} '
                     f'<span class="{"ok" if ok else "bad"}">{"ok" if ok else "FAILED"}</span>{dur}')
            body = f'<details><summary>output</summary><pre>{_esc(e.get("output",""))}</pre></details>'
        elif typ == "state":
            label = f'{_esc(e.get("state",""))}'
            if e.get("note"): body = f'<div class="meta">{_esc(e["note"])}</div>'
        elif typ == "error":
            label = f'{_esc(e.get("message",""))}'
            if e.get("where"): body = f'<div class="meta">at {_esc(e["where"])}</div>'
        elif typ == "run_end":
            label = f'status: <span class="{"ok" if e.get("status")=="ok" else "bad"}">{_esc(e.get("status","?"))}</span>'
            if e.get("final"): body = f'<pre>{_esc(e.get("final",""))}</pre>'
        else:
            label = _esc(typ)
        rows.append(
            f'<div class="ev {typ}"><div class="row"><span class="t">+{off}s</span>'
            f'<div class="lbl"><span class="tag">{_esc(tag)}</span>{label}</div>{body}</div></div>')

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{_esc(title)} - agent trace</title><style>{_CSS}</style></head>
<body><div class="wrap">
<h1>{_esc(s["agent"])} <span class="meta">trace</span></h1>
<p class="task">{_esc(s["task"])}</p>
<div class="cards">{card_html}</div>
<div class="tl">{''.join(rows)}</div>
</div></body></html>"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render an agent trace JSONL to a self-contained HTML timeline.")
    ap.add_argument("trace", help="path to trace .jsonl")
    ap.add_argument("-o", "--output", default="trace.html")
    ap.add_argument("--title", default="Agent run")
    args = ap.parse_args(argv)
    events = load_trace(args.trace)
    htmlout = render_html(events, title=args.title)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(htmlout)
    s = summarize(events)
    print(f"Wrote {args.output}: {len(events)} events, {s['tool_calls']} tool calls, "
          f"{s['errors']} errors, {s['input_tokens']+s['output_tokens']:,} tokens.")


if __name__ == "__main__":
    main()
