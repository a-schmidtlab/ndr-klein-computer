#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Builds the Z80 bus interface into avg67's design (GPL-3, so the result is GPL-3 as well).

Reads the unchanged sources in external/ and writes to out/fpga/:
  nkc_z80_top.vhd   top module with z80_bus_interface instead of the core T80se
  nkc_z80.cst       pin assignment
  nkc_z80.gprj      project file for Gowin EDA; all other files stay in external/
  files.txt         the same list of files for the simulation
Why patch by script instead of copying the file and editing it? The original stays untouched, every change is visible here,
and each text must occur exactly once: if avg67 changes the design, the script stops instead of doing something wrong.
Usage: python3 fpga/integrate.py
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "external/avg67-nkc/tang_nano_20k/NKC_68k16_Z80/VHDL"
TARGET = ROOT / "out/fpga"


def read(path):
    return path.read_text(encoding="latin-1").replace("\r\n", "\n")


def replace(text, old, new):
    assert text.count(old) == 1, f"found {text.count(old)} times: {old[:80]!r}"
    return text.replace(old, new)


def replace_range(text, start, end, new):
    """Replaces everything from start up to, but not including, end. start must be unique, end is the first match after it."""
    assert text.count(start) == 1, f"found {text.count(start)} times: {start[:80]!r}"
    a = text.index(start)
    b = text.index(end, a)
    return text[:a] + new + text[b:]


# --- Top module -----------------------------------------------------------------------------------------------------
HEADER = """--------------------------------------------------------------------------------
-- Changed by fpga/integrate.py: a real Z80 in a socket (z80_bus_interface) instead of T80se. Do not edit by hand.
"""

PORTS = """       -- Z80 in its socket, through level shifters (pins: docs/reference.md)
       --------------------------
       z_clk_o       : out std_ulogic;
       z_reset_n_o   : out std_ulogic;
       z_int_n_o     : out std_ulogic;
       z_wait_n_o    : out std_ulogic;                       -- always 1, the FPGA stops the clock instead
       z_mreq_n_i    : in  std_ulogic;
       z_iorq_n_i    : in  std_ulogic;
       z_rd_n_i      : in  std_ulogic;
       z_wr_n_i      : in  std_ulogic;
       z_ctl_n_o     : out std_ulogic;                       -- enable level shifter for control signals, always 0
       z_adr_i       : in  std_ulogic_vector(7 downto 0);    -- A0-A7 and A8-A15 one after the other
       z_adr_lo_n_o  : out std_ulogic;                       -- enable level shifter A0-A7
       z_adr_hi_n_o  : out std_ulogic;                       -- enable level shifter A8-A15
       z_d_io        : inout std_logic_vector(7 downto 0);
       z_d_n_o       : out std_ulogic;                       -- enable level shifter for data
       z_d_dir_o     : out std_ulogic;                       -- 1: FPGA drives towards the Z80
"""

CONSTANTS = """architecture rtl of nkc_gowin_top is

"""

# Meaning according to Flomon: D7 serial output, D6 serial input, D5 slow step rate, D4 printer output to the screen,
# D3-D0 baud rate (0 = 9600). Without D4, printing waits forever for a Centronics card (port 49h).
DIP_OLD = 'constant dipswitches_c : std_logic_vector(7 downto 0) := X"01";'
DIP_NEW = 'constant dipswitches_c : std_logic_vector(7 downto 0) := X"10"; -- Flomon: 9600 baud, printer output to the screen'

SIGNALS = """      signal DI_CPU,DO_CPU  : std_logic_vector(7 downto 0);
"""

SIGNALS_NEW = """      signal INT_IORQ       : std_ulogic;
      signal own            : std_ulogic;                     -- 1: the FPGA answers this access
      signal z80_run        : std_ulogic;                     -- 0: Z80 in reset
      signal z_a,z_do,z_di  : std_ulogic_vector(7 downto 0);
      signal z_a16          : std_ulogic_vector(15 downto 0);
      signal z_d_out        : std_ulogic_vector(7 downto 0);
      signal z_d_en         : std_ulogic;
   begin
"""

