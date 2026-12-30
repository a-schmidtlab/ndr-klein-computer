#!/usr/bin/env python3
"""Quick check of the placement without DRC: overlapping courtyards, parts beyond the edge, net lengths.   python3 hw/layout/placement_check.py

The courtyard is the area a part needs for itself, including room for assembly."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pcbnew  # noqa: E402
import manual_tracks  # noqa: E402
import outline  # noqa: E402
from placement import PLACEMENT  # noqa: E402
from board import ROOT, Board  # noqa: E402

p = Board(ROOT / "out" / "netlist.xml")
for ref, (x, y, rot) in PLACEMENT.items():
    p.place(ref, x, y, rot)
manual_tracks.draw(p)
courtyard = {}
for ref in p.placed:
    b = p.fp[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
    courtyard[ref] = [round(pcbnew.ToMM(v), 2) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
refs = sorted(courtyard)
n = 0
for i, a in enumerate(refs):
    for c in refs[i + 1:]:
        A, C = courtyard[a], courtyard[c]
        dx, dy = min(A[2], C[2]) - max(A[0], C[0]), min(A[3], C[3]) - max(A[1], C[1])
        if dx > 0.02 and dy > 0.02:
            n += 1
            print(f"  {a:5} {c:5} overlap {dx:.2f} × {dy:.2f}   {A} {C}")
for r in refs:
    if courtyard[r][0] < 0 or courtyard[r][1] < 0 or courtyard[r][2] > outline.WIDTH or courtyard[r][3] > outline.HEIGHT:
        print("  beyond the edge:", r, courtyard[r])
print(n, "overlaps;", "not placed:", " ".join(r for r in p.fp if r not in p.placed) or "none")

# net lengths: shortest tree over the pads, without the plane nets
lengths = {}
for net in p.b.GetNetsByName():
    n = str(net)
    if n in ("", "GND", "+5V", "+3V3", "+1V0") or n.startswith("unconnected"):
        continue
    pk = [(pcbnew.ToMM(q.GetPosition().x), pcbnew.ToMM(q.GetPosition().y)) for q in p.b.GetPads() if q.GetNetname() == n]
    pending, total = pk[1:], 0.0
    connected = pk[:1]
    while pending:
        d, i = min((min(abs(a[0] - q[0]) + abs(a[1] - q[1]) for a in connected), i) for i, q in enumerate(pending))
        total += d
        connected.append(pending.pop(i))
    lengths[n] = total
print(f"Total {sum(lengths.values()):.0f} mm;", ", ".join(f"{n} {l:.0f}" for n, l in sorted(lengths.items(), key=lambda t: -t[1])[:45]))
