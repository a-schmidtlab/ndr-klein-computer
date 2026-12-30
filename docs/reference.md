# Reference: pins, memory, ports, clocks

Numbers to look up while reading the code. The pin tables are not just text: `fpga/sim/check_pins.py` compares them with the generated pin assignment and fails if they differ.

## FPGA pins

The FPGA is a Gowin GW2AR-LV18QN88C8/I7, the chip on the Tang Nano 20K board. 66 of its 88 pins can be used. avg67's design already occupies 49 of them, and 9 of the other 17 are needed to configure the chip. That shortage shaped the whole design, see [lesson 3](lessons/03-connecting-two-worlds.md).

New signals, on pins that avg67 leaves free:

| Signal | Pin | Meaning |
|---|---|---|
| `z_clk_o` | 10 | clock for the Z80 |
| `z_wait_n_o` | 11 | /WAIT, always 1 |
| `z_mreq_n_i` | 13 | /MREQ |
| `z_adr_hi_n_o` | 32 | enable level shifter A8–A15 |
| `z_ctl_n_o` | 79 | enable level shifter for control signals |

Pins with a new job:

| Signal | Pin | Meaning |
|---|---|---|
| `z_reset_n_o` | 15 | /RESET to the Z80 |
| `z_d_n_o` | 16 | enable level shifter for data |
| `z_int_n_o` | 17 | /INT to the Z80 |
| `z_adr_lo_n_o` | 20 | enable level shifter A0–A7 |
| `z_wr_n_i` | 25 | /WR |
| `z_iorq_n_i` | 26 | /IORQ |
| `z_rd_n_i` | 28 | /RD |
| `z_d_dir_o` | 30 | direction of the data level shifter |

Everything else, including the 8 data pins and the 8 shared address pins, stays where avg67's file `Z80_SOC.cst` puts it. Pins 71 and 73 are spare and go to a pin header.

Pins to be careful with: 5–8 JTAG, 9 RECONFIG_N, 59–62 configuration flash, 57 and 63 its WP and HOLD, 88 MODE0. Pin 87 is MODE1 and the reset button at the same time: do not hold the button while switching on, or the FPGA will not load its configuration.

## Memory map

The Z80 can address 64 KB. The bank register at port C8h selects what it sees: D0–D3 choose the bank, D7 = 1 hides the boot ROM. After reset it is 00h.

| Address | after reset (D7 = 0) | bank 14 (value 8Eh) | other banks |
|---|---|---|---|
| 0000–1FFFh | ROM Flomon | ROM Grundprogramm | RAM |
| 2000–3FFFh | ROM ZEAT | ROM GOSI | RAM |
| 4000–5FFFh | ROM ZEAT | ROM BASIC | RAM |
| 6000–7FFFh | 8 KB RAM | ROM EZASS | RAM |
| 8000–FFFFh | RAM of the selected bank | RAM | RAM |

16 banks of 64 KB make 1 MB. The RAM is the SDRAM inside the FPGA package, the ROMs are part of the FPGA configuration.

## Ports

| Port | Function | Where |
|---|---|---|
| 20h, 21h | SD card | FPGA |
| 30h, 31h | parallel input and output, like the original IOE card | chips on the board |
| 50h, 51h | sound (AY-3-8910 compatible) | FPGA |
| 60h, 61h, 70–7Fh, A0h, A1h, A4–A7h | graphics | FPGA |
| 68h, 69h | keyboard, DIP switches (fixed value 10h) | FPGA |
| C8h | bank register | FPGA |
| F0–F3h, F4–F7h | serial port, timer | FPGA |

Missing compared with the original: cassette (CAh, CBh) and floppy (C0–C4h). The mouse (88–8Fh) is wired, but switched off in avg67's Z80 design.

## Clocks

| Speed step | Z80 clock | high | low | suitable Z80 |
|---|---|---|---|---|
| 0 (default) | 4 MHz | 125 ns | 125 ns | every type for 4 MHz or more |
| 1 | 6.67 MHz | 75 ns | 75 ns | Z84C0008, Z84C0010, Z84C0020 |
| 2 | 8 MHz | 50 ns | 75 ns | Z84C0010, Z84C0020 |

The step is the generic `z80_speed_g` of the top module. The rest of the machine runs at 40 MHz, the SDRAM at 80 MHz.

**A Z84C0008 is an 8 MHz part, yet it must not run at 8 MHz here.** It needs at least 55 ns high and 55 ns low (data sheet PS0178, p. 35). The FPGA can only place clock edges on a 25 ns grid, and 125 ns cannot be split into two parts of at least 55 ns on that grid. [Exercise 5](exercises.md) lets you check this yourself.
