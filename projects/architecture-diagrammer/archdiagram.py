"""architecture-diagrammer: turn a system spec (YAML or JSON) into a clean,
self-contained SVG architecture diagram.

Describe agents, tools, data stores, and the flows between them in a short spec;
get one HTML file with an inline SVG (boxes coloured by node type, arrowed edges,
a legend, a title). Layout is automatic: nodes are placed in columns by their
longest-path depth from the inputs, so flows read left to right.

Useful for documenting an agent system or explaining one to a client. Pure
standard library plus PyYAML (JSON specs work with no extra deps).
"""
from __future__ import annotations
import argparse
import html
import json
from collections import deque

TYPE_COLORS = {
    "input": "#8b93a4", "agent": "#5cb6ff", "llm": "#ff8a72", "tool": "#3ec98a",
    "data": "#ffb454", "output": "#c79bff", "default": "#9aa3b2",
}
BOX_W, BOX_H, GAP_X, GAP_Y, MARGIN = 160, 48, 80, 26, 36


def load_spec(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if path.endswith((".yaml", ".yml")):
        import yaml
        return yaml.safe_load(text)
    return json.loads(text)


def compute_layers(node_ids: list, edges: list) -> dict:
    succ = {n: [] for n in node_ids}
    indeg = {n: 0 for n in node_ids}
    for a, b in edges:
        if a in succ and b in indeg:
            succ[a].append(b)
            indeg[b] += 1
    layer = {}
    q = deque()
    for n in node_ids:
        if indeg[n] == 0:
            layer[n] = 0
            q.append(n)
    processed = 0
    indeg_work = dict(indeg)
    while q:
        u = q.popleft()
        processed += 1
        for v in succ[u]:
            layer[v] = max(layer.get(v, 0), layer[u] + 1)
            indeg_work[v] -= 1
            if indeg_work[v] == 0:
                q.append(v)
    if processed < len(node_ids):  # cycle fallback: park the rest one column right
        m = max(layer.values(), default=-1) + 1
        for n in node_ids:
            layer.setdefault(n, m)
    return layer


def layout(nodes: list, edges: list) -> dict:
    node_ids = [n["id"] for n in nodes]
    layer = compute_layers(node_ids, edges)
    # rows: order within a layer follows spec order
    rows = {}
    pos = {}
    for n in nodes:
        lay = layer[n["id"]]
        r = rows.get(lay, 0)
        rows[lay] = r + 1
        x = MARGIN + lay * (BOX_W + GAP_X)
        y = MARGIN + r * (BOX_H + GAP_Y)
        pos[n["id"]] = (x, y)
    max_layer = max(layer.values(), default=0)
    max_rows = max(rows.values(), default=1)
    width = MARGIN * 2 + (max_layer + 1) * BOX_W + max_layer * GAP_X
    height = MARGIN * 2 + max_rows * BOX_H + (max_rows - 1) * GAP_Y + 40
    return {"pos": pos, "width": width, "height": height, "layer": layer}


def _esc(s) -> str:
    return html.escape(str(s))


def render(spec: dict) -> str:
    nodes = spec.get("nodes", [])
    edges = [tuple(e) for e in spec.get("edges", [])]
    title = spec.get("title", "Architecture")
    lay = layout(nodes, edges)
    pos = lay["pos"]
    W, H = lay["width"], lay["height"] + 30
    by_id = {n["id"]: n for n in nodes}

    parts = []
    # edges first (under boxes)
    for a, b in edges:
        if a not in pos or b not in pos:
            continue
        x1, y1 = pos[a]; x2, y2 = pos[b]
        sx, sy = x1 + BOX_W, y1 + BOX_H / 2
        tx, ty = x2, y2 + BOX_H / 2
        if x2 < x1:  # back edge: leave from left, enter right
            sx, tx = x1, x2 + BOX_W
        midx = (sx + tx) / 2
        parts.append(
            f'<path d="M {sx:.0f} {sy:.0f} C {midx:.0f} {sy:.0f} {midx:.0f} {ty:.0f} {tx:.0f} {ty:.0f}" '
            f'fill="none" stroke="#6b7480" stroke-width="2" marker-end="url(#arrow)"/>')
    # boxes
    for n in nodes:
        x, y = pos[n["id"]]
        color = TYPE_COLORS.get(n.get("type", "default"), TYPE_COLORS["default"])
        label = _esc(n.get("label", n["id"]))
        parts.append(
            f'<g><rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="8" '
            f'fill="{color}" stroke="#11141c" stroke-width="1.5"/>'
            f'<text x="{x + BOX_W/2:.0f}" y="{y + BOX_H/2 + 5:.0f}" text-anchor="middle" '
            f'font-family="JetBrains Mono, monospace" font-size="13" fill="#0b0d11" '
            f'font-weight="600">{label}</text></g>')
    # legend
    used = []
    for n in nodes:
        t = n.get("type", "default")
        if t not in used:
            used.append(t)
    lx = MARGIN
    ly = H - 22
    leg = []
    for t in used:
        leg.append(f'<rect x="{lx}" y="{ly-10}" width="12" height="12" rx="2" fill="{TYPE_COLORS.get(t, TYPE_COLORS["default"])}"/>'
                   f'<text x="{lx+18}" y="{ly}" font-family="JetBrains Mono, monospace" font-size="11" fill="#cfd4de">{_esc(t)}</text>')
        lx += 22 + 9 * (len(t) + 1)

    svg = (f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">'
           f'<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
           f'markerHeight="7" orient="auto-start-reverse">'
           f'<path d="M 0 0 L 10 5 L 0 10 z" fill="#6b7480"/></marker></defs>'
           f'<rect width="{W}" height="{H}" fill="#0e1014"/>'
           f'<text x="{MARGIN}" y="24" font-family="JetBrains Mono, monospace" font-size="16" '
           f'fill="#dfe3ec" font-weight="700">{_esc(title)}</text>'
           + "".join(parts) + "".join(leg) + "</svg>")
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{_esc(title)}</title>'
            f'<style>body{{margin:0;background:#0e1014}}</style></head><body>{svg}</body></html>')


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a system spec (YAML/JSON) to an SVG architecture diagram.")
    ap.add_argument("spec", help="path to the spec (.yaml/.yml/.json)")
    ap.add_argument("-o", "--output", default="diagram.html")
    args = ap.parse_args(argv)
    spec = load_spec(args.spec)
    out = render(spec)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(out)
    print(f"Wrote {args.output}: {len(spec.get('nodes', []))} nodes, {len(spec.get('edges', []))} edges.")


if __name__ == "__main__":
    main()
