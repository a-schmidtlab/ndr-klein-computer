# FPGA: avg67's design with a real Z80

[rtl/z80_bus_interface.vhd](rtl/z80_bus_interface.vhd) replaces the Z80 core `T80se` in avg67's design (`nkc_z80_top.vhd`, GPL-3). Towards the inside it behaves like the core. Towards the outside it serves the Z80 in the socket through level shifters. It is clocked with 40 MHz.

New here? Start with the [lessons](../docs/lessons/01-first-simulation.md). This page is the technical summary.

## The course of an access

The FPGA generates the Z80 clock itself, so it knows every edge in advance.

1. **Address ahead of time:** after each falling clock edge the FPGA reads A8–A15 and A0–A7, one after the other, without waiting for /MREQ. If there was no time for that, it does so as soon as /MREQ or /IORQ is active.
2. **Access:** /RD or /WR starts the access inside at once. The Z80 clock keeps running.
3. **Hold only when needed:** the clock stays low before the rising edge of T3, and only if the access has not finished. Writes finish inside while the Z80 completes its cycle.

/WAIT is not used and stays 1. Refresh and interrupt acknowledge trigger nothing inside. For foreign ports (such as 30h/31h) the FPGA leaves the data bus alone.

## Files

| File | Content |
|---|---|
| `rtl/z80_bus_interface.vhd` | the bus interface, the only part that goes into the FPGA |
| `integrate.py` | builds it into avg67's design, output in `out/fpga/` |
| `build.sh`, `gowin.tcl`, `timing_report.py` | synthesis with Gowin EDA and a summary of size and timing |
| `sim/interface.sh`, `sim/tb_z80_bus_interface.vhd` | simulation of the interface alone |
| `sim/system.sh`, `sim/tb_system.vhd` | simulation of the whole computer |
| `sim/z80_board.vhd` | Z80 with data sheet timing, level shifters, register at port 30h, monitors |
| `sim/gowin_models.vhd` | simple models for encrypted or vendor-specific blocks |
| `sim/tb_wait_time.vhd` | longest wait for the SDRAM under full load |
| `sim/mutate.py` | faults for the mutation test |
| `sim/check_pins.py` | compares the pin assignment with [docs/reference.md](../docs/reference.md) |
| `sim/screen_text.py` | turns logged graphics commands into readable text |
| `sim/test_program.mac` | test program for the Z80 |

avg67's sources stay unchanged in `external/`. The integration script replaces individual text passages and stops if one does not occur exactly once. Differences from the original:

- No `T80se`, no NKC bus, instead pins for the Z80. SD card through the port pair 20h/21h, ROMs in bank 14 switched on.
- Speed step as generic `z80_speed_g` of the top module: 0 = 4 MHz (default), 1 = 6.67 MHz, 2 = 8 MHz.
- DIP switch value 10h: printer output goes to the screen, serial port at 9600 baud. The original has 01h (50 baud).
- Interrupts of timer, serial port and I2C reach the Z80. In the original they were not connected.
- The Z80 stays in reset until the FPGA has cleared the SDRAM after power-up (about 40 ms).

## Commands

```
sh tools/fetch_external.sh              once: fetch avg67's design
sh fpga/sim/interface.sh                interface alone: 4 Z80 types, 3 speeds, 3 timing cases, 27 runs, seconds
sh fpga/sim/interface.sh sweep          Z80 delays 10 to 100 % of the maximum, shifters 1, 7 and 13 ns, 270 runs
sh fpga/sim/interface.sh mutants        17 built-in faults, every one must be caught
sh fpga/sim/interface.sh speed          mean clock with a short memory wait time
sh fpga/sim/interface.sh wave           one run with waveform
sh fpga/sim/system.sh build             whole design: integration, pin check, elaboration as VHDL-2008 and VHDL-93
sh fpga/sim/system.sh wait              SDRAM wait time under full load, 8 cases
sh fpga/sim/system.sh test              whole design with test program, 7 cases, about 1 minute
sh fpga/sim/system.sh program FILE      whole design with your own program; picture in out/system/screen.png
sh fpga/sim/system.sh flomon            original software up to the menu, 3 speeds at once, about 10 minutes
sh fpga/build.sh                        FPGA configuration out/fpga/impl/pnr/nkc_z80.fs, about 40 s, needs Gowin EDA
```

Exit code 0 means passed. Gowin EDA is only needed for the last command. The free Education edition is enough (we use 1.9.11.03); `gw_sh` must be in the PATH.

