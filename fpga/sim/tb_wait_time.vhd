-- SPDX-License-Identifier: GPL-3.0-only
-- Longest time the Z80 waits for the SDRAM: memory arbiter gdp_vram and sdram.v by avg67 under full load.
-- Video output and graphics processor request again as soon as their last access is done (in reality the video output
-- needs a block only every 1.6 us); refresh runs every 15 us as in the design.
-- The Z80 requests at random times, reads and writes mixed. Measured in cycles of 25 ns.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;
use std.env.all;

entity tb_wait_time is
  generic (
    ACCESSES    : positive := 50000;
    LIMIT       : positive := 40;     -- number of cycles that tb_z80_bus_interface covers (WAIT_MAX)
    VIDEO_PAUSE : natural  := 0;      -- cycles between two blocks of the video output, 0 = full load
    GPU_PAUSE   : natural  := 0;      -- graphics processor: random pause of up to this many cycles, 0 = full load
    GPU_WRITES  : integer  := 2);     -- graphics processor: 0 reads, 1 writes, 2 mixed
end entity;

architecture sim of tb_wait_time is
  signal clk_40m, clk, clk80, reset_n : std_ulogic := '0';
  signal k_req, k_wr, k_busy, c_req, c_wr, c_busy, v_req, v_busy : std_ulogic := '0';
  signal k_adr : std_ulogic_vector(19 downto 0) := (others => '0');
  signal c_adr : std_ulogic_vector(21 downto 0) := (others => '0');
  signal v_adr : std_ulogic_vector(17 downto 0) := (others => '0');
  signal d_clk, d_cs, d_ras, d_cas, d_we, c_cs, c_ras, c_cas, c_we : std_logic;
  signal d_dq : std_logic_vector(31 downto 0);
  signal d_a  : std_logic_vector(12 downto 0);
  signal d_ba, m_ba : std_logic_vector(1 downto 0);
  signal d_dqm, m_dqm : std_logic_vector(3 downto 0);
  signal m_a  : std_logic_vector(10 downto 0);
begin
  clk_40m    <= not clk_40m after 12.5 ns;
  reset_n <= '1' after 3 us;
  pll : entity work.pll_80m port map (reset => '0', clkin => clk_40m, clkout => clk80, clkoutd => clk, lock => open);

  dut : entity work.gdp_vram
    generic map (cpu_early_ack_g => false)
    port map (
      clk_i => clk, clk_en_i => '1', sdctrl_clk_i => clk80, reset_n_i => reset_n, mem_init_i => '0', mem_init_ack_o => open,
      kernel_clk_en_i => '1', kernel_req_i => k_req, kernel_wr_i => k_wr, kernel_clrscr_i => '0', kernel_addr_i => k_adr,
      kernel_data_i => x"55", kernel_data_o => open, kernel_busy_o => k_busy, kernel_ack_o => open,
      cpu_req_i => c_req, cpu_wr_i => c_wr, cpu_addr_i => c_adr, cpu_data_i => x"1234", cpu_data_bv_i => "01",
      cpu_data_o => open, cpu_busy_o => c_busy, cpu_ack_o => open, cpu_ack_tgl_o => open,
      rd_req_i => v_req, rd_addr_i => v_adr, rd_data_o => open, rd_data_valid_o => open, rd_busy_o => v_busy, rd_ack_o => open,
      sdram_clk => d_clk, sdram_cke => open, sdram_cs_n => d_cs, sdram_cas_n => d_cas, sdram_ras_n => d_ras, sdram_wen_n => d_we,
      sdram_dq => d_dq, sdram_addr => d_a, sdram_ba => d_ba, sdram_dqm => d_dqm);
  c_cs <= d_cs after 1 ns; c_ras <= d_ras after 1 ns; c_cas <= d_cas after 1 ns; c_we <= d_we after 1 ns;
  m_a <= d_a(10 downto 0) after 1 ns; m_ba <= d_ba after 1 ns; m_dqm <= d_dqm after 1 ns;
  ram : entity work.sdram_chip
    port map (clk => d_clk, cs_n => c_cs, ras_n => c_ras, cas_n => c_cas, we_n => c_we, a => m_a, ba => m_ba, dqm => m_dqm, dq => d_dq);

  process (clk)                                        -- graphics processor and video output
    variable s1 : positive := 11; variable s2 : positive := 17; variable r : real;
    variable pause, k_pause : natural := 0;
  begin
    if rising_edge(clk) and reset_n = '1' then
      k_req <= '0'; v_req <= '0';
      if k_pause /= 0 then k_pause := k_pause - 1;
      elsif k_req = '0' and k_busy = '0' then
        uniform(s1, s2, r); k_pause := integer(floor(r * real(GPU_PAUSE + 1)));
        uniform(s1, s2, r);
        k_req <= '1';
        k_wr  <= '1' when GPU_WRITES = 1 or (GPU_WRITES = 2 and r < 0.5) else '0';
        k_adr <= std_ulogic_vector(unsigned(k_adr) + 4099);
      end if;
      if pause /= 0 then pause := pause - 1;
      elsif v_req = '0' and v_busy = '0' then
        v_req <= '1'; v_adr <= std_ulogic_vector(unsigned(v_adr) + 8); pause := VIDEO_PAUSE;
      end if;
    end if;
  end process;

  process                                              -- Z80
    variable s1 : positive := 3; variable s2 : positive := 5; variable r : real;
    variable n, longest, total : natural := 0;
    type histogram_t is array (0 to 200) of natural;
    variable histogram : histogram_t := (others => 0);
  begin
    wait until rising_edge(clk) and reset_n = '1';
    for i in 1 to 300 loop wait until rising_edge(clk); end loop;
    for i in 1 to ACCESSES loop
      uniform(s1, s2, r);
      for k in 0 to integer(floor(r * 40.0)) loop wait until rising_edge(clk); end loop;
      uniform(s1, s2, r);
      c_wr  <= '1' when r < 0.3 else '0';
      c_adr <= std_ulogic_vector(unsigned(c_adr) + 4097);
      c_req <= '1';
      wait until rising_edge(clk);
      c_req <= '0';
      n := 0;
      loop
        wait until rising_edge(clk);
        n := n + 1;
        exit when c_busy = '0' or n = 200;
      end loop;
      histogram(n) := histogram(n) + 1; total := total + n;
      if n > longest then longest := n; end if;
    end loop;
    report "SDRAM wait time over " & integer'image(ACCESSES) & " accesses, video pause " & integer'image(VIDEO_PAUSE)
           & ", graphics pause " & integer'image(GPU_PAUSE) & ", graphics " & integer'image(GPU_WRITES) & ": mean " & integer'image(total * 25 / ACCESSES)
           & " ns, longest " & integer'image(longest * 25) & " ns";
    if longest > LIMIT then report "FAILED: longer than the interface test bench assumes" severity error; finish(1); end if;
    report "PASSED"; finish(0);
  end process;
end architecture;
