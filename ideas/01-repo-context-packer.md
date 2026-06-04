# repo-context-packer

**What:** A CLI that walks a code repository and packs it into one well-structured,
LLM-ready context file (a file tree plus the contents of the files that matter),
respecting .gitignore, skipping binaries/noise, ranking files by relevance, and
truncating to a token budget so it fits a model's context window.

**Why useful + impressive:** Anyone feeding a codebase to an LLM (Kolio, constantly)
needs this. It is the unglamorous tool that makes every "here is my repo, help"
prompt work. Portfolio: clean, fast, thoughtful defaults; comparable to repomix/
gitingest but self-built and token-aware.

**Tech:** Python standard library only (os, fnmatch, argparse, pathlib). Token
estimate via a documented heuristic (and tiktoken if installed). Outputs Markdown
or plain text.

**Objective "done" (self-verifiable):** Run it on a real repo (the agentcentral
repo) and on a crafted fixture; assert: gitignored files excluded, binaries
skipped, a correct file tree, the token budget respected (output under N tokens),
and deterministic output. pytest covers the fixture cases.

**Red-flag screen:** No paid APIs, no accounts, no Kolio data beyond a public local
repo, no LLM needed. PASS.