PROCESS = """      process(pixel_clk,reset_n)
      begin
         if reset_n = '0' then
            nRD_d        <= '1';
            nWR_d        <= '1';
            gdp_Rd       <= '0';
            gdp_Wr       <= '0';
            cpu_req_d    <= '0';
            z80_run      <= '0';
         elsif rising_edge(pixel_clk) then
            nWR_d      <= nWR;
            nRD_d      <= nRD;
            gdp_Rd     <= not nRD and nRD_d;
            gdp_Wr     <= not nWR and nWR_d;
            cpu_req_d  <= cpu_req1;
            -- After power-up the FPGA first clears the SDRAM (about 40 ms). The first RAM access would be stuck
            -- that long, and with it the Z80 clock, which NMOS types do not tolerate. So the Z80 waits in reset.
            z80_run    <= reset_n_int_d and not mem_init_reg;
         end if;
      end process;

      Z80: entity work.z80_bus_interface
         generic map (SPEED_g => z80_speed_g)
         port map (
            clk_i        => pixel_clk,
            reset_n_i    => z80_run,
            z_clk_o      => z_clk_o,
            z_reset_n_o  => z_reset_n_o,
            z_int_n_o    => z_int_n_o,
            z_adr_i      => z_adr_i,
            z_adr_lo_n_o => z_adr_lo_n_o,
            z_adr_hi_n_o => z_adr_hi_n_o,
            z_d_i        => z_a,
            z_d_o        => z_d_out,
            z_d_en_o     => z_d_en,
            z_d_dir_o    => z_d_dir_o,
            z_mreq_n_i   => z_mreq_n_i,
            z_iorq_n_i   => z_iorq_n_i,
            z_rd_n_i     => z_rd_n_i,
            z_wr_n_i     => z_wr_n_i,
            MREQ_n_o     => MReq_n,
            IORQ_n_o     => IORq_n,
            RD_n_o       => Rd_n,
            WR_n_o       => Wr_n,
            A_o          => z_a16,
            DO_o         => z_do,
            DI_i         => z_di,
            WAIT_n_i     => wait_n,
            INT_n_i      => nIRQ,
            own_i        => own);

      Cpu_A      <= std_logic_vector(z_a16);
      DO_CPU     <= std_logic_vector(z_do);
      z_di       <= std_ulogic_vector(DI_CPU);
      z_a        <= std_ulogic_vector(z_d_io);
      z_d_io     <= std_logic_vector(z_d_out) when z_d_en='1' else (others => 'Z');
      z_wait_n_o <= '1';
      z_ctl_n_o  <= '0';
      z_d_n_o    <= not reset_n;
      -- Foreign ports (such as 30h/31h) belong to chips on the Z80 bus: the FPGA must not drive there.
      own        <= MREQ or INT_IORQ or bank_reg_en;

"""


def top_module():
    t = read(SOURCE / "vhdl/rtl/nkc_z80_top.vhd")
    assert t.startswith("-" * 80 + "\n")
    t = HEADER + t
    t = replace(t, "use_test_rom_g : boolean := false;\n"
                   "          is_pcb         : boolean := true); -- set to true for \"official\" PCB, false for prototype\n",
                "use_test_rom_g : boolean := false;\n"
                "          z80_speed_g    : natural := 0);    -- Z80 clock: 0 = 4 MHz, 1 = 6.67 MHz, 2 = 8 MHz\n")
    t = replace_range(t, "       -- NKC Bus\n", "--\t   \n", PORTS)
    t = replace(t, "architecture rtl of nkc_gowin_top is\n\n", CONSTANTS)
    t = replace(t, DIP_OLD, DIP_NEW)
    for name in ("BASIC", "EZASS", "GOSI", "GRUND"):
        t, n = re.subn(rf"(constant USE_{name}_c +: boolean :=)false; -- Test feature[^\n]*", r"\1true;  -- bank 14", t)
        assert n == 1, name
    assert len(re.findall(r"constant use_sdio_c +: boolean := true;", t)) == 1      # SDIO at port 20h/21h, not SPI
    assert len(re.findall(r"constant use_spi_c +: boolean := false;", t)) == 1

    t = replace(t, "      constant IO_WAITSTATES_c : natural := 4;\n", "")
    t = replace(t, "      signal logic1         : std_ulogic;\n      signal logic0         : std_ulogic;\n"
                   "      signal reset          : std_ulogic;\n      signal cycle_cnt      : natural range 0 to 4;\n"
                   "      signal CPUEN          : std_ulogic;\n" + SIGNALS, SIGNALS)
    t = replace_range(t, "      signal INT_IORQ       : std_ulogic;\n", "      logic1 <= '1';\n", SIGNALS_NEW)
    t = replace_range(t, "      logic1 <= '1';\n", "   bank_reg_en <= '1' when", PROCESS)
    t = replace(t, "                std_logic_vector(ext_data_reg)           when EXT_IORQ='1' else\n", "")
    t = replace(t, "                     ext_io_wait when EXT_IORQ='1' else\n", "")
    t = replace_range(t, "      nkc_nreset_o <= reset_n;\n", "   end block;\n", "")
    for leftover in ("EXT_IORQ", "nkc_nRD", "nkc_nWR_o", "nkc_ADDR_o", "nkc_nIORQ_o", "nkc_nreset_o", "is_pcb", "CPUEN",
                 "T80se", "nIRQ_i", "driver_DIR ", "ext_io", "ext_d"):
        lines = [z for z in t.split("\n") if leftover in z.split("--")[0]]
        assert not lines, f"{leftover} still present: {lines}"
    return t


