#!/usr/bin/env python3
"""Search the JLCPCB parts stock through the public jlcsearch API (tscircuit, data from jlcparts).

    python3 checks/part_search.py TLV62569DBVR USBLC6-2SC6
    python3 checks/part_search.py --json TLV62569DBVR        raw data

Output per hit: LCSC number, manufacturer part number, package, stock, basic/extended, price, temperature range (from the
description). Just an aid for choosing parts; check the datasheet before you rely on it.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request

API = "https://jlcsearch.tscircuit.com/api/search"
SOURCE = "jlcsearch.tscircuit.com (JLCPCB stock via jlcparts)"


def search(term: str, count: int = 8) -> list[dict]:
    url = f"{API}?{urllib.parse.urlencode({'q': term, 'limit': count})}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pcb-tools/1.0"}), timeout=30) as r:
        return json.load(r).get("components", [])


def temperature(description: str) -> str:
    m = re.search(r"(-?\d+)℃~\+?(\d+)℃(@\(T[JA]\))?", description or "")
    return f"{m.group(1)}…{m.group(2)}{' Tj' if m.group(3) and 'TJ' in m.group(3) else ''}" if m else "?"


def main() -> None:
    raw = "--json" in sys.argv
    for term in [a for a in sys.argv[1:] if a != "--json"]:
        try:
            hits = search(term)
        except Exception as e:  # the search service rejects some terms
            print(f"== {term}: error {e}")
            continue
        if raw:
            print(json.dumps(hits, indent=1, ensure_ascii=False))
            continue
        print(f"== {term}")
        for c in hits:
            price = c.get("price")
            if isinstance(price, str):
                price = price.split(",")[0].split(":")[-1]
            print(f"  C{c['lcsc']:<9} {c['mfr'][:28]:<28} {c['package'][:18]:<18} {str(c.get('stock')):>8} "
                  f"{'basic' if c.get('is_basic') else 'ext':<5} {price!s:>7}  {temperature(c.get('description', ''))}")


if __name__ == "__main__":
    main()
