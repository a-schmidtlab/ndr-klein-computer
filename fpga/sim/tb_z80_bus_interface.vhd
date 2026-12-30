-- SPDX-License-Identifier: GPL-3.0-only
-- Test bench for z80_bus_interface alone: Z80 with level shifters (z80_board) and a memory with varying wait time.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;
use std.textio.all;
use std.env.all;

entity tb_z80_bus_interface is
  generic (
    CPU_TYPE   : string  := "Z84C0010";
    SPEED      : integer := 0;           -- 0: 4 MHz, 1: 6.67 MHz, 2: 8 MHz
    TIMING     : integer := 1;           -- see z80_board.vhd
    SHIFTER_NS : integer := 10;          -- delay of the level shifters including pins
    WAIT_MAX   : integer := 40;          -- longest wait time of the memory in cycles of 25 ns
    ROM_FILE   : string  := "out/sim/rom.txt");
end entity;

architecture sim of tb_z80_bus_interface is
  signal clk            : std_ulogic := '0';
  signal reset_n        : std_ulogic := '0';
  -- FPGA pins
  signal f_clk, f_reset_n, f_int_n, f_lo_n, f_hi_n, f_den, f_dir : std_ulogic;
  signal f_adr, f_d     : std_logic_vector(7 downto 0);
  signal f_do           : std_ulogic_vector(7 downto 0);
  signal f_mreq_n, f_iorq_n, f_rd_n, f_wr_n : std_ulogic := '1';
  -- inside
  signal MREQ_n, IORQ_n, RD_n, WR_n, WAIT_n, own : std_ulogic;
  signal A              : std_ulogic_vector(15 downto 0);
  signal DO, DI         : std_ulogic_vector(7 downto 0);
  signal bank           : std_ulogic_vector(7 downto 0) := x"00";
  signal reg79, reg79_out : std_ulogic_vector(7 downto 0) := x"00";
  signal rd_d, rd_pulse  : std_ulogic := '0';
  signal intreq         : std_ulogic := '0';
  signal banked         : std_ulogic;
  signal rom_dout, ram_dout : std_ulogic_vector(7 downto 0) := x"FF";
  signal busy, req_d    : std_ulogic := '0';
  signal ram_sel, rom_sel : std_ulogic;
  signal errors, bus_errors : natural := 0;
  signal finished           : boolean := false;
  signal accesses, cycles : natural := 0;
  signal high_max, low_max, hold_min : time := 0 ns;
  type memory_t is array (natural range <>) of std_ulogic_vector(7 downto 0);
  type memory_p is access memory_t;
  impure function load return memory_t is
    file f : text open read_mode is ROM_FILE;
    variable l : line; variable v : integer; variable i : natural := 0;
    variable r : memory_t(0 to 24575) := (others => x"FF");
  begin
    while not endfile(f) loop
      readline(f, l); read(l, v); r(i) := std_ulogic_vector(to_unsigned(v, 8)); i := i + 1;
    end loop;
    return r;
  end function;
  constant ROM : memory_t(0 to 24575) := load;