# --- Pin assignment -----------------------------------------------------------------------------------------------------
RENAMED = [("nkc_DB", "z_d_io"), ("nkc_ADDR_o", "z_adr_i"), ("nkc_nRD_o", "z_rd_n_i"), ("nkc_nWR_o", "z_wr_n_i"),
             ("nkc_nIORQ_o", "z_iorq_n_i"), ("driver_nEN_o", "z_d_n_o"), ("driver_DIR_o", "z_d_dir_o"),
             ("driver_DIR1_o", "z_adr_lo_n_o"), ("nkc_nreset_o", "z_reset_n_o")]
NEW_PINS = [("z_clk_o", 10, ""), ("z_wait_n_o", 11, ""), ("z_mreq_n_i", 13, " PULL_MODE=UP"),
             ("z_adr_hi_n_o", 32, ""), ("z_ctl_n_o", 79, "")]


def pin_list():
    t = read(SOURCE / "GDP936X/syn_z80/Z80_SOC.cst")
    t = replace(t, 'IO_LOC "nIRQ_i" 17;\nIO_PORT "nIRQ_i" IO_TYPE=LVCMOS33 PULL_MODE=UP;\n',
                'IO_LOC "z_int_n_o" 17;\nIO_PORT "z_int_n_o" IO_TYPE=LVCMOS33;\n')
    for old, new in RENAMED:
        assert re.search(rf'"{old}[\["]', t), old
        t = re.sub(rf'"{old}(?=[\["])', f'"{new}', t)
    # Inputs with pull-ups: while the level shifters are off, address and control pins would float.
    for name in ["z_rd_n_i", "z_wr_n_i", "z_iorq_n_i"] + [f"z_adr_i[{i}]" for i in range(8)]:
        t = replace(t, f'IO_PORT "{name}" IO_TYPE=LVCMOS33;', f'IO_PORT "{name}" IO_TYPE=LVCMOS33 PULL_MODE=UP;')
    t = t.rstrip("\n") + "\n\n// Z80 bus interface, additional pins\n"
    for name, pin, extra in NEW_PINS:
        t += f'IO_LOC "{name}" {pin};\nIO_PORT "{name}" IO_TYPE=LVCMOS33{extra};\n'
    return "// Generated by fpga/integrate.py from Z80_SOC.cst\n" + t


# --- Project file -------------------------------------------------------------------------------------------------
def project():
    folder = SOURCE / "GDP936X/syn_z80/Z80_SOC"
    files = []

    def path(m):
        name, rest = m.group(1), m.group(2)
        if re.search(r"/t80/|\.rao$", name):        # no Z80 core any more; the logic analyser refers to its signals
            return ""
        if name.endswith("Z80_SOC.cst"):
            new = TARGET / "nkc_z80.cst"
        elif name.endswith("nkc_z80_top.vhd"):
            new = TARGET / "nkc_z80_top.vhd"
        else:
            new = (folder / name).resolve()
            assert new.exists(), new
        entries = [ROOT / "fpga/rtl/z80_bus_interface.vhd", new] if name.endswith("nkc_z80_top.vhd") else [new]
        files.extend(entries)
        return "".join(f'        <File path="{relative(e)}"{rest}\n' for e in entries)

    def relative(p):
        return "../../" + p.relative_to(ROOT).as_posix() if TARGET not in p.parents else p.name

    t = read(folder / "Z80_SOC.gprj")
    before = t.count("<File ")
    t = re.sub(r'        <File path="([^"]+)"([^\n]*)\n', path, t)
    assert before == 70 and t.count("<File ") == before - 7 + 1, (before, t.count("<File "))
    return t, files


if __name__ == "__main__":
    TARGET.mkdir(parents=True, exist_ok=True)
    (TARGET / "nkc_z80_top.vhd").write_text(top_module(), encoding="latin-1")
    (TARGET / "nkc_z80.cst").write_text(pin_list(), encoding="latin-1")
    gprj, files = project()
    (TARGET / "nkc_z80.gprj").write_text(gprj, encoding="latin-1")
    (TARGET / "files.txt").write_text("".join(p.relative_to(ROOT).as_posix() + "\n" for p in files), encoding="utf-8")
    print(f"out/fpga: nkc_z80_top.vhd, nkc_z80.cst, nkc_z80.gprj ({len(files)} files)")
