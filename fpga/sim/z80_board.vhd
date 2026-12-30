-- SPDX-License-Identifier: GPL-3.0-only
-- Z80 in its socket with the level shifters, shared by both test benches: the model T80a (from avg67's design) with output
-- delays from the data sheet PS0178, the register at port 30h as on the board, and monitors for setup time, clock timing and bus conflicts.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity z80_board is
  generic (
    CPU_TYPE : string;
    SPEED    : integer;           -- 0: 4 MHz, 1: 6.67 MHz, 2: 8 MHz
    SHIFTER  : time    := 10 ns;  -- delay of the level shifters including pins, per direction; 0.5 ns if TIMING = 0
    TIMING   : integer);          -- 1: maximum values from the data sheet; 0: everything 5 ns (assumed, PS0178 gives no minimum);
                                  -- 2: control signals 5 ns, address and data maximum (harsher than the data sheet allows)
                                  -- 10 to 100: all delays this percentage of the maximum, but at least 5 ns (values in between)
                                  -- Write data vanish as late as allowed for 1 (no. 42), otherwise as early as allowed (no. 35).
  port (
    -- pins of the FPGA
    f_clk, f_reset_n, f_int_n : in  std_ulogic;
    f_wait_n                  : in  std_ulogic := '1';
    f_lo_n, f_hi_n, f_dir     : in  std_ulogic;
    f_dn, f_ctl_n             : in  std_ulogic := '0';   -- enable shifters for data and control
    f_adr                     : out std_logic_vector(7 downto 0);
    f_d                       : inout std_logic_vector(7 downto 0);
    f_mreq_n, f_iorq_n, f_rd_n, f_wr_n : out std_ulogic := '1';
    -- observation at the Z80
    a_o                       : out std_logic_vector(15 downto 0);
    d_o                       : out std_logic_vector(7 downto 0);
    m1_n_o, mreq_n_o, iorq_n_o, rd_n_o, wr_n_o, halt_n_o : out std_ulogic;
    errors_o, bus_errors_o, cycles_o : out natural := 0;
    high_max_o, low_max_o    : out time := 0 ns;        -- longest high and low phase of the Z80 clock, also during reset
    hold_min_o               : out time := 1 ms);       -- shortest hold time at the register of port 30h; 1 ms: never written
end entity;

architecture sim of z80_board is
  type timing_t is record
    a, mreq, rdm, rdio, wrm, wrio, iorq, d, dz, setup_m1, setup, clk_h, clk_l, halt : time;   -- halt: deduction in no. 35
  end record;
  impure function timing_values return timing_t is   -- PS0178 p. 35/36
    variable z : timing_t;
    function scaled(t : time) return time is
    begin
      if t * TIMING / 100 < 5 ns then return 5 ns; else return t * TIMING / 100; end if;
    end function;
  begin
    if    CPU_TYPE = "Z84C0004" then z := (110 ns, 85 ns, 95 ns, 85 ns, 80 ns, 65 ns, 75 ns, 150 ns, 90 ns, 35 ns, 50 ns, 110 ns, 110 ns, 70 ns);
    elsif CPU_TYPE = "Z84C0008" then z := ( 80 ns, 60 ns, 70 ns, 60 ns, 60 ns, 60 ns, 55 ns, 115 ns, 70 ns, 30 ns, 30 ns,  55 ns,  55 ns, 50 ns);
    elsif CPU_TYPE = "Z84C0010" then z := ( 65 ns, 55 ns, 65 ns, 55 ns, 55 ns, 50 ns, 50 ns, 110 ns, 65 ns, 25 ns, 25 ns,  40 ns,  40 ns, 40 ns);
    else                        z := ( 57 ns, 40 ns, 40 ns, 40 ns, 40 ns, 40 ns, 40 ns,  75 ns, 40 ns, 12 ns, 12 ns,  20 ns,  20 ns, 25 ns);
    end if;
    if TIMING = 0 then
      z.a := 5 ns; z.d := 5 ns; z.dz := 5 ns;
    end if;
    if TIMING >= 10 then
      z.a := scaled(z.a); z.d := scaled(z.d); z.dz := scaled(z.dz);
      z.mreq := scaled(z.mreq); z.rdm := scaled(z.rdm); z.rdio := scaled(z.rdio);
      z.wrm := scaled(z.wrm); z.wrio := scaled(z.wrio); z.iorq := scaled(z.iorq);
    elsif TIMING /= 1 then
      z.mreq := 5 ns; z.rdm := 5 ns; z.rdio := 5 ns; z.wrm := 5 ns; z.wrio := 5 ns; z.iorq := 5 ns;
    end if;
    return z;
  end function;
  constant Z : timing_t := timing_values;
  -- Floating input of a shifter: level undefined, yet the output still drives. Modelled as a strong 1 so that conflicts show up.
  function floating_is_1(v : std_logic_vector) return std_logic_vector is
    variable e : std_logic_vector(v'range);
  begin
    for i in v'range loop
      if v(i) = 'Z' then e(i) := '1'; else e(i) := to_x01(v(i)); end if;
    end loop;
    return e;
  end function;
  impure function shifter_delay return time is begin if TIMING /= 0 then return SHIFTER; else return 0.5 ns; end if; end function;
  constant T_SHIFT : time := shifter_delay;           -- delay of a level shifter
  -- Data sheet SN74LVC8T245 p. 11 with 3.3 V on both sides: 0.7 to 6.3 ns, turning around up to 8.8 ns. Rounded up to 10 ns.
  constant T_138        : time := 13 ns;       -- 74AHCT138 in front of the clock input of the 74HCT273 (maximum value for the circuit)
  constant T_SETUP      : time := 25 ns;       -- 74HCT273 at 4.5 V; hold time 0 ns

  impure function data_delay return time is
    variable low_time : time := 125 ns;
  begin
    if SPEED /= 0 then low_time := 75 ns; end if;
    if Z.d > low_time then return Z.d - low_time; else return 0 ns; end if;
  end function;

  signal clk_z, reset_z, int_z, wait_z : std_logic := '0';
  signal a0, a_z        : std_logic_vector(15 downto 0);
  signal d_cpu, d_z     : std_logic_vector(7 downto 0);
  signal d_cpu_out        : std_logic_vector(7 downto 0) := (others => 'Z');
  signal m1_0, mreq0, iorq0, rd0, wr0 : std_logic;
  signal mreq_z, iorq_z, rd_z, wr_z   : std_logic := '1';
  signal halt_n, writing : std_logic;
  signal cpu_data          : std_logic_vector(7 downto 0);
  signal ts             : std_logic_vector(2 downto 0);
  signal ioe            : std_logic_vector(7 downto 0) := x"00";
  signal errors, clock_errors, bus_errors, cycles : natural := 0;
  signal high_max, low_max : time := 0 ns;
  signal low_min, hold_min : time := 1 ms;
  signal write30_n    : std_ulogic := '1';                  -- clock input of the register at port 30h
  signal reg_errors     : natural := 0;
  constant T_NO_EDGE_MAX       : time := 2000 ns;     -- NMOS types Z0840004/06/08: TwCh and TwCl at most 2000 ns (PS0178 p. 38)
begin
  a_o <= a_z; d_o <= d_z; m1_n_o <= m1_0; mreq_n_o <= mreq_z; iorq_n_o <= iorq_z; rd_n_o <= rd_z; wr_n_o <= wr_z; halt_n_o <= halt_n;
  hold_min_o <= hold_min;
  errors_o <= errors + clock_errors + reg_errors; bus_errors_o <= bus_errors; cycles_o <= cycles; high_max_o <= high_max; low_max_o <= low_max;

  -- level shifters --------------------
  clk_z    <= transport f_clk after T_SHIFT;
  reset_z  <= transport f_reset_n after T_SHIFT;
  int_z    <= transport f_int_n after T_SHIFT;
  wait_z   <= transport f_wait_n after T_SHIFT;
  f_mreq_n <= transport to_x01(mreq_z) after T_SHIFT when f_ctl_n = '0' else '1';
  f_iorq_n <= transport to_x01(iorq_z) after T_SHIFT when f_ctl_n = '0' else '1';
  f_rd_n   <= transport to_x01(rd_z) after T_SHIFT when f_ctl_n = '0' else '1';
  f_wr_n   <= transport to_x01(wr_z) after T_SHIFT when f_ctl_n = '0' else '1';
  process (all)
  begin
    if f_lo_n = '0' then f_adr <= transport a_z(7 downto 0) after T_SHIFT; else f_adr <= transport (others => 'Z') after T_SHIFT; end if;
  end process;
  process (all)
  begin
    if f_hi_n = '0' then f_adr <= transport a_z(15 downto 8) after T_SHIFT; else f_adr <= transport (others => 'Z') after T_SHIFT; end if;
  end process;
  process (all)
  begin
    if f_dir = '0' and f_dn = '0' then f_d <= transport to_x01(d_z) after T_SHIFT; else f_d <= transport (others => 'Z') after T_SHIFT; end if;
  end process;
  process (all)
  begin
    if f_dir = '1' and f_dn = '0' then d_z <= transport floating_is_1(f_d) after T_SHIFT; else d_z <= transport (others => 'Z') after T_SHIFT; end if;
  end process;
  d_z <= (others => 'H');                                   -- pull-ups

  -- Z80 with data sheet timing --------------------
  cpu : entity work.T80a
    port map (RESET_n => reset_z, R800_mode => '0', CLK_n => clk_z, WAIT_n => wait_z, INT_n => int_z, NMI_n => '1', BUSRQ_n => '1',
              M1_n => m1_0, MREQ_n => mreq0, IORQ_n => iorq0, RD_n => rd0, WR_n => wr0, RFSH_n => open, HALT_n => halt_n,
              BUSAK_n => open, Write_o => writing, DO_o => cpu_data, TS_o => ts, A => a0, D => d_cpu);
  a_z    <= transport a0 after Z.a;
  mreq_z <= transport mreq0 after Z.mreq;
  iorq_z <= transport iorq0 after Z.iorq;
  rd_z   <= transport rd0 after Z.rdm;     -- the longer of the two values for memory and port
  wr_z   <= transport wr0 after Z.wrm;
  -- The Z80 drives write data after the falling edge of T1 (PS0178 no. 53) and removes them after T1 of the next
  -- cycle (no. 42). The T80 model outputs them only at the start of T2, so the low phase has already passed by then.
  -- After /WR only low phase + TrC - halt is guaranteed (no. 35); here with TrC = 0 and the shortest low phase measured.
  process (cpu_data, writing, ts, wr_z)
  begin
    if TIMING /= 1 and rising_edge(wr_z) then
      d_cpu_out <= transport (others => 'Z') after low_min - Z.halt;
    elsif writing = '1' and (cpu_data'event or writing'event or (ts'event and ts = "010")) then
      d_cpu_out <= transport cpu_data after data_delay;
    elsif writing'event then
      d_cpu_out <= transport (others => 'Z') after Z.dz;
    end if;
  end process;
  d_z   <= d_cpu_out;
  d_cpu <= to_x01(d_z) when writing = '0' else (others => 'Z');

  -- register outside the FPGA (port 30h), directly on the Z80 bus --------------------
  write30_n <= transport '0' after T_138 when wr_z = '0' and iorq_z = '0' and a_z(7 downto 0) = x"30" else '1' after T_138;
  process (write30_n, d_z)
    variable edge_time : time := 0 ns;
    variable measuring  : boolean := false;
  begin
    if measuring and d_z'event then
      measuring := false;
      if now - edge_time < hold_min then hold_min <= now - edge_time; end if;
    end if;
    if rising_edge(write30_n) and reset_z = '1' then
      ioe <= to_x01(d_z); edge_time := now; measuring := true;
      if d_z'last_event < T_SETUP or is_x(to_x01(d_z)) then
        report "Register at port 30h: data not stable at the clock edge at " & time'image(now) severity warning;
        reg_errors <= reg_errors + 1;
      end if;
    end if;
  end process;
  d_z <= ioe after 30 ns when iorq_z = '0' and rd_z = '0' and a_z(7 downto 0) = x"30" else (others => 'Z') after 20 ns;

  -- timing checks at the Z80 --------------------
  process (clk_z)
    variable last_edge : time := 0 ns;
    procedure complain(t : string) is begin
      report t & " at " & time'image(now) severity warning; errors <= errors + 1;
    end procedure;
  begin
    if reset_z = '1' and now > 10 us then
      if rising_edge(clk_z) then
        if now - last_edge < Z.clk_l then complain("Clock low phase too short"); end if;
        if ts = "010" and m1_0 = '0' and rd_z = '0' then
          if d_z'last_event < Z.setup_m1 or is_x(to_x01(d_z)) then complain("Instruction byte not valid in time"); end if;
        end if;
      elsif falling_edge(clk_z) then
        if now - last_edge < Z.clk_h then complain("Clock high phase too short"); end if;
        if ts = "011" and m1_0 = '1' and rd_z = '0' then
          if d_z'last_event < Z.setup or is_x(to_x01(d_z)) then complain("Read data not valid in time"); end if;
        end if;
      end if;
    end if;
    if rising_edge(clk_z) then cycles <= cycles + 1; end if;
    if clk_z'event then
      if last_edge > 0 ns then                              -- before the first edge the FPGA has no clock yet
        if clk_z = '0' and now - last_edge > high_max then high_max <= now - last_edge; end if;
        if clk_z = '1' and now - last_edge > low_max then low_max <= now - last_edge; end if;
        if clk_z = '1' and now - last_edge < low_min then low_min <= now - last_edge; end if;
      end if;
      last_edge := now;
    end if;
  end process;
  process                                                -- also reports a clock that never starts again
  begin
    wait on clk_z;
    loop
      wait on clk_z for T_NO_EDGE_MAX;
      if not clk_z'event then
        report "Clock stopped for more than 2000 ns (limit of NMOS types) at " & time'image(now) severity warning;
        clock_errors <= clock_errors + 1;
        wait on clk_z;
      end if;
    end loop;
  end process;
  process (d_z) begin                                    -- two drivers fighting on the Z80 bus
    if now > 10 us then
      for i in d_z'range loop
        if d_z(i) = 'X' then report "Bus conflict at the Z80 at " & time'image(now) severity warning; bus_errors <= bus_errors + 1; exit; end if;
      end loop;
    end if;
  end process;
  process (f_adr) begin
    if now > 10 us then
      for i in f_adr'range loop
        if f_adr(i) = 'X' and f_lo_n = '0' and f_hi_n = '0' then report "both address shifters enabled" severity failure; end if;
      end loop;
    end if;
  end process;
end architecture;
