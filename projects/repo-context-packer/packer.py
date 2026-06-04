"""repo-context-packer: pack a code repository into one LLM-ready context file.

Walks a repo, respects .gitignore plus a sensible default-ignore set, skips
binaries, ranks files by relevance, estimates tokens, and emits a single
Markdown (or text) document with a file tree and the file contents, truncated
to a token budget so it fits a model context window.

Pure standard library. If `tiktoken` is importable it is used for token counts;
otherwise a documented heuristic (~1 token per 4 characters) is used.
"""
from __future__ import annotations
import argparse
import os
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

# ----------------------------- token estimation -----------------------------
try:
    import tiktoken  # type: ignore
    _ENC = tiktoken.get_encoding("cl100k_base")

    def est_tokens(text: str) -> int:
        return len(_ENC.encode(text, disallowed_special=()))
    TOKENIZER = "tiktoken/cl100k_base"
except Exception:  # heuristic fallback, no network/deps
    def est_tokens(text: str) -> int:
        # ~4 chars/token is the widely used rule of thumb for English+code.
        return max(1, round(len(text) / 4)) if text else 0
    TOKENIZER = "heuristic (chars/4)"

# ----------------------------- ignore handling ------------------------------
DEFAULT_IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
    "env", ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist", "build",
    ".next", ".nuxt", ".idea", ".vscode", "target", ".cache", "coverage",
    ".gradle", "out", "bin", "obj", ".terraform",
}
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".svg", ".pdf",
    ".zip", ".gz", ".tar", ".7z", ".rar", ".exe", ".dll", ".so", ".dylib",
    ".bin", ".dat", ".o", ".a", ".class", ".jar", ".pyc", ".pyd", ".wasm",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".ttf", ".otf", ".woff", ".woff2",
    ".eot", ".db", ".sqlite", ".sqlite3", ".lock", ".pdf", ".psd", ".ai",
}


def _compile_pattern(pat: str):
    """Translate a .gitignore pattern to (regex, negate, dir_only)."""
    negate = pat.startswith("!")
    if negate:
        pat = pat[1:]
    dir_only = pat.endswith("/")
    pat = pat.rstrip("/")
    anchored = pat.startswith("/") or ("/" in pat)
    pat = pat.lstrip("/")
    out = ["^" if anchored else r"(?:^|.*/)"]
    i, n = 0, len(pat)
    while i < n:
        if pat[i:i + 3] == "**/":
            out.append(r"(?:.*/)?"); i += 3; continue
        if pat[i:i + 2] == "**":
            out.append(r".*"); i += 2; continue
        c = pat[i]
        if c == "*":
            out.append(r"[^/]*"); i += 1
        elif c == "?":
            out.append(r"[^/]"); i += 1
        elif c == "[":
            j = pat.find("]", i)
            if j < 0:
                out.append(r"\["); i += 1
            else:
                out.append(pat[i:j + 1]); i = j + 1
        else:
            out.append(re.escape(c)); i += 1
    out.append(r"$")
    return re.compile("".join(out)), negate, dir_only


class GitIgnore:
    """A pragmatic subset of .gitignore matching (last match wins, negation,
    directory-only patterns, *, ?, [], ** and anchoring)."""

    def __init__(self, lines=()):
        self.rules = []
        for raw in lines:
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            self.rules.append(_compile_pattern(line.strip()))

    @classmethod
    def from_file(cls, path: str):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return cls(f.readlines())
        except OSError:
            return cls([])

    def ignored(self, relpath: str, is_dir: bool) -> bool:
        decision = False
        for rx, negate, dir_only in self.rules:
            if dir_only and not is_dir:
                continue
            if rx.match(relpath):
                decision = not negate
        return decision


# ----------------------------- ranking --------------------------------------
SOURCE_EXTS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".rb", ".php",
    ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".kt", ".swift", ".scala",
    ".html", ".css", ".scss", ".vue", ".svelte", ".sh", ".sql",
}
CONFIG_EXTS = {".yml", ".yaml", ".toml", ".ini", ".cfg", ".json", ".env", ".conf"}
MANIFESTS = {
    "package.json", "pyproject.toml", "requirements.txt", "cargo.toml",
    "go.mod", "setup.py", "setup.cfg", "makefile", "dockerfile", "pom.xml",
    "build.gradle", "gemfile", "composer.json",
}


def _rank(relpath: str, size: int) -> tuple:
    """Lower tuple sorts first (higher priority). Deterministic."""
    p = PurePosixPath(relpath)
    name = p.name.lower()
    ext = p.suffix.lower()
    depth = len(p.parts)
    is_test = any(seg in ("test", "tests", "spec", "specs", "__tests__")
                  for seg in (s.lower() for s in p.parts)) or "test" in name
    if name.startswith("readme"):
        tier = 0
    elif name in MANIFESTS:
        tier = 1
    elif ext in (".md", ".rst", ".txt"):
        tier = 2
    elif ext in SOURCE_EXTS:
        tier = 4 if is_test else 3
    elif ext in CONFIG_EXTS:
        tier = 5
    else:
        tier = 6
    return (tier, depth, size, relpath)


# ----------------------------- core ----------------------------------------
@dataclass
class FileEntry:
    relpath: str
    size: int
    text: str
    tokens: int


@dataclass
class PackResult:
    repo_name: str
    included: list = field(default_factory=list)
    omitted: list = field(default_factory=list)  # (relpath, reason)
    total_tokens: int = 0
    budget: int = 0
    document: str = ""


