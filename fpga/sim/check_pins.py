#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Checks out/fpga/nkc_z80.cst. Exit code 0 = no errors.

- every pin at most once, every signal exactly once, every port of the top module has a pin
- new and reassigned signals are where docs/reference.md, section "FPGA pins", says
- all other signals, plus the data and address pins, are where avg67's Z80_SOC.cst puts them
- configuration pins stay free; the spare pins on the header carry at most the second SPI port (SD1)
A swapped pin cannot be repaired on a finished board. That is why this is a script and not a careful look.
Usage: python3 fpga/sim/check_pins.py [other.cst]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CST = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/fpga/nkc_z80.cst"
TOP = ROOT / "out/fpga/nkc_z80_top.vhd"
ORIGINAL = ROOT / "external/avg67-nkc/tang_nano_20k/NKC_68k16_Z80/VHDL/GDP936X/syn_z80/Z80_SOC.cst"
CONFIGURATION = {5, 6, 7, 8, 9, 57, 59, 60, 61, 62, 63, 88}     # JTAG, RECONFIG, flash with WP and HOLD, MODE0
SPARE = {71, 73}
errors = []


def check(condition, text):
    if not condition:
        errors.append(text)


def read_cst(path):
    pairs = []
    for line in path.read_text(encoding="latin-1").splitlines():
        m = re.match(r'\s*IO_LOC\s+"([^"]+)"\s+([\d,\s]+);', line)
        if m:
            pairs.append((m.group(1), [int(p) for p in m.group(2).split(",")]))
        else:
            check(not line.strip().startswith("IO_LOC"), f"cannot read: {line}")
    return pairs


pairs = read_cst(CST)
signals = [s for s, _ in pairs]
pins = [p for _, ps in pairs for p in ps]
for s in sorted(set(signals)):
    check(signals.count(s) == 1, f"signal {s} assigned more than once")
for p in sorted(set(pins)):
    check(pins.count(p) == 1, f"pin {p} used more than once: {[s for s, ps in pairs if p in ps]}")
    check(1 <= p <= 88 and p not in CONFIGURATION, f"pin {p} is not a free pin")
location = dict(pairs)

# docs/reference.md
section = (ROOT / "docs/reference.md").read_text(encoding="utf-8").split("## FPGA pins", 1)[1].split("\n## ", 1)[0]
documented = {name: int(pin) for name, pin in re.findall(r"^\| `(\w+)` \| (\d+) \|", section, re.M)}
check(len(documented) == 13, f"docs/reference.md: {len(documented)} pins found instead of 13")
for name, pin in documented.items():
    check(location.get(name) == [pin], f"{name}: pin {location.get(name)}, docs/reference.md says {pin}")
for s, ps in pairs:
    check(s in ("SD1_MOSI_o", "SD1_MISO_i") or not set(ps) & SPARE, f"spare pin {ps} is used by {s}")

# unchanged compared with avg67
original = dict(read_cst(ORIGINAL))
for s, ps in location.items():
    if s not in documented:
        before = s.replace("z_d_io[", "nkc_DB[").replace("z_adr_i[", "nkc_ADDR_o[")
        check(original.get(before) == ps, f"{s}: pin {ps}, avg67 has {original.get(before)}")

# ports of the top module
ports = set()
head = TOP.read_text(encoding="latin-1").split("entity nkc_gowin_top is", 1)[1].split("end nkc_gowin_top;", 1)[0]
head = re.sub(r"--[^\n]*", "", head).split("port(", 1)[1]
for name, width in re.findall(r"(\w+)\s*:\s*(?:inout|in|out)\s+\w+(?:\((\d+) downto 0\))?", head):
    if re.match(r"(O|IO)_sdram_|tmds_\w+_n$", name):        # SDRAM inside the package; _n belongs to the pair of the _p signal
        continue
    ports |= {f"{name}[{i}]" for i in range(int(width) + 1)} if width else {name}
check(len(ports) > 40, "ports of the top module not recognised")
check(ports == set(signals), f"top module and pin list differ: {sorted(ports ^ set(signals))}")

for e in errors:
    print("ERROR", e)
print(f"{len(signals)} signals on {len(pins)} pins, {len(errors)} errors")
sys.exit(1 if errors else 0)
