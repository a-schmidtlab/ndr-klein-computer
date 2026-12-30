#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Draws docs/figures/block_diagram.svg and .png. Usage: python3 docs/figures/block_diagram.py (needs rsvg-convert)"""
import pathlib
import subprocess
from html import escape

B, H = 1700, 975
F5, F3, FF, FEXT = "#fff3df", "#e6f1fb", "#cfe3f7", "#fff"
RED, BLUE, GREEN, GREY, PURPLE = "#b5480f", "#1f5f9e", "#2f7d32", "#444", "#7a3e9d"
o = []


def text(x, y, s, g=14, f="#222", a="start", bold=False):
    w = ' font-weight="bold"' if bold else ""
    o.append(f'<text x="{x}" y="{y}" font-size="{g}" fill="{f}" text-anchor="{a}"{w}>{escape(s)}</text>')


def box(x, y, b, h, title, lines=(), fill_="#fff", border=GREY, g=12.5, gt=15):
    o.append(f'<rect x="{x}" y="{y}" width="{b}" height="{h}" rx="7" fill="{fill_}" stroke="{border}" stroke-width="2"/>')
    text(x + b / 2, y + 21, title, gt, a="middle", bold=True)
    for i, z in enumerate(lines):
        text(x + b / 2, y + 40 + i * (g + 5), z, g, a="middle")


def line(pkt, colour=GREY, thick=2, end=True, start=False):
    p = " ".join(f"{x},{y}" for x, y in pkt)
    m = (f' marker-end="url(#p{colour[1:]})"' if end else "") + (f' marker-start="url(#p{colour[1:]})"' if start else "")
    o.append(f'<polyline points="{p}" fill="none" stroke="{colour}" stroke-width="{thick}"{m}/>')


def dot(x, y, colour):
    o.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{colour}"/>')


# ---- Voltage domains -------------------------------------------------------
o.append(f'<rect x="25" y="65" width="645" height="845" rx="12" fill="{F5}"/>')
o.append(f'<rect x="670" y="65" width="1022" height="845" rx="12" fill="{F3}"/>')
text(40, 90, "5 V domain", 16, RED, bold=True)
text(1660, 90, "3.3 V domain", 16, BLUE, "end", True)
text(25, 42, "NKC single-board computer: block diagram", 23, bold=True)

# ---- CPU, buses, level shifters ------------------------------------------------
box(60, 130, 230, 440, "CPU Z80", ["DIP-40, in a socket"], border=RED)
for i, z in enumerate(["4 MHz: any type", "Z84C00, Z80A, UA880D", "", "6.67 MHz: Z84C0008", "8 MHz: Z84C0010, Z84C0020"]):
    text(175, 300 + i * 19, z, 13, a="middle")

def shifter(y, a, b):
    o.append(f'<rect x="580" y="{y-26}" width="180" height="52" rx="6" fill="#fff" stroke="{GREY}" stroke-width="2"/>')
    text(670, y - 4, a, 13.5, a="middle", bold=True)
    text(670, y + 14, b, 12, a="middle")

for y, f, t, dat in ((180, RED, "Address A0–A7", 0), (245, RED, "Address A8–A15", 0), (330, GREEN, "Data D0–D7", 1), (415, BLUE, "Control", 0)):
    line([(294 if dat else 290, y), (572, y)], f, 6, True, bool(dat))
    text(300, y - 9, t, 14, f, bold=True)
line([(760, 180), (800, 180), (800, 245), (760, 245)], RED, 6, False)
line([(800, 212), (872, 212)], RED, 6)
text(808, 200, "8 pins", 13, RED)
line([(768, 330), (872, 330)], GREEN, 6, True, True)
line([(760, 415), (872, 415)], BLUE, 6)
line([(880, 500), (768, 500)], PURPLE, 4)
line([(580, 500), (298, 500)], PURPLE, 4)
text(300, 491, "CLK /RESET /WAIT /INT", 13, PURPLE, bold=True)
shifter(180, "Shifter A0–A7", "74LVC245")
shifter(245, "Shifter A8–A15", "74LVC245")
shifter(330, "Shifter D0–D7", "74LVC8T245")
shifter(415, "Shifter control", "74LVC245")
shifter(500, "5 V driver", "74AHCT125")

# ---- I/O and power ------------------------------------------------------
box(320, 640, 230, 100, "I/O like the IOE card", ["ports 30h and 31h", "2 × 8 inputs, 2 × 8 outputs", "74HCT logic"])
for x, y, f in ((475, 180, RED), (508, 330, GREEN), (541, 415, BLUE)):
    dot(x, y, f)
    line([(x, y), (x, 636)], f, 3)
box(320, 800, 230, 62, "Pin header 2 × 20", ["for your experiments"], "#e5f3e3", GREEN)
line([(435, 744), (435, 796)], GREY, 2, True, True)
box(60, 640, 220, 160, "Power supply", ["5 V from USB-C, e-fuse", "3.3 V converter (TLV62569)", "1.0 V converter (TLV62569)", "power LED", "test points"])

# ---- FPGA --------------------------------------------------------------------
box(880, 110, 390, 750, "FPGA GW2AR-18 (as on Tang Nano 20K)", ["pin assignment from avg67 (Z80_SOC.cst)"], FF, BLUE)


