"""Schematic generator for hw/*.kicad_sch.

Each sheet describes its parts and which pin is on which net in Python (hw/gen/sheet_*.py). The generator places the symbols
from the KiCad libraries on a grid, draws a short wire at every pin and names the net with a global label (a power symbol for
supplies). So every net in the whole project is defined by its name alone; no wire has to be traced across a page.

Rules:
  - every pin of a part must be assigned to a net or to "NC" (no-connect marker), otherwise generation stops.
    A forgotten pin is therefore an error message, not a surprise on the finished board.
  - net names are global across the project; only supply rails start with "+"
  - nets in POWER get a power symbol from the KiCad library, all others a global label
"""
from __future__ import annotations

import copy
import functools
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from sexp import Sym, find_all, dump, find_first, parse, num

KICAD_SYM = Path("/usr/share/kicad/symbols")
HW = Path(__file__).resolve().parent.parent
PROJECT_LIB = HW / "lib" / "nkc.kicad_sym"
GRID = 1.27
STUB = 2.54
POWER = {"GND", "+3V3", "+5V", "+1V0"}          # nets with a power symbol (power.kicad_sym)
PROJECT_NAME = "nkc"
NS = uuid.UUID("b3b0c1de-5d1c-4c43-8a3e-7e0f6a4c9d21")     # deterministic UUIDs: same input → same file, so version control shows real changes only


def uid(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(map(str, parts))))


def snap(x: float) -> float:
    return round(x / GRID) * GRID


# ---------------------------------------------------------------------------------------------------------------
# Libraries

@functools.cache
def _lib(nick: str) -> dict[str, list]:
    path = PROJECT_LIB if nick == "nkc" else KICAD_SYM / f"{nick}.kicad_sym"
    tree = parse(path.read_text(encoding="utf-8"))
    return {e[1]: e for e in find_all(tree, "symbol")}


@functools.cache
def lib_symbol(lib_id: str) -> list:
    """Symbol with `extends` resolved, name 'Lib:Name' (the form used in lib_symbols of a schematic)."""
    nick, name = lib_id.split(":", 1)
    raw = _lib(nick).get(name)
    if raw is None:
        raise KeyError(f"Symbol {lib_id} not found")
    ext = find_first(raw, "extends")
    if ext:
        base = copy.deepcopy(lib_symbol(f"{nick}:{ext[1]}"))
        own = {p[1]: p for p in find_all(raw, "property")}
        new = [Sym("symbol"), f"{nick}:{name}"]
        for e in base[2:]:
            if isinstance(e, list) and e[0] == "property" and e[1] in own:
                new.append(copy.deepcopy(own.pop(e[1])))
            elif isinstance(e, list) and e[0] == "symbol":
                e = copy.deepcopy(e)
                e[1] = re.sub(rf"^{re.escape(ext[1])}_", f"{name}_", e[1])
                new.append(e)
            else:
                new.append(e)
        # insert the extra properties of the derived symbol before its sub-symbols
        pos = next(i for i, e in enumerate(new) if isinstance(e, list) and e[0] == "symbol")
        for p in own.values():
            new.insert(pos, copy.deepcopy(p))
        return new
    new = copy.deepcopy(raw)
    new[1] = f"{nick}:{name}"
    return new


@dataclass
class Pin:
    number: str
    name: str
    etype: str
    x: float          # library coordinates (y points up)
    y: float
    angle: int       # direction from the connection point to the body
    hidden: bool


@functools.cache
def pins(lib_id: str, unit: int = 1) -> list[Pin]:
    sym = lib_symbol(lib_id)
    out = []
    for sub in find_all(sym, "symbol"):
        m = re.search(r"_(\d+)_(\d+)$", sub[1])
        u, style = int(m.group(1)), int(m.group(2))
        if u not in (0, unit) or style not in (0, 1):
            continue
        for p in find_all(sub, "pin"):
            at = find_first(p, "at")
            name = find_first(p, "name")[1]
            number = find_first(p, "number")[1]
            hidden = Sym("hide") in p or (find_first(p, "hide") or [None, None])[1] == "yes"
            out.append(Pin(number, name, str(p[1]), float(at[1]), float(at[2]), int(float(at[3])) % 360, hidden))
    return out


@functools.cache
def unit_count(lib_id: str) -> int:
    sym = lib_symbol(lib_id)
    return max([int(re.search(r"_(\d+)_\d+$", u[1]).group(1)) for u in find_all(sym, "symbol")] + [1])


