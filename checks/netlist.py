"""Read a netlist (kicad-cli sch export netlist --format kicadxml)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------------------------------------------
# Values

_PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "R": 1.0, "F": 1.0}


def si_value(text: str) -> float | None:
    """Component value in SI units: '10k' → 1e4, '4k7' → 4700, '49.9' → 49.9, '1u' / '1uF' / '1µF' → 1e-6, '100nF/50V' → 1e-7."""
    if not text:
        return None
    t = text.strip().replace(",", ".").split("/")[0].split(" ")[0]
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([pnuµmkKMR]?)(\d*)(?:F|Ω|Ohm|H)?", t)
    if not m:
        return None
    num, unit, rest = m.groups()
    if rest:  # notation 4k7
        num = f"{num}.{rest}"
    return float(num) * _PREFIX.get(unit, 1.0)


# ---------------------------------------------------------------------------------------------------------------
# Netlist (kicad-cli sch export netlist --format kicadxml)

def pin_name(function: str, pin: str) -> str:
    """Pin name from the netlist field pinfunction. KiCad 10 writes '<name>_<number>' (e.g. 'MDC_13'),
    older versions just '<name>'; the suffix '_<pin number>' is removed."""
    suffix = f"_{pin}"
    return function[: -len(suffix)] if pin and function.endswith(suffix) else function


@dataclass
class Node:
    ref: str
    pin: str          # pin number
    name: str         # pin name (pinfunction)
    etype: str          # pintype


@dataclass
class Component:
    ref: str
    value: str
    footprint: str
    datasheet: str
    fields: dict = field(default_factory=dict)
    dnp: bool = False
    not_in_bom: bool = False
    pins: dict = field(default_factory=dict)   # pin number → net name

    @property
    def is_two_pin(self) -> bool:
        return len(self.pins) == 2

    def other_net(self, net: str) -> str | None:
        nets = list(self.pins.values())
        if len(nets) != 2 or net not in nets:
            return None
        return nets[1] if nets[0] == net else nets[0]


class Netlist:
    def __init__(self, path: Path):
        tree = ET.parse(path).getroot()
        self.components: dict[str, Component] = {}
        for c in tree.iter("comp"):
            fields = {f.get("name"): (f.text or "") for f in c.iter("field")}
            props = {p.get("name"): p.get("value") for p in c.iter("property")}
            self.components[c.get("ref")] = Component(
                ref=c.get("ref"),
                value=(c.findtext("value") or ""),
                footprint=(c.findtext("footprint") or ""),
                datasheet=(c.findtext("datasheet") or ""),
                fields={**fields, **{k: v for k, v in props.items() if v is not None}},
                dnp="dnp" in props,
                not_in_bom="exclude_from_bom" in props,
            )
        self.nets: dict[str, list[Node]] = {}
        for n in tree.iter("net"):
            nodes = [Node(k.get("ref"), k.get("pin"), pin_name(k.get("pinfunction") or "", k.get("pin") or ""),
                             k.get("pintype") or "") for k in n.iter("node")]
            name = n.get("name")
            self.nets[name] = nodes
            for k in nodes:
                if k.ref in self.components:
                    self.components[k.ref].pins[k.pin] = name

    def on_net(self, net: str) -> list[Component]:
        return [self.components[k.ref] for k in self.nets.get(net, []) if k.ref in self.components]

    @staticmethod
    def unconnected(net: str) -> bool:
        return net.startswith("unconnected-")

    # --- passive parts around a net
    def two_pins(self, net: str, prefix: str) -> list[tuple[Component, str]]:
        """Two-pin parts with this reference prefix (R, C, L, D) on <net>: (component, net at the other end)."""
        out = []
        for b in self.on_net(net):
            if b.dnp or not re.fullmatch(rf"{prefix}\d+", b.ref):
                continue
            other = b.other_net(net)
            if other is not None:
                out.append((b, other))
        return out

    def resistors(self, net: str, to: str | None = None) -> list[tuple[Component, float]]:
        return [(b, si_value(b.value)) for b, a in self.two_pins(net, "R") if to is None or a == to]

    def capacitors(self, net: str, to: str | None = None) -> list[tuple[Component, float]]:
        return [(b, si_value(b.value)) for b, a in self.two_pins(net, "C") if to is None or a == to]