## Timing

| Step | Clock | high | low | suitable |
|---|---|---|---|---|
| 0 | 4 MHz | 125 ns | 125 ns | all types for 4 MHz or more |
| 1 | 6.67 MHz | 75 ns | 75 ns | Z84C0008, Z84C0010, Z84C0020 |
| 2 | 8 MHz | 50 ns | 75 ns | Z84C0010, Z84C0020 |

**Why the low phase is the longer one:** the hold time of write data depends on it (PS0178 p. 36, no. 35). For the Z84C0010 it is 75 − 40 = 35 ns. The 74AHCT138 takes 13 ns of that, which leaves 22 ns for the register at port 30h/31h; 12 ns for the Z84C0008 at 6.67 MHz. The register needs 0 ns. With a low phase of 50 ns it would be −3 ns, not counting the rise time of the clock.

**NMOS types** (Z0840004, Z8400A) tolerate at most 2000 ns without a clock edge (p. 38, no. 2 and 3). The clock therefore runs during reset as well. Longest stop measured: 1225 ns with a memory wait time of 1000 ns.

## Results (30 December 2026)

Everything here is simulation or synthesis. **The design has not run on an FPGA yet.**

- Interface: 27 of 27 runs passed, 270 of 270 with intermediate values, 17 of 17 built-in faults caught.
- Pin assignment: 50 signals on 54 pins, 0 errors.
- Whole design with test program: 7 of 7 runs passed, including a press of the reset button halfway through.
- Flomon starts, shows its menu and polls the keyboard. After key 3 the Grundprogramm starts and draws its menu, at all three speeds.

Mean Z80 clock in Flomon and Grundprogramm, Z80 with maximum data sheet delays:

| Set to | Z80 | Mean | Grundprogramm polls the keyboard after |
|---|---|---|---|
| 4 MHz, earlier version | Z84C0008 | 3.29 MHz | 214 ms |
| 4 MHz | Z84C0008 | 4.00 MHz | 192 ms |
| 6.67 MHz | Z84C0008 | 5.83 MHz | 153 ms |
| 8 MHz | Z84C0010 | 7.03 MHz | 134 ms |

At 4 MHz, ROM and ports never hold the clock; the SDRAM holds it for 22 % of the reads and 2 % of the writes, 0.1 % of the time in total. At the higher speeds every read holds it briefly, for the ROM mostly 50 to 75 ns.

Synthesis for the GW2AR-18:

| Resource | used |
|---|---|
| Logic | 5659 of 20736 (28 %) |
| Registers | 2379 of 15915 (15 %) |
| Block RAM | 32 of 46 (70 %) |
| Pins | 54 of 66 |

| Clock | required | reached |
|---|---|---|
| Computer and bus interface | 40 MHz | 69.1 MHz |
| SDRAM | 80 MHz | 145.7 MHz |
| Video | 40 MHz | 78.2 MHz |

Four endpoints violate their timing: the reset of the three HDMI outputs (−3.4 ns) and the divider of the audio clock (−1.6 ns). avg67's unchanged design has the same four with nearly the same values. `timing_report.py` accepts only these.

## Limits and assumptions

**Only imitated:** HDMI, PLL, sound and the encrypted FIFO blocks. avg67's SDRAM controller is the real one, the SDRAM chip is a model. Clearing the SDRAM is shortened to the last 16 KB in simulation, a pause of the Grundprogramm from 100 to 2 frames.

**Assumed:**

- Minimum delays of the Z80: 5 ns. PS0178 names none.
- 13 ns for the 74AHCT138 (data sheet SCLS266O p. 6, 50 pF); 0.5 to 10 ns for the level shifters. The SN74LVC8T245 is specified with 0.7 to 6.3 ns at 3.3 V on both sides, up to 8.8 ns for turning around.
- The wait times are measured, an upper bound is not proven. From about 1775 ns on, the limit of the NMOS types would be reached.
- Addresses are read a fixed time after the clock edge. That leaves 35 to 45 ns for drivers, shifters and FPGA pins, depending on the speed. 26 ns are tested, about 25 ns calculated.
- The 4 MHz values are the same in PS0178 for the Z84C0004 (p. 35) and the NMOS type Z0840004 (p. 38). For Z8400A and UA880D we took them over without checking their data sheets.

**Open:** the timing of the pins to the Z80 has no constraint in the `.sdc` file. SD card, mouse, sound, serial port and I2C are not simulated.
