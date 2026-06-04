"""prompt-linter: a static analyzer that scores prompt templates and flags common
issues, like a linter for prompts.

Point it at prompt files (.txt/.md/.j2) or pass text directly. It runs a set of
rules, reports findings with severities and line numbers, and gives a 0-100
score. Pure standard library, deterministic, no LLM.

Rules cover: leftover human placeholders, unbalanced template braces, prompt-
injection trigger phrases, missing output-format guidance, excessive length,
hardcoded secrets / PII, token-wasting filler, and vague instructions.
"""
from __future__ import annotations
import argparse
import json
import re
from dataclasses import dataclass, asdict

SEVERITY_WEIGHT = {"error": 18, "warn": 8, "info": 2}


@dataclass
class Finding:
    rule: str
    severity: str
    message: str
    line: int


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _est_tokens(text: str) -> int:
    return max(1, round(len(text) / 4)) if text else 0


# ------------------------------- rules --------------------------------------
def rule_leftover_placeholder(text):
    out = []
    pats = [
        (r"\b(TODO|FIXME|XXX)\b", "leftover {0} marker"),
        (r"<\s*(YOUR[A-Z0-9_ ]*|[A-Z][A-Z0-9_ ]{2,})\s*>", "unfilled placeholder {0}"),
        (r"\[\s*(INSERT|PLACEHOLDER|TODO|YOUR)[^\]]*\]", "bracketed placeholder {0}"),
        (r"\[[^\]]*\.\.\.\s*\]", "bracketed placeholder {0}"),
        (r"\bLOREM IPSUM\b", "lorem ipsum filler text"),
    ]
    for pat, msg in pats:
        for m in re.finditer(pat, text, re.IGNORECASE):
            out.append(Finding("leftover_placeholder", "warn",
                               msg.format(m.group(0).strip()), _line_of(text, m.start())))
    return out


def rule_unbalanced_braces(text):
    out = []
    if text.count("{") != text.count("}"):
        out.append(Finding("unbalanced_braces", "error",
                           f"unbalanced curly braces ({text.count('{')} '{{' vs {text.count('}')} '}}')", 1))
    if text.count("[") != text.count("]"):
        out.append(Finding("unbalanced_braces", "warn",
                           f"unbalanced square brackets ({text.count('[')} '[' vs {text.count(']')} ']')", 1))
    return out


def rule_injection(text):
    out = []
    pats = [r"ignore (the |all )?(previous|above|prior)", r"disregard (the )?(previous|above|prior)",
            r"ignore your (instructions|rules)", r"forget (the |all )?(previous|above)"]
    for pat in pats:
        for m in re.finditer(pat, text, re.IGNORECASE):
            out.append(Finding("injection_phrase", "warn",
                               f"prompt-injection trigger phrase: {m.group(0)!r}", _line_of(text, m.start())))
    return out


_FORMAT_WORDS = ("json", "yaml", "format", "schema", "list", "bullet", "step",
                 "table", "markdown", "output", "return", "respond with", "<", "```")


def rule_output_format(text):
    if len(text) > 200 and not any(w in text.lower() for w in _FORMAT_WORDS):
        return [Finding("no_output_format", "info",
                        "no output-format guidance found; consider specifying the expected shape", 1)]
    return []


def rule_length(text):
    t = _est_tokens(text)
    if t > 8000:
        return [Finding("excessive_length", "warn", f"very long prompt (~{t} tokens); trim or chunk", 1)]
    if t > 4000:
        return [Finding("long_prompt", "info", f"long prompt (~{t} tokens); watch context budget", 1)]
    return []


def rule_secrets(text):
    out = []
    rules = [
        (r"sk-[A-Za-z0-9]{16,}", "error", "looks like an OpenAI-style API key"),
        (r"AKIA[0-9A-Z]{16}", "error", "looks like an AWS access key id"),
        (r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{8,}",
         "error", "hardcoded secret/credential"),
        (r"[\w.+-]+@[\w-]+\.[\w.-]+", "warn", "email address (possible PII)"),
        (r"\b\d{13,16}\b", "warn", "long digit sequence (possible card number)"),
    ]
    for pat, sev, msg in rules:
        for m in re.finditer(pat, text):
            out.append(Finding("secret_or_pii", sev, f"{msg}: {m.group(0)[:24]}...",
                               _line_of(text, m.start())))
    return out


def rule_filler(text):
    pats = r"\b(please|kindly|thank you|thanks|as an ai|i would like you to|could you|simply|just)\b"
    hits = list(re.finditer(pats, text, re.IGNORECASE))
    if len(hits) >= 3:
        return [Finding("token_filler", "info",
                        f"politeness/filler wastes tokens ({len(hits)} occurrences)",
                        _line_of(text, hits[0].start()))]
    return []


def rule_vague(text):
    out = []
    pats = [r"\betc\.?", r"and so on", r"as appropriate", r"use your (best )?judg(e)?ment",
            r"something like that"]
    for pat in pats:
        for m in re.finditer(pat, text, re.IGNORECASE):
            out.append(Finding("vague_instruction", "info",
                               f"vague instruction: {m.group(0)!r}", _line_of(text, m.start())))
    return out


RULES = [rule_leftover_placeholder, rule_unbalanced_braces, rule_injection,
         rule_output_format, rule_length, rule_secrets, rule_filler, rule_vague]


def lint(text: str) -> dict:
    findings = []
    for rule in RULES:
        findings.extend(rule(text))
    findings.sort(key=lambda f: (f.line, {"error": 0, "warn": 1, "info": 2}[f.severity]))
    penalty = sum(SEVERITY_WEIGHT[f.severity] for f in findings)
    score = max(0, 100 - penalty)
    counts = {"error": 0, "warn": 0, "info": 0}
    for f in findings:
        counts[f.severity] += 1
    return {"score": score, "counts": counts, "findings": [asdict(f) for f in findings]}


def format_report(name: str, result: dict) -> str:
    c = result["counts"]
    lines = [f"=== {name} ===",
             f"score: {result['score']}/100   "
             f"({c['error']} error, {c['warn']} warn, {c['info']} info)"]
    if not result["findings"]:
        lines.append("  no issues found.")
    for f in result["findings"]:
        mark = {"error": "E", "warn": "W", "info": "i"}[f["severity"]]
        lines.append(f"  [{mark}] line {f['line']:>3}  {f['rule']}: {f['message']}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lint prompt templates: flag issues and score 0-100.")
    ap.add_argument("files", nargs="*", help="prompt files to lint")
    ap.add_argument("--text", help="lint an inline string instead of files")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    jobs = []
    if args.text is not None:
        jobs.append(("<text>", args.text))
    for path in args.files:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            jobs.append((path, f.read()))
    if not jobs:
        ap.error("provide prompt files or --text")

    results = {name: lint(text) for name, text in jobs}
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for name, res in results.items():
            print(format_report(name, res))
            print()
    # exit non-zero if any errors, useful in CI
    return 1 if any(r["counts"]["error"] for r in results.values()) else 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
