#!/usr/bin/env python3
"""Generate the layout: netlist + outline + placement + critical tracks → nkc.kicad_pcb, fill the zones, optionally autoroute, then DRC.

    python3 hw/layout/generate_layout.py                  board to out/layout/nkc.kicad_pcb, with DRC
    python3 hw/layout/generate_layout.py --out out/x      separate output directory (parallel runs)
    python3 hw/layout/generate_layout.py --route          route the remaining nets with our own router, result in hw/layout/routing.txt (about half an hour)
    python3 hw/layout/generate_layout.py --use-routing    use the existing hw/layout/routing.txt
    python3 hw/layout/generate_layout.py --release        copy the result to hw/nkc.kicad_pcb
    python3 hw/layout/generate_layout.py --brand FOLDER   put the logos from a KiCad package folder on the board (see hw/README.md); not with --release
    python3 hw/layout/generate_layout.py --images         one PNG per layer in the output directory

DRC = design rules check: KiCad compares clearances, widths and drills with what the manufacturer can make.
HDMI, high-speed USB, the regulators and the FPGA core supply are laid out by hand in manual_tracks.py and locked.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pcbnew  # noqa: E402
import yaml  # noqa: E402

import manual_tracks  # noqa: E402
import silkscreen  # noqa: E402
import outline  # noqa: E402
import autoroute  # noqa: E402
import power_vias  # noqa: E402
from placement import PLACEMENT  # noqa: E402
from board import MM, V, ROOT, Board  # noqa: E402

HW = ROOT / "hw"
ROUNDS = 200


def write_project(target: Path, frame: Path | None = None):
    """nkc.kicad_pro with net classes; rules and severities are taken unchanged from hw/nkc.kicad_pro."""
    pro = json.loads((HW / "nkc.kicad_pro").read_text(encoding="utf-8"))
    classes, patterns = [], []
    for i, (name, k) in enumerate(outline.CLASSES.items()):
        classes.append({
            "name": name, "priority": 2147483647 if name == "Default" else i, "clearance": k["clearance"],
            "track_width": k["track"], "via_diameter": k["via"], "via_drill": k["drill"],
            "diff_pair_width": k.get("dp_width", 0.2), "diff_pair_gap": k.get("dp_gap", 0.25), "diff_pair_via_gap": 0.25,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "bus_width": 12, "line_style": 0, "wire_width": 6,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "tuning_profile": ""})
        patterns += [{"netclass": name, "pattern": n} for n in k["nets"]]
    pro["net_settings"] = {"classes": classes, "meta": {"version": 5}, "net_colors": None, "netclass_assignments": None,
                           "netclass_patterns": patterns}
    if frame:                                                  # drawing sheet of the house brand for schematic and board
        for part in ("pcbnew", "schematic"):
            pro.setdefault(part, {})["page_layout_descr_file"] = str(frame)
    target.write_text(json.dumps(pro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def insert_stackup(file: Path):
    """Write the layer stackup from spec/fab.yaml into (setup ...); the Python interface cannot reach it."""
    fab = yaml.safe_load((ROOT / "spec" / "fab.yaml").read_text(encoding="utf-8"))
    mask, silk = fab["colours"]["solder_mask"], fab["colours"]["silkscreen"]
    layers = [f'(layer "F.SilkS" (type "Top Silk Screen") (color "{silk}"))', '(layer "F.Paste" (type "Top Solder Paste"))',
             f'(layer "F.Mask" (type "Top Solder Mask") (color "{mask}") (thickness 0.01))']
    n = 0
    for s in fab["stackup"]["layers"]:
        if s["type"] == "copper":
            layers.append(f'(layer "{s["name"]}" (type "copper") (thickness {s["thickness"]}))')
        else:
            n += 1
            layers.append(f'(layer "dielectric {n}" (type "{s["type"]}") (thickness {s["thickness"]}) (material "FR4") '
                         f'(epsilon_r {s["dk"]}) (loss_tangent 0.02))')
    layers += [f'(layer "B.Mask" (type "Bottom Solder Mask") (color "{mask}") (thickness 0.01))',
              '(layer "B.Paste" (type "Bottom Solder Paste"))', f'(layer "B.SilkS" (type "Bottom Silk Screen") (color "{silk}"))',
              f'(copper_finish "{fab["finish"]}")', "(dielectric_constraints yes)"]
    text = file.read_text(encoding="utf-8")
    if "(stackup" not in text:
        text = text.replace("(setup", "(setup\n\t\t(stackup\n\t\t\t" + "\n\t\t\t".join(layers) + "\n\t\t)", 1)
        file.write_text(text, encoding="utf-8")


def build(target: Path, router: str = "", brand: Path | None = None) -> Path:
    p = Board(ROOT / "out" / "netlist.xml")
    p.draw_outline()
    for ref, (x, y, rot) in PLACEMENT.items():
        p.place(ref, x, y, rot)
    manual_tracks.draw(p)
    power_vias.connect(p)
    if router == "new":
        target.mkdir(parents=True, exist_ok=True)
        if not autoroute.route(p, ROUNDS, target):
            raise SystemExit("  Router: no variant without conflicts; hw/layout/routing.txt stays unchanged")
    if router:
        autoroute.read_back(p)
    silkscreen.draw(p, brand is not None)
    if brand:
        p.brand(next(brand.glob("*.pretty")))
    p.connect_gnd()
    rest = [r for r in p.fp if r not in p.placed]
    x, y = outline.WIDTH + 20, 0.0
    for r in rest:
        p.fp[r].SetPosition(V(x, y)); y += 12
        if y > 200:
            x, y = x + 20, 0.0
    print(f"  {len(p.placed)} parts placed, {len(rest)} not placed" + (f": {' '.join(rest[:40])}" if rest else ""))
    # the board identification of the house brand prints title, revision and date: keep them short enough for its width
    tb = p.b.GetTitleBlock(); tb.SetTitle("NKC-SBC" if brand else "NKC Single-Board Computer")
    tb.SetRevision("0.1"); tb.SetDate("2026-12"); tb.SetCompany("schmidtlab")
    target.mkdir(parents=True, exist_ok=True)
    file = target / "nkc.kicad_pcb"
    for f in HW.glob("*.kicad_sch"):
        shutil.copy(f, target)
    for f in ("sym-lib-table", "fp-lib-table"):
        t = (HW / f).read_text(encoding="utf-8").replace("${KIPRJMOD}", str(HW))
        (target / f).write_text(t, encoding="utf-8")
    shutil.copy(HERE / "nkc.kicad_dru", target / "nkc.kicad_dru")
    write_project(target / "nkc.kicad_pro", next(brand.glob("*.kicad_wks"), None) if brand else None)
    pcbnew.SaveBoard(str(file), p.b, True)
    insert_stackup(file)
    return file


def fill_zones(file: Path):
    b = pcbnew.LoadBoard(str(file))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(str(file), b, True)


def gnd_vias(file: Path, pitch: float = 4.0, spacing: float = 2.5):
    """GND vias on a grid wherever F.Cu, In1 and B.Cu have filled GND copper and there is no GND hole nearby yet.
    They tie the ground areas together. Call it after filling; fill again afterwards."""
    b = pcbnew.LoadBoard(str(file))
    gnd = b.FindNet("GND")
    logos = [f.GetBoundingBox(False) for f in b.GetFootprints() if f.GetReference().startswith("LOGO")]
    zones = {}
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.B_Cu):
        s = pcbnew.SHAPE_POLY_SET()
        for z in b.Zones():
            if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(layer):
                s.BooleanAdd(z.GetFilledPolysList(layer))
        s.Inflate(-MM(0.4), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))      # radius 0.3 + 0.1 left to the edge of the zone
        zones[layer] = s
    existing = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
    existing += [p.GetPosition() for p in b.GetPads() if p.GetNetname() == "GND" and p.GetDrillSizeX()]
    smd = pcbnew.SHAPE_POLY_SET()                                      # leave out solder pads with a margin of 0.25
    for p in b.GetPads():
        if not p.GetDrillSizeX():
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if p.IsOnLayer(layer):
                    p.TransformShapeToPolygon(smd, layer, MM(0.55), MM(0.005), pcbnew.ERROR_OUTSIDE)
    new = 0
    for i in range(int(outline.WIDTH / pitch)):
        for k in range(int(outline.HEIGHT / pitch)):
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                o = V(pitch * (i + 0.5) + dx, pitch * (k + 0.5) + dy)
                if not smd.Collide(o) and not any(q.GetInflated(MM(1.3)).Contains(o) for q in logos) and all(s.Collide(o) for s in zones.values()) and all((o - d).EuclideanNorm() >= MM(spacing) for d in existing):
                    v = pcbnew.PCB_VIA(b)
                    v.SetPosition(o); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd); b.Add(v)
                    existing.append(o); new += 1
                    break
    pcbnew.SaveBoard(str(file), b, True)
    print(f"  {new} GND vias added on the grid")


def drc(file: Path) -> dict:
    out = file.with_name("drc.json")
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--schematic-parity", "--severity-all",
                    "-o", str(out), str(file)], capture_output=True, text=True, check=False)
    d = json.loads(out.read_text(encoding="utf-8"))
    def on_board(v):
        return all(-1 < i.get("pos", {}).get("x", 0) < outline.WIDTH + 2 for i in v["items"])
    v = [x for x in d["violations"] if on_board(x)]
    z = Counter((x["severity"], x["type"]) for x in v)
    print(f"  DRC on the board: {sum(n for (s, _), n in z.items() if s == 'error')} errors, "
          f"{sum(n for (s, _), n in z.items() if s == 'warning')} warnings, unrouted {len(d['unconnected_items'])}, "
          f"parity {len(d['schematic_parity'])}")
    for (s, t), n in sorted(z.items()):
        print(f"    {s:8} {t:32} {n}")
    for x in [x for x in v if x["severity"] == "error"][:40]:
        places = "; ".join(f"{i['description']} @({i['pos']['x']:.2f},{i['pos']['y']:.2f})" for i in x["items"])
        print(f"    ! {x['type']}: {x['description']} — {places}")
    for x in d["schematic_parity"][:10]:
        print(f"    P {x['description']}")
    return d


def images(file: Path):
    """One PNG per copper layer (copper, pads, outline, courtyard, names) and the assembly view."""
    for name, layers in {"F": "F.Cu,F.Mask,F.SilkS,F.CrtYd,Edge.Cuts", "In1": "In1.Cu,Edge.Cuts", "In2": "In2.Cu,Edge.Cuts",
                        "B": "B.Cu,Edge.Cuts", "assembly": "F.Mask,F.Fab,F.CrtYd,Edge.Cuts"}.items():
        svg = file.with_name(f"layer-{name}.svg")
        r = subprocess.run(["kicad-cli", "pcb", "export", "svg", "--mode-single", "--layers", layers, "--page-size-mode", "2",
                            "--exclude-drawing-sheet", "-o", str(svg), str(file)], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-300:])
            continue
        subprocess.run(["/usr/bin/rsvg-convert", "-w", "3600", "-b", "white", str(svg), "-o", str(svg.with_suffix(".png"))], check=False)


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--out", default="out/layout"); a.add_argument("--route", action="store_true"); a.add_argument("--use-routing", action="store_true")
    a.add_argument("--release", action="store_true"); a.add_argument("--images", action="store_true")
    a.add_argument("--brand", type=Path, metavar="FOLDER")
    o = a.parse_args()
    if o.brand and o.release:
        a.error("--release writes the public board, which carries no logo; do not combine it with --brand")
    target = (ROOT / o.out).resolve()
    file = build(target, "new" if o.route else "saved" if o.use_routing else "", o.brand and o.brand.resolve())
    fill_zones(file)
    if o.route or o.use_routing:
        gnd_vias(file)
        fill_zones(file)
    d = drc(file)
    if o.images:
        images(file)
    if o.release:
        for f in ("nkc.kicad_pcb", "nkc.kicad_pro", "nkc.kicad_dru"):
            shutil.copy(target / f, HW / f)
        print("  → hw/nkc.kicad_pcb")
    errors = [v for v in d["violations"] if v["severity"] == "error"]
    return 1 if errors or d["unconnected_items"] or d["schematic_parity"] else 0


if __name__ == "__main__":
    sys.exit(main())
