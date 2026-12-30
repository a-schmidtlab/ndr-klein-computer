# SPDX-License-Identifier: GPL-3.0-only
"""Turns T80a.vhd (from avg67's design) into the Z80 model of the test benches: adds the outputs Write_o, DO_o and TS_o.
Usage: make_z80_model.py T80a.vhd target.vhd"""
import sys

source = open(sys.argv[1], encoding="latin-1").read().replace("\r\n", "\n")
for old, new in (
    ("\t\tBUSAK_n         : out std_logic;\n", "\t\tBUSAK_n         : out std_logic;\n\t\tWrite_o : out std_logic;\n"
     "\t\tDO_o : out std_logic_vector(7 downto 0);\n\t\tTS_o : out std_logic_vector(2 downto 0);\n"),
    ("\tCEN <= '1';\n", "\tCEN <= '1';\n\tWrite_o <= Write; DO_o <= DO; TS_o <= TState;\n"),
):
    assert source.count(old) == 1, old
    source = source.replace(old, new)
open(sys.argv[2], "w", encoding="latin-1").write(source)
