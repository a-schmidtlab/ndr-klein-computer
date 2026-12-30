# Design decisions

Every project is a chain of decisions. Written down, they can be questioned later: by others, and by yourself after three months. For each one we note the reason, and what it costs.

| No. | Decision | Reason | Price |
|---|---|---|---|
| D1 | A real Z80 in a socket; everything else inside one FPGA on the board | The processor is the part worth touching. Memory and graphics from 1984 are hard to buy; in the FPGA they exist already | A connection between 5 V and 3.3 V has to be built |
| D2 | A closed computer without slots for original cards | Bus drivers and connectors would double the size | Original cards cannot be used |
| D3 | FPGA Gowin GW2AR-LV18QN88C8/I7, the chip on the Tang Nano 20K | avg67's design runs on it; SDRAM is inside the package; it can be tested on a cheap ready-made board first | Only 66 usable pins |
| D4 | Same pin assignment as avg67, new signals only on pins that are free there | avg67's ready-made files should run on our board, so the board can be tested without our own design | Little freedom in the layout |
| D5 | A0–A7 and A8–A15 one after the other through the same 8 pins | There are not enough pins for the full address bus | About 100 ns per access, see [lesson 3](lessons/03-connecting-two-worlds.md) |
| D6 | Memory map as in avg67's Z80 system | Flomon, Grundprogramm and CP/M expect it like this | none |
| D7 | The FPGA makes the Z80 clock: 4 MHz first, 6.67 or 8 MHz later | It can hold the clock until data are ready, and slow old Z80s can be used as well | Old NMOS types limit how long it may stop, see [lesson 4](lessons/04-the-speed-problem.md) |
| D8 | Extras: USB keyboard, loudspeaker, input and output like the IOE card | PS/2 keyboards are rare; the experiments of the original course need inputs and outputs | More parts |
| D9 | Assembled by JLCPCB, two boards | The smallest possible order; the FPGA is in stock there | The number of part types drives the price |
| D10 | The level shifter for data gets 3.3 V on the Z80 side, too | At 5 V it would need 3.5 V for a "1", an NMOS Z80 guarantees only 2.4 V | none, its pins tolerate 5 V |
| D11 | FT2232HL as USB chip | Works like the Tang Nano, no special driver | More expensive than the alternative CH347T |
| D12 | A second USB-C socket "SERVICE" and a BOOTSEL button | The keyboard controller gets its firmware without additional tools | Never use both keyboard sockets at once |
| D13 | Board 100 × 100 mm, four layers | Largest size at the special price; continuous layers for ground and supply | Tight around the FPGA |

## Roads not taken

**Everything from real chips.** Z80, RAM, ROM and logic on the board, and a plugged-in Tang Nano 20K only for the graphics. This was the first concept, worked out in detail. We dropped it for practical reasons: the module had a long delivery time, the ROM chips need a programming device, and a board with a module on top cannot be ordered ready-assembled.

**No real Z80 at all.** avg67's design already contains a Z80 as a circuit description, and the computer would run without a chip in a socket. It would be cheaper, faster and safer. It would also be a computer in which there is nothing left to measure. D1 is a decision about teaching, not about engineering.

**/WAIT instead of holding the clock.** This is what the Z80 designers intended. We have the wire on the board but do not use it. /WAIT can only add whole clock periods, and the Z80 looks at it early, at the falling edge of T2. Holding the clock works in steps of 25 ns and allows a later decision. [Exercise 10](exercises.md) invites you to build the other version and compare.
