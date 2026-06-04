import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rag  # noqa: E402


def _corpus(d):
    def w(name, text):
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write(text)
    w("photosynthesis.md", "Photosynthesis converts sunlight, water, and carbon "
      "dioxide into glucose and oxygen inside chloroplasts.\n\n"
      "The light-dependent reactions occur in the thylakoid membranes.")
    w("mitochondria.md", "Mitochondria are the powerhouse of the cell and produce "
      "ATP through cellular respiration.\n\nThey have their own DNA.")
    w("rome.txt", "Rome is the capital of Italy and was the centre of the Roman "
      "Empire. The Colosseum is a famous landmark.")


def test_retrieval_ranks_right_doc_first():
    with tempfile.TemporaryDirectory() as d:
        _corpus(d)
        idx = rag.RagIndex(rag.load_folder(d), method="bm25")
        res = idx.query("how do cells produce ATP energy", k=3)
        assert res, "expected results"
        assert res[0][0].source == "mitochondria.md"  # ATP lives here
        res2 = idx.query("sunlight water glucose chloroplast", k=3)
        assert res2[0][0].source == "photosynthesis.md"


def test_chunking():
    chunks = rag.chunk_text("a b c\n\nd e f\n\n" + ("word " * 400), max_words=150)
    assert len(chunks) >= 2
    # the big paragraph gets split into <=150-word chunks
    assert all(len(c.split()) <= 150 for c in chunks)


def test_highlight_and_snippet():
    h = rag.highlight("The quick brown Fox jumps", "fox quick")
    assert "[[quick]]" in h
    assert "[[Fox]]" in h  # case-insensitive match, original case kept
    s = rag.snippet("x" * 500 + " findme here " + "y" * 500, "findme")
    assert "[[findme]]" in s
    assert s.startswith("...")  # windowed


def test_extractive_provider_uses_top():
    with tempfile.TemporaryDirectory() as d:
        _corpus(d)
        idx = rag.RagIndex(rag.load_folder(d))
        res = idx.query("ATP cellular respiration", k=3)
        ans = rag.ExtractiveProvider().synth("ATP cellular respiration", res)
        assert "mitochondria.md" in ans
        assert "ATP" in ans


def test_no_results_for_nonsense():
    with tempfile.TemporaryDirectory() as d:
        _corpus(d)
        idx = rag.RagIndex(rag.load_folder(d))
        assert idx.query("zzqqxx nonexistentterm", k=5) == []


def test_tfidf_method_if_available():
    try:
        import sklearn  # noqa
    except Exception:
        return  # optional path
    with tempfile.TemporaryDirectory() as d:
        _corpus(d)
        idx = rag.RagIndex(rag.load_folder(d), method="tfidf")
        res = idx.query("Roman Empire Colosseum", k=2)
        assert res[0][0].source == "rome.txt"
