#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Summarises size and timing from out/fpga/impl/pnr. Exit code 1 if there is an unexpected timing violation.

Known violations, equally large in avg67's unchanged design: the HDMI reset (gwSer0-2/RESET) and the audio clock divider.
"""
import html
import pathlib
import re
import sys

PNR = pathlib.Path(__file__).resolve().parents[1] / "out/fpga/impl/pnr"
KNOWN = re.compile(r"serializer/gwSer[012]/RESET$|^video2hdmi/clk_audio_s0/D$")


def table(text, title):
    a = text.index("<table", text.index(title, text.index("Timing Details") if title.endswith("Paths Table") else 0))
    for row in re.findall(r"<tr.*?</tr>", text[a:text.index("</table>", a)], re.S)[1:]:
        yield [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", cell))).strip()
               for cell in re.findall(r"<t[dh].*?</t[dh]>", row, re.S)]


for line in (PNR / "nkc_z80.rpt.txt").read_text(errors="replace").split("\n"):
    if re.match(r"  (Logic|Register|CLS|I/O Port|BSRAM) ", line):
        print(re.sub(r"\s+", " ", line).strip())
report = (PNR / "nkc_z80_tr_content.html").read_text(errors="replace")
for r in table(report, "Max Frequency Summary"):
    print(f"clock {r[1]}: required {r[2]}, reached {r[3]}")
violations = 0
for kind in ("Setup", "Hold", "Recovery", "Removal"):
    paths = list(table(report, f"{kind} Paths Table"))
    assert paths, kind
    for r in paths:
        if float(r[1]) < 0:
            new = not KNOWN.search(r[3])
            violations += new
            print(f"{kind} {r[1]} ns: {r[3]} ({'NEW' if new else 'known'})")
print(f"{violations} unexpected violations")
sys.exit(violations > 0)
