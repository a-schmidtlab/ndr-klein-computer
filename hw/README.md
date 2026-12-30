# Hardware: schematic and board

This folder holds a complete computer on a 100 × 100 mm board: a real Z80 in a socket, an FPGA that plays the part of the original NKC cards, HDMI, USB keyboard, SD card, audio and the I/O ports of 1984.

> **This board has never been built.** It passes every automatic check described below, but no check replaces a powered-up prototype. Read it as a worked example, not as a proven product.

![Rendered top view of the board](../docs/figures/board_top.png)

*3D rendering, not a photo. A few sockets and buttons show only their pads because no 3D model was at hand.*

## The idea: the schematic is a program

Nobody drew this schematic with the mouse. Python scripts describe which pin connects to which net, and KiCad files come out:

```
gen/*.py ──► *.kicad_sch ──► netlist ──► layout/*.py ──► nkc.kicad_pcb ──► Gerber files
               (ERC)         (checks)       (DRC)
```

Why go to this trouble?

- **You can read the reasons.** Each sheet script starts with the calculation or datasheet page behind the circuit. A drawing shows a 33 Ω resistor; the script can say why it is there.
- **Changes are visible.** `git diff` on a script shows one changed value, not hundreds of shifted coordinates.
- **Everything can be repeated.** One command rebuilds the board, so nothing depends on a forgotten manual step.

The price: the generated sheets look plainer than hand-drawn ones. Connections run by net name instead of long wires. Two pins carrying the same label are connected.

Open `nkc.kicad_pro` in KiCad to look around. Make changes in the scripts, though; the next run overwrites edits made in KiCad.

## A tour of the seven sheets

| Sheet | Script | What it does | Look out for |
|---|---|---|---|
| 1 `power` | [sheet_power.py](gen/sheet_power.py) | 5 V from USB-C, an electronic fuse, two switching regulators for 3.3 V and 1.0 V | how two resistors set an output voltage |
| 2 `cpu` | [sheet_cpu.py](gen/sheet_cpu.py) | the Z80 and the level shifters between its 5 V world and the 3.3 V FPGA | how 16 address lines share 8 FPGA pins |
| 3 `fpga` | [sheet_fpga.py](gen/sheet_fpga.py) | Gowin GW2AR-18 with flash, 27 MHz oscillator and decoupling | the table `PINS`: every FPGA pin and its net |
| 4 `usb` | [sheet_usb.py](gen/sheet_usb.py) | FT2232H: loads the FPGA over JTAG and provides a serial port | one chip, two independent channels |
| 5 `keyboard` | [sheet_keyboard.py](gen/sheet_keyboard.py) | RP2040 that translates a USB keyboard to PS/2 | how the resistor and capacitors at the crystal were chosen |
| 6 `video` | [sheet_video.py](gen/sheet_video.py) | HDMI, microSD card, speaker and line output | the four differential pairs of HDMI |
| 7 `ioe` | [sheet_ioe.py](gen/sheet_ioe.py) | 16 inputs and 16 outputs at addresses 30h and 31h, like the original IOE card | classic address decoding with two 74AHCT138 |

Good first read: sheet 2, together with its script.

![Z80 and level shifters](../docs/figures/schematic_cpu.png)

Three things to find in this picture:

1. **U202 and U203 have the same outputs**, `F_A0` to `F_A7`. The FPGA enables them one after the other (`F_OE_AL_N`, `F_OE_AH_N`) and so reads 16 address bits through 8 pins. Enabling both at once would short outputs together.
2. **U206 drives the Z80 from 5 V.** The Z80 clock input needs at least Vcc − 0.6 V, and a 3.3 V output cannot reach that.
3. **The inputs A4–A7 of U204 are tied to GND.** Unused CMOS inputs should not float: a level in between makes the input stage draw current and oscillate.

## The four copper layers

| Layer | Content |
|---|---|
| F.Cu (top) | all parts, fast signals, ground in the remaining area |
| In1.Cu | ground, without interruption |
| In2.Cu | +5 V, with islands for +3.3 V and +1.0 V |
| B.Cu (bottom) | remaining signals, ground in the remaining area |

The unbroken ground layer directly below the top is the most important decision here. The return current of a fast signal flows right underneath its track. A gap in the ground forces it into a detour, and that detour radiates and picks up noise. The distance to this layer also sets the impedance of the HDMI tracks (100 Ω differential).

| Top (F.Cu) | Bottom (B.Cu) |
|---|---|
| ![Top copper layer](../docs/figures/layers_f.png) | ![Bottom copper layer](../docs/figures/layers_b.png) |

The routing is shared work. HDMI, USB, the regulators and the FPGA core supply were laid out by hand in [manual_tracks.py](layout/manual_tracks.py). All other nets were routed by our own autorouter, [router.cpp](layout/router.cpp). It lets nets cross at first and makes every contested spot more expensive, round by round, until no crossing is left. FPGA tools route in the same way.

## Colours and logo

The board is made with black solder mask, white silkscreen and gold-plated pads (ENIG). These are the colours of schmidtlab, where this project was designed. They are set in [fab.yaml](../spec/fab.yaml).

The pictures show the edition with the schmidtlab logo. Because a logo is a trademark, the logo files are not in this repository, and `nkc.kicad_pcb` carries none. You can put your own mark in the same places:

