import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import packer  # noqa: E402


def _make_repo(d):
    def w(rel, content, mode="w"):
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode, **({"encoding": "utf-8"} if mode == "w" else {})) as f:
            f.write(content)
    w("README.md", "# Sample\nThe readme.\n")
    w("src/app.py", "def main():\n    return 42\n")
    w("src/util.js", "export const x = 1;\n")
    w("tests/test_app.py", "def test_x():\n    assert True\n")
    w(".gitignore", "secret.txt\nbuild/\n*.log\n")
    w("secret.txt", "TOPSECRET should be excluded\n")
    w("build/out.py", "print('generated, should be excluded')\n")
    w("app.log", "noise\n")
    w("node_modules/dep/index.js", "// should be pruned\n")
    w("logo.png", b"\x89PNG\x00\x00binary", mode="wb")
    w("data.bin", b"\x00\x01\x02\x03nullbytes", mode="wb")


def test_filtering_and_ranking():
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        res = packer.pack_repo(d, budget=120_000)
        rels = [e.relpath for e in res.included]
        # included
        assert "README.md" in rels
        assert "src/app.py" in rels
        assert "src/util.js" in rels
        # excluded by .gitignore
        assert "secret.txt" not in rels
        assert "build/out.py" not in rels
        assert "app.log" not in rels
        # pruned default dir
        assert not any(r.startswith("node_modules/") for r in rels)
        # binaries skipped (by ext and by null bytes)
        assert "logo.png" not in rels
        assert "data.bin" not in rels
        # README ranks first
        assert rels[0] == "README.md"
        # tests rank below normal source
        assert rels.index("src/app.py") < rels.index("tests/test_app.py")
        # the document mentions the tree and the readme content
        assert "## File tree" in res.document
        assert "the readme" in res.document.lower()


def test_budget_respected_and_deterministic():
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        # huge file that would blow a tiny budget
        with open(os.path.join(d, "big.py"), "w", encoding="utf-8") as f:
            f.write("x = 1\n" * 5000)
        r1 = packer.pack_repo(d, budget=300)
        r2 = packer.pack_repo(d, budget=300)
        assert r1.total_tokens <= 300
        assert r1.document == r2.document  # deterministic
        assert len(r1.omitted) >= 1


def test_gitignore_negation():
    gi = packer.GitIgnore(["*.log", "!keep.log", "node_modules/"])
    assert gi.ignored("a.log", False) is True
    assert gi.ignored("keep.log", False) is False
    assert gi.ignored("node_modules", True) is True


def test_render_has_fences_and_omitted_section():
    with tempfile.TemporaryDirectory() as d:
        _make_repo(d)
        with open(os.path.join(d, "zzz_big.py"), "w", encoding="utf-8") as f:
            f.write("x = 1\n" * 4000)  # ~6000 tokens, far over the tiny budget
        res = packer.pack_repo(d, budget=120)  # small budget forces omission
        assert "```python" in res.document
        assert "## Omitted" in res.document
        assert res.total_tokens <= 120
