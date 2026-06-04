# local-rag-search

Offline semantic-ish search over a folder of documents. It chunks your docs,
ranks chunks against a query with BM25 (or TF-IDF), returns highlighted snippets
with source citations, and can synthesize an answer through a pluggable provider.

No embeddings API, no vector database service, no network. The retrieval half of
RAG, done honestly and verifiably on local hardware.

## Why it is useful

RAG is everywhere in agent work, but most demos lean on a hosted embeddings API
and a vector DB. This shows the mechanics with zero external dependencies: real
chunking, real ranking (BM25), real citations and highlighting. Point it at your
notes, docs, or a codebase and search them instantly. The answer-synthesis step
is a clean provider interface: the default is a deterministic extractive provider
(stitches the top passages, no API), and an Anthropic provider drops in for
generative answers when credits exist.

## How to run

```bash
# Rank passages for a query (BM25, the default; pure stdlib)
python rag.py /path/to/docs "how do cells produce ATP" -k 5

# Use TF-IDF instead (needs scikit-learn)
python rag.py /path/to/docs "Roman Empire" --method tfidf

# Also synthesize an answer from the top passages (extractive, offline)
python rag.py /path/to/docs "what is photosynthesis" --answer
# (--provider anthropic uses a real model when credits are available)
```

## How it was verified

- `pytest` (see `tests/`): on a small fixture corpus, the query about ATP ranks
  `mitochondria.md` first and the photosynthesis query ranks `photosynthesis.md`
  first; chunking splits oversized paragraphs to the word cap; highlighting marks
  key terms case-insensitively while skipping stopwords; the extractive provider
  returns the top passage with its source; a nonsense query returns no matches;
  and the optional TF-IDF path ranks the right doc when scikit-learn is present.
- Demo run searches this repo's own `ideas/` folder and returns ranked, cited,
  highlighted snippets.

## What it demonstrates

The retrieval core of RAG built from scratch (BM25, chunking, scoring, citation,
highlighting) plus a clean provider abstraction that separates retrieval from
generation, all dependency-light and fully testable offline.
