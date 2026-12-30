-- SPDX-License-Identifier: GPL-3.0-only
-- Simple simulation models for everything in avg67's design that GHDL cannot process.
-- sim_control      signals between test bench and models
-- video2hdmi       replaces HDMI with its PLL and clock divider: supplies 40 MHz, writes one frame as a PPM file on request
-- pll_80m          80 MHz and 40 MHz with fixed phase
-- sdram            wrapper around the controller sdram_core, converted from sdram.v
-- sdram_chip       the SDRAM inside the GW2AR-18 package (4 x 2048 x 256 x 32 bit, CL 2)
-- dual_video_fifo, ps2_fifo   rebuilt from the settings in the ipc files (the originals are encrypted)
-- jt49_bus         registers only, no sound
-- gdp_screen_dumper   empty; avg67's own simulation uses it to write every frame as a BMP
-- test_rom         1 KByte from out/system/test.txt instead of Flomon (only with sim_g = true)

package sim_control is
  signal picture_start  : boolean := false;     -- test bench: write the next complete frame
  signal picture_done : boolean := false;
end package;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use work.sim_control.all;

entity video2hdmi is
  port (
    clk        : in  std_ulogic;
    clk_40     : out std_ulogic;
    pll_lock   : out std_ulogic;
    vreset     : in  std_ulogic;
    vvmode     : in  std_logic_vector(1 downto 0);
    vwide      : in  std_logic;
    r, g, b    : in  std_ulogic_vector(7 downto 0);
    audio0, audio1 : in std_logic_vector(15 downto 0);
    tmds_clk_n, tmds_clk_p : out std_logic;
    tmds_d_n, tmds_d_p     : out std_logic_vector(2 downto 0));
end entity;

architecture sim of video2hdmi is
  constant WIDTH : natural := 1056;          -- cycles per line and lines per frame according to gdp_video.vhd
  constant HEIGHT  : natural := 628;
  signal clk_40m, lock : std_ulogic := '0';
