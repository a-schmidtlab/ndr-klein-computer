-- SPDX-License-Identifier: GPL-3.0-only
-- Test bench for the whole design: out/fpga/nkc_z80_top.vhd with the Z80 in its socket (z80_board) and the SDRAM.
-- TESTROM = true: test program instead of Flomon, result at port FEh.
-- TESTROM = false: Flomon starts. As soon as it waits for a key, the keys from KEYS are sent over PS/2,
-- each one after the next keyboard poll. The run has passed when the last key is sent and the program polls again.
-- Port accesses of the Z80 to the graphics (60h, 70h-7Fh, A0h/A1h) and keys go to LOG_FILE: time in us, kind, port, value.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use std.env.all;
use work.sim_control.all;

entity tb_system is
  generic (
    CPU_TYPE     : string  := "Z84C0008";
    TIMING       : integer := 1;
    SPEED        : integer := 0;                        -- 0: 4 MHz, 1: 6.67 MHz, 2: 8 MHz
    TESTROM      : boolean := true;
    RESET_BUTTON : boolean := true;                     -- with TESTROM: press the reset button halfway through
    KEYS         : string  := "";                       -- digits only
    PICTURE      : boolean := false;                    -- write one full frame to out/system/screen.ppm at the end
    LIMIT_MS     : integer := 100;                      -- give up after this many ms of simulated time
    LOG_FILE     : string  := "out/system/ports.txt");
end entity;

architecture sim of tb_system is
  signal clk27, button : std_ulogic := '0';
  signal f_clk, f_reset_n, f_int_n, f_wait_n, f_lo_n, f_hi_n, f_dir, f_dn, f_ctl_n : std_ulogic;
  signal f_adr, f_d     : std_logic_vector(7 downto 0);
  signal f_mreq_n, f_iorq_n, f_rd_n, f_wr_n : std_ulogic;
  signal a              : std_logic_vector(15 downto 0);
  signal d              : std_logic_vector(7 downto 0);
  signal m1_n, mreq_n, iorq_n, rd_n, wr_n, halt_n : std_ulogic;
  signal errors, bus_errors, cycles : natural;
  signal high_max, low_max : time;
  signal ps2clk, ps2dat, mouse_clk, mouse_dat : std_logic;
  signal sd_clk, sd_cke, sd_cs, sd_ras, sd_cas, sd_we : std_logic;
  signal c_cs, c_ras, c_cas, c_we : std_logic;
  signal sd_dq          : std_logic_vector(31 downto 0);
  signal sd_a, c_a      : std_logic_vector(10 downto 0);
  signal sd_ba, c_ba    : std_logic_vector(1 downto 0);
  signal sd_dqm, c_dqm  : std_logic_vector(3 downto 0);
  signal bank           : std_logic_vector(7 downto 0) := x"00";
  signal waiting         : boolean := false;             -- the Z80 does nothing but poll the keyboard
  signal iorq_early       : std_ulogic := '1';            -- /IORQ shortly before the end of /RD or /WR
  signal sent       : natural := 0;
  signal finished, test_done, keys_done : boolean := false;
