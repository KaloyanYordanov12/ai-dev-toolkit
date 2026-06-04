import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import archdiagram as AD

NODES = [{"id":"a","label":"A","type":"input"},{"id":"b","label":"B","type":"agent"},
         {"id":"c","label":"C","type":"data"},{"id":"d","label":"D","type":"output"}]
EDGES = [("a","b"),("b","c"),("b","d")]

def test_longest_path_layers():
    layer = AD.compute_layers([n["id"] for n in NODES], EDGES)
    assert layer["a"] == 0
    assert layer["b"] == 1
    assert layer["c"] == 2 and layer["d"] == 2

def test_diamond_longest_path():
    nodes=["a","b","c","d"]; edges=[("a","b"),("a","c"),("b","d"),("c","d")]
    layer=AD.compute_layers(nodes,edges)
    assert layer["a"]==0 and layer["b"]==1 and layer["c"]==1 and layer["d"]==2

def test_cycle_does_not_hang():
    nodes=["a","b","c"]; edges=[("a","b"),("b","c"),("c","a")]
    layer=AD.compute_layers(nodes,edges)
    assert set(layer) == {"a","b","c"}   # all nodes get a layer, no infinite loop

def test_render_contains_everything_and_deterministic():
    spec={"title":"T","nodes":NODES,"edges":[list(e) for e in EDGES]}
    h1=AD.render(spec); h2=AD.render(spec)
    assert h1==h2
    for n in NODES: assert f'>{n["label"]}</text>' in h1
    assert "T</text>" in h1
    assert h1.count("marker-end=\"url(#arrow)\"") == len(EDGES)   # one arrow per edge
    assert h1.strip().startswith("<!doctype html")

def test_layout_sizes_positive():
    lay=AD.layout(NODES,EDGES)
    assert lay["width"]>0 and lay["height"]>0
    assert set(lay["pos"]) == {"a","b","c","d"}
