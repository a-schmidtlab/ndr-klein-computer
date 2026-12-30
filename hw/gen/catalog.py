"""Parts catalog for the generator: selected parts (hw/part_selection.yaml) and passives (hw/gen/passives*.yaml).

Passives live in hw/gen/passives.yaml (shared) and hw/gen/passives_<sheet>.yaml (per sheet). Every entry has been checked
against jlcsearch, a public search over the JLCPCB parts stock: LCSC number, MPN, package, stock, basic part or not, temperature.

    python3 hw/gen/catalog.py search 0603WAF1002T5E CL10B104KB8NNNC     look up candidates
    python3 hw/gen/catalog.py choose R 470 0603                         candidates by value and package (R or C)
    python3 hw/gen/catalog.py choose C 4.7u 0805
    python3 hw/gen/catalog.py verify hw/gen/passives.yaml               check entries against jlcsearch, fill in the fields
"""
from __future__ import annotations

import functools
import re
import sys
from pathlib import Path

import yaml

GEN = Path(__file__).resolve().parent
HW = GEN.parent
ROOT = HW.parent
sys.path.insert(0, str(ROOT / "checks"))

FOOTPRINT = {
    ("R", "0402"): "Resistor_SMD:R_0402_1005Metric", ("R", "0603"): "Resistor_SMD:R_0603_1608Metric",
    ("R", "0805"): "Resistor_SMD:R_0805_2012Metric", ("R", "1206"): "Resistor_SMD:R_1206_3216Metric",
    ("R", "2512"): "Resistor_SMD:R_2512_6332Metric",
    ("C", "0402"): "Capacitor_SMD:C_0402_1005Metric", ("C", "0603"): "Capacitor_SMD:C_0603_1608Metric",
    ("C", "0805"): "Capacitor_SMD:C_0805_2012Metric", ("C", "1206"): "Capacitor_SMD:C_1206_3216Metric",
    ("C", "1210"): "Capacitor_SMD:C_1210_3225Metric",
    ("LED", "0603"): "LED_SMD:LED_0603_1608Metric", ("LED", "0805"): "LED_SMD:LED_0805_2012Metric",
    ("FB", "0603"): "Inductor_SMD:L_0603_1608Metric", ("FB", "0805"): "Inductor_SMD:L_0805_2012Metric",
}
SYMBOL = {"R": "Device:R", "C": "Device:C", "LED": "Device:LED", "FB": "Device:FerriteBead", "L": "Device:L"}


def temp_field(text: str) -> str:
    """'-40…150 Tj' → '-40…150'."""
    numbers = re.findall(r"[-+]?\d+", str(text))
    return f"{int(numbers[0])}…{int(numbers[1])}" if len(numbers) >= 2 else ""


# ---------------------------------------------------------------------------------------------------------------
# Parts chosen by hand

@functools.cache
def _selection() -> dict:
    data = yaml.safe_load((HW / "part_selection.yaml").read_text(encoding="utf-8"))
    return {t["id"]: t for t in data["parts"]}


def select(part_id: str, **overrides) -> dict:
    """Keyword arguments for Sheet.part(): lib_id, footprint, datasheet, fields (LCSC, MPN, temperature, Footprint_checked)."""
    t = _selection()[part_id]
    fp = str(t["footprint"]).split(" (")[0].strip('"')
    fg = str(t.get("footprint_checked") or "")
    fields = {"LCSC": t["lcsc"], "MPN": str(t["mpn"]), "Manufacturer": t.get("manufacturer", ""),
              "Temperature": temp_field(t["temperature"]),
              "Footprint_checked": "yes" if fg.startswith("yes") else "no"}
    sym = str(t["symbol"]).split(" (")[0].strip('"')
    out = {"lib_id": sym, "footprint": fp, "datasheet": t["datasheet"], "fields": fields}
    for k, v in overrides.items():
        if k == "fields":
            out["fields"] = {**out["fields"], **v}
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------------------------------------------
# Passives

