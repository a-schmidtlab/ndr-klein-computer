"""Helpers for the layout: board from the netlist, placement, tracks, vias, zones (pcbnew, KiCad 10).

All dimensions in mm, angles in degrees (positive = counter-clockwise, as in KiCad).
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew

import outline
from placement import PLACEMENT

ROOT = Path(__file__).resolve().parents[2]
KICAD_FP = Path("/usr/share/kicad/footprints")
LIBS = {"nkc": ROOT / "hw" / "lib" / "nkc.pretty"}
MM = pcbnew.FromMM
LAYERS = {"F": pcbnew.F_Cu, "1": pcbnew.In1_Cu, "2": pcbnew.In2_Cu, "B": pcbnew.B_Cu}


def V(x, y):
    return pcbnew.VECTOR2I(MM(float(x)), MM(float(y)))


class Board:
    def __init__(self, netlist_file: Path):
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(4)
        for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):           # inner layers carry planes only
            self.b.SetLayerType(layer, pcbnew.LT_POWER)
        self._gnd_pads: list = []
        self.fp: dict[str, pcbnew.FOOTPRINT] = {}
        self.placed: dict[str, str] = {}
        self.block = "outline"
        self._nets: dict[str, pcbnew.NETINFO_ITEM] = {}
        self._load(netlist_file)

    # ------------------------------------------------------------------ netlist
    def _load(self, path: Path):
        root = ET.parse(path).getroot()
        for n in root.iter("net"):
            if n.get("name").startswith("unconnected-"):      # KiCad writes "/" in net names of the layout as {slash}
                n.set("name", n.get("name").replace("/", "{slash}"))
            ni = pcbnew.NETINFO_ITEM(self.b, n.get("name"))
            self.b.Add(ni)
            self._nets[n.get("name")] = ni
        pin_net = {(k.get("ref"), k.get("pin")): n.get("name") for n in root.iter("net") for k in n.iter("node")}
        for c in root.iter("comp"):
            ref, fpid = c.get("ref"), c.findtext("footprint")
            lib, name = fpid.split(":", 1)
            fp = pcbnew.FootprintLoad(str(LIBS.get(lib, KICAD_FP / f"{lib}.pretty")), name)
            assert fp, f"Footprint {fpid} ({ref}) is missing"
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            fp.SetReference(ref)
            fp.SetValue(c.findtext("value") or "")
            for f in c.find("fields").iter("field"):
                if f.get("name") not in ("Footprint", "Reference", "Value"):
                    fp.SetField(f.get("name"), f.text or "")
            for f in fp.GetFields():
                if f.GetName() not in ("Reference", "Value"):
                    f.SetVisible(False)
            fp.Value().SetVisible(False)
            sp = c.find("sheetpath").get("tstamps")
            fp.SetPath(pcbnew.KIID_PATH(sp + c.findtext("tstamps").split()[0]))
            attrs = {p.get("name"): p.get("value") for p in c.iter("property")}
            fp.SetSheetname(attrs.get("Sheetname", "")); fp.SetSheetfile(attrs.get("Sheetfile", ""))
            for p in fp.Pads():
                net = pin_net.get((ref, p.GetNumber()))
                if net:
                    p.SetNet(self._nets[net])
            self.b.Add(fp)
            self.fp[ref] = fp

    def net(self, name: str):
        if name not in self._nets:
            raise KeyError(f"Net {name} does not exist")
        return self._nets[name]

    # ------------------------------------------------------------------ parts
    def place(self, ref: str, x: float, y: float, rot: float = 0):
        """Place a part with its footprint origin (centre for R, C, IC; pin 1 for connectors) at (x, y)."""
        if ref in self.placed:
            raise ValueError(f"{ref} has already been placed by {self.placed[ref]}")
        fp = self.fp[ref]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(V(x, y))
        self.placed[ref] = self.block

    def pad(self, ref: str, pin: str, n: int = 0) -> tuple[float, float]:
        """Centre of the n-th pad with this number (call it after placing the part)."""
        pads = [p for p in self.fp[ref].Pads() if p.GetNumber() == str(pin)]
        p = pads[n].GetPosition()
        return round(pcbnew.ToMM(p.x), 4), round(pcbnew.ToMM(p.y), 4)

    def text_ref(self, ref: str, x: float, y: float, rot: float = 0, size: float = 1.0):
        """Show the reference on the silkscreen (default: only on F.Fab) and place it at an absolute position."""
        t = self.fp[ref].Reference()
        t.SetLayer(pcbnew.F_SilkS); t.SetVisible(True)
        t.SetTextSize(V(size, size)); t.SetTextThickness(MM(0.15))
        t.SetPosition(V(x, y)); t.SetTextAngleDegrees(rot); t.SetKeepUpright(True)

    def text(self, content: str, x: float, y: float, rot: float = 0, size: float = 1.0, layer=pcbnew.F_SilkS, left=False):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(content); t.SetLayer(layer); t.SetPosition(V(x, y))
        t.SetTextSize(V(size, size)); t.SetTextThickness(MM(max(0.15, 0.15 * size))); t.SetTextAngleDegrees(rot)
        if left:
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        self.b.Add(t)
        return t

    def brand(self, folder: Path):
        """Place the logo footprints listed in outline.BRAND and keep the ground area out from under them."""
        for i, (name, x, y, back) in enumerate(outline.BRAND, start=1):
            fp = pcbnew.FootprintLoad(str(folder), name)
            assert fp, f"Footprint {name} not found in {folder}"
            fp.SetFPID(pcbnew.LIB_ID("", name))
            fp.SetReference(f"LOGO{i}"); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
            fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
            self.b.Add(fp)
            if back:
                fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            box = fp.GetBoundingBox(False)
            fp.SetPosition(V(x, y) - (box.GetCenter() - fp.GetPosition()))
            for t in fp.GraphicalItems():                       # smallest text the manufacturer prints reliably
                if isinstance(t, pcbnew.PCB_TEXT) and t.IsVisible() and t.GetTextHeight() < MM(1.0):
                    t.SetTextSize(V(1.0, 1.0)); t.SetTextThickness(MM(0.15))
            box = fp.GetBoundingBox(False)
            z = pcbnew.ZONE(self.b)
            z.SetIsRuleArea(True); z.SetZoneName(f"logo{i}")
            z.SetLayer(pcbnew.B_Cu if back else pcbnew.F_Cu)
            z.SetDoNotAllowZoneFills(name.endswith("_ENIG")); z.SetDoNotAllowVias(True)
            z.SetDoNotAllowTracks(name.endswith("_ENIG")); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
            o = z.Outline(); o.NewOutline()
            for px, py in ((box.GetLeft(), box.GetTop()), (box.GetRight(), box.GetTop()), (box.GetRight(), box.GetBottom()), (box.GetLeft(), box.GetBottom())):
                o.Append(px, py)
            self.b.Add(z)

    # ------------------------------------------------------------------ copper
    def track(self, net: str, points, width: float, layer: str = "F"):
        """Track along the points; point = (x, y) or ("REF", "pin")."""
        pk = [self.pad(*p) if isinstance(p[0], str) else p for p in points]
        for (x1, y1), (x2, y2) in zip(pk, pk[1:]):
            if math.hypot(x2 - x1, y2 - y1) < 1e-4:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2)); t.SetWidth(MM(width)); t.SetLayer(LAYERS[layer])
            t.SetNet(self.net(net)); t.SetLocked(True)
            self.b.Add(t)

    def via(self, net: str, x: float, y: float, d: float = 0.6, drill: float = 0.3):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(drill)); v.SetNet(self.net(net)); v.SetLocked(True)
        self.b.Add(v)

    def vias(self, net: str, points, d: float = 0.6, drill: float = 0.3):
        for x, y in points:
            self.via(net, x, y, d, drill)

    def zone(self, net: str, layer: str, points, priority: int = 10, clearance: float = 0.2, min_width: float = 0.2,
                full: bool = False, spoke: float = 0.4, name: str = ""):
        """Copper zone. full=True: pads without thermal relief (power, thermal pads); the higher priority wins where zones overlap.

        GND with priority > 0 does not create a second zone (two zones of the same net meet with a hairline gap); instead it connects
        the GND pads inside the polygon to the main ground zone: solid, or with spokes of width `spoke`."""
        if net == "GND" and priority > 0:
            self._gnd_pads.append((layer, [(float(x), float(y)) for x, y in points], full, spoke))
            return None
        new = pcbnew.SHAPE_POLY_SET(); new.NewOutline()
        for x, y in points:
            new.Append(MM(float(x)), MM(float(y)))
        for old in self.b.Zones():        # same net, same layer and priority, overlapping: one zone instead of two with a seam
            if not old.GetIsRuleArea() and old.GetNetname() == net and old.GetLayer() == LAYERS[layer] and old.GetAssignedPriority() == priority:
                overlap = pcbnew.SHAPE_POLY_SET(old.Outline()); overlap.BooleanIntersection(new)
                if overlap.OutlineCount():
                    old.Outline().BooleanAdd(new)
                    assert old.Outline().OutlineCount() == 1
                    return old
        z = pcbnew.ZONE(self.b)
        z.SetLayer(LAYERS[layer]); z.SetNet(self.net(net)); z.SetAssignedPriority(priority)
        z.SetLocalClearance(MM(clearance)); z.SetMinThickness(MM(min_width))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(spoke))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(name or f"{self.block}_{net}_{layer}")
        o = z.Outline(); o.NewOutline()
        for x, y in points:
            o.Append(MM(float(x)), MM(float(y)))
        self.b.Add(z)
        return z

    def connect_gnd(self):
        """Connect pads to the main GND zone as collected by zone("GND", ...); call it after all other drawing steps."""
        for layer, points, full, spoke in self._gnd_pads:
            poly = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in points:
                poly.Append(MM(x), MM(y))
            poly.SetClosed(True)
            hits = [p for p in self.b.GetPads()
                       if p.GetNetname() == "GND" and p.IsOnLayer(LAYERS[layer]) and poly.PointInside(p.GetPosition())]
            for p in hits:
                if full:
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
                else:
                    p.SetLocalThermalSpokeWidthOverride(MM(spoke))

    def keepout(self, layers: str, points, tracks=True, vias=True, copper=True, components=False, name=""):
        """Keep-out area on the given layers, e.g. "F12B"."""
        z = pcbnew.ZONE(self.b)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(LAYERS[l])
        z.SetIsRuleArea(True); z.SetLayerSet(ls)
        z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(copper)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(components); z.SetZoneName(name)
        o = z.Outline(); o.NewOutline()
        for x, y in points:
            o.Append(MM(float(x)), MM(float(y)))
        self.b.Add(z)

    def edge(self, points, closed=True):
        """Line on Edge.Cuts (cut-outs)."""
        pk = list(points) + ([points[0]] if closed else [])
        for a, e in zip(pk, pk[1:]):
            s = pcbnew.PCB_SHAPE(self.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(*a)); s.SetEnd(V(*e)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); self.b.Add(s)

    # ------------------------------------------------------------------ outline
    def draw_outline(self):
        w, h, r = outline.WIDTH, outline.HEIGHT, outline.CORNER_RADIUS
        s = pcbnew.PCB_SHAPE(self.b); s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(V(0, 0)); s.SetEnd(V(w, h)); s.SetCornerRadius(MM(r))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); self.b.Add(s)
        for ref in [r for r in self.fp if r.startswith("H") and r[1:].isdigit()]:           # screw head and spacer: keep 7 mm diameter clear
            x, y, _ = PLACEMENT[ref]
            n, rr = 24, outline.HOLE_CLEAR_D / 2
            self.keepout("F12B", [(x + rr * math.cos(2 * math.pi * i / n), y + rr * math.sin(2 * math.pi * i / n)) for i in range(n)],
                              name=f"clear_{ref}")
        for name, (x, y) in outline.FIDUCIALS.items():
            fp = pcbnew.FootprintLoad(str(KICAD_FP / "Fiducial.pretty"), "Fiducial_1mm_Mask2mm")
            fp.SetFPID(pcbnew.LIB_ID("Fiducial", "Fiducial_1mm_Mask2mm"))
            fp.SetReference(name); fp.Value().SetVisible(False); fp.Reference().SetVisible(False)
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_BOARD_ONLY)
            fp.SetPosition(V(x, y)); self.b.Add(fp)
        e = 0.5
        full = [(e, e), (w - e, e), (w - e, h - e), (e, h - e)]
        self.zone("GND", "1", full, priority=0, clearance=0.2, min_width=0.2, name="GND_In1")
        self.zone("GND", "F", full, priority=0, clearance=0.2, min_width=0.2, name="GND_F")
        self.zone("GND", "B", full, priority=0, clearance=0.2, min_width=0.2, name="GND_B")
        for net, priority, poly in outline.PLANES_IN2:
            self.zone(net, "2", poly, priority=priority, clearance=0.2, min_width=0.2, name=f"{net}_In2")
        # references: the silkscreen shows only ICs, connectors, fuses, test points (with text_ref); F.Fab carries all of them (${REFERENCE})
        for fp in self.fp.values():
            fp.Reference().SetVisible(False)
        self.b.GetDesignSettings().m_SolderMaskMinWidth = MM(0.13)
