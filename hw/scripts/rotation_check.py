#!/usr/bin/env python3
"""Determine the rotation between a KiCad footprint and the EasyEDA footprint (JLCPCB assembles according to EasyEDA).

    python3 hw/scripts/rotation_check.py [directory]      default out/easyeda-all, with one Cxxxx.pretty per order number (easyeda2kicad)

Lays the pads of both footprints on top of each other by pad number, tries 0/90/180/270° with and without mirroring and prints the residual.
A large residual or "MIRRORED" means: check the footprint or its pin numbering.
"""
import csv
import math
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[2]
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "easyeda-all"
b = pcbnew.LoadBoard(str(ROOT / "hw" / "nkc.kicad_pcb"))
MM = pcbnew.ToMM


def pads(f, angle=0.0):
    """Pad number → centre of its pads with the rotation of the part removed (x right, y up)."""
    d, w = {}, math.radians(-angle)
    for p in f.Pads():
        if p.GetNumber() and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
            x, y = MM(p.GetPosition().x - f.GetPosition().x), -MM(p.GetPosition().y - f.GetPosition().y)
            d.setdefault(p.GetNumber(), []).append((x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w)))
    return {n: (sum(x for x, _ in l) / len(l), sum(y for _, y in l) / len(l)) for n, l in d.items()}


for z in csv.DictReader((ROOT / "out/fabrication/bom.csv").open(encoding="utf-8")):
    files = list(folder.glob(f"{z['LCSC']}.pretty/*.kicad_mod"))
    if not files:
        continue
    f = b.FindFootprintByReference(z["Designator"].split(",")[0])
    e = pcbnew.FootprintLoad(str(files[0].parent), files[0].stem)
    k, v = pads(f, f.GetOrientationDegrees()), pads(e)
    common = sorted(set(k) & set(v))
    if len(common) < 2:
        print(f"{z['LCSC']:10} {z['Footprint']:45} no common pad numbers: {sorted(k)[:6]} / {sorted(v)[:6]}")
        continue
    results = []
    for mirror in (1, -1):
        for deg in (0, 90, 180, 270):
            c, s = round(math.cos(math.radians(deg))), round(math.sin(math.radians(deg)))
            g = {n: (mirror * v[n][0] * c - v[n][1] * s, mirror * v[n][0] * s + v[n][1] * c) for n in common}
            dx, dy = (sum(k[n][i] - g[n][i] for n in common) / len(common) for i in (0, 1))
            results.append((max(math.hypot(k[n][0] - g[n][0] - dx, k[n][1] - g[n][1] - dy) for n in common) + (0.02 if mirror < 0 else 0), mirror, deg, dx, dy))      # single row of pins: prefer the unmirrored result
    r, mirror, deg, dx, dy = min(results)
    print(f"{z['LCSC']:10} {z['Footprint'][:45]:45} {deg:3}° residual {r:.2f} mm, offset {dx:+.2f} {dy:+.2f}, {len(common)}/{len(k)}/{len(v)} pads{'  MIRRORED' if mirror < 0 and len(common) > 2 else ''}")
