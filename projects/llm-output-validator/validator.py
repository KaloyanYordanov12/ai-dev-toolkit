"""llm-output-validator: turn almost-JSON model output into valid, schema-checked
data.

LLMs return JSON that is *nearly* valid: wrapped in ```json fences, with prose
around it, trailing commas, single quotes, Python True/False/None, comments, or
truncated. This extracts the JSON, repairs the common problems, parses it, and
optionally validates (and coerces) it against a small JSON-Schema subset.

The reliability layer between a model's tool-call/output and your code. Pure
standard library, deterministic, no LLM.
"""
from __future__ import annotations
import argparse
import json
import sys


def strip_fences(text: str) -> str:
    t = text.strip()
    if "```" in t:
        # take the content of the first fenced block if present
        parts = t.split("```")
        if len(parts) >= 3:
            block = parts[1]
            if block.lstrip().lower().startswith("json"):
                block = block.lstrip()[4:]
            return block.strip()
    return t


def extract_json(text: str) -> str:
    """Extract the first balanced JSON value (object or array) from arbitrary text.
    If truncated (no closing bracket), returns from the first opener to the end."""
    t = strip_fences(text)
    start = None
    for i, c in enumerate(t):
        if c in "{[":
            start = i
            break
    if start is None:
        return t.strip()
    open_c = t[start]
    close_c = "}" if open_c == "{" else "]"
    depth = 0
    in_str = False
    esc = False
    quote = None
    for i in range(start, len(t)):
        c = t[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                in_str = False
            continue
        if c in "\"'":
            in_str = True
            quote = c
        elif c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
            if depth == 0:
                return t[start:i + 1]
    return t[start:]  # truncated; repair() will try to close it


def _normalize(s: str) -> str:
    """Single pass: convert single-quoted strings to double, strip comments,
    replace Python literals, drop trailing commas. String contents are preserved."""
    out = []
    i, n = 0, len(s)
    in_str = False
    quote = None
    while i < n:
        c = s[i]
        if in_str:
            if c == "\\" and i + 1 < n:
                out.append(c); out.append(s[i + 1]); i += 2; continue
            if c == quote:
                out.append('"'); in_str = False; quote = None; i += 1; continue
            if c == '"' and quote == "'":
                out.append('\\"'); i += 1; continue
            out.append(c); i += 1; continue
        # not in a string
        if c == '"':
            in_str = True; quote = '"'; out.append(c); i += 1; continue
        if c == "'":
            in_str = True; quote = "'"; out.append('"'); i += 1; continue
        if c == "/" and i + 1 < n and s[i + 1] == "/":
            while i < n and s[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and s[i + 1] == "*":
            i += 2
            while i + 1 < n and not (s[i] == "*" and s[i + 1] == "/"):
                i += 1
            i += 2; continue
        matched = False
        for word, rep in (("True", "true"), ("False", "false"), ("None", "null")):
            if s.startswith(word, i) and (i + len(word) == n or not (s[i + len(word)].isalnum() or s[i + len(word)] == "_")):
                out.append(rep); i += len(word); matched = True; break
        if matched:
            continue
        if c == ",":
            j = i + 1
            while j < n and s[j] in " \t\r\n":
                j += 1
            if j < n and s[j] in "}]":
                i += 1; continue  # drop trailing comma
        out.append(c); i += 1
    return "".join(out)


def _close_truncated(s: str) -> str:
    """Append missing closing brackets for a truncated-but-otherwise-valid value."""
    stack = []
    in_str = False
    esc = False
    quote = None
    for c in s:
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                in_str = False
            continue
        if c in "\"'":
            in_str = True; quote = c
        elif c in "{[":
            stack.append("}" if c == "{" else "]")
        elif c in "}]":
            if stack:
                stack.pop()
    tail = ""
    if in_str:
        tail += '"'
    tail += "".join(reversed(stack))
    return s + tail


def loads_lenient(text: str):
    """Best-effort parse of almost-JSON. Raises ValueError if unrecoverable."""
    candidate = extract_json(text)
    for attempt in (candidate, _normalize(candidate), _close_truncated(_normalize(candidate))):
        try:
            return json.loads(attempt)
        except (json.JSONDecodeError, ValueError):
            continue
    raise ValueError("could not parse JSON from input after repair attempts")


# ------------------------------ schema validation ---------------------------
_TYPES = {
    "string": str, "object": dict, "array": list, "null": type(None),
}


def _type_ok(obj, t: str) -> bool:
    if t == "integer":
        return isinstance(obj, int) and not isinstance(obj, bool)
    if t == "number":
        return isinstance(obj, (int, float)) and not isinstance(obj, bool)
    if t == "boolean":
        return isinstance(obj, bool)
    return isinstance(obj, _TYPES.get(t, object))


def validate(obj, schema: dict, path: str = "$") -> list:
    errors = []
    t = schema.get("type")
    if t and not _type_ok(obj, t):
        errors.append(f"{path}: expected {t}, got {type(obj).__name__}")
        return errors
    if "enum" in schema and obj not in schema["enum"]:
        errors.append(f"{path}: {obj!r} not in {schema['enum']}")
    if t == "object" and isinstance(obj, dict):
        for req in schema.get("required", []):
            if req not in obj:
                errors.append(f"{path}.{req}: required field missing")
        for k, sub in schema.get("properties", {}).items():
            if k in obj:
                errors.extend(validate(obj[k], sub, f"{path}.{k}"))
    if t == "array" and isinstance(obj, list):
        items = schema.get("items")
        if items:
            for idx, el in enumerate(obj):
                errors.extend(validate(el, items, f"{path}[{idx}]"))
    return errors


def coerce(obj, schema: dict):
    """Best-effort coercion of scalars to the schema's declared type."""
    t = schema.get("type")
    if t == "object" and isinstance(obj, dict):
        return {k: (coerce(v, schema["properties"][k]) if k in schema.get("properties", {}) else v)
                for k, v in obj.items()}
    if t == "array" and isinstance(obj, list) and "items" in schema:
        return [coerce(el, schema["items"]) for el in obj]
    if isinstance(obj, str):
        s = obj.strip()
        try:
            if t == "integer":
                return int(s)
            if t == "number":
                return float(s)
            if t == "boolean":
                if s.lower() in ("true", "yes", "1"):
                    return True
                if s.lower() in ("false", "no", "0"):
                    return False
        except ValueError:
            return obj
    return obj


def process(text: str, schema: dict | None = None, do_coerce: bool = False) -> dict:
    obj = loads_lenient(text)
    if do_coerce and schema:
        obj = coerce(obj, schema)
    errors = validate(obj, schema) if schema else []
    return {"data": obj, "valid": not errors, "errors": errors}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Repair and validate almost-JSON LLM output.")
    ap.add_argument("--in", dest="infile", help="input file (default: stdin)")
    ap.add_argument("--schema", help="JSON Schema file to validate against")
    ap.add_argument("--coerce", action="store_true", help="coerce scalar types to the schema")
    args = ap.parse_args(argv)
    text = open(args.infile, encoding="utf-8").read() if args.infile else sys.stdin.read()
    schema = json.load(open(args.schema, encoding="utf-8")) if args.schema else None
    try:
        res = process(text, schema, args.coerce)
    except ValueError as e:
        print(f"PARSE ERROR: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res["data"], indent=2, ensure_ascii=False))
    if schema:
        if res["valid"]:
            print("VALID against schema.", file=sys.stderr)
        else:
            print("SCHEMA ERRORS:", file=sys.stderr)
            for e in res["errors"]:
                print("  - " + e, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
