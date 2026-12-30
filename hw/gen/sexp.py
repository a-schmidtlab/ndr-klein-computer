"""Read and write KiCad S-expressions (symbol libraries, schematic sheets).

An S-expression is a nested list in brackets, e.g. (at 10 20 90). KiCad stores all its files this way."""
from __future__ import annotations

import re

_TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


class Sym(str):
    """Unquoted atom (keyword, number, yes/no)."""


def _unescape(s: str) -> str:
    return re.sub(r'\\(.)', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def parse(text: str):
    stack: list[list] = [[]]
    for m in _TOKEN.finditer(text):
        t = m.group()
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        elif t[0] == '"':
            stack[-1].append(_unescape(t[1:-1]))
        else:
            stack[-1].append(Sym(t))
    return stack[0][0]


def num(x: float) -> Sym:
    s = f"{x:.4f}".rstrip("0").rstrip(".")
    return Sym("0" if s in ("-0", "") else s)


def _atom(x) -> str:
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, (int, float)):
        return str(num(x))
    s = str(x).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{s}"'


def dump(x, depth: int = 0) -> str:
    if not isinstance(x, list):
        return _atom(x)
    head, rest = [], []
    for i, e in enumerate(x):
        if isinstance(e, list):
            rest = x[i:]
            break
        head.append(_atom(e))
    simple = all(not isinstance(e, list) or not any(isinstance(f, list) for f in e) for e in rest) and len(rest) <= 4
    if not rest:
        return "(" + " ".join(head) + ")"
    if simple and sum(len(dump(e)) for e in rest) < 100:
        return "(" + " ".join(head + [dump(e) for e in rest]) + ")"
    tab = "\t" * (depth + 1)
    inside = "\n".join(tab + dump(e, depth + 1) if isinstance(e, list) else tab + _atom(e) for e in rest)
    return "(" + " ".join(head) + "\n" + inside + "\n" + "\t" * depth + ")"


def find_first(x: list, key: str) -> list | None:
    for e in x:
        if isinstance(e, list) and e and e[0] == key:
            return e
    return None


def find_all(x: list, key: str) -> list[list]:
    return [e for e in x if isinstance(e, list) and e and e[0] == key]
