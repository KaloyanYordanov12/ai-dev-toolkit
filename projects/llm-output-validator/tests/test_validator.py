import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import validator as V  # noqa: E402


def test_clean_json():
    assert V.loads_lenient('{"a": 1, "b": [2, 3]}') == {"a": 1, "b": [2, 3]}


def test_strips_fences_and_prose():
    text = 'Sure! Here is the result:\n```json\n{"ok": true, "n": 5}\n```\nHope that helps.'
    assert V.loads_lenient(text) == {"ok": True, "n": 5}


def test_trailing_commas():
    assert V.loads_lenient('{"a": 1, "b": [1, 2, 3,], }') == {"a": 1, "b": [1, 2, 3]}


def test_single_quotes_and_python_literals():
    text = "{'name': 'Ada', 'active': True, 'mid': None, 'score': 9}"
    assert V.loads_lenient(text) == {"name": "Ada", "active": True, "mid": None, "score": 9}


def test_apostrophe_inside_double_string_preserved():
    assert V.loads_lenient('{"msg": "it\'s fine"}') == {"msg": "it's fine"}


def test_comments_removed():
    text = '{\n  "a": 1, // inline comment\n  /* block */ "b": 2\n}'
    assert V.loads_lenient(text) == {"a": 1, "b": 2}


def test_truncated_object_recovered():
    # missing closing braces and an open string
    text = '{"items": [1, 2, 3], "note": "unfinished'
    obj = V.loads_lenient(text)
    assert obj["items"] == [1, 2, 3]
    assert "note" in obj


def test_unrecoverable_raises():
    try:
        V.loads_lenient("this is just prose with no json at all")
        assert False
    except ValueError:
        pass


SCHEMA = {
    "type": "object",
    "required": ["name", "age"],
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer"},
        "role": {"type": "string", "enum": ["admin", "user"]},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
}


def test_schema_validation_passes_and_fails():
    good = V.process('{"name":"A","age":30,"role":"user","tags":["x","y"]}', SCHEMA)
    assert good["valid"] and good["errors"] == []
    bad = V.process('{"name":"A","age":"thirty","role":"superadmin","tags":["x",1]}', SCHEMA)
    assert not bad["valid"]
    joined = " ".join(bad["errors"])
    assert "age" in joined and "role" in joined and "not in" in joined and "tags[1]" in joined


def test_required_missing_detected():
    res = V.process('{"name":"A"}', SCHEMA)
    assert not res["valid"]
    assert any("age" in e and "required" in e for e in res["errors"])


def test_coercion():
    res = V.process('{"name":"A","age":"42"}', SCHEMA, do_coerce=True)
    assert res["data"]["age"] == 42
    assert res["valid"]  # now an int, passes


def test_integer_not_bool():
    assert V._type_ok(5, "integer") is True
    assert V._type_ok(True, "integer") is False
    assert V._type_ok(3.0, "integer") is False
