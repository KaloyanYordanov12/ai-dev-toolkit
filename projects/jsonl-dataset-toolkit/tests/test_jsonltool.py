import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jsonltool as J  # noqa: E402


def _write(d, name, lines):
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return p


def test_load_reports_errors():
    with tempfile.TemporaryDirectory() as d:
        p = _write(d, "x.jsonl", [
            '{"a": 1}',
            'not json',
            '[1,2,3]',          # valid json but not an object
            '{"a": 2}',
        ])
        recs, errs = J.load(p)
        assert len(recs) == 2
        lines = [ln for ln, _ in errs]
        assert 2 in lines and 3 in lines


def test_stats():
    recs = [{"prompt": "hello world", "label": "x"},
            {"prompt": "hi", "label": "y"},
            {"prompt": "hello world", "label": "x"}]  # dup of first
    s = J.stats(recs, text_field="prompt")
    assert s["records"] == 3
    assert s["field_coverage_pct"]["prompt"] == 100.0
    assert s["exact_duplicates"] == 1
    assert s["est_tokens"]["total"] >= 1
    assert s["chars"]["max"] == len("hello world")


def test_dedup_full_and_by_key():
    recs = [{"id": 1, "t": "a"}, {"id": 2, "t": "b"}, {"id": 1, "t": "a"},
            {"id": 3, "t": "a"}]
    kept, removed = J.dedup(recs)
    assert removed == 1 and len(kept) == 3       # full-record dup removed
    kept2, removed2 = J.dedup(recs, key="t")
    assert removed2 == 2 and len(kept2) == 2     # by "t": only a,b survive


def test_split_deterministic_disjoint_and_sized():
    recs = [{"id": i} for i in range(100)]
    tr1, te1 = J.split(recs, 0.8)
    tr2, te2 = J.split(recs, 0.8)
    assert len(tr1) == 80 and len(te1) == 20
    assert tr1 == tr2 and te1 == te2             # deterministic
    ids_tr = {r["id"] for r in tr1}
    ids_te = {r["id"] for r in te1}
    assert ids_tr.isdisjoint(ids_te)             # no leakage
    assert ids_tr | ids_te == set(range(100))    # covers all


def test_validate_required_fields(tmp_path=None):
    with tempfile.TemporaryDirectory() as d:
        p = _write(d, "v.jsonl", ['{"q":"x","a":"y"}', '{"q":"only q"}'])
        recs, errs = J.load(p)
        assert errs == []
        missing = [r for r in recs if "a" not in r]
        assert len(missing) == 1


def test_round_trip_write_read():
    with tempfile.TemporaryDirectory() as d:
        recs = [{"a": 1, "b": [1, 2]}, {"a": 2}]
        out = os.path.join(d, "o.jsonl")
        J.write_jsonl(out, recs)
        back, errs = J.load(out)
        assert errs == [] and back == recs
