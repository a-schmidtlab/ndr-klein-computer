-- SPDX-License-Identifier: GPL-3.0-only
-- Connects a real Z80 to the NKC design inside the FPGA (GW2AR-18).
--
-- It replaces the Z80 core T80se in nkc_z80_top.vhd (by avg67). Towards the inside it offers the same signals as the core
-- (MREQ_n, IORQ_n, RD_n, WR_n, A, DI, DO, WAIT_n). Towards the outside it drives the pins that lead to the level shifters.
-- Clock: pixel_clk, 40 MHz, so one FPGA cycle is 25 ns.
--
-- The FPGA generates the Z80 clock itself, so it knows every clock edge in advance. It uses this twice:
--   1. Address ahead of time: the Z80 puts the address on its pins before the falling edge of T1. After every falling edge
--      the FPGA therefore reads A8-A15 and then A0-A7 through the same 8 pins, without waiting for /MREQ. If there was no
--      time for that, it reads the address as soon as /MREQ or /IORQ is active.
--   2. Stop the clock only when needed: the clock keeps running after /RD or /WR. It stops only before the rising edge at
--      which the Z80 needs the data (T3), and only if the access inside the FPGA has not finished by then. It always stops
--      during the low phase. Writes finish inside the FPGA while the Z80 already completes its bus cycle ("posted write").
--      /WAIT is not needed. NMOS types of the Z80 tolerate at most 2000 ns without a clock edge.
-- Refresh cycles and interrupt acknowledge have neither /RD nor /WR, so they trigger nothing inside.
--
-- New to this? Read docs/lessons/02-z80-bus-cycles.md and docs/lessons/04-the-speed-problem.md first.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity z80_bus_interface is
  generic (
    SPEED_g        : natural range 0 to 2 := 0;  -- 0: 4 MHz, 1: 6.67 MHz, 2: 8 MHz
    MEM_MIN_g      : natural := 1;    -- cycles until WAIT_n_i is meaningful after a memory request; data are valid when it is 1
    IO_CYCLES_g    : natural := 6;    -- cycles until the read registers of the peripherals are valid; 2 are needed
    RESET_CYCLES_g : natural := 255); -- length of the Z80 reset after reset_n_i (at least 3 Z80 clocks)
  port (
    clk_i          : in  std_ulogic;  -- 40 MHz
    reset_n_i      : in  std_ulogic;
    -- pins to the Z80 (through level shifters)
    z_clk_o        : out std_ulogic;
    z_reset_n_o    : out std_ulogic;
    z_int_n_o      : out std_ulogic;
    z_adr_i        : in  std_ulogic_vector(7 downto 0);
    z_adr_lo_n_o   : out std_ulogic;  -- enable level shifter A0-A7, 0 = on
    z_adr_hi_n_o   : out std_ulogic;  -- enable level shifter A8-A15, 0 = on
    z_d_i          : in  std_ulogic_vector(7 downto 0);
    z_d_o          : out std_ulogic_vector(7 downto 0);
    z_d_en_o       : out std_ulogic;  -- 1: the FPGA drives its data pins
    z_d_dir_o      : out std_ulogic;  -- 1: the level shifter drives towards the Z80
    z_mreq_n_i     : in  std_ulogic;
    z_iorq_n_i     : in  std_ulogic;
    z_rd_n_i       : in  std_ulogic;
    z_wr_n_i       : in  std_ulogic;
    -- inside, same as T80se
    MREQ_n_o       : out std_ulogic;
    IORQ_n_o       : out std_ulogic;
    RD_n_o         : out std_ulogic;
    WR_n_o         : out std_ulogic;
    A_o            : out std_ulogic_vector(15 downto 0);
    DO_o           : out std_ulogic_vector(7 downto 0);
    DI_i           : in  std_ulogic_vector(7 downto 0);
    WAIT_n_i       : in  std_ulogic;
    INT_n_i        : in  std_ulogic;
    own_i          : in  std_ulogic); -- 1: this read access is answered by the FPGA
end entity;

