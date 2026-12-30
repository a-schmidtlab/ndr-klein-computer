"""Generate the project footprints hw/lib/nkc.pretty.

    python3 hw/lib/footprints.py <directory with the EasyEDA export>

Sockets and trimmer come from the JLCPCB/EasyEDA parts library (easyeda2kicad, 29 Dec 2026); here shield pads are renamed
to "SH" and contacts get names. FPGA: KiCad footprint QFN-88 (thermal pad 6.74 mm), pads according to EasyEDA C380550, plus 16 vias in the thermal pad.
Audio jack PJ-320A: contacts matched by position with the KiCad footprint PJ320D (locating holes 7 mm, distances 1.6/-2.4/-5.4 mm).
"""
import re
import shutil
import sys
from pathlib import Path

import pcbnew

TARGET = Path(__file__).resolve().parent / "nkc.pretty"
MODELS_3D = Path(__file__).resolve().parent / "nkc.3dshapes"
KICAD = Path("/usr/share/kicad/footprints")
MM = pcbnew.FromMM

EASY = {  # source: (target name, renamed pads)
    "USB-A-TH_USB-A-F-90": ("USB_A_KH-AF90DIP-112", {"0": "SH"}),      # drill pattern is then taken from the drawing, see usb_a()
    "HDMI-SMD_HDMI-019S": ("HDMI_A_HDMI-019S", {"20": "SH", "21": "SH", "22": "SH", "23": "SH"}),
    "TF-SMD_TF-01A": ("microSD_TF-01A", {"10": "SH", "11": "SH", "12": "SH", "13": "SH"}),
    "AUDIO-TH_XKB_PJ-320A": ("AudioJack_PJ-320A", {"4": "T", "3": "R1", "2": "R2", "5": "S"}),
    "RES-ADJ-TH_3362P": ("Trimpot_3362P", {}),
}


def via(fp, number, x, y):
    p = pcbnew.PAD(fp)
    p.SetNumber(number)
    p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(MM(0.6), MM(0.6)))
    p.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))
    p.SetLayerSet(pcbnew.LSET.AllCuMask())
    p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    fp.Add(p)


def usb_a(fp):
    """Drill pattern from drawing Kinghelm KH-AF90DIP-112: contacts 1.0 mm diameter at ±3.5 and ±1.0, shield 3.0 mm diameter at ±6.62, 2.6 mm in front."""
    x = {"1": -3.5, "2": -1.0, "3": 1.0, "4": 3.5}
    for p in fp.Pads():
        n = p.GetNumber()
        if n == "SH":
            position, drill, pad = (6.62 if p.GetPosition().x > 0 else -6.62, 1.24), 3.0, 4.0
        else:
            position, drill, pad = (x[n], -1.36), 1.0, 1.55
        p.SetPosition(pcbnew.VECTOR2I(MM(position[0]), MM(position[1])))
        p.SetDrillSize(pcbnew.VECTOR2I(MM(drill), MM(drill)))
        p.SetSize(pcbnew.VECTOR2I(MM(pad), MM(pad)))


def main():
    source = Path(sys.argv[1])
    TARGET.mkdir(exist_ok=True)
    MODELS_3D.mkdir(exist_ok=True)
    for q, (name, renames) in EASY.items():
        fp = pcbnew.FootprintLoad(str(source / "e.pretty"), q)
        for p in fp.Pads():
            if p.GetNumber() in renames:
                p.SetNumber(renames[p.GetNumber()])
        for m in fp.Models():
            file = Path(m.m_Filename).with_suffix(".step").name
            if (source / "e.3dshapes" / file).exists():
                shutil.copy(source / "e.3dshapes" / file, MODELS_3D / f"{name}.step")
        if name.startswith("USB_A"):
            usb_a(fp)
        for p in fp.Pads():                       # locating holes without copper; audio jack 1.4 mm according to the XKB drawing
            if not p.GetNumber() and p.GetDrillSizeX():
                d = 1.4 if name.startswith("AudioJack") else pcbnew.ToMM(p.GetDrillSizeX())
                p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
                p.SetDrillSize(pcbnew.VECTOR2I(MM(d), MM(d)))
                p.SetSize(pcbnew.VECTOR2I(MM(d), MM(d)))
                p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
        fp.SetFPID(pcbnew.LIB_ID("nkc", name))
        pcbnew.FootprintSave(str(TARGET), fp)
        # Models() hands out copies, so the portable model path is written into the saved file
        saved = TARGET / f"{name}.kicad_mod"
        saved.write_text(re.sub(r'\(model "[^"]*"', f'(model "${{KIPRJMOD}}/lib/nkc.3dshapes/{name}.step"', saved.read_text(encoding="utf-8")), encoding="utf-8")
    fp = pcbnew.FootprintLoad(str(KICAD / "Package_DFN_QFN.pretty"), "ArtInChip_QFN-88-1EP_10x10mm_P0.4mm_EP6.74x6.74mm")
    for p in list(fp.Pads()):                                 # pads as in JLCPCB/EasyEDA C380550: 0.2 × 0.8 mm (KiCad's 0.3 mm width would leave only 0.1 mm between pads)
        if p.GetNumber() == "89" or not p.GetNumber():
            continue
        x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        horizontal = abs(x) > abs(y)
        p.SetSize(pcbnew.VECTOR2I(MM(0.8), MM(0.2)) if horizontal else pcbnew.VECTOR2I(MM(0.2), MM(0.8)))
        p.SetPosition(pcbnew.VECTOR2I(MM(5.0 if x > 0 else -5.0), MM(y)) if horizontal else pcbnew.VECTOR2I(MM(x), MM(5.0 if y > 0 else -5.0)))
    pitch = 1.6
    for i in range(4):
        for j in range(4):
            via(fp, "89", (i - 1.5) * pitch, (j - 1.5) * pitch)
    fp.SetFPID(pcbnew.LIB_ID("nkc", "QFN-88-1EP_10x10mm_P0.4mm_EP6.74x6.74mm_Vias"))
    pcbnew.FootprintSave(str(TARGET), fp)
    fp = pcbnew.FootprintLoad(str(KICAD / "Package_DFN_QFN.pretty"), "QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm")      # RP2040
    for i in (-1, 1):
        for j in (-1, 1):
            via(fp, "57", i * 0.95, j * 0.95)
    fp.SetFPID(pcbnew.LIB_ID("nkc", "QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm_Vias"))
    pcbnew.FootprintSave(str(TARGET), fp)
    print(sorted(f.name for f in TARGET.glob("*.kicad_mod")))


if __name__ == "__main__":
    main()