begin
  finished <= test_done or keys_done;
  clk27 <= not clk27 after 18.518 ns;
  -- With the test program the reset button is pressed halfway through; after that it must run again from the start.
  button <= '0', '1' after 1500 us, '0' after 1520 us when TESTROM and RESET_BUTTON else '0';

  dut : entity work.nkc_gowin_top
    generic map (sim_g => TESTROM, use_test_rom_g => TESTROM, z80_speed_g => SPEED)
    port map (
      reset_i => button, refclk_i => clk27,
      z_clk_o => f_clk, z_reset_n_o => f_reset_n, z_int_n_o => f_int_n, z_wait_n_o => f_wait_n,
      z_mreq_n_i => f_mreq_n, z_iorq_n_i => f_iorq_n, z_rd_n_i => f_rd_n, z_wr_n_i => f_wr_n, z_ctl_n_o => f_ctl_n,
      z_adr_i => std_ulogic_vector(f_adr), z_adr_lo_n_o => f_lo_n, z_adr_hi_n_o => f_hi_n,
      z_d_io => f_d, z_d_n_o => f_dn, z_d_dir_o => f_dir,
      RxD_i => '1', TxD_o => open,
      Ps2Clk_io => ps2clk, Ps2Dat_io => ps2dat, Ps2MouseClk_io => mouse_clk, Ps2MouseDat_io => mouse_dat,
      PWM_OUT_o => open, tmds_clk_n => open, tmds_clk_p => open, tmds_d_n => open, tmds_d_p => open,
      SD_SCK_o => open, SD_nCS_o => open, SD_MOSI_o => open, SD_MISO_i => '1',
      SD1_SCK_o => open, SD1_MOSI_o => open, SD1_MISO_i => '1',
      O_sdram_clk => sd_clk, O_sdram_cke => sd_cke, O_sdram_cs_n => sd_cs, O_sdram_cas_n => sd_cas, O_sdram_ras_n => sd_ras,
      O_sdram_wen_n => sd_we, IO_sdram_dq => sd_dq, O_sdram_addr => sd_a, O_sdram_ba => sd_ba, O_sdram_dqm => sd_dqm);

  c_cs <= sd_cs after 1 ns; c_ras <= sd_ras after 1 ns; c_cas <= sd_cas after 1 ns; c_we <= sd_we after 1 ns;
  c_a  <= sd_a after 1 ns;  c_ba <= sd_ba after 1 ns;   c_dqm <= sd_dqm after 1 ns;
  ram : entity work.sdram_chip
    port map (clk => sd_clk, cs_n => c_cs, ras_n => c_ras, cas_n => c_cas, we_n => c_we, a => c_a, ba => c_ba, dqm => c_dqm, dq => sd_dq);

  z80 : entity work.z80_board
    generic map (CPU_TYPE => CPU_TYPE, SPEED => SPEED, TIMING => TIMING)
    port map (
      f_clk => f_clk, f_reset_n => f_reset_n, f_int_n => f_int_n, f_wait_n => f_wait_n,
      f_lo_n => f_lo_n, f_hi_n => f_hi_n, f_dir => f_dir, f_dn => f_dn, f_ctl_n => f_ctl_n,
      f_adr => f_adr, f_d => f_d, f_mreq_n => f_mreq_n, f_iorq_n => f_iorq_n, f_rd_n => f_rd_n, f_wr_n => f_wr_n,
      a_o => a, d_o => d, m1_n_o => m1_n, mreq_n_o => mreq_n, iorq_n_o => iorq_n, rd_n_o => rd_n, wr_n_o => wr_n, halt_n_o => halt_n,
      errors_o => errors, bus_errors_o => bus_errors, cycles_o => cycles, high_max_o => high_max, low_max_o => low_max, hold_min_o => open);

  ps2clk <= 'H'; ps2dat <= 'H'; mouse_clk <= 'H'; mouse_dat <= 'H';

  iorq_early <= transport iorq_n after 20 ns;
  -- log port accesses, detect keyboard polling --------------------
  process (wr_n, rd_n)
    file f           : text open write_mode is LOG_FILE;
    variable l       : line;
    variable port_nr : natural;
    variable polls : natural := 0;
    procedure log_port(kind : string) is
    begin
      write(l, now / 1 us); write(l, kind); write(l, to_hstring(a(7 downto 0)) & " " & to_hstring(to_x01(d))); writeline(f, l);
    end procedure;
  begin
    if f_reset_n = '1' and iorq_early = '0' and rising_edge(wr_n) then
      port_nr  := to_integer(unsigned(a(7 downto 0)));
      if port_nr = 16#C8# then bank <= to_x01(d); end if;
      if port_nr = 16#FE# and TESTROM then
        if to_x01(d) = x"A5" then test_done <= true;
        else report "FAILED test program reports error " & to_hstring(d) severity error; finish(1); end if;
      end if;
      if port_nr = 16#60# or (port_nr >= 16#70# and port_nr < 16#80#) or port_nr = 16#A0# or port_nr = 16#A1# then
        log_port(" W "); polls := 0; waiting <= false;
      end if;
    end if;
    if f_reset_n = '1' and iorq_early = '0' and rising_edge(rd_n) and a(7 downto 0) = x"68" then
      if to_x01(d(7)) = '1' then
        polls := polls + 1;
        if polls = 50 then waiting <= true; end if;
      else
        log_port(" T "); polls := 0; waiting <= false;
      end if;
    end if;
  end process;

  -- keyboard --------------------
  process
    type codes_t is array (0 to 9) of std_logic_vector(7 downto 0);
    constant CODES : codes_t := (x"45", x"16", x"1E", x"26", x"25", x"2E", x"36", x"3D", x"3E", x"46");
    procedure send_bit(b : std_logic) is
    begin
      ps2dat <= b;                            -- drive a strong 1: PS2_Decoder does not recognise the code F0 from 'H'
      wait for 20 us; ps2clk <= '0'; wait for 40 us; ps2clk <= 'Z'; wait for 20 us;
    end procedure;
    procedure send(w : std_logic_vector(7 downto 0)) is
      variable p : std_logic := '1';
    begin
      send_bit('0');
      for i in 0 to 7 loop send_bit(w(i)); p := p xor w(i); end loop;
      send_bit(p); send_bit('1'); ps2dat <= 'Z';
      wait for 200 us;
    end procedure;
    variable z : natural;
  begin
    ps2clk <= 'Z'; ps2dat <= 'Z';
    if not TESTROM then
      for i in KEYS'range loop
        if not waiting then wait until waiting; end if;
        report "waiting for a key at " & integer'image(now / 1 us) & " us, sending " & KEYS(i);
        z := character'pos(KEYS(i)) - character'pos('0');
        sent <= sent + 1;
        send(CODES(z));
        if waiting then wait until not waiting for 2 ms; end if;
        send(x"F0"); send(CODES(z));
      end loop;
      if not waiting then wait until waiting; end if;
      report "waiting for a key at " & integer'image(now / 1 us) & " us";
      keys_done <= true;
    end if;
    wait;
  end process;

  -- clock held --------------------
  -- How much longer the low phase lasts than planned, attributed to the most recent access.
  process (f_clk, f_rd_n, f_wr_n, f_reset_n, finished)
    type kind_t is (ROM_READ, RAM_READ, RAM_WRITE, PORT_ACCESS);
    type values_t is record n, held : natural; total, longest : time; end record;
    type table_t is array (kind_t) of values_t;
    variable w      : table_t := (others => (0, 0, 0 ns, 0 ns));
    variable kind    : kind_t := ROM_READ;
    variable start, low_start, extra : time := 0 ns;
    variable start_cycles : natural := 0;
    variable running : boolean := false;
    function nominal return time is
    begin
      if SPEED = 0 then return 125 ns; else return 75 ns; end if;
    end function;
  begin
    if rising_edge(f_reset_n) then
      start := now; start_cycles := cycles; running := true; w := (others => (0, 0, 0 ns, 0 ns));
    end if;
    if running and (falling_edge(f_rd_n) or falling_edge(f_wr_n)) then
      if iorq_n = '0' then kind := PORT_ACCESS;
      elsif f_wr_n = '0' then kind := RAM_WRITE;
      elsif ((bank(7) or a(15)) = '0' and unsigned(a(14 downto 13)) < 3) or (bank(7) = '1' and bank(3 downto 0) = x"E" and a(15) = '0') then kind := ROM_READ;
      else kind := RAM_READ; end if;
      w(kind).n := w(kind).n + 1;
    end if;
    if falling_edge(f_clk) then low_start := now; end if;
    if rising_edge(f_clk) and running and low_start > start then
      extra := now - low_start - nominal;
      if extra > 1 ns then
        w(kind).held := w(kind).held + 1; w(kind).total := w(kind).total + extra;
        if extra > w(kind).longest then w(kind).longest := extra; end if;
      end if;
    end if;
    if finished'event and finished then
      for i in kind_t loop
        report "clock held " & kind_t'image(i) & ": " & integer'image(w(i).held) & " of " & integer'image(w(i).n)
               & " accesses, total " & integer'image(w(i).total / 1 us) & " us, longest " & integer'image(w(i).longest / 1 ns) & " ns";
      end loop;
      report "mean clock " & integer'image(integer(real(cycles - start_cycles) / real((now - start) / 1 us) * 1.0e3))
             & " kHz over " & integer'image((now - start) / 1 us) & " us, longest phase " & integer'image(high_max / 1 ns)
             & " ns high, " & integer'image(low_max / 1 ns) & " ns low";
    end if;
  end process;

  process
  begin
    if not finished then wait until finished for LIMIT_MS * 1 ms; end if;
    if not finished then
      report "FAILED: not finished after " & integer'image(LIMIT_MS) & " ms, " & integer'image(sent) & " keys sent, address "
             & to_hstring(a) & ", bank " & to_hstring(bank) & ", timing errors " & integer'image(errors) & ", bus conflicts " & integer'image(bus_errors) severity error;
      finish(2);
    end if;
    if PICTURE then
      picture_start <= true;
      wait until picture_done;
    end if;
    wait for 1 us;
    if errors = 0 and bus_errors = 0 then
      report "PASSED " & CPU_TYPE & " speed=" & integer'image(SPEED) & " timing=" & integer'image(TIMING) & " at " & integer'image(now / 1 us) & " us"; finish(0);
    else
      report "FAILED timing errors " & integer'image(errors) & ", bus conflicts " & integer'image(bus_errors) severity error; finish(1);
    end if;
  end process;
end architecture;
