# local-rag-search

**What:** An offline retrieval engine over a folder of documents (md/txt/code).
Chunks documents, builds TF-IDF and BM25 indexes, and answers queries with ranked,
highlighted snippets. The optional answer-synthesis step is a pluggable provider
(deterministic extractive mock by default; Anthropic drop-in when credits exist).

**Why useful + impressive:** RAG is core to agent work, and a fully local retriever
(no embeddings API, no vector DB service) is genuinely handy for searching one's
own notes/code and demos the retrieval half of RAG honestly. Portfolio: shows
RAG mechanics without hand-waving.

**Tech:** Python + scikit-learn (TfidfVectorizer) and a small BM25 implementation;
standard library for chunking/CLI. Provider interface for synthesis.

**Objective "done" (self-verifiable):** On a fixture corpus, assert that a query
whose answer lives in a specific document ranks that document/chunk first, that
highlighting marks the query terms, and that the extractive mock synthesis returns
the relevant snippet. pytest covers it; a CLI demo prints ranked results.

**Red-flag screen:** Retrieval is 100% local and verifiable; synthesis defaults to a
local mock so nothing needs paid API. PASS.
