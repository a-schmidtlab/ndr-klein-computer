# SPDX-License-Identifier: GPL-3.0-only
"""Mutation testing: writes copies of the Z80 bus interface, each with one deliberate fault. A good test bench must
notice every one of them; a fault that survives shows a gap in the tests, not in the design.
See docs/lessons/05-can-your-test-fail.md. Usage: mutate.py source.vhd target_folder"""
import pathlib
import sys

# name: (correct text, faulty text). Each correct text must occur exactly once.
FAULTS = {
    "clock_never_held": ("elsif pending = '0' or edge_ok = '1' then", "else"),
    "edge_counted_wrong": ("(z_clk = '1' or since_edge < 2)", "z_clk = '1'"),
    "write_not_awaited": ("state = WRITING or ", ""),
    "settling_time_missing": ("state <= SETTLING;", "state <= DONE;"),
    "write_data_missing": ("              DO_o     <= d_prev;\n", ""),
    "wait_ignored": ("elsif WAIT_n_i = '1' then\n            z_d_o", "else\n            z_d_o"),
    "address_high_byte_wrong": ("A_o(15 downto 8) <= z_adr_i;", "A_o(15 downto 8) <= not z_adr_i;"),
    "address_too_early": ("ADDR_DELAY_c : table_t := (1, 2, 2)", "ADDR_DELAY_c : table_t := (1, 1, 1)"),
    "address_stale": ("if new_cycle = '1' or state = DONE then", "if new_cycle = '1' and new_cycle = '0' then"),
    "both_shifters_on": ("            z_adr_hi_n_o     <= '1';", "            z_adr_hi_n_o     <= '0';"),
    "bus_not_released": ("z_d_dir_o <= drive and not z_rd_n_i;", "z_d_dir_o <= drive;"),
    "foreign_port_answered": ("drive <= own_i;", "drive <= '1';"),
    "interrupt_missing": ("int1  <= INT_n_i;", "int1  <= '1';"),
    "low_phase_too_short": ("(5, 3, 2);\n  constant LOW_c        : table_t := (5, 3, 3);",
                            "(5, 3, 3);\n  constant LOW_c        : table_t := (5, 3, 2);"),
    "clock_stops_in_reset": ("      if clk_count /= 0 then\n", "      if reset_n_i = '0' then null;\n      elsif clk_count /= 0 then\n"),
    "port_read_too_short": ("mreq = '0' and count < IO_CYCLES_g", "mreq = '0' and count < 0"),
}
source = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
target = pathlib.Path(sys.argv[2])
for old in target.glob("mutant_*.vhd"):
    old.unlink()
for name, (right, wrong) in FAULTS.items():
    assert source.count(right) == 1, f"{name}: text found {source.count(right)} times"
    (target / f"mutant_{name}.vhd").write_text(source.replace(right, wrong), encoding="utf-8")