@functools.cache
def _passives() -> dict[str, dict]:
    """passives.yaml (shared) and passives_<sheet>.yaml; keys in per-sheet files start with '<sheet>:'.
    An unreadable file is reported and skipped."""
    entries = {}
    for path in sorted(GEN.glob("passives*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        except yaml.YAMLError as x:
            print(f"  WARNING {path.name} is not readable, skipped: {x}", file=sys.stderr)
            continue
        sheet = path.stem.removeprefix("passives").lstrip("_")
        for e in data:
            k = e.get("key", "")
            if sheet and not k.startswith(f"{sheet}:"):
                print(f"  WARNING {path.name}: key '{k}' lacks the prefix '{sheet}:', skipped", file=sys.stderr)
                continue
            if k in entries:
                print(f"  WARNING {path.name}: key '{k}' is a duplicate, skipped", file=sys.stderr)
                continue
            entries[k] = e | {"file": path.name}
    return entries


def passive(key: str) -> dict:
    """Keyword arguments for Sheet.part() of a catalog entry, e.g. passive('R0603 10k')."""
    try:
        e = _passives()[key]
    except KeyError:
        raise KeyError(f"Passive '{key}' is not in the catalog (hw/gen/passives*.yaml); available: "
                       + ", ".join(sorted(_passives()))) from None
    if not e.get("verified"):
        raise ValueError(f"Passive '{key}' ({e['file']}) has not been verified against jlcsearch (catalog.py verify)")
    return {"lib_id": e.get("symbol") or SYMBOL[e["kind"]],
            "footprint": e.get("footprint") or FOOTPRINT[(e["kind"], e["size"])],
            "datasheet": e.get("datasheet") or f"https://www.lcsc.com/product-detail/{e['lcsc']}.html",
            "value": e["value"],
            "fields": {"LCSC": e["lcsc"], "MPN": e["mpn"], "Temperature": temp_field(e["temperature"])}}


def entries() -> dict[str, dict]:
    return dict(_passives())


# ---------------------------------------------------------------------------------------------------------------
# Verify against jlcsearch (category lists for R/C by value and package, otherwise full-text search for the MPN)

CATEGORY_URL = "https://jlcsearch.tscircuit.com"


def _category_list(kind: str, value_si: float, size: str) -> list[dict]:
    import json
    import urllib.parse
    import urllib.request
    path, param, key = {"R": ("resistors", "resistance", "resistors"),
                               "C": ("capacitors", "capacitance", "capacitors")}[kind]
    url = f"{CATEGORY_URL}/{path}/list.json?" + urllib.parse.urlencode({"package": size, param: repr(value_si)})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pcb-tools/1.0"}), timeout=30) as r:
        return json.load(r).get(key, [])


def _si(value: str) -> float:
    from netlist import si_value as value_si
    w = value_si(str(value))
    if w is None:
        raise ValueError(f"Cannot read value '{value}'")
    return w


def _temp(c: dict) -> str:
    from part_search import temperature
    t = temperature(c.get("description", ""))
    if t == "?":   # ceramic capacitors: temperature range follows from the EIA class of the dielectric
        m = re.search(r"\b(X7R|X5R|X6S|X7S|C0G|NP0)\b", c.get("description", ""))
        t = {"X7R": "-55…125", "X7S": "-55…125", "X6S": "-55…105", "X5R": "-55…85", "C0G": "-55…125",
             "NP0": "-55…125"}.get(m.group(1), "?") if m else "?"
    return t


def _candidates(e: dict) -> list[dict]:
    from part_search import search
    out = []
    if e["kind"] in ("R", "C"):
        try:
            out += _category_list(e["kind"], _si(e["value"]), e["size"])
        except Exception as x:
            print(f"  {e['key']}: category list: {x}")
    try:
        out += search(e["mpn"], 20)
    except Exception as x:
        print(f"  {e['key']}: search: {x}")
    return out


def _verify(path: Path) -> int:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    errors = 0
    for e in data:
        hits = next((c for c in _candidates(e) if c["mfr"] == e["mpn"] and c.get("stock") is not None), None)
        if not hits:
            print(f"  MISSING  {e['key']:<22} {e['mpn']} (not found, or no stock figure)")
            e["verified"] = False
            errors += 1
            continue
        size_ok = e["kind"] == "L" or e.get("size", "") in hits.get("package", "")
        temp = _temp(hits)
        e.update({"lcsc": f"C{hits['lcsc']}", "stock": hits.get("stock"), "basic": bool(hits.get("is_basic")),
                  "package": hits.get("package", ""), "temperature": temp,
                  "description": hits.get("description", "")[:160], "verified": size_ok and temp != "?"})
        if not e["verified"]:
            errors += 1
        print(f"  {'ok' if e['verified'] else 'CHECK'}  {e['key']:<22} {e['lcsc']:<9} {e['mpn']:<22} {hits.get('package', ''):<8} "
              f"{hits.get('stock')!s:>9} {'basic' if e['basic'] else 'ext':<5} {temp}")
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")
    return 1 if errors else 0


def _choose(kind: str, value: str, size: str):
    """Candidates from the category list, basic parts first, then by stock."""
    rows = [c for c in _category_list(kind, _si(value), size) if c.get("stock")]
    rows.sort(key=lambda c: (not c.get("is_basic"), -(c.get("stock") or 0)))
    for c in rows[:12]:
        print(f"  C{c['lcsc']:<9} {c['mfr'][:26]:<26} {c.get('package', ''):<6} {c.get('stock')!s:>9} "
              f"{'basic' if c.get('is_basic') else 'ext':<5} {_temp(c):<9} {c.get('description', '')[:90]}")


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "verify":
        return max(_verify(Path(p)) for p in sys.argv[2:])
    if len(sys.argv) == 5 and sys.argv[1] == "choose":
        _choose(sys.argv[2], sys.argv[3], sys.argv[4])
        return 0
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        from part_search import search
        for q in sys.argv[2:]:
            print(f"== {q}")
            try:
                hits = search(q, 50)
            except Exception as e:  # jlcsearch answers some terms with HTTP 500/503
                print(f"  Error: {e}")
                continue
            for c in hits:
                print(f"  C{c['lcsc']:<9} {c['mfr'][:26]:<26} {c.get('package', '')[:12]:<12} {c.get('stock')!s:>9} "
                      f"{'basic' if c.get('is_basic') else 'ext':<5} {_temp(c)}  {c.get('description', '')[:70]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