begin
  clk_40m <= not clk_40m after 12.5 ns;
  lock <= '1' after 2 us;
  clk_40 <= clk_40m; pll_lock <= lock;
  tmds_clk_n <= '1'; tmds_clk_p <= '0'; tmds_d_n <= "111"; tmds_d_p <= "000";
  -- Count pixels from vreset onwards; vreset comes only once, after that the picture runs in a fixed raster.
  process (clk_40m)
    variable x, y    : natural := 0;
    variable running, capturing : boolean := false;
    file f           : text;
    variable l       : line;
    impure function value(v : std_ulogic_vector) return string is
    begin
      if is_x(v) then return "255 0 255 "; else return integer'image(to_integer(unsigned(v))) & " "; end if;
    end function;
  begin
    if rising_edge(clk_40m) then
      if vreset = '1' then
        x := 0; y := 0; running := true;
      elsif running then
        if x = WIDTH - 1 then
          x := 0;
          if y = HEIGHT - 1 then y := 0; else y := y + 1; end if;
        else
          x := x + 1;
        end if;
      end if;
      if running and x = 0 and y = 0 then
        if capturing then
          file_close(f); capturing := false; picture_done <= true;
        elsif picture_start and not picture_done then
          file_open(f, "out/system/screen.ppm", write_mode); capturing := true;
          write(l, string'("P3 1056 628 255")); writeline(f, l);
        end if;
      end if;
      if capturing then
        if is_x(r & g & b) then write(l, string'("255 0 255"));
        else write(l, value(r) & value(g) & value(b)); end if;
        writeline(f, l);
      end if;
    end if;
  end process;
end architecture;

library ieee;
use ieee.std_logic_1164.all;

entity pll_80m is
  port (
    reset, clkin          : in  std_ulogic;
    clkout, clkoutd, lock : out std_ulogic := '0');
end entity;

architecture sim of pll_80m is
begin
  process
  begin
    wait until clkin'event and reset = '0';
    clkout  <= '1', '0' after 6.25 ns;
    clkoutd <= clkin;                        -- both clocks in the same simulation step, otherwise there are races
  end process;
  lock <= '0' when reset /= '0' else '1' after 1 us;
end architecture;

library ieee;
use ieee.std_logic_1164.all;

entity sdram is
  port (
    clk_i, reset_n_i  : in  std_ulogic;
    ready_o           : out std_logic;
    refresh_i         : in  std_logic;
    din               : in  std_ulogic_vector(31 downto 0);
    dout              : out std_logic_vector(31 downto 0);
    dout_valid_o, dout_valid_tgl_o, cmd_ready_o : out std_logic;
    addr_i            : in  std_logic_vector(20 downto 0);
    ds_i              : in  std_ulogic_vector(3 downto 0);
    cs_i, we_i        : in  std_ulogic;
    read_burst_i      : in  std_logic;
    sd_clk, sd_cke    : out std_logic;
    sd_data           : inout std_logic_vector(31 downto 0);
    sd_addr           : out std_logic_vector(12 downto 0);
    sd_dqm            : out std_logic_vector(3 downto 0);
    sd_ba             : out std_logic_vector(1 downto 0);
    sd_cs, sd_we, sd_ras, sd_cas : out std_logic);
end entity;

architecture sim of sdram is
  signal dq_out : std_logic_vector(31 downto 0);
  signal oe  : std_logic;
begin
  core : entity work.sdram_core
    port map (
      clk_i => clk_i, reset_n_i => reset_n_i, refresh_i => refresh_i, din => std_logic_vector(din), addr_i => addr_i, ds_i => std_logic_vector(ds_i),
      cs_i => cs_i, we_i => we_i, read_burst_i => read_burst_i, sd_data => sd_data, ready_o => ready_o, dout => dout,
      dout_valid_o => dout_valid_o, dout_valid_tgl_o => dout_valid_tgl_o, cmd_ready_o => cmd_ready_o,
      sd_clk => sd_clk, sd_cke => sd_cke, sd_data_out => dq_out, sd_data_oe => oe, sd_addr => sd_addr, sd_dqm => sd_dqm,
      sd_ba => sd_ba, sd_cs => sd_cs, sd_we => sd_we, sd_ras => sd_ras, sd_cas => sd_cas);
  sd_data <= dq_out when oe = '1' else (others => 'Z');
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity sdram_chip is
  port (
    clk, cs_n, ras_n, cas_n, we_n : in std_logic;
    a   : in    std_logic_vector(10 downto 0);
    ba  : in    std_logic_vector(1 downto 0);
    dqm : in    std_logic_vector(3 downto 0);
    dq  : inout std_logic_vector(31 downto 0));
end entity;

architecture sim of sdram_chip is
  subtype word_t is std_logic_vector(31 downto 0);
  type memory_t is array (natural range <>) of word_t;
  type memory_p is access memory_t;
begin
  process (clk)
    variable ram    : memory_p := new memory_t(0 to 2**21 - 1);
    type rows_t is array (0 to 3) of natural;
    variable row  : rows_t := (others => 0);
    variable addr    : natural;
    variable q0, q1 : word_t;
    variable v0, v1 : boolean := false;
    variable initialised : boolean := false;
    variable bank   : natural range 0 to 3;
  begin
    if not initialised then       -- The FPGA clears the first 2 MByte after power-up; the rest holds arbitrary values.
      for i in ram'range loop
        if i < 2**19 then ram(i) := (others => '0'); else ram(i) := x"A5C396E1"; end if;
      end loop;
      initialised := true;
    end if;
    if rising_edge(clk) then
      v1 := v0; q1 := q0; v0 := false;
      if cs_n = '0' then
        bank := to_integer(unsigned(ba));
        addr  := (bank * 2048 + row(bank)) * 256 + to_integer(unsigned(a(7 downto 0)));
        if ras_n = '0' and cas_n = '1' and we_n = '1' then           -- open a row
          row(bank) := to_integer(unsigned(a));
        elsif ras_n = '1' and cas_n = '0' and we_n = '1' then        -- read
          q0 := ram(addr); v0 := true;
        elsif ras_n = '1' and cas_n = '0' and we_n = '0' then        -- write
          for i in 0 to 3 loop
            if dqm(i) = '0' then ram(addr)(8 * i + 7 downto 8 * i) := dq(8 * i + 7 downto 8 * i); end if;
          end loop;
        end if;
      end if;
      -- CAS latency 2: data are there 5.4 ns after the next edge and until 2.5 ns after the one after that.
      if v1 then dq <= transport (others => 'X') after 2.5 ns, q1 after 5.4 ns;
      else dq <= transport (others => 'Z') after 2.5 ns; end if;
    end if;
  end process;
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity dual_video_fifo is                       -- 32 x 32 bit, data are available without a read command
  port (
    Data : in std_logic_vector(31 downto 0);
    WrReset, RdReset, WrClk, RdClk, WrEn, RdEn : in std_logic;
    AlmostEmptyTh : in std_logic_vector(4 downto 0);
    Almost_Empty, Empty, Full : out std_logic;
    Q : out std_logic_vector(31 downto 0));
end entity;

architecture sim of dual_video_fifo is
  type memory_t is array (0 to 31) of std_logic_vector(31 downto 0);
  signal memory   : memory_t;
  signal wp, wp1, wp2, rp : unsigned(5 downto 0) := (others => '0');
  signal level      : unsigned(5 downto 0);
begin
  process (WrClk, WrReset) begin
    if WrReset = '1' then wp <= (others => '0');
    elsif rising_edge(WrClk) then
      if WrEn = '1' and wp - rp /= 32 then
        memory(to_integer(wp(4 downto 0))) <= Data; wp <= wp + 1;
      end if;
    end if;
  end process;
  process (RdClk, RdReset) begin
    if RdReset = '1' then rp <= (others => '0'); wp1 <= (others => '0'); wp2 <= (others => '0');
    elsif rising_edge(RdClk) then
      wp1 <= wp; wp2 <= wp1;                    -- pointers cross into the read clock domain through two stages
      if RdEn = '1' and level /= 0 then rp <= rp + 1; end if;
    end if;
  end process;
  level        <= wp2 - rp;
  Empty        <= '1' when level = 0 else '0';
  Almost_Empty <= '1' when level <= unsigned(AlmostEmptyTh) else '0';
  Full         <= '1' when wp - rp = 32 else '0';
  Q            <= memory(to_integer(rp(4 downto 0)));
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity ps2_fifo is                              -- 8 x 7 bit, data one cycle after RdEn
  port (
    Data : in std_logic_vector(6 downto 0);
    Clk, WrEn, RdEn, Reset : in std_logic;
    Q : out std_logic_vector(6 downto 0);
    Empty, Full : out std_logic);
end entity;

architecture sim of ps2_fifo is
  type memory_t is array (0 to 7) of std_logic_vector(6 downto 0);
  signal memory : memory_t;
  signal wp, rp   : unsigned(3 downto 0) := (others => '0');
begin
  process (Clk, Reset) begin
    if Reset = '1' then wp <= (others => '0'); rp <= (others => '0'); Q <= (others => '0');
    elsif rising_edge(Clk) then
      if WrEn = '1' and wp - rp /= 8 then memory(to_integer(wp(2 downto 0))) <= Data; wp <= wp + 1; end if;
      if RdEn = '1' and wp /= rp then Q <= memory(to_integer(rp(2 downto 0))); rp <= rp + 1; end if;
    end if;
  end process;
  Empty <= '1' when wp = rp else '0';
  Full  <= '1' when wp - rp = 8 else '0';
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity jt49_bus is
  port (
    rst_n, clk, clk_en, bdir, bc1 : in std_ulogic;
    din      : in  std_ulogic_vector(7 downto 0);
    sel      : in  std_ulogic;
    dout     : out std_ulogic_vector(7 downto 0);
    sound    : out std_ulogic_vector(9 downto 0);
    IOA_in   : in  std_ulogic_vector(7 downto 0);
    IOA_out  : out std_ulogic_vector(7 downto 0);
    IOA_oe   : out std_ulogic;
    IOB_in   : in  std_ulogic_vector(7 downto 0);
    IOB_out  : out std_ulogic_vector(7 downto 0);
    IOB_oe   : out std_ulogic);
end entity;

architecture sim of jt49_bus is
  type memory_t is array (0 to 15) of std_ulogic_vector(7 downto 0);
  signal reg : memory_t := (others => x"00");
  signal addr : natural range 0 to 15 := 0;
begin
  process (clk) begin
    if rising_edge(clk) then
      if rst_n = '0' then reg <= (others => x"00"); addr <= 0;
      elsif bdir = '1' and bc1 = '1' then addr <= to_integer(unsigned(din(3 downto 0)));
      elsif bdir = '1' then reg(addr) <= din; end if;
      dout <= reg(addr);
    end if;
  end process;
  sound <= "1000000000"; IOA_out <= x"00"; IOB_out <= x"00"; IOA_oe <= '0'; IOB_oe <= '0';
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity test_rom is
  port (
    CLK  : in  std_logic;
    ADDR : in  std_logic_vector(9 downto 0);
    DATA : out std_logic_vector(7 downto 0));
end entity;

architecture sim of test_rom is
  type memory_t is array (0 to 1023) of std_logic_vector(7 downto 0);
  impure function load return memory_t is
    file f : text open read_mode is "out/system/test.txt";
    variable l : line; variable v : integer; variable i : natural := 0;
    variable r : memory_t := (others => x"FF");
  begin
    while not endfile(f) loop
      readline(f, l); read(l, v); r(i) := std_logic_vector(to_unsigned(v, 8)); i := i + 1;
    end loop;
    return r;
  end function;
  constant ROM : memory_t := load;
begin
  process (CLK) begin
    if rising_edge(CLK) then DATA <= ROM(to_integer(unsigned(ADDR))); end if;
  end process;
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity gdp_screen_dumper is
  port (
    reset_n_i, clk_en_i, clk_i : in std_ulogic;
    pixel_red_i, pixel_green_i, pixel_blue_i : in std_ulogic_vector(2 downto 0);
    Hsync_i, Vsync_i, vid_en_i : in std_ulogic;
    line_i, column_i : in unsigned(10 downto 0));
end entity;

architecture empty_model of gdp_screen_dumper is
begin
end architecture;
