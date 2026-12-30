# SPDX-License-Identifier: GPL-3.0-only
"""Prepares sdram.v (Till Harbaum, GPL-3) for conversion to VHDL with "ghdl synth".
GHDL cannot handle inout ports in Verilog, so the data bus is split into input, output and enable.
Usage: convert_sdram.py sdram.v target.v"""
import sys

text = open(sys.argv[1], encoding="latin-1").read().replace("\r\n", "\n")
for old, new in (
    ("module sdram (", "module sdram_core ("),
    ("inout reg [31:0]  sd_data,", "input [31:0] sd_data, output [31:0] sd_data_out, output sd_data_oe,"),
    ("assign sd_data = (!sd_cs && we_i) ? { sd_data_reg } : 32'bzzzz_zzzz_zzzz_zzzz_zzzz_zzzz_zzzz_zzzz;",
     "assign sd_data_out = sd_data_reg;\nassign sd_data_oe = !sd_cs && we_i;"),
):
    assert text.count(old) == 1, old
    text = text.replace(old, new)
open(sys.argv[2], "w", encoding="latin-1").write(text)
