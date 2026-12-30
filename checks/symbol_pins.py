#!/usr/bin/env python3
"""List the pins of a symbol from a .kicad_sym file (to compare the symbol with the datasheet).

    python3 checks/symbol_pins.py /usr/share/kicad/symbols/Interface_USB.kicad_sym FT2232HL
"""
import re, sys
def read_symbols(path):
    t = open(path, encoding="utf-8").read()
    # split into top-level symbols
    parts = re.split(r'\n\t\(symbol "', t)
    out = {}
    for s in parts[1:]:
        name = s.split('"', 1)[0]
        ext = re.search(r'\(extends "([^"]+)"\)', s)
        pins = re.findall(r'\(pin (\w+) \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', s, re.S)
        out[name] = (ext.group(1) if ext else None, pins)
    return out
path, *names = sys.argv[1:]
S = read_symbols(path)
for n in names:
    if n not in S: print("MISSING", n); continue
    ext, pins = S[n]
    while ext and not pins: ext, pins = S[ext]
    print(f"== {n} ({len(pins)} pins)")
    print("  " + ", ".join(f"{num}:{name}[{etype[:3]}]" for etype, name, num in sorted(pins, key=lambda p: (len(p[2]), p[2]))))
