"""jsonl-dataset-toolkit: inspect, validate, dedup, and split JSONL datasets.

JSONL is the lingua franca of LLM eval and fine-tune data. This is the toolkit
for keeping those files sane: report stats (record count, field coverage, type
distribution, text length / token estimates, duplicates), validate that every
line is a well-formed object (optionally requiring fields), remove duplicates,
and produce a deterministic train/test split.

Pure standard library, deterministic, no LLM.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys


def est_tokens(text: str) -> int:
    return max(1, round(len(text) / 4)) if text else 0


def load(path: str):
    """Return (records, errors). errors = list of (line_number, message)."""
    records, errors = [], []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append((i, f"invalid JSON: {e.msg}"))
                continue
            if not isinstance(obj, dict):
                errors.append((i, f"not a JSON object (got {type(obj).__name__})"))
                continue
            records.append(obj)
    return records, errors


def stats(records: list, text_field: str | None = None) -> dict:
    n = len(records)
    fields = {}
    types = {}
    for r in records:
        for k, v in r.items():
            fields[k] = fields.get(k, 0) + 1
            tn = type(v).__name__
            td = types.setdefault(k, {})
            td[tn] = td.get(tn, 0) + 1
    coverage = {k: round(100 * c / n, 1) for k, c in sorted(fields.items())} if n else {}
    # duplicates by full-record JSON
    seen, dups = set(), 0
    for r in records:
        key = json.dumps(r, sort_keys=True)
        if key in seen:
            dups += 1
        seen.add(key)
    out = {"records": n, "field_coverage_pct": coverage,
           "field_types": types, "exact_duplicates": dups}
    if text_field:
        lengths = [len(str(r[text_field])) for r in records if text_field in r]
        toks = [est_tokens(str(r[text_field])) for r in records if text_field in r]
        if lengths:
            out["text_field"] = text_field
            out["chars"] = {"min": min(lengths), "max": max(lengths),
                            "mean": round(sum(lengths) / len(lengths), 1)}
            out["est_tokens"] = {"min": min(toks), "max": max(toks),
                                 "mean": round(sum(toks) / len(toks), 1),
                                 "total": sum(toks)}
    return out


def dedup(records: list, key: str | None = None):
    """Remove duplicates (by full record, or by a key field). Returns (kept, removed)."""
    seen, kept = set(), []
    for r in records:
        sig = json.dumps(r.get(key), sort_keys=True) if key else json.dumps(r, sort_keys=True)
        if sig in seen:
            continue
        seen.add(sig)
        kept.append(r)
    return kept, len(records) - len(kept)


def split(records: list, ratio: float = 0.8, key: str | None = None):
    """Deterministic train/test split. Each record is hashed (by key field or by
    full JSON); records are ordered by hash and sliced at `ratio`. Stable across
    runs and machines, and the same record always lands on the same side."""
    def h(r):
        basis = json.dumps(r.get(key), sort_keys=True) if key else json.dumps(r, sort_keys=True)
        return hashlib.md5(basis.encode("utf-8")).hexdigest()
    ordered = sorted(records, key=h)
    cut = round(len(ordered) * ratio)
    return ordered[:cut], ordered[cut:]


def write_jsonl(path: str, records: list):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Inspect/validate/dedup/split JSONL datasets.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("stats", help="dataset statistics")
    p.add_argument("file"); p.add_argument("--text-field")

    p = sub.add_parser("validate", help="check every line is a well-formed object")
    p.add_argument("file"); p.add_argument("--require", help="comma-separated required fields")

    p = sub.add_parser("dedup", help="remove duplicate records")
    p.add_argument("file"); p.add_argument("--key"); p.add_argument("-o", "--output", required=True)

    p = sub.add_parser("split", help="deterministic train/test split")
    p.add_argument("file"); p.add_argument("--ratio", type=float, default=0.8)
    p.add_argument("--key"); p.add_argument("--out-prefix", required=True)

    args = ap.parse_args(argv)
    records, errors = load(args.file)

    if args.cmd == "stats":
        print(json.dumps(stats(records, args.text_field), indent=2))
        if errors:
            print(f"\n{len(errors)} malformed line(s); run `validate` to see them.", file=sys.stderr)

    elif args.cmd == "validate":
        req = [s.strip() for s in args.require.split(",")] if args.require else []
        missing = []
        for idx, r in enumerate(records, 1):
            absent = [k for k in req if k not in r]
            if absent:
                missing.append((idx, absent))
        ok = not errors and not missing
        print(f"{len(records)} valid object line(s); {len(errors)} malformed line(s); "
              f"{len(missing)} missing required fields.")
        for ln, msg in errors[:20]:
            print(f"  line {ln}: {msg}")
        for idx, absent in missing[:20]:
            print(f"  record {idx}: missing {absent}")
        return 0 if ok else 1

    elif args.cmd == "dedup":
        kept, removed = dedup(records, args.key)
        write_jsonl(args.output, kept)
        print(f"Wrote {args.output}: kept {len(kept)}, removed {removed} duplicate(s).")

    elif args.cmd == "split":
        tr, te = split(records, args.ratio, args.key)
        write_jsonl(f"{args.out_prefix}.train.jsonl", tr)
        write_jsonl(f"{args.out_prefix}.test.jsonl", te)
        print(f"Split {len(records)} -> {len(tr)} train / {len(te)} test "
              f"({args.out_prefix}.train.jsonl, {args.out_prefix}.test.jsonl).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