@functools.cache
def bounds(lib_id: str) -> tuple[float, float, float, float]:
    """Bounding box in library coordinates (xmin, ymin, xmax, ymax) from pins and graphics."""
    xs, ys = [0.0], [0.0]
    sym = lib_symbol(lib_id)

    def collect(x):
        if isinstance(x, list) and x:
            if x[0] in ("xy", "start", "end", "center", "mid") and len(x) >= 3:
                try:
                    xs.append(float(x[1]))
                    ys.append(float(x[2]))
                except ValueError:
                    pass
            if x[0] == "circle":
                (cx, cy), r = [next(e for e in x if isinstance(e, list) and e[0] == k)[1:3] for k in ("center", "radius")]
                xs.extend((float(cx) - float(r[0]), float(cx) + float(r[0])))
                ys.extend((float(cy) - float(r[0]), float(cy) + float(r[0])))
            if x[0] in ("property", "text"):
                return
            for e in x[1:]:
                collect(e)

    for sub in find_all(sym, "symbol"):
        collect(sub)
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------------------------------------------------------
# Parts and sheets

@dataclass
class Part:
    lib_id: str
    value: str
    nets: dict                     # pin number or pin name → net ("NC" = no-connect)
    footprint: str = ""
    datasheet: str = ""
    fields: dict = field(default_factory=dict)
    ref: str | None = None          # otherwise automatic (prefix from the symbol, number range of the sheet)
    prefix: str | None = None
    description: str = ""
    dnp: bool = False
    in_bom: bool = True
    group: str = ""
    unit: int = 1
    # set by the generator
    x: float = 0.0
    y: float = 0.0
    pin_nets: dict = field(default_factory=dict)   # pin number → net

    def resolve_pins(self):
        ps = pins(self.lib_id, self.unit)
        by_number = {p.number: p for p in ps}
        names: dict[str, list[Pin]] = {}
        for p in ps:
            names.setdefault(p.name, []).append(p)
        z = {}
        for key, net in self.nets.items():
            key = str(key)
            if key in by_number:
                z[key] = net
            elif key in names:
                for p in names[key]:
                    z[p.number] = net
            else:
                raise KeyError(f"{self.lib_id} ({self.value}): pin '{key}' does not exist. Pins: "
                               + ", ".join(f"{p.number}={p.name}" for p in ps))
        missing = [f"{p.number}={p.name}" for p in ps if p.number not in z]
        if missing:
            raise ValueError(f"{self.lib_id} ({self.value}, {self.ref or '?'}): pins without a net: {', '.join(missing)}")
        # pins at the same position must have the same net
        places: dict[tuple, str] = {}
        for p in ps:
            k = (p.x, p.y)
            if k in places and places[k] != z[p.number]:
                raise ValueError(f"{self.lib_id}: pins at the same position {k} with different nets")
            places[k] = z[p.number]
        self.pin_nets = z


_DIRECTION = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}    # pin angle → stub pointing outwards (schematic: y points down)


def _text_width(s: str) -> float:
    return 1.27 * 0.9 * len(s) + 3.0