def inner(x, y, h, title, lines, new=False):
    o.append(f'<rect x="{x}" y="{y}" width="172" height="{h}" rx="5" fill="#fff" stroke="{PURPLE if new else BLUE}" stroke-width="{2 if new else 1}"/>')
    text(x + 86, y + 19, title, 13.5, a="middle", bold=True)
    for i, z in enumerate(lines):
        text(x + 86, y + 36 + i * 16, z, 12, a="middle")


inner(893, 180, 350, "Z80 bus interface", ["reads A0–A7 and A8–A15", "one after the other,", "serves memory and ports,", "holds the clock when", "data are late"], True)
inner(893, 550, 60, "RAM 1 MB", ["SDRAM inside the FPGA"])
inner(893, 620, 92, "ROM", ["Flomon, ZEAT,", "Grundprogramm, GOSI,", "BASIC, EZASS"])
inner(893, 722, 45, "Bank register", ["port C8h"])
inner(893, 777, 62, "Clock and reset", ["Z80 clock", "4 / 6.67 / 8 MHz"])
functions = [(170, "Graphics (GDP)", "70–7Fh, 60h, A0h"), (240, "SD card", "20/21h"), (310, "Serial, timer", "F0–F3h, F4–F7h"),
         (470, "Keyboard, mouse", "68h/69h, 88–8Fh"), (610, "Sound (AY)", "50/51h")]
for y, a, b in functions:
    inner(1085, y, 46, a, [b])
inner(1085, 390, 46, "Configuration", ["loaded at power-up"])

# ---- Chips and sockets on the right --------------------------------------------
def chip(y, a, b):
    o.append(f'<rect x="1320" y="{y}" width="150" height="46" rx="5" fill="#fff" stroke="{GREY}" stroke-width="2"/>')
    text(1395, y + 19, a, 13.5, a="middle", bold=True)
    text(1395, y + 36, b, 12, a="middle")


def socket(y, a, b):
    o.append(f'<rect x="1515" y="{y}" width="150" height="46" rx="5" fill="#e5f3e3" stroke="{GREEN}" stroke-width="2"/>')
    text(1590, y + 19, a, 13.5, a="middle", bold=True)
    text(1590, y + 36, b, 12, a="middle")


socket(170, "HDMI", "Monitor")
line([(1257, 193), (1511, 193)])
socket(240, "microSD", "CP/M, programs")
line([(1261, 263), (1511, 263)], start=True)
chip(310, "FT2232HL", "USB serial + JTAG")
socket(310, "USB-C", "power, PC")
line([(1261, 333), (1316, 333)], start=True)
line([(1474, 333), (1511, 333)], start=True)
chip(390, "SPI flash", "W25Q64, 8 MB")
line([(1316, 413), (1261, 413)])
chip(470, "RP2040", "USB → PS/2")
socket(470, "USB-A", "Keyboard, mouse")
line([(1261, 493), (1316, 493)], start=True)
line([(1511, 493), (1474, 493)])
socket(540, "PS/2 header", "spare, protected")
dot(1293, 493, GREY)
line([(1293, 493), (1293, 563), (1511, 563)])
chip(610, "PAM8302", "amplifier")
socket(610, "Speaker", "2 pins")
line([(1257, 633), (1316, 633)])
line([(1470, 633), (1511, 633)])
socket(680, "Audio jack", "line out")
dot(1293, 633, GREY)
line([(1293, 633), (1293, 703), (1511, 703)])
chip(770, "Oscillator", "27 MHz")
line([(1320, 793), (1274, 793)])
socket(770, "Reset button", "")
line([(1590, 816), (1590, 838), (1274, 838)])
# 5 V from USB-C to the power supply
line([(1665, 333), (1685, 333), (1685, 888), (170, 888), (170, 804)], RED, 3)
text(900, 880, "+5 V", 14, RED, bold=True)

# ---- Legend -----------------------------------------------------------------
y = 945
for x, f, d, t in ((40, RED, 6, "Address"), (215, GREEN, 6, "Data"), (335, BLUE, 6, "Control: /MREQ /IORQ /RD /WR"), (680, PURPLE, 4, "from FPGA to Z80"), (880, GREY, 2, "single lines")):
    line([(x, y), (x + 40, y)], f, d, False)
    text(x + 50, y + 5, t)
o.append(f'<rect x="1065" y="{y-10}" width="26" height="20" rx="3" fill="#e5f3e3" stroke="{GREEN}" stroke-width="2"/>')
text(1100, y + 5, "socket or connector")
o.append(f'<rect x="1290" y="{y-10}" width="26" height="20" rx="3" fill="#fff" stroke="{PURPLE}" stroke-width="2"/>')
text(1325, y + 5, "written here; rest of the FPGA by avg67")
colours = {RED, BLUE, GREEN, GREY, PURPLE}
defs = "".join(f'<marker id="p{f[1:]}" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="11" markerHeight="11" '
               f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{f}"/></marker>' for f in sorted(colours))
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{B}" height="{H}" viewBox="0 0 {B} {H}" font-family="DejaVu Sans, Arial, sans-serif">'
       f'<defs>{defs}</defs><rect width="100%" height="100%" fill="#fff"/>{"".join(o)}</svg>')
target = pathlib.Path(__file__).with_name("block_diagram.svg")
target.write_text(svg, encoding="utf-8")
subprocess.run(["rsvg-convert", "-o", str(target.with_suffix(".png")), str(target)], check=True)
