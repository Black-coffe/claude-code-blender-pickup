"""Load contract.yaml without PyYAML (Blender's Python does not ship it).

Supported subset: nested mappings by indentation, `key: value` scalars (int, float,
bool, null, quoted or bare strings), inline lists `[a, b]`, inline maps `{k: v, k2: [a, b]}`
(nesting allowed inside them), and `#` comments.
Anything else raises ValueError, so an unsupported construct never loads silently.
"""
import os

CONTRACT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "contract.yaml")


def _strip_comment(line):
    out, quote = [], None
    for ch in line:
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        out.append(ch)
    return "".join(out).rstrip()


def _split_top(text):
    """Split on commas that are not inside brackets, braces or quotes."""
    parts, depth, quote, cur = [], 0, None, []
    for ch in text:
        if quote:
            quote = None if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    parts.append("".join(cur))
    return parts


def _scalar(text):
    t = text.strip()
    if t.startswith("[") and t.endswith("]"):
        inner = t[1:-1].strip()
        return [_scalar(p) for p in _split_top(inner)] if inner else []
    if t.startswith("{") and t.endswith("}"):
        out = {}
        for item in _split_top(t[1:-1]) if t[1:-1].strip() else []:
            key, sep, value = item.partition(":")
            if not sep or not key.strip():
                raise ValueError(f"inline map item without a key: {item!r}")
            out[key.strip()] = _scalar(value)
        return out
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        return t[1:-1]
    low = t.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    for conv in (int, float):
        try:
            return conv(t)
        except ValueError:
            pass
    return t


def loads(text):
    root = {}
    stack = [(-1, root)]  # (indent, mapping)
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw)
        if not line.strip():
            continue
        if "\t" in line[: len(line) - len(line.lstrip())]:
            raise ValueError(f"contract.yaml:{lineno}: tabs not allowed for indentation")
        indent = len(line) - len(line.lstrip(" "))
        body = line.strip()
        if body.startswith("- ") or ":" not in body:
            raise ValueError(f"contract.yaml:{lineno}: unsupported syntax: {body!r}")
        key, _, value = body.partition(":")
        key = key.strip()
        while indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if key in parent:
            raise ValueError(f"contract.yaml:{lineno}: duplicate key {key!r}")
        if value.strip():
            parent[key] = _scalar(value)
        else:
            child = {}
            parent[key] = child
            stack.append((indent, child))
    return root


def load(path=CONTRACT_PATH):
    with open(path, encoding="utf-8") as f:
        return loads(f.read())


def for_object(C, name):
    """The contract as seen by one object: objects.<name> may override keys of the shared
    sections (damage, finish, uv, fracture, physics) under the same names, e.g.
    objects.barrel.damage.dent_radius. Raises KeyError if objects.<name> is missing."""
    obj = C["objects"][name]
    out = dict(C)
    for section in ("damage", "finish", "uv", "fracture", "physics"):
        if isinstance(obj.get(section), dict):
            out[section] = {**C[section], **obj[section]}
    out["object"] = obj
    return out