```bash
python3 hw/layout/generate_layout.py --use-routing --out out/brand --brand path/to/your/kicad-package
```

The folder must contain a footprint library (`*.pretty`) and may contain a drawing sheet (`*.kicad_wks`). Names and positions of the footprints are listed under `BRAND` in [outline.py](layout/outline.py). A name ending in `_ENIG` means bare, gold-plated copper; the program keeps the ground area out from under it. All tracks stay as they are, and the DRC checks the result like any other board.

## What is where

| Path | Content |
|---|---|
| `gen/sheet_*.py` | the seven sheets, with the reasoning behind each circuit |
| `gen/passives.yaml`, `part_selection.yaml` | parts with order numbers |
| `lib/` | our own symbols and footprints, and the scripts that generate them |
| `layout/placement.py` | the position of every part |
| `layout/manual_tracks.py` | tracks laid out by hand |
| `layout/outline.py` | board outline, supply planes, net classes |
| `layout/power_vias.py` | vias from the supply pads to the inner layers |
| `layout/router.cpp`, `autoroute.py` | the autorouter and its interface to KiCad |
| `layout/routing.txt` | the stored result of the autorouter |
| `scripts/` | bill of materials, production data, 3D views, footprint check |
| `bom.csv` | bill of materials with prices |
| `../checks/` | rules the netlist must obey |
| `../spec/fab.yaml` | what the manufacturer can make, and the values we use |

## Run it yourself

You need **KiCad 10** (we used 10.0.9) with its standard symbol and footprint libraries. The scripts expect these in `/usr/share/kicad`, where Linux packages put them. On other systems, change the paths at the top of `gen/generate.py`, `gen/sch.py` and `layout/board.py`.

Use the Python that ships with KiCad, because it contains the module `pcbnew`. On most Linux systems that is simply `python3`; on Windows, start the "KiCad Command Prompt". The scripts also need the package PyYAML, and `kicad-cli` must be in the search path. The autorouter additionally needs `g++`.

Run all commands from the top folder of the repository. `tools/fetch_external.sh` must have run once, because the checks compare our FPGA pins with the original project.

```bash
# 1. Schematic: write the sheets, run the electrical rules check (ERC), export the netlist
python3 hw/gen/generate.py

# 2. Check the netlist, then check the checks
python3 checks/run_checks.py
python3 checks/run_checks.py --mutate

# 3. Board: overlaps and net lengths, then build it with the stored routing and run the DRC
python3 hw/layout/placement_check.py
python3 hw/layout/generate_layout.py --use-routing

# 4. What happens when a live USB cable is plugged in? (needs the Python package numpy; see O13 in docs/open-points.md)
python3 checks/usb_hotplug.py

# 5. Look at it: 3D views in out/render
python3 hw/scripts/render.py

# 6. Bill of materials, then Gerber files, drill files and placement list in out/fabrication
python3 hw/scripts/bom.py
python3 hw/scripts/fabrication.py
```

Good to know:

- Step 3 writes to `out/layout`. Add `--release` to replace `hw/nkc.kicad_pcb`.
- After moving parts, the stored routing no longer fits. `generate_layout.py --route` routes again; that takes about half an hour.
- `bom.py` rewrites `hw/bom.csv`. The prices come from a local cache that is not in Git, so run `bom.py --prices` first; it looks them up in a public parts search, at most 40 per call.
- `fabrication.py` refuses to write anything while the DRC reports an error.

### What you should see

| Check | Result |
|---|---|
| ERC | 0 errors, 4 warnings (the grounded inputs of U204, intended) |
| `run_checks.py` | 17 of 17 checks passed, 271 components, 322 nets |
| `run_checks.py --mutate` | 26 of 26 injected faults found |
| DRC | 0 errors, 0 unconnected nets, 0 differences from the schematic; 16 warnings about silkscreen |
| `usb_hotplug.py` | at most 5.68 V on the 5 V rail, 0 of 972 combinations above 6.0 V |
| `fabrication.py` | 246 parts with a position, 69 line items |

`--mutate` deserves a closer look. It swaps two wires, removes a pull-up or deletes a capacitor, and expects the right rule to complain. A check that never fails proves nothing.

`bom.csv` has 66 line items and `fabrication.py` counts 69, because the assembly list keeps parts with the same order number but different labels apart.

## Not in this repository

- `out/`: everything the scripts can produce again.
- `lib/nkc.3dshapes/`: 3D models from the EasyEDA parts library. The board works without them; those parts simply look bare in the 3D view. To get them, export the parts with `easyeda2kicad` and run `lib/footprints.py` on the result.
- `external/`: other people's projects, fetched by `tools/fetch_external.sh`.

## Try this

Run `generate.py` and `run_checks.py` after each change, and undo it with `git restore hw` afterwards.

1. The 3.3 V regulator in `gen/sheet_power.py` uses a 68k resistor. Calculate the voltage you would get with 10k, then make the change. What does the rule "Voltages" report?
2. Swap `F_A0` and `F_A1` in the table `PINS` of `gen/sheet_fpga.py`. Which rule fails, and what would have happened on a real board?
3. Work out from `gen/sheet_ioe.py` which levels on A0–A7 select port 30h. Then compare with the check named "Decoding" in `checks/net_rules.py`.