class Sheet:
    def __init__(self, name: str, title: str, number: int, paper: str = "A3"):
        self.name, self.title, self.number, self.paper = name, title, number, paper
        self.parts: list[Part] = []
        self.notes: list[str] = []
        self.uuid = uid("sheet", name)

    def part(self, lib_id: str, value: str, nets: dict, **kw) -> Part:
        t = Part(lib_id=lib_id, value=value, nets=nets, **kw)
        self.parts.append(t)
        return t

    def note(self, text: str):
        """Text on the sheet (reasons, sources)."""
        self.notes.append(text)

    # --- reference numbers
    def assign_references(self, used: set[str]):
        counter: dict[str, int] = {}
        for t in self.parts:
            if t.ref:
                used.add(t.ref)
        for t in self.parts:
            if t.ref:
                continue
            p = t.prefix or _prefix(t.lib_id)
            n = counter.get(p, self.number * 100)
            while True:
                n += 1
                if f"{p}{n}" not in used:
                    break
            counter[p] = n
            t.ref = f"{p}{n}"
            used.add(t.ref)

    # --- placement: each group is a block (parts row by row), blocks fill columns; smallest paper size that fits
    def place(self):
        groups: dict[str, list[Part]] = {}
        for t in self.parts:
            t.resolve_pins()
            groups.setdefault(t.group, []).append(t)
        for paper in ("A4", "A3", "A2", "A1", "A0"):
            if self._arrange(list(groups.values()), paper):
                self.paper = paper
                return
        raise ValueError(f"Sheet {self.name}: too many parts even for A0")

    @staticmethod
    def _space_needed(t: Part) -> tuple[float, float, float, float]:
        """Width, height, distance of the origin from the left and from the top, including labels and captions."""
        xmin, ymin, xmx, ymx = bounds(t.lib_id)
        ps = pins(t.lib_id, t.unit)
        margin = {w: max([_text_width(t.pin_nets[p.number]) for p in ps if p.angle == w] + [0]) + STUB for w in (0, 180, 270, 90)}
        text = _text_width(t.value) + 2
        if _label_on_top(t):                                          # caption above the body and above the top pins
            b, head = max(xmx - xmin + margin[0] + margin[180], margin[0] + text), _head_height(t) + 5
            return b + 7, ymx - ymin + head + margin[90] + 5, margin[0] - xmin, head + ymx
        return xmx - xmin + margin[0] + max(margin[180], text) + 3, ymx - ymin + margin[270] + margin[90] + 5, margin[0] - xmin, margin[270] + ymx

    def _arrange(self, groups: list[list[Part]], paper: str) -> bool:
        width, height = _PAPER[paper]
        x0, y0, y_bottom = 25.4, 25.4, height - 45
        block_width = min(max(170, max(self._space_needed(t)[0] for g in groups for t in g)), width - 45)
        note = 8 + sum(2.0 * (n.count("\n") + 2) for n in self.notes)
        x, y, column, bottom = x0, y0, 0.0, y0
        for g in groups:
            rows, zx, zh, by, places, bb = [], 0.0, 0.0, 0.0, [], 0.0
            for t in g:
                b, h, ox, oy = self._space_needed(t)
                if zx + b > block_width and zx > 0:
                    by, zx, zh = by + zh, 0.0, 0.0
                places.append((t, zx + ox, by + oy))
                zx, zh = zx + b, max(zh, h)
                bb = max(bb, zx)
            bh = by + zh
            if y + bh > y_bottom and y > y0:                   # next column
                x, y, column = x + column + 8, y0, 0.0
            if x + bb > width - 15 or y + bh > y_bottom:
                return False
            for t, tx, ty in places:
                t.x, t.y = snap(x + tx), snap(y + ty)
            y += bh + 4
            column, bottom = max(column, bb), max(bottom, y)
        if x == x0 or bottom + note <= height - 20:            # notes below the columns
            self._used_height = bottom
            return bottom + note <= height - 12
        self._used_height = bottom
        return False

    # --- output
    def sexp(self, root_uuid: str, sheet_uuid: str, title_block: dict) -> list:
        lib_ids = sorted({t.lib_id for t in self.parts} | {"power:PWR_FLAG"} |
                         {f"power:{n}" for t in self.parts for n in t.pin_nets.values() if n in POWER})
        path = f"/{root_uuid}/{sheet_uuid}"
        out = [Sym("kicad_sch"), [Sym("version"), Sym("20260306")], [Sym("generator"), "eeschema"],
               [Sym("generator_version"), "10.0"], [Sym("uuid"), self.uuid], [Sym("paper"), self.paper],
               _title_block(title_block | {"title": self.title})]
        out.append([Sym("lib_symbols")] + [lib_symbol(i) for i in lib_ids])
        pwr = 0
        for t in self.parts:
            out.append(_symbol_instance(t, path, t.ref, t.value))
            ps = pins(t.lib_id, t.unit)
            seen = set()
            for p in ps:
                k = (p.x, p.y)
                if k in seen:
                    continue
                seen.add(k)
                net = t.pin_nets[p.number]
                px, py = t.x + p.x, t.y - p.y
                if net == "NC":
                    out.append([Sym("no_connect"), [Sym("at"), num(px), num(py)], [Sym("uuid"), uid(t.ref, p.number, "nc")]])
                    continue
                dx, dy = _DIRECTION[p.angle]
                ex, ey = px + dx * STUB, py + dy * STUB
                out.append([Sym("wire"), [Sym("pts"), [Sym("xy"), num(px), num(py)], [Sym("xy"), num(ex), num(ey)]],
                            [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]],
                            [Sym("uuid"), uid(t.ref, p.number, "w")]])
                if net in POWER:
                    pwr += 1
                    near = [q.x - p.x for q in ps if dx == 0 and q.angle == p.angle and 0 < abs(q.x - p.x) < 6
                            and t.pin_nets[q.number] in POWER]
                    # supply names side by side: write them vertically in a dense row, otherwise move the two apart
                    apart = "vertical" if near and min(map(abs, near)) < 4 else 0 if len(near) != 1 else -1.4 if near[0] > 0 else 1.4
                    out.append(_power_instance(net, ex, ey, (dx, dy), path, f"#PWR{self.number:02d}{pwr:03d}",
                                              uid(t.ref, p.number, "pwr"), apart))
                else:
                    out.append(_global_label(net, ex, ey, (dx, dy), uid(t.ref, p.number, "gl")))
        # notes at the bottom left
        width, height = _PAPER[self.paper]
        y = snap(self._used_height + 8)
        for i, n in enumerate(self.notes):
            out.append([Sym("text"), n, [Sym("exclude_from_sim"), Sym("no")], [Sym("at"), 25.4, num(y), 0],
                        [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]], [Sym("justify"), Sym("left"), Sym("top")]],
                        [Sym("uuid"), uid(self.name, "note", i)]])
            y = snap(y + 2.0 * (n.count("\n") + 2))
        out.append([Sym("embedded_fonts"), Sym("no")])
        return out


_PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}


def _label_on_top(t) -> bool:
    ps = pins(t.lib_id, t.unit)
    return len(ps) > 2 or any(p.angle in (0, 180) for p in ps)


def _head_height(t) -> float:
    """Height above the body taken by top pins with a label or a supply symbol."""
    top = bounds(t.lib_id)[3]
    nets = [(t.pin_nets[p.number], p.y - top) for p in pins(t.lib_id, t.unit) if p.angle == 270 and p.y >= top - 0.1]
    xs = sorted(p.x for p in pins(t.lib_id, t.unit) if p.angle == 270 and t.pin_nets[p.number] in POWER)
    dense = any(b - a < 4 for a, b in zip(xs, xs[1:]))
    return max([pin + STUB + ((8.5 if dense else 6) if n in POWER else _text_width(n)) + 1.5 for n, pin in nets if n != "NC"] + [2.0])


def _prefix(lib_id: str) -> str:
    sym = lib_symbol(lib_id)
    ref = next(p[2] for p in find_all(sym, "property") if p[1] == "Reference")
    return ref.rstrip("?") or "U"


def _text_effects(hidden=False, justify=None):
    e = [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]]]
    if justify:
        e.append([Sym("justify")] + [Sym(j) for j in justify])
    if hidden:
        e.append([Sym("hide"), Sym("yes")])
    return e


def _prop(name, value, x, y, hidden=False, angle=0, justify=None):
    return [Sym("property"), name, str(value), [Sym("at"), num(x), num(y), angle], _text_effects(hidden, justify)]


