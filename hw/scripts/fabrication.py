#!/usr/bin/env python3
"""Production data for JLCPCB in out/fabrication: Gerber files, drill files, bill of materials, placement list.

    python3 hw/scripts/fabrication.py [pcb]      default hw/nkc.kicad_pcb

Stops if the DRC reports errors or unconnected nets. Only the preview at JLCPCB shows the rotation of the parts for certain; what to look at there is listed in checklist.txt.
"""
import csv
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "checks"))
from netlist import Netlist  # noqa: E402

pcb = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "hw/nkc.kicad_pcb").resolve()
target = ROOT / "out" / "fabrication"
gerber_dir = target / "gerber"
gerber_dir.mkdir(parents=True, exist_ok=True)


def kicad(*a):
    r = subprocess.run(["kicad-cli", "pcb", *a], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]


kicad("drc", "--format", "json", "--schematic-parity", "--severity-error", "-o", str(target / "drc.json"), str(pcb))
d = json.loads((target / "drc.json").read_text(encoding="utf-8"))
defects = len(d["violations"]) + len(d["unconnected_items"]) + len(d["schematic_parity"])
if defects:
    print(f"DRC: {len(d['violations'])} errors, {len(d['unconnected_items'])} unconnected items, {len(d['schematic_parity'])} differences from the schematic. No production data written.")
    sys.exit(1)
for f in gerber_dir.iterdir():
    f.unlink()
kicad("export", "gerbers", "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts", "--subtract-soldermask", "--no-x2",
      "-o", str(gerber_dir) + "/", str(pcb))
kicad("export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", "-o", str(gerber_dir) + "/", str(pcb))
kicad("export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "-o", str(target / "positions_raw.csv"), str(pcb))
with zipfile.ZipFile(target / "nkc-gerber.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(gerber_dir.iterdir()):
        z.write(f, f.name)

parts = {b.ref: b for b in Netlist(ROOT / "out" / "netlist.xml").components.values() if not b.not_in_bom}
groups = {}
for b in parts.values():
    groups.setdefault((b.fields["LCSC"], b.value), []).append(b)
with (target / "bom.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
    for (nr, value), bs in sorted(groups.items(), key=lambda g: g[1][0].ref):
        w.writerow([value, ",".join(sorted(b.ref for b in bs)), bs[0].footprint.split(":")[-1], nr])
# JLCPCB assembles according to the orientation in the EasyEDA footprint. Offset added to the KiCad rotation; MEASURED with rotation_check.py, ASSUMED from the
# same package type in the same library. Anything missing here goes out with the KiCad rotation and is listed in checklist.txt like the assumptions.
MEASURED = {"QFN-88": 270, "SOIC-8": 270, "MSOP-8": 270, "USON-10": 270, "SOT-23-5": 180, "SOT-23-6": 180, "D_SOD-123F": 180, "QFN-56": 0, "Crystal_SMD": 0,
            "Oscillator_SMD": 0, "HDMI_A": 0, "USB_A": 0, "Trimpot": 0, "microSD": 0, "C_0": 0, "R_0": 0, "L_0": 0, "L_Changjiang": 0, "Fuse_1812": 0, "Fuse_1206": 0,
            "JST_PH": 180}
ASSUMED = {"TSSOP": 270, "LQFP-64": 270, "SOT-23": 180, "D_SOD-123": 180}


def rotation_offset(footprint):
    for tab, measured in ((MEASURED, True), (ASSUMED, False)):          # "SOT-23-5" is tried before "SOT-23"
        for prefix in sorted(tab, key=len, reverse=True):
            if footprint.startswith(prefix):
                return tab[prefix], measured
    return 0, False


def pad_center(ref):
    """Centre of the pads; for headers and sockets the footprint origin is pin 1."""
    xy = [p.GetPosition() for p in board.FindFootprintByReference(ref).Pads()]
    return tuple((min(w) + max(w)) / 2e6 for w in ([p.x for p in xy], [-p.y for p in xy]))


board = pcbnew.LoadBoard(str(pcb))
seen, to_check = set(), {}
with (target / "positions_raw.csv").open(encoding="utf-8") as q, (target / "cpl.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Rotation", "Layer"])
    for z in csv.DictReader(q):
        if z["Ref"] in parts:
            fp = parts[z["Ref"]].footprint.split(":")[-1]
            x, y = pad_center(z["Ref"]) if fp.startswith(("PinHeader", "DIP-")) else (float(z["PosX"]), float(z["PosY"]))
            plus, measured = rotation_offset(fp)
            if not measured:
                to_check.setdefault(fp, []).append(z["Ref"])
            w.writerow([z["Ref"], f"{x:.3f}", f"{y:.3f}", f"{(float(z['Rot']) + plus) % 360:.0f}", "Top"])
            seen.add(z["Ref"])
(target / "checklist.txt").write_text("Rotation not measured; check pin 1 or the cathode in the preview at JLCPCB:\n"
                                     + "".join(f"  {fp}: {' '.join(sorted(r))}\n" for fp, r in sorted(to_check.items())), encoding="utf-8")
missing = sorted(set(parts) - seen)
print(f"{len(list(gerber_dir.iterdir()))} files in the Gerber package, {len(groups)} line items, {len(seen)} parts with a position; without position: {' '.join(missing) or 'none'}")
sys.exit(1 if missing else 0)