architecture rtl of z80_bus_interface is
  -- Timing tables, one column per speed step, in cycles of 25 ns.
  type table_t is array (0 to 2) of natural;
  -- Length of the high and low phase. The longer phase is the low one, because the Z80 holds write data after /WR only for
  -- TwCl + TrC - 40 ns (Z84C0010, PS0178 p. 35 f., no. 35), and the register at port 30h lives on that. Shortest phase
  -- allowed: 110 ns for the Z84C0004, 55 ns for the Z84C0008 (hence 6.67 MHz at most), 40 ns for the Z84C0010.
  constant HIGH_c       : table_t := (5, 3, 2);
  constant LOW_c        : table_t := (5, 3, 3);
  -- This many cycles after the falling edge the address has arrived at the FPGA. The Z80 needs up to 110 ns after the rising
  -- edge of T1 (Z84C0004, no. 6), 80 ns (Z84C0008) or 65 ns (Z84C0010); shifters, drivers and pins add about 25 ns.
  constant ADDR_DELAY_c : table_t := (1, 2, 2);
  -- Cycles between data at the FPGA pin and the next rising edge. Setup time (no. 15): 35 ns for the Z84C0004, at most
  -- 30 ns for the faster types, plus about 10 ns difference between the data path and the clock path.
  constant SETTLE_c     : table_t := (3, 2, 2);

  type state_t is (IDLE, PORT_DATA, READING, WRITING, SETTLING, DONE);
  signal state                          : state_t;
  type addr_state_t is (HIGH_ON, PAUSE1, LOW1, LOW2, PAUSE2, HIGH1);
  signal addr_state                     : addr_state_t;
  signal count                          : natural range 0 to 15;
  signal mreq1, mreq, iorq1, iorq       : std_ulogic;  -- synchronised, 1 = active
  signal rd1, rd, wr1, wr               : std_ulogic := '0';
  signal int1                           : std_ulogic;
  signal bus_active, bus_active_d       : std_ulogic;
  signal d_prev                         : std_ulogic_vector(7 downto 0);
  signal drive, drive_d                 : std_ulogic;
  signal addr_valid                     : std_ulogic;  -- A_o belongs to the current bus cycle
  signal addr_current                   : std_ulogic;  -- the read-in under way still belongs to the same bus cycle
  signal addr_due, addr_due2            : std_ulogic;
  signal pending, pending_d             : std_ulogic;  -- access detected, not finished inside yet
  signal edge_ok, edge_ok_r             : std_ulogic;  -- one more rising edge is allowed
  signal z_clk                          : std_ulogic := '0';
  signal fell                           : std_ulogic := '0';
  signal clk_count                      : natural range 0 to 7 := 0;
  signal since_edge                     : natural range 0 to 2 := 0;  -- cycles since the last Z80 clock edge, saturates at 2
  signal reset_count                    : natural range 0 to RESET_CYCLES_g;
