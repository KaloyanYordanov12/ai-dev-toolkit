# Candidates considered and NOT built (red-flag screen)

Ideas that were generated but rejected before building, so the run never stalls.

- **Live LLM chat app / "talk to your docs" with real answers** - core value is the
  model's generated answer, which I cannot produce (no Anthropic credit, no local
  model) and therefore cannot verify. RULE 1. (Kept the *retrieval* half as
  local-rag-search, which I can verify.)
- **Reddit/LinkedIn lead-gen bot (live)** - needs account auth, scraping creds, and
  real external data/users. RULE 1 (accounts, network domains, real users).
- **Auto-poster / outreach sender** - sends real messages from his accounts. RULE 1
  (accounts, real-world side effects, only he can approve "send").
- **Anything deployed to his infra / a hosted demo** - production + accounts. RULE 1.
- **Fine-tuning / training a model** - needs GPU/hardware and large dataset
  downloads; verification is fuzzy and resource-bound. RULE 1 (hardware) + weak
  self-verifiability.
- **Embeddings semantic map via downloaded transformer model** - depends on a
  Hugging Face model download that may be blocked/large; verification fine but the
  dependency is fragile. Deferred in favor of TF-IDF retrieval (no download).
- **Voice / image-generation tool** - needs paid multimodal APIs or large model
  downloads. RULE 1.
- **"Does Kolio like this design" visual polish piece** - success is his subjective
  taste, which only he can judge. RULE 1 (taste-gated done).

These were screened out up front; none were started, so none cost build time.
