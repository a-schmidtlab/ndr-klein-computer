"""Building blocks for the sheet descriptions hw/gen/sheet_*.py.

    from blocks import R, C, FB, L, LED, TP, chosen, part, flag

    R(b, "R0603 10k", "NMI_N", "+5V")                 catalog entry (hw/gen/passives*.yaml), pins 1/2
    C(b, "C0603 100n 50V", "+3V3", "GND")
    LED(b, "LED0603 green", anode="LED_RUN", cathode="GND")
    TP(b, "+3V3")                                     test point (Connector:TestPoint, not in the bill of materials)
    chosen(b, "ft2232", "FT2232HL", {...})            part from hw/part_selection.yaml (symbol, footprint, LCSC, MPN ...)
    part(b, "Mechanical:MountingHole", "M3", {...}, footprint=..., fields={...})   any other part
    flag(b, "+5V")                                    PWR_FLAG: tells the ERC that this net has a source although no
                                                      power_out pin drives it (exactly once per net)

Extra keyword arguments (fields=, group=, ref=, description=, dnp=) are passed on to sch.Sheet.part.
fields is merged with the fields from the catalog (e.g. fields={"Rail": "+5V"}).
"""
from __future__ import annotations

from catalog import passive, select
from sch import Sheet, Part


def _merge(entry: dict, kw: dict) -> dict:
    fields = {**entry.get("fields", {}), **kw.pop("fields", {})}
    out = {k: v for k, v in entry.items() if k not in ("fields", "value", "lib_id")}
    out.update(kw)
    out["fields"] = fields
    return out


def _two_pin(b: Sheet, key: str, p1: str, p2: str, n1: str, n2: str, **kw) -> Part:
    entry = passive(key)
    return b.part(entry["lib_id"], kw.pop("value", entry["value"]), {p1: n1, p2: n2}, **_merge(entry, kw))


def R(b: Sheet, key: str, n1: str, n2: str, **kw) -> Part:
    return _two_pin(b, key, "1", "2", n1, n2, **kw)


def C(b: Sheet, key: str, n1: str, n2: str, **kw) -> Part:
    return _two_pin(b, key, "1", "2", n1, n2, **kw)


def FB(b: Sheet, key: str, n1: str, n2: str, **kw) -> Part:
    return _two_pin(b, key, "1", "2", n1, n2, **kw)


def L(b: Sheet, key: str, n1: str, n2: str, **kw) -> Part:
    return _two_pin(b, key, "1", "2", n1, n2, **kw)


def LED(b: Sheet, key: str, anode: str, cathode: str, **kw) -> Part:
    return _two_pin(b, key, "A", "K", anode, cathode, **kw)


def TP(b: Sheet, net: str, footprint: str = "TestPoint:TestPoint_Pad_D1.5mm", **kw) -> Part:
    return b.part("Connector:TestPoint", net, {"1": net}, footprint=footprint, in_bom=False, prefix="TP", **kw)


def RN(b: Sheet, part_id: str, nets: list, common: str, **kw) -> Part:
    """Array of four resistors, one end of each on `common` (pull-up/pull-down); None in nets = unused, both ends on common."""
    z = {}
    for i, n in enumerate(nets + [None] * (4 - len(nets))):
        z[str(i + 1)] = n or common
        z[str(8 - i)] = common
    return chosen(b, part_id, "4x10k", z, **kw)


def chosen(b: Sheet, part_id: str, value: str, nets: dict, **kw) -> Part:
    entry = select(part_id)
    return b.part(kw.pop("lib_id", entry["lib_id"]), value, nets, **_merge(entry, kw))


def part(b: Sheet, lib_id: str, value: str, nets: dict, **kw) -> Part:
    return b.part(lib_id, value, nets, **kw)


def flag(b: Sheet, net: str) -> Part:
    return b.part("power:PWR_FLAG", "PWR_FLAG", {"1": net}, prefix="#FLG", in_bom=False, group="flags")
