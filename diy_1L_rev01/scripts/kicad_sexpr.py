"""Minimal S-expression reader/writer for KiCad files (no external deps)."""
from __future__ import annotations

import re

_TOKEN = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))')


class Sym(str):
    """Unquoted atom."""


def parse(text: str):
    stack = [[]]
    pos = 0
    n = len(text)
    while pos < n:
        m = _TOKEN.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError(f"parse error at {pos}: {text[pos:pos+40]!r}")
        pos = m.end()
        lp, rp, s, a = m.groups()
        if lp:
            stack.append([])
        elif rp:
            node = stack.pop()
            stack[-1].append(node)
        elif s is not None:
            stack[-1].append(bytes(s[1:-1], "utf-8").decode("unicode_escape") if "\\" in s else s[1:-1])
        elif a is not None:
            stack[-1].append(Sym(a))
    assert len(stack) == 1, "unbalanced parentheses"
    return stack[0]


def quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def dump(node, indent: int = 0) -> str:
    """Serialise a parsed tree back to text (KiCad-compatible, tab indented)."""
    if isinstance(node, Sym):
        return str(node)
    if isinstance(node, str):
        return quote(node)
    if isinstance(node, (int,)):
        return str(node)
    if isinstance(node, float):
        return fmt(node)
    # list
    simple = all(not isinstance(x, list) for x in node)
    if simple:
        return "(" + " ".join(dump(x) for x in node) + ")"
    out = "(" + dump(node[0])
    for x in node[1:]:
        if isinstance(x, list):
            out += "\n" + "\t" * (indent + 1) + dump(x, indent + 1)
        else:
            out += " " + dump(x)
    return out + "\n" + "\t" * indent + ")"


def fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def find(node, key):
    for x in node:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def find_all(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]
