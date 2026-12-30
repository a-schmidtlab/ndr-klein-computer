#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Turns the port log of the system simulation into readable text.
The original computer has no text mode: every character is a command to the graphics processor, which draws it. This script
follows position, character size and page of the graphics processor and prints what the commands put on the screen.
Usage: screen_text.py ports.txt [text ...]   Exit code 1 if one of the texts never was on the screen"""
import collections
import sys

x = y = page = 0
size = 0x11
pen = down = True                             # pen False: eraser; down False: nothing is drawn
characters = collections.defaultdict(dict)    # page -> {(y, x): (character, width)}
commands = collections.Counter()
seen = set()


def rows(p):
    found = collections.defaultdict(list)
    for (cy, cx), c in characters[p].items():
        found[cy].append((cx, c))
    for cy in sorted(found, reverse=True):    # the origin is at the bottom left
        columns = {cx // width: c for cx, (c, width) in found[cy]}
        yield "".join(columns.get(i, " ") for i in range(max(columns) + 1)).rstrip()


def show(title):
    print(f"--- {title}")
    for p in sorted(characters):
        text = [r for r in rows(p) if r.strip()]
        seen.update(text)
        if text:
            print(f"Page {p}:")
            print("\n".join("  |" + r for r in text))


for line in open(sys.argv[1]):
    time, kind, port, value = line.split()
    port, value = int(port, 16), int(value, 16)
    if kind == "T":
        show(f"{int(time) / 1000:.1f} ms: key {chr(value & 127)!r} read")
        continue
    if port == 0x60: page = value >> 6
    elif port == 0x71: pen, down = bool(value & 2), bool(value & 1)
    elif port == 0x73: size = value
    elif port == 0x78: x = x & 0xFF | (value & 15) << 8
    elif port == 0x79: x = x & 0xF00 | value
    elif port == 0x7A: y = y & 0xFF | (value & 15) << 8
    elif port == 0x7B: y = y & 0xF00 | value
    elif port == 0x70:
        width = 6 * ((size >> 4) or 16)
        if 0x20 <= value < 0x80:
            commands["character"] += 1
            if not down: pass
            elif pen: characters[page][y, x] = chr(value), width
            else: characters[page].pop((y, x), None)
            x += width
        elif value == 0x0A:                   # block of 5 x 8 pixels, erases with the eraser
            commands["block"] += 1
            if down and not pen: characters[page].pop((y, x), None)
            x += width
        elif value in (4, 6, 7, 12):
            commands["clear screen"] += 1
            characters[page].clear()
            if value != 4 and value != 12: x = y = 0
            if value == 7: size, pen, down = 0x11, False, False      # command 7 resets all registers
        elif value == 0: pen = True
        elif value == 1: pen = False
        elif value == 2: down = True
        elif value == 3: down = False
        elif value == 5: x = y = 0
        else: commands["line" if value >= 0x10 else "other"] += 1
show("End")
print("Commands at port 70h:", dict(commands))
missing = [t for t in sys.argv[2:] if not any(t in s for s in seen)]
for t in missing:
    print(f"NOT FOUND: {t}")
sys.exit(1 if missing else 0)
