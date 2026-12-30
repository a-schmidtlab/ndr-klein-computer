#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Converts the text PPM (P3) written by the simulation to PNG, with the Python standard library only.
The simulation records 1056 x 628 points including borders and blanking. The graphics processor draws only on the
upper left 512 x 512 of them (256 lines, each shown twice), so only this part is kept. --all keeps everything.
Usage: ppm2png.py picture.ppm picture.png [--all]"""
import struct
import sys
import zlib

words = open(sys.argv[1]).read().split()
assert words[0] == "P3" and words[3] == "255"
width, height = int(words[1]), int(words[2])
pixels = bytes(map(int, words[4:4 + 3 * width * height]))
assert len(pixels) == 3 * width * height, "picture is not complete"
lines = [pixels[3 * width * y:3 * width * (y + 1)] for y in range(height)]
if "--all" not in sys.argv:
    width, height = 512, 512
    lines = [line[:3 * width] for line in lines[:height]]


def chunk(kind, data):              # a PNG file is a list of chunks: length, type, data, checksum
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


rows = b"".join(b"\0" + line for line in lines)         # 0: no filter
with open(sys.argv[2], "wb") as f:
    f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))
