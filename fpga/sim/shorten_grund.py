# SPDX-License-Identifier: GPL-3.0-only
"""Shortens a pause of the Grundprogramm for the simulation: after the copyright line it waits for 100 video frames
(LD B,100 / CALL sync / JP C). That is about 1.7 s in real time, but more than an hour in simulation. Now it is 2 frames.
Usage: shorten_grund.py grund_rom.vhd target.vhd"""
import re
import sys

text = open(sys.argv[1], encoding="latin-1").read()
places = [(m.start(1), int(m[1], 2)) for m in re.finditer(r'D <= "([01]{8})";\s*-- 0x', text)]
values = [v for _, v in places]
hits = [i for i in range(len(values) - 5) if values[i:i + 3] == [0x06, 100, 0xCD] and values[i + 5] == 0xDA]
assert len(hits) == 1, f"wait loop found {len(hits)} times"
at = places[hits[0] + 1][0]
open(sys.argv[2], "w", encoding="latin-1").write(text[:at] + f"{2:08b}" + text[at + 8:])