def _is_binary(path: str) -> bool:
    if PurePosixPath(path).suffix.lower() in BINARY_EXTS:
        return True
    try:
        with open(path, "rb") as f:
            chunk = f.read(4096)
        return b"\x00" in chunk
    except OSError:
        return True


def collect_files(root: str, extra_ignore=()):
    """Yield (relpath, abspath, size) for text files not ignored, sorted by rank."""
    root = os.path.abspath(root)
    gi = GitIgnore.from_file(os.path.join(root, ".gitignore"))
    extra = GitIgnore(extra_ignore)
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        # prune ignored / default dirs
        keep = []
        for d in dirnames:
            if d in DEFAULT_IGNORE_DIRS:
                continue
            rd = f"{rel_dir}/{d}" if rel_dir else d
            if gi.ignored(rd, True) or extra.ignored(rd, True):
                continue
            keep.append(d)
        dirnames[:] = sorted(keep)
        for fn in filenames:
            rel = f"{rel_dir}/{fn}" if rel_dir else fn
            if gi.ignored(rel, False) or extra.ignored(rel, False):
                continue
            ap = os.path.join(dirpath, fn)
            if _is_binary(ap):
                continue
            try:
                size = os.path.getsize(ap)
            except OSError:
                continue
            found.append((rel, ap, size))
    found.sort(key=lambda t: _rank(t[0], t[2]))
    return found


LANG = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".tsx": "tsx",
    ".jsx": "jsx", ".go": "go", ".rs": "rust", ".java": "java", ".rb": "ruby",
    ".c": "c", ".cpp": "cpp", ".h": "c", ".cs": "csharp", ".html": "html",
    ".css": "css", ".json": "json", ".yml": "yaml", ".yaml": "yaml",
    ".toml": "toml", ".md": "markdown", ".sh": "bash", ".sql": "sql",
}


def _tree(paths) -> str:
    """ASCII tree of the included relpaths."""
    root = {}
    for rp in sorted(paths):
        node = root
        for part in rp.split("/"):
            node = node.setdefault(part, {})
    lines = []

    def walk(node, prefix=""):
        items = sorted(node.items())
        for i, (name, child) in enumerate(items):
            last = i == len(items) - 1
            lines.append(prefix + ("`-- " if last else "|-- ") + name)
            if child:
                walk(child, prefix + ("    " if last else "|   "))
    walk(root)
    return "\n".join(lines)


def pack_repo(root: str, budget: int = 120_000, max_file_tokens: int = 30_000,
              extra_ignore=()) -> PackResult:
    root = os.path.abspath(root)
    name = os.path.basename(root.rstrip("/\\")) or "repo"
    files = collect_files(root, extra_ignore)
    res = PackResult(repo_name=name, budget=budget)
    used = 0
    for rel, ap, _size in files:
        try:
            with open(ap, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            res.omitted.append((rel, "unreadable"))
            continue
        tok = est_tokens(text)
        if tok > max_file_tokens:
            # truncate big single files to the per-file cap
            approx_chars = max_file_tokens * 4
            text = text[:approx_chars] + "\n... [truncated: file exceeds per-file token cap]\n"
            tok = est_tokens(text)
        if used + tok > budget:
            remaining = budget - used
            if remaining > 800:  # room for a partial include
                approx_chars = remaining * 4
                text = text[:approx_chars] + "\n... [truncated: context budget reached]\n"
                tok = est_tokens(text)
                res.included.append(FileEntry(rel, _size, text, tok))
                used += tok
            res.omitted.append((rel, "over budget"))
            continue
        res.included.append(FileEntry(rel, _size, text, tok))
        used += tok
    res.total_tokens = used
    res.document = render(res)
    return res


def render(res: PackResult, fmt: str = "md") -> str:
    inc = res.included
    tree = _tree([e.relpath for e in inc])
    head = (
        f"# Repository context: {res.repo_name}\n\n"
        f"Packed by repo-context-packer. Tokenizer: {TOKENIZER}.\n"
        f"Files included: {len(inc)} | omitted: {len(res.omitted)} | "
        f"est tokens: {res.total_tokens:,} / budget {res.budget:,}.\n\n"
        f"## File tree\n\n```\n{tree}\n```\n\n## Files\n"
    )
    parts = [head]
    for e in inc:
        lang = LANG.get(PurePosixPath(e.relpath).suffix.lower(), "")
        parts.append(f"\n### {e.relpath}  ({e.tokens:,} tokens)\n\n```{lang}\n{e.text}\n```\n")
    if res.omitted:
        parts.append("\n## Omitted\n\n")
        for rp, reason in res.omitted:
            parts.append(f"- {rp} ({reason})\n")
    return "".join(parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pack a repo into one LLM-ready context file.")
    ap.add_argument("repo", help="path to the repository root")
    ap.add_argument("-o", "--output", help="output file (default: stdout)")
    ap.add_argument("-b", "--budget", type=int, default=120_000,
                    help="token budget for the whole document (default 120000)")
    ap.add_argument("--max-file-tokens", type=int, default=30_000,
                    help="per-file token cap before truncation (default 30000)")
    ap.add_argument("--ignore", action="append", default=[],
                    help="extra gitignore-style pattern to exclude (repeatable)")
    args = ap.parse_args(argv)
    res = pack_repo(args.repo, budget=args.budget,
                    max_file_tokens=args.max_file_tokens, extra_ignore=args.ignore)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(res.document)
        print(f"Wrote {args.output}: {len(res.included)} files, "
              f"{res.total_tokens:,} tokens ({len(res.omitted)} omitted).")
    else:
        print(res.document)
    return res


if __name__ == "__main__":
    main()
