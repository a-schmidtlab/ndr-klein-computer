#!/usr/bin/env python3
"""3D views: python3 hw/scripts/render.py [pcb] [output directory]   (default hw/nkc.kicad_pcb → out/render).

If the 3D model package of KiCad is not installed, the models needed are downloaded once to out/3dmodels."""
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/master/"


def fetch_models(file: Path) -> Path:
    local, store = Path("/usr/share/kicad/3dmodels"), ROOT / "out" / "3dmodels"
    if local.exists() and any(local.iterdir()):
        return local
    text = file.read_text(encoding="utf-8")
    for rel in sorted(set(re.findall(r'\(model "\$\{KICAD\d*_3DMODEL_DIR\}/([^"]+)"', text))):
        for k in [rel] + ([rel[:-5] + ".wrl"] if rel.endswith(".step") else []):
            target = store / k
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with urllib.request.urlopen(URL + urllib.parse.quote(k), timeout=30) as r:
                        target.write_bytes(r.read())
                except Exception:
                    continue
            if k != rel:
                text = text.replace(rel, k)
            break
        else:
            print(f"  3D model missing: {rel}")
    file.write_text(text, encoding="utf-8")
    return store


def opaque_black(file: Path):
    """KiCad draws black solder mask so thin that the copper shines through brown. Real black mask hides it almost completely."""
    file.write_text(file.read_text(encoding="utf-8").replace('(color "Black")', '(color "#0A0B0DF0")'), encoding="utf-8")


source = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "hw/nkc.kicad_pcb").resolve()
target = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "out/render").resolve()
target.mkdir(parents=True, exist_ok=True)
file = target / "render.kicad_pcb"
shutil.copy(source, file)
models = fetch_models(file)
opaque_black(file)
runs = {name: subprocess.Popen(["kicad-cli", "pcb", "render", "-o", str(target / f"board-{name}.png"), "--use-board-stackup-colors", "--quality", "basic", "--background", "opaque",
                                  "-w", "1700", "-h", "1500", "-D", f"KICAD10_3DMODEL_DIR={models}", "-D", f"KIPRJMOD={ROOT / 'hw'}", *args, str(file)],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
          for name, args in (("top", ["--side", "top"]), ("bottom", ["--side", "bottom"]),
                             ("angled", ["--side", "top", "--rotate", "-40,0,25", "--perspective", "--zoom", "0.9"]))}
for name, p in runs.items():
    _, errors = p.communicate()
    print(name, "ok" if p.returncode == 0 else errors[-400:])
