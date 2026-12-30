#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Draws timing diagrams for the lessons from a real simulation run, not by hand.

    sh fpga/sim/interface.sh wave
    python3 docs/figures/timing_diagram.py          writes bus_fetch.svg and bus_held.svg next to this script

bus_fetch: an instruction fetch from ROM, the clock runs through
bus_held:  the read access during which the clock was held longest
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
VCD = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/sim/interface.vcd"
BOARD, DUT = "tb_z80_bus_interface.z80.", "tb_z80_bus_interface.dut."
ROWS = [    # label, signal, kind
    ("Z80 clock", BOARD + "clk_z", "bit"),
    ("A0–A15 at the Z80", BOARD + "a_z", "bus"),
    ("/MREQ", BOARD + "mreq_z", "bit"),
    ("/RD", BOARD + "rd_z", "bit"),
    ("shifter A8–A15 on", DUT + "z_adr_hi_n_o", "inverted"),
    ("shifter A0–A7 on", DUT + "z_adr_lo_n_o", "inverted"),
    ("8 shared FPGA pins", DUT + "z_adr_i", "bus"),
    ("D0–D7 at the Z80", BOARD + "d_z", "bus"),
]
BLUE, ORANGE, INK, GREY = "#1f5f9e", "#b5480f", "#222", "#999"


def read_vcd(path):
    """Returns {hierarchical name: [(time in ns, value), ...]}."""
    names, traces, scope, time, unit = {}, {}, [], 0.0, 1e-6      # GHDL writes femtoseconds
    for line in path.read_text().splitlines():
        if line.startswith("$scope"):
            scope.append(line.split()[2])
        elif line.startswith("$upscope"):
            scope.pop()
        elif line.startswith("$var"):
            _, _, _, code, name, *_ = line.split()
            names.setdefault(code, []).append(".".join(scope + [re.sub(r"\[.*", "", name)]))
        elif line.startswith("#"):
            time = int(line[1:]) * unit
        elif line and line[0] in "01xzuwlhXZUWLH-":
            traces.setdefault(line[1:], []).append((time, line[0].lower()))
        elif line.startswith("b"):
            value, code = line[1:].split()
            traces.setdefault(code, []).append((time, value.lower()))
    return {n: traces.get(c, []) for c, ns in names.items() for n in ns}


def cut(trace, start, end):
    """Segments (from, to, value) inside the window, neighbours with the same value joined."""
    result, last = [], None
    for t, v in trace:
        if t > end:
            break
        if t <= start:
            last = (start, v)
            continue
        if last and v != last[1]:
            if t > last[0]:
                result.append((last[0], t, last[1]))
            last = (t, v)
    result.append((last[0], end, last[1]))
    return result


def bus_text(bits):
    if set(bits) == {"h"}:
        return None                                           # nobody drives, only the pull-ups
    bits = bits.translate(str.maketrans("hl", "10"))
    if re.fullmatch("[01]+", bits):
        return f"{int(bits, 2):0{(len(bits) + 3) // 4}X}h"
    return None                                               # undefined, the lines are just changing


