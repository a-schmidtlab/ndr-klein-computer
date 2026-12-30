#!/usr/bin/env python3
"""Generate the schematic: hw/gen/sheet_*.py → <out>/nkc.kicad_sch and its sub-sheets, then run ERC and export the netlist.

    python3 hw/gen/generate.py                    writes to hw/; ERC report and netlist go to out/
    python3 hw/gen/generate.py --out out/gen      separate working directory
    python3 hw/gen/generate.py --only cpu fpga    only these sheets

ERC = electrical rules check: KiCad looks for unconnected pins, shorted outputs, unpowered supply pins and the like.
Run checks/run_checks.py afterwards. Exit code 0 only if every sheet was generated.
"""
from __future__ import annotations

import argparse
import importlib
import json
import shutil
import subprocess
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GEN = Path(__file__).resolve().parent
HW = GEN.parent
ROOT = HW.parent
sys.path.insert(0, str(GEN))

import sch  # noqa: E402

# order = sheet number = number range of the references (power: R101 ..., cpu: R201 ...)
SHEETS = [
    ("sheet_power", "power", "Power supply"),
    ("sheet_cpu", "cpu", "Z80 and level shifters"),
    ("sheet_fpga", "fpga", "FPGA"),
    ("sheet_usb", "usb", "USB to PC: programming and serial"),
    ("sheet_keyboard", "keyboard", "USB keyboard and mouse"),
    ("sheet_video", "video", "HDMI, SD card, audio"),
    ("sheet_ioe", "ioe", "I/O ports 30h and 31h"),
]

TITLE_BLOCK = {"title": "NKC Single-Board Computer", "company": "schmidtlab", "rev": "0.1", "date": "2026-12-30",
              "comment1": "Design, never built", "comment2": "Source: hw/gen/", "comment3": "", "comment4": ""}

FP_LIBS = {"nkc": HW / "lib" / "nkc.pretty"}
KICAD_FP = Path("/usr/share/kicad/footprints")


def footprint_exists(fp: str) -> bool:
    if ":" not in fp:
        return False
    lib, name = fp.split(":", 1)
    folder = FP_LIBS.get(lib, KICAD_FP / f"{lib}.pretty")
    return (folder / f"{name}.kicad_mod").exists()


def load_sheets(only: list[str] | None) -> tuple[list[sch.Sheet], list[str]]:
    sheets, errors = [], []
    for i, (module, name, title) in enumerate(SHEETS, start=1):
        if only and name not in only:
            continue
        try:
            m = importlib.import_module(module)
        except ModuleNotFoundError as e:
            if e.name == module:
                print(f"  {name}: {module}.py does not exist yet - skipped")
                continue
            errors.append(f"{name}: {e}")
            traceback.print_exc()
            continue
        try:
            b = sch.Sheet(name, title, i)
            m.draw(b)
            for t in b.parts:
                t.resolve_pins()
            sheets.append(b)
        except Exception as e:  # a sheet with an error: report it and carry on with the others
            errors.append(f"{name}: {type(e).__name__}: {e}")
            traceback.print_exc()
    return sheets, errors


def project_files(target: Path):
    if target.resolve() == HW.resolve():
        return
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(HW / "nkc.kicad_pro", target / "nkc.kicad_pro")
    for f in ("sym-lib-table", "fp-lib-table"):   # in a working directory ${KIPRJMOD} does not point to hw/
        if (HW / f).exists():
            (target / f).write_text((HW / f).read_text(encoding="utf-8").replace("${KIPRJMOD}", str(HW)), encoding="utf-8")


def kicad(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["kicad-cli", *args], capture_output=True, text=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HW))
    ap.add_argument("--only", nargs="*", help="only these sheets (names such as power, cpu ...)")
    a = ap.parse_args()
    target = Path(a.out)
    if not target.is_absolute():
        target = ROOT / target
    project_files(target)

    sheets, errors = load_sheets(a.only)
    if not sheets:
        print("no sheets generated")
        return 1
    sch.write_schematic(sheets, TITLE_BLOCK, [], target)
    print(f"{len(sheets)} sheets, {sum(len([t for t in b.parts if not t.ref.startswith('#')]) for b in sheets)} parts → {target}")

    missing_fp = sorted({f"{t.ref}: {t.footprint or '(empty)'}" for b in sheets for t in b.parts
                          if not t.ref.startswith(("#", "TP")) and not footprint_exists(t.footprint)})
    if missing_fp:
        print(f"  footprints not found ({len(missing_fp)}): " + "; ".join(missing_fp[:30]))

    sch_file = target / "nkc.kicad_sch"
    r = kicad("sch", "upgrade", "--force", str(sch_file))
    if r.returncode:
        print("kicad-cli sch upgrade:", r.stdout, r.stderr)
        return 1
    # reports never go into hw/: when the target is hw/ they are written to out/ (where checks/run_checks.py looks for them)
    report_dir = ROOT / "out" if target.resolve() == HW.resolve() else target
    report_dir.mkdir(parents=True, exist_ok=True)
    erc = report_dir / "erc.json"
    net = report_dir / "netlist.xml"
    with ThreadPoolExecutor() as ex:
        e = ex.submit(kicad, "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc), str(sch_file))
        r = ex.submit(kicad, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net), str(sch_file)).result()
        e.result()
    if r.returncode:
        print("Netlist:", r.stdout, r.stderr)
        return 1
    violations = [(s["path"], v) for s in json.loads(erc.read_text())["sheets"] for v in s["violations"]]
    print(f"  ERC: {sum(v['severity'] == 'error' for _, v in violations)} errors, "
          f"{sum(v['severity'] == 'warning' for _, v in violations)} warnings")
    for path, v in violations[:60]:
        items = "; ".join(i["description"] for i in v.get("items", [])[:2])
        print(f"    {v['severity']:<7} {path:<14} {v['type']:<28} {items[:110]}")

    ok = not errors
    if errors:
        print("Sheets with errors:\n  " + "\n  ".join(errors))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