begin
  clk     <= not clk after 12.5 ns when not finished else '0';
  -- Reset as in the design: long enough to notice a clock that stops during reset; plus a second reset while running.
  reset_n <= '1' after 5 us, '0' after 40 us, '1' after 45 us;

  dut : entity work.z80_bus_interface
    generic map (SPEED_g => SPEED)
    port map (
      clk_i => clk, reset_n_i => reset_n,
      z_clk_o => f_clk, z_reset_n_o => f_reset_n, z_int_n_o => f_int_n,
      z_adr_i => std_ulogic_vector(f_adr), z_adr_lo_n_o => f_lo_n, z_adr_hi_n_o => f_hi_n,
      z_d_i => std_ulogic_vector(f_d), z_d_o => f_do, z_d_en_o => f_den, z_d_dir_o => f_dir,
      z_mreq_n_i => f_mreq_n, z_iorq_n_i => f_iorq_n, z_rd_n_i => f_rd_n, z_wr_n_i => f_wr_n,
      MREQ_n_o => MREQ_n, IORQ_n_o => IORQ_n, RD_n_o => RD_n, WR_n_o => WR_n,
      A_o => A, DO_o => DO, DI_i => DI, WAIT_n_i => WAIT_n, INT_n_i => not intreq, own_i => own);

  f_d <= std_logic_vector(f_do) when f_den = '1' else (others => 'Z');
  z80 : entity work.z80_board
    generic map (CPU_TYPE => CPU_TYPE, SPEED => SPEED, TIMING => TIMING, SHIFTER => SHIFTER_NS * 1 ns)
    port map (
      f_clk => f_clk, f_reset_n => f_reset_n, f_int_n => f_int_n, f_lo_n => f_lo_n, f_hi_n => f_hi_n, f_dir => f_dir,
      f_adr => f_adr, f_d => f_d, f_mreq_n => f_mreq_n, f_iorq_n => f_iorq_n, f_rd_n => f_rd_n, f_wr_n => f_wr_n,
      a_o => open, d_o => open, m1_n_o => open, mreq_n_o => open, iorq_n_o => open, rd_n_o => open, wr_n_o => open, halt_n_o => open,
      errors_o => errors, bus_errors_o => bus_errors, cycles_o => cycles, high_max_o => high_max, low_max_o => low_max, hold_min_o => hold_min);

  -- the inside of the FPGA, modelled after nkc_z80_top.vhd --------------------
  banked  <= bank(7) or A(15);
  rom_sel <= '1' when MREQ_n = '0' and banked = '0' and unsigned(A(15 downto 13)) < 3 else '0';
  ram_sel <= '1' when MREQ_n = '0' and rom_sel = '0' else '0';
  own   <= '1' when MREQ_n = '0' else
             '1' when IORQ_n = '0' and (A(7 downto 0) = x"C8" or A(7 downto 0) = x"79") else '0';
  DI      <= rom_dout when rom_sel = '1' else ram_dout when ram_sel = '1' else
             bank when A(7 downto 0) = x"C8" else reg79_out when A(7 downto 0) = x"79" else x"FF";
  WAIT_n  <= not (ram_sel and busy);
  process (clk)
    variable ram    : memory_p := new memory_t(0 to 2**20 + 8191);
    variable addr    : natural;
    variable remaining   : natural := 0;
    variable s1, s2 : positive := 7;
    variable r      : real;
    variable wr_d   : std_ulogic := '1';
  begin
    if rising_edge(clk) then
      rom_dout <= ROM(to_integer(unsigned(A)) mod 24576);
      req_d    <= ram_sel;
      -- Reading a peripheral as in the design: a read pulse one cycle after RD_n; only then the data are in the register.
      rd_d <= not RD_n; rd_pulse <= not RD_n and not rd_d;
      if IORQ_n = '0' and rd_pulse = '1' and A(7 downto 0) = x"79" then reg79_out <= reg79; end if;
      if ram_sel = '1' and req_d = '0' then           -- like the SDRAM: busy for 0 to 40 cycles
        uniform(s1, s2, r);
        remaining := integer(floor(r * real(WAIT_MAX + 1)));
        busy <= '1'; accesses <= accesses + 1;
        ram_dout <= (others => 'X');
      elsif busy = '1' then
        if remaining = 0 then
          busy <= '0';
          if banked = '0' then addr := 2**20 + to_integer(unsigned(A(12 downto 0)));
          else addr := to_integer(unsigned(std_ulogic_vector'(bank(3 downto 0) & A))); end if;
          if WR_n = '0' then ram(addr) := DO; end if;
          ram_dout <= ram(addr);
        else remaining := remaining - 1; end if;
      end if;
      if IORQ_n = '0' and WR_n = '0' and wr_d = '1' then
        case A(7 downto 0) is
          when x"C8" => bank   <= DO;
          when x"79" => reg79  <= DO;
          when x"F4" => intreq <= DO(0);
          when x"FE" =>
            if DO = x"A5" and errors = 0 and bus_errors = 0 then
              report "PASSED " & CPU_TYPE & " speed=" & integer'image(SPEED) & " timing=" & integer'image(TIMING)
                     & ", mean clock " & integer'image(cycles * 1000 / (now / 1 us)) & " kHz, longest phase " & integer'image(high_max / 1 ns) & " ns high, " & integer'image(low_max / 1 ns) & " ns low, hold time port 30h " & integer'image(hold_min / 1 ns) & " ns";
              finish(0);
            else
              report "FAILED code " & to_hstring(DO) & ", timing errors " & integer'image(errors) & ", bus conflicts " & integer'image(bus_errors) severity error;
              finish(1);
            end if;
          when others => null;
        end case;
      end if;
      wr_d := WR_n;
    end if;
  end process;

  process begin
    wait for 10 ms;          -- the test program needs at most 2.7 ms
    report "FAILED: no answer from the test program" severity error; finish(2);
  end process;
end architecture;