def _symbol_instance(t: Part, path: str, ref: str, value: str) -> list:
    xmin, ymin, xmax, ymax = bounds(t.lib_id)
    s = [Sym("symbol"), [Sym("lib_id"), t.lib_id], [Sym("at"), num(t.x), num(t.y), 0], [Sym("unit"), t.unit],
         [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes" if t.in_bom else "no")],
         [Sym("on_board"), Sym("yes")], [Sym("dnp"), Sym("yes" if t.dnp else "no")],
         [Sym("uuid"), uid("part", ref)]]
    if _label_on_top(t):
        dy = _head_height(t)
        s.append(_prop("Reference", ref, t.x + xmin, t.y - ymax - dy - 2.4, justify=["left"]))
        s.append(_prop("Value", value, t.x + xmin, t.y - ymax - dy, justify=["left"]))
    else:
        s.append(_prop("Reference", ref, t.x + xmax + 1.27, t.y - 1.27, justify=["left"]))
        s.append(_prop("Value", value, t.x + xmax + 1.27, t.y + 1.27, justify=["left"]))
    s.append(_prop("Footprint", t.footprint, t.x, t.y, True))
    s.append(_prop("Datasheet", t.datasheet, t.x, t.y, True))
    s.append(_prop("Description", t.description, t.x, t.y, True))
    for k, v in t.fields.items():
        s.append(_prop(k, v, t.x, t.y, True))
    for p in pins(t.lib_id, t.unit):
        s.append([Sym("pin"), p.number, [Sym("uuid"), uid(ref, "pin", p.number)]])
    s.append([Sym("instances"), [Sym("project"), PROJECT_NAME,
                                 [Sym("path"), path, [Sym("reference"), ref], [Sym("unit"), t.unit]]]])
    return s


def _power_instance(net, x, y, direction, path, ref, u, apart=0) -> list:
    # GND points away from the stub; so do the supplies
    if net == "GND":
        angle = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[direction]
    else:
        angle = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[direction]
    text_x, text_y, text_angle = x + direction[0] * 5.6, y + direction[1] * 4.0, angle % 180
    if apart == "vertical":
        text_y, text_angle = y + direction[1] * 5.4, 90
    else:
        text_x += apart
    return [Sym("symbol"), [Sym("lib_id"), f"power:{net}"], [Sym("at"), num(x), num(y), angle], [Sym("unit"), 1],
            [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes")], [Sym("on_board"), Sym("yes")],
            [Sym("dnp"), Sym("no")], [Sym("uuid"), u],
            _prop("Reference", ref, x, y, True), _prop("Value", net, text_x, text_y, angle=text_angle),
            _prop("Footprint", "", x, y, True), _prop("Datasheet", "", x, y, True), _prop("Description", "", x, y, True),
            [Sym("pin"), "1", [Sym("uuid"), uid(u, "pin")]],
            [Sym("instances"), [Sym("project"), PROJECT_NAME, [Sym("path"), path, [Sym("reference"), ref], [Sym("unit"), 1]]]]]


def _global_label(net, x, y, direction, u) -> list:
    angle, justify = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}[direction]
    return [Sym("global_label"), net, [Sym("shape"), Sym("passive")], [Sym("at"), num(x), num(y), angle],
            [Sym("fields_autoplaced"), Sym("yes")], _text_effects(justify=[justify]), [Sym("uuid"), u],
            [Sym("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [Sym("at"), num(x), num(y), 0], _text_effects(True)]]


def _title_block(tb: dict) -> list:
    out = [Sym("title_block")]
    for k in ("title", "date", "rev", "company"):
        if tb.get(k):
            out.append([Sym(k), tb[k]])
    for i in range(1, 5):
        if tb.get(f"comment{i}"):
            out.append([Sym("comment"), i, tb[f"comment{i}"]])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Project: root sheet with sheet symbols, sub-sheets, one PWR_FLAG per supply

def write_schematic(sheets: list[Sheet], title_block: dict, flags: list[str], target: Path = HW) -> list[Path]:
    root_uuid = uid("root")
    used: set[str] = set()
    # PWR_FLAG: nets without a driving power pin (regulator behind an inductor, connector, protection circuit)
    if flags:
        b0 = sheets[0]
        for n in flags:
            b0.part("power:PWR_FLAG", "PWR_FLAG", {"1": n}, ref=f"#FLG{len([t for t in b0.parts if t.lib_id == 'power:PWR_FLAG']) + 1:02d}",
                    group="flags", in_bom=False)
    for b in sheets:
        b.assign_references(used)
    for b in sheets:
        b.place()
    files = []
    root = [Sym("kicad_sch"), [Sym("version"), Sym("20260306")], [Sym("generator"), "eeschema"],
              [Sym("generator_version"), "10.0"], [Sym("uuid"), root_uuid], [Sym("paper"), "A3"],
              _title_block(title_block), [Sym("lib_symbols")]]
    for i, b in enumerate(sheets):
        su = uid("sheetsymbol", b.name)
        x, y = 30 + (i % 3) * 120, 40 + (i // 3) * 70
        root.append([Sym("sheet"), [Sym("at"), x, y], [Sym("size"), 90, 40], [Sym("exclude_from_sim"), Sym("no")],
                       [Sym("in_bom"), Sym("yes")], [Sym("on_board"), Sym("yes")], [Sym("dnp"), Sym("no")],
                       [Sym("fields_autoplaced"), Sym("yes")],
                       [Sym("stroke"), [Sym("width"), 0.1524], [Sym("type"), Sym("solid")]],
                       [Sym("fill"), [Sym("color"), 0, 0, 0, 0.0]], [Sym("uuid"), su],
                       [Sym("property"), "Sheetname", b.title, [Sym("at"), x, num(y - 0.7116), 0], _text_effects(justify=["left", "bottom"])],
                       [Sym("property"), "Sheetfile", f"{b.name}.kicad_sch", [Sym("at"), x, num(y + 40.5884), 0],
                        _text_effects(justify=["left", "top"])],
                       [Sym("instances"), [Sym("project"), PROJECT_NAME, [Sym("path"), f"/{root_uuid}", [Sym("page"), str(i + 2)]]]]])
        content = b.sexp(root_uuid, su, title_block)
        path = target / f"{b.name}.kicad_sch"
        path.write_text(dump(content) + "\n", encoding="utf-8")
        files.append(path)
    root.append([Sym("sheet_instances"), [Sym("path"), "/", [Sym("page"), "1"]]])
    root.append([Sym("embedded_fonts"), Sym("no")])
    path = target / f"{PROJECT_NAME}.kicad_sch"
    path.write_text(dump(root) + "\n", encoding="utf-8")
    return [path] + files
