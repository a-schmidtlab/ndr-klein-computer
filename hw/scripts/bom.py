#!/usr/bin/env python3
"""Bill of materials from the netlist: hw/bom.csv with quantity, order number, price and stock.

    python3 hw/scripts/bom.py            write the list, prices from out/prices.json
    python3 hw/scripts/bom.py --prices   query missing prices and stock (jlcsearch), at most 40 per call

Prices are distributor figures in US dollars without tax, shipping and assembly.
"""
import csv
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "checks"))
from netlist import Netlist  # noqa: E402
from part_search import search  # noqa: E402

BOARDS = 2
CACHE = ROOT / "out" / "prices.json"


def tier_price(p, quantity):
    """Unit price at this quantity; jlcsearch returns a number or text 'from-to:price,...'."""
    if not isinstance(p, str):
        return p
    values = [(int(a), float(c)) for a, c in re.findall(r"(\d+)-\d*:([\d.]+)", p)]
    matching = [c for a, c in values if a <= quantity]
    return matching[-1] if matching else (values[0][1] if values else None)


def ref_key(ref):
    return re.match(r"\D+", ref).group(), int(re.search(r"\d+", ref).group())


groups = defaultdict(list)
for b in Netlist(ROOT / "out" / "netlist.xml").components.values():
    if not b.not_in_bom:
        groups[b.fields["LCSC"]].append(b)

prices = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
if "--prices" in sys.argv:
    missing = [nr for nr in sorted(groups) if nr not in prices]
    for nr in missing[:40]:
        try:
            t = [c for c in search(nr, 10) if f"C{c['lcsc']}" == nr]
        except Exception as e:
            print("  Error", nr, e)
            t = None
        if t:
            prices[nr] = {"price": t[0].get("price"), "stock": t[0].get("stock"), "basic": bool(t[0].get("is_basic")), "mpn": t[0].get("mfr")}
        CACHE.write_text(json.dumps(prices, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(1.1)

rows, total, extended, unpriced = [], 0.0, 0, []
for nr, parts in sorted(groups.items(), key=lambda g: min(ref_key(b.ref) for b in g[1])):
    p = prices.get(nr, {})
    quantity = len(parts) * BOARDS
    unit_price = tier_price(p.get("price"), quantity)
    if unit_price is None:
        unpriced.append(nr)
    total += (unit_price or 0) * quantity
    extended += not p.get("basic", False)
    rows.append([len(parts), parts[0].value, p.get("mpn", ""), nr, " ".join(sorted((b.ref for b in parts), key=ref_key)),
                   "" if unit_price is None else f"{unit_price:.4f}", "" if unit_price is None else f"{unit_price * quantity:.2f}",
                   p.get("stock", ""), "yes" if p.get("basic") else "no"])
target = ROOT / "hw" / "bom.csv"
with target.open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Quantity per board", "Value", "Manufacturer part number", "LCSC", "References", "Unit price in $", f"Price for {BOARDS} boards in $", "Stock", "Basic part"])
    w.writerows(rows)
print(f"{len(rows)} line items, {sum(z[0] for z in rows)} parts per board, material for {BOARDS} boards {total:.2f} $, "
      f"{extended} items that are not basic parts, without price: {' '.join(unpriced) or 'none'}")