def draw(signals, start, end, title, notes, target):
    left, scale, row_h, top = 190, 1.45, 46, 92
    width, height = int(left + (end - start) * scale + 25), top + row_h * len(ROWS) + 45
    X = lambda t: left + (t - start) * scale
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
         f'font-family="DejaVu Sans, Arial, sans-serif" font-size="13"><rect width="100%" height="100%" fill="#fff"/>',
         f'<text x="15" y="28" font-size="17" font-weight="bold" fill="{INK}">{title}</text>']
    # clock states T1, T2 ... between rising edges
    clock = cut(signals[ROWS[0][1]], start, end)
    edges = [a for a, b, v in clock if v == "1"]
    bottom = top + row_h * len(ROWS)
    states = cut(signals[BOARD + "ts"], start, end)
    for a, b in zip(edges, edges[1:] + [end]):
        o.append(f'<line x1="{X(a):.1f}" y1="{top - 30}" x2="{X(a):.1f}" y2="{bottom}" stroke="#ddd"/>')
        number = next((v for s, e, v in states if s <= a + 1 < e), None)
        if number and re.fullmatch("[01]+", number) and X(b) - X(a) > 30:
            o.append(f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{top - 14}" text-anchor="middle" font-weight="bold" fill="{INK}">T{int(number, 2)}</text>')
    for a, b, text in notes:                                  # shaded part with a remark
        o.append(f'<rect x="{X(a):.1f}" y="{top - 8}" width="{X(b) - X(a):.1f}" height="{bottom - top + 8}" fill="#fde9d9" opacity="0.7"/>')
        o.append(f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{bottom + 18}" text-anchor="middle" fill="{ORANGE}">{text}</text>')
    for i, (label, name, kind) in enumerate(ROWS):
        y0 = top + i * row_h + 30                             # low level
        y1 = y0 - 22
        o.append(f'<text x="{left - 12}" y="{y0 - 6}" text-anchor="end" fill="{INK}">{label}</text>')
        points = []
        for a, b, v in cut(signals[name], start, end):
            if kind == "bus":
                text = bus_text(v)
                if text:
                    xa, xb, s = X(a), X(b), min(3, (X(b) - X(a)) / 2)
                    o.append(f'<polygon points="{xa:.1f},{(y0 + y1) / 2} {xa + s:.1f},{y1} {xb - s:.1f},{y1} {xb:.1f},{(y0 + y1) / 2} {xb - s:.1f},{y0} {xa + s:.1f},{y0}" '
                             f'fill="#e6f1fb" stroke="{BLUE}" stroke-width="1.6"/>')
                    if xb - xa > 9 * len(text):
                        o.append(f'<text x="{(xa + xb) / 2:.1f}" y="{y0 - 6}" text-anchor="middle" fill="{INK}">{text}</text>')
                else:
                    o.append(f'<line x1="{X(a):.1f}" y1="{(y0 + y1) / 2}" x2="{X(b):.1f}" y2="{(y0 + y1) / 2}" stroke="{GREY}" stroke-width="1.6"/>')
            else:
                high = v in "1h" if kind == "bit" else v in "0l"
                points += [f"{X(a):.1f},{y1 if high else y0}", f"{X(b):.1f},{y1 if high else y0}"]
        if points:
            o.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{BLUE}" stroke-width="2"/>')
    y = height - 12
    o.append(f'<line x1="{left}" y1="{y}" x2="{left + 100 * scale}" y2="{y}" stroke="{INK}" stroke-width="2"/>')
    o.append(f'<text x="{left + 100 * scale + 8}" y="{y + 4}" fill="{INK}">100 ns</text></svg>')
    target.write_text("\n".join(o) + "\n", encoding="utf-8")
    print(target.relative_to(ROOT))


def at(trace, t):
    return next(v for a, b, v in trace if a <= t < b)


s = read_vcd(VCD)
START, END = 60_000, 118_000                                  # after the second reset of the test bench
clock, address, rd, m1 = (cut(s[BOARD + n], START, END) for n in ("clk_z", "a_z", "rd_z", "m1_0"))
low = [(a, b) for a, b, v in clock[2:-2] if v == "0"]
normal = min(b - a for a, b in low)
here = pathlib.Path(__file__).parent

# an instruction fetch without any stretched low phase, at an address whose two halves differ
for t in [a for a, b, v in m1[1:] if v == "0"]:
    value = bus_text(at(address, t + 200))
    if value[:2] != value[2:4] and value[:2] != "00" and all(b - a < normal + 1 for a, b in low if t - 300 < a < t + 1100):
        break
else:                                                         # the test program runs below 0100h at this point
    t = next(a for a, b, v in m1[1:] if v == "0" and all(y - x < normal + 1 for x, y in low if a - 300 < x < a + 1100))
draw(s, t - 90, t + 1010, "Instruction fetch from ROM at 4 MHz: the clock runs through", [], here / "bus_fetch.svg")

# a read for which the clock was held between 200 and 400 ns, enough to see it
a, b = next((a, b) for a, b in low if 200 <= b - a - normal <= 400 and at(rd, b - 1) == "0")
begin = max(x for x, y, v in clock if v == "1" and x < max(x for x, y, v in rd if v == "0" and x < b))
draw(s, begin - 90, b + 330, "Read from SDRAM at 4 MHz: the FPGA holds the clock until the data are there",
     [(a + normal, b, f"clock held {b - a - normal:.0f} ns")], here / "bus_held.svg")
