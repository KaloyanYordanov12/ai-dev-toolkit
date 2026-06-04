"""local-rag-search: offline retrieval over a folder of documents.

Chunks documents, ranks chunks against a query with BM25 (pure standard library)
or TF-IDF cosine (scikit-learn, if installed), returns highlighted snippets, and
optionally synthesizes an answer through a pluggable provider. The default
provider is a deterministic extractive one (stitches the top snippets), so the
whole tool runs and self-verifies with no API access. An Anthropic provider is
a drop-in for real generative answers when credits are available.

The retrieval half is what makes RAG work, and it is 100% local and verifiable.
"""
from __future__ import annotations
import argparse
import math
import os
import re
from dataclasses import dataclass

TEXT_EXTS = {".md", ".txt", ".rst", ".py", ".js", ".ts", ".json", ".yaml",
             ".yml", ".html", ".css", ".java", ".go", ".rs", ".c", ".cpp"}

_WORD = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list:
    return _WORD.findall(text.lower())


@dataclass
class Chunk:
    source: str
    idx: int
    text: str


def chunk_text(text: str, max_words: int = 150) -> list:
    """Split into paragraph-based chunks, greedily merged up to max_words."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, buf, count = [], [], 0
    for p in paras:
        w = len(p.split())
        if w >= max_words:  # a big paragraph becomes its own chunk(s)
            if buf:
                chunks.append("\n\n".join(buf)); buf, count = [], 0
            words = p.split()
            for i in range(0, len(words), max_words):
                chunks.append(" ".join(words[i:i + max_words]))
            continue
        if count + w > max_words and buf:
            chunks.append("\n\n".join(buf)); buf, count = [], 0
        buf.append(p); count += w
    if buf:
        chunks.append("\n\n".join(buf))
    return chunks or ([text.strip()] if text.strip() else [])


def load_folder(folder: str, exts=TEXT_EXTS, max_words: int = 150) -> list:
    folder = os.path.abspath(folder)
    out = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in sorted(dn) if d not in
                 {".git", "node_modules", "__pycache__", ".venv", "venv"}]
        for name in sorted(fn):
            if os.path.splitext(name)[1].lower() not in exts:
                continue
            ap = os.path.join(dp, name)
            rel = os.path.relpath(ap, folder).replace(os.sep, "/")
            try:
                with open(ap, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue
            for i, ck in enumerate(chunk_text(text, max_words)):
                out.append(Chunk(rel, i, ck))
    return out


class BM25:
    def __init__(self, docs_tokens, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.docs = docs_tokens
        self.N = len(docs_tokens)
        self.avgdl = (sum(len(d) for d in docs_tokens) / self.N) if self.N else 0.0
        df = {}
        self.tf = []
        for d in docs_tokens:
            counts = {}
            for w in d:
                counts[w] = counts.get(w, 0) + 1
            self.tf.append(counts)
            for w in counts:
                df[w] = df.get(w, 0) + 1
        self.idf = {w: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for w, n in df.items()}

    def score(self, q_tokens, i) -> float:
        dl = len(self.docs[i])
        s = 0.0
        for w in q_tokens:
            f = self.tf[i].get(w)
            if not f:
                continue
            idf = self.idf.get(w, 0.0)
            s += idf * (f * (self.k1 + 1)) / (f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1)))
        return s


class RagIndex:
    def __init__(self, chunks: list, method: str = "bm25"):
        self.chunks = chunks
        self.method = method
        self._tok = [tokenize(c.text) for c in chunks]
        self._bm25 = BM25(self._tok)
        self._tfidf = None
        if method == "tfidf":
            self._build_tfidf()

    def _build_tfidf(self):
        from sklearn.feature_extraction.text import TfidfVectorizer  # optional
        self._vec = TfidfVectorizer().fit([c.text for c in self.chunks])
        self._mat = self._vec.transform([c.text for c in self.chunks])
        self._tfidf = True

    def query(self, q: str, k: int = 5) -> list:
        if self.method == "tfidf":
            if self._tfidf is None:
                self._build_tfidf()
            from sklearn.metrics.pairwise import cosine_similarity
            qv = self._vec.transform([q])
            sims = cosine_similarity(qv, self._mat)[0]
            scored = list(enumerate(sims))
        else:
            qt = tokenize(q)
            scored = [(i, self._bm25.score(qt, i)) for i in range(len(self.chunks))]
        scored.sort(key=lambda t: (-t[1], self.chunks[t[0]].source, self.chunks[t[0]].idx))
        return [(self.chunks[i], float(sc)) for i, sc in scored[:k] if sc > 0]


STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are",
    "do", "does", "how", "what", "i", "you", "it", "with", "as", "at", "by",
    "be", "this", "that", "from", "can", "will", "my", "me", "we", "they",
}


def _keyterms(query: str) -> list:
    """Query terms worth highlighting: not stopwords, length >= 3."""
    return [t for t in dict.fromkeys(tokenize(query)) if len(t) >= 3 and t not in STOPWORDS]


def highlight(text: str, query: str, lo="[[", hi="]]") -> str:
    terms = _keyterms(query)
    if not terms:
        return text
    pat = re.compile(r"\b(" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")\b",
                     re.IGNORECASE)
    return pat.sub(lambda m: f"{lo}{m.group(0)}{hi}", text)


def snippet(text: str, query: str, width: int = 280) -> str:
    """A window of text centred on the first query-term hit, highlighted."""
    terms = _keyterms(query) or tokenize(query)
    low = text.lower()
    pos = min([low.find(t) for t in terms if low.find(t) >= 0] or [0])
    start = max(0, pos - width // 3)
    seg = text[start:start + width].strip()
    pre = "..." if start > 0 else ""
    post = "..." if start + width < len(text) else ""
    return pre + highlight(seg, query) + post


# --------------------------- answer synthesis ------------------------------
class ExtractiveProvider:
    """Deterministic, no API: the answer is the highest-ranked snippet(s)."""
    name = "extractive-mock"

    def synth(self, query: str, results: list) -> str:
        if not results:
            return "No relevant passages found."
        top = results[:2]
        body = "\n\n".join(f"From {c.source} (chunk {c.idx}):\n{c.text.strip()}" for c, _ in top)
        return f"[extractive answer; top {len(top)} passage(s)]\n\n{body}"


class AnthropicProvider:
    """Drop-in real synthesis. Requires anthropic + working credits (not needed
    for this project's verification)."""
    name = "anthropic"

    def __init__(self, model="claude-haiku-4"):
        import anthropic
        self.client = anthropic.Anthropic()
        self.model = model

    def synth(self, query: str, results: list) -> str:
        ctx = "\n\n".join(f"[{c.source}#{c.idx}] {c.text}" for c, _ in results[:5])
        msg = self.client.messages.create(
            model=self.model, max_tokens=500,
            messages=[{"role": "user", "content":
                       f"Answer using only the context. Cite sources like [file#chunk].\n\n"
                       f"Context:\n{ctx}\n\nQuestion: {query}"}])
        return msg.content[0].text


def get_provider(name: str):
    return AnthropicProvider() if name == "anthropic" else ExtractiveProvider()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Offline RAG search over a folder of docs.")
    ap.add_argument("folder", help="folder of documents to search")
    ap.add_argument("query", help="search query")
    ap.add_argument("-k", type=int, default=5, help="top K results")
    ap.add_argument("--method", choices=["bm25", "tfidf"], default="bm25")
    ap.add_argument("--answer", action="store_true", help="synthesize an answer from top results")
    ap.add_argument("--provider", choices=["mock", "anthropic"], default="mock")
    args = ap.parse_args(argv)

    chunks = load_folder(args.folder)
    if not chunks:
        print("No documents found."); return
    idx = RagIndex(chunks, method=args.method)
    results = idx.query(args.query, k=args.k)
    print(f"{len(chunks)} chunks indexed ({args.method}). Top {len(results)} for: {args.query!r}\n")
    for rank, (c, sc) in enumerate(results, 1):
        print(f"#{rank}  score={sc:.4f}  {c.source} (chunk {c.idx})")
        print("    " + snippet(c.text, args.query).replace("\n", " ") + "\n")
    if args.answer:
        prov = get_provider(args.provider)
        print(f"--- answer ({prov.name}) ---")
        try:
            print(prov.synth(args.query, results))
        except Exception as e:
            print(f"[provider {prov.name} failed: {type(e).__name__}: {e}]")
            print("Falling back to extractive:\n")
            print(ExtractiveProvider().synth(args.query, results))


if __name__ == "__main__":
    main()
