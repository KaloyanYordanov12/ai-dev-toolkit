# architecture-diagrammer

Turn a short system spec (YAML or JSON) into a clean, self-contained SVG
architecture diagram, one HTML file you can open or hand to a client. Nodes are
coloured by type (input, agent, llm, tool, data, output), edges are arrows, and
the layout is automatic: columns by longest-path depth so flows read left to
right.

## Why it is useful

Explaining an agent system, to a client, a teammate, or a README, usually means
hand-drawing boxes in some web tool. Here you write a few lines of spec and get a
tidy, consistent diagram, versionable alongside the code. For an agent-services
business, "here is exactly how your pipeline works" as a clean picture is a real
asset.

## Spec format

```yaml
title: Deal Hunter pipeline
nodes:
  - {id: reddit, label: "Reddit feed", type: input}
  - {id: scan,   label: "Scan posts",  type: agent}
  - {id: llm,    label: "Claude",      type: llm}
  - {id: db,     label: "Leads DB",    type: data}
edges:
  - [reddit, scan]
  - [scan, llm]
  - [scan, db]
```

## How to run

```bash
python archdiagram.py examples/deal_hunter.yaml -o diagram.html
# open diagram.html  (a sample render is checked in as deal_hunter.html)
```

YAML specs need PyYAML; JSON specs use only the standard library.

## How it was verified

- `pytest` (see `tests/`): longest-path layering is correct on a chain and on a
  diamond (a node downstream of two paths lands in the later column); a cyclic
  spec still terminates and lays out every node; rendering is deterministic and
  contains every node label, the title, and exactly one arrow marker per edge;
  layout produces positive canvas dimensions and positions for all nodes.
- Rendered the sample spec and screenshot-verified the diagram (coloured boxes,
  arrowed left-to-right flow with a branch, and a type legend).

## What it demonstrates

Spec-to-visual code generation: a graph layout (longest-path layering, cycle-safe)
and clean SVG rendering with no external drawing libraries, producing a portable,
client-ready architecture diagram from a few lines of text.