begin

  -- Synchronise the inputs from the Z80. Its outputs change at any time relative to our clock; two flip-flops in a row keep a
  -- metastable first stage from spreading. The price is a delay of two to three cycles.
  process (clk_i, reset_n_i)
  begin
    if reset_n_i = '0' then
      mreq1 <= '0'; mreq <= '0'; iorq1 <= '0'; iorq <= '0';
      rd1 <= '0'; rd <= '0'; wr1 <= '0'; wr <= '0';
      int1 <= '1'; z_int_n_o <= '1'; d_prev <= (others => '0');
    elsif rising_edge(clk_i) then
      mreq1 <= not z_mreq_n_i; mreq <= mreq1;
      iorq1 <= not z_iorq_n_i; iorq <= iorq1;
      rd1   <= not z_rd_n_i;   rd   <= rd1;
      wr1   <= not z_wr_n_i;   wr   <= wr1;
      int1  <= INT_n_i;        z_int_n_o <= int1;
      d_prev <= z_d_i;
    end if;
  end process;
  bus_active <= mreq or iorq;

  -- Which edges may the clock still produce while an access is running?
  -- Memory: /MREQ and /RD fall after the falling edge of T1, /WR after that of T2. After that exactly one rising edge is
  -- harmless (T2, for writes T3). Port: /IORQ falls after the rising edge of T2; again exactly one is harmless (TW).
  -- Because of the synchroniser we notice an access between 3 and 6 cycles after its cause. If we notice it right after a
  -- clock edge, it was caused by the edge before, and the one permitted edge is already gone.
  pending <= '1' when state = PORT_DATA or state = READING or state = WRITING or state = SETTLING else
             bus_active and (rd or wr) when state = IDLE else '0';
  edge_ok <= edge_ok_r when pending_d = '1' else
             '0' when mreq = '1' and (z_clk = '1' or since_edge < 2) else
             '0' when mreq = '0' and z_clk = '1' and since_edge < 2 else
             '1';

  -- The Z80 clock. It deliberately has no reset: NMOS types (Z0840004, Z8400A) tolerate at most 2000 ns without an edge
  -- (PS0178 p. 38, no. 2 and 3), even during /RESET.
  process (clk_i)
  begin
    if rising_edge(clk_i) then
      fell <= '0';
      if since_edge /= 2 then since_edge <= since_edge + 1; end if;
      pending_d <= pending;
      edge_ok_r <= edge_ok;
      if clk_count /= 0 then
        clk_count <= clk_count - 1;
      elsif z_clk = '1' then
        z_clk <= '0'; fell <= '1'; since_edge <= 0;
        clk_count <= LOW_c(SPEED_g) - 1;
      elsif pending = '0' or edge_ok = '1' then
        z_clk <= '1'; since_edge <= 0;
        clk_count <= HIGH_c(SPEED_g) - 1;
        edge_ok_r <= '0';
      end if;
    end if;
  end process;
  z_clk_o <= z_clk;

  process (clk_i, reset_n_i)
  begin
    if reset_n_i = '0' then
      reset_count <= 0; z_reset_n_o <= '0';
    elsif rising_edge(clk_i) then
      if reset_count /= RESET_CYCLES_g then
        reset_count <= reset_count + 1;
      else
        z_reset_n_o <= '1';
      end if;
    end if;
  end process;

  -- Read in the address. Never enable both shifters at once: there is a pause of one cycle in between.
  process (clk_i, reset_n_i)
    variable due, new_cycle : std_ulogic;
  begin
    if reset_n_i = '0' then
      addr_state <= PAUSE2; A_o <= (others => '0');
      z_adr_lo_n_o <= '1'; z_adr_hi_n_o <= '1';
      addr_valid <= '0'; addr_current <= '0'; addr_due <= '0'; addr_due2 <= '0'; bus_active_d <= '0';
    elsif rising_edge(clk_i) then
      bus_active_d <= bus_active;
      due := addr_due or addr_due2;
      addr_due2 <= '0';
      if fell = '1' then
        if ADDR_DELAY_c(SPEED_g) = 1 then due := '1'; else due := '0'; addr_due2 <= '1'; end if;
      end if;
      -- A new bus cycle may begin here: whatever was read in before no longer counts.
      new_cycle := (fell and not bus_active) or (bus_active_d and not bus_active);
      if new_cycle = '1' or state = DONE then
        addr_valid <= '0'; addr_current <= '0';
      end if;
      case addr_state is
        when HIGH_ON =>
          if state = IDLE and ((bus_active = '0' and due = '1') or (bus_active = '1' and addr_valid = '0')) then
            A_o(15 downto 8) <= z_adr_i;
            z_adr_hi_n_o     <= '1';
            addr_current     <= '1';
            due              := '0';
            addr_state       <= PAUSE1;
          end if;
        when PAUSE1 =>
          z_adr_lo_n_o <= '0';
          addr_state   <= LOW1;
        when LOW1 =>
          addr_state <= LOW2;
        when LOW2 =>
          A_o(7 downto 0) <= z_adr_i;
          z_adr_lo_n_o    <= '1';
          addr_valid      <= addr_current and not new_cycle;
          addr_state      <= PAUSE2;
        when PAUSE2 =>
          z_adr_hi_n_o <= '0';
          addr_state   <= HIGH1;
        when HIGH1 =>
          addr_state <= HIGH_ON;
      end case;
      addr_due <= due;
    end if;
  end process;

  -- The course of one access
  process (clk_i, reset_n_i)
  begin
    if reset_n_i = '0' then
      state <= IDLE; count <= 0;
      DO_o <= (others => '0'); z_d_o <= (others => '0');
      MREQ_n_o <= '1'; IORQ_n_o <= '1'; RD_n_o <= '1'; WR_n_o <= '1';
      drive <= '0'; drive_d <= '0';
    elsif rising_edge(clk_i) then
      drive_d <= drive;
      case state is
        when IDLE =>
          count <= 0;
          if bus_active = '1' and addr_valid = '1' then
            if rd = '1' then
              MREQ_n_o <= not mreq; IORQ_n_o <= not iorq; RD_n_o <= '0';
              state    <= READING;
            elsif wr = '1' and mreq = '1' then      -- memory: the data are there before /WR
              DO_o     <= d_prev;
              MREQ_n_o <= '0'; WR_n_o <= '0';
              state    <= WRITING;
            elsif wr = '1' then
              state    <= PORT_DATA;
            end if;
          end if;
        when PORT_DATA =>                           -- port: the data come after /WR (PS0178 no. 33), 15 ns for the Z84C0004
                                                    -- at 4 MHz, 45 ns for the Z84C0008 at 6.67 MHz; at least 75 ns have passed
          DO_o     <= z_d_i;
          IORQ_n_o <= '0'; WR_n_o <= '0';
          state    <= WRITING;
        when READING =>
          drive <= own_i;                           -- turn the shifter around ahead of time, the data follow
          if (mreq = '1' and count < MEM_MIN_g) or (mreq = '0' and count < IO_CYCLES_g) then
            count <= count + 1;
          elsif WAIT_n_i = '1' then
            z_d_o <= DI_i;
            count <= 0;
            state <= SETTLING;
          end if;
        when WRITING =>
          if count < IO_CYCLES_g and (iorq = '1' or count < MEM_MIN_g) then
            count <= count + 1;
          elsif WAIT_n_i = '1' then
            state <= DONE;
          end if;
        when SETTLING =>
          if count < SETTLE_c(SPEED_g) - 2 then
            count <= count + 1;
          else
            state <= DONE;
          end if;
        when DONE =>
          if (rd or wr) = '0' then
            MREQ_n_o <= '1'; IORQ_n_o <= '1'; RD_n_o <= '1'; WR_n_o <= '1';
            drive    <= '0';
            if bus_active = '0' then
              state <= IDLE;
            end if;
          end if;
      end case;
    end if;
  end process;

  -- Data bus: let go at the very end of /RD, without waiting for the synchroniser.
  -- First turn the level shifter around, one cycle later switch on the FPGA pins.
  z_d_dir_o <= drive and not z_rd_n_i;
  z_d_en_o  <= drive and drive_d and not z_rd_n_i;
end architecture;
