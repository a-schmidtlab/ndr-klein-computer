# Exercises

They start easy and end open. ★ needs only the assembler and a text editor, ★★ asks you to change VHDL, ★★★ is a small project. Numbers in the solutions come from real runs. The ★★★ exercises have no model solution.

Before you start, make a branch, so you can always go back: `git switch -c exercises`. To undo your changes to a file: `git restore path/to/file`.

## ★ 1. Be the assembler

Translate this by hand into bytes, then check with `python3 tools/z80asm.py yourfile.mac --list`:

```
	ld	hl,1234h
	ld	a,(hl)
	jr	$
```

You need the table of instructions in the [Z80 CPU User Manual](http://www.z80.info/zip/z80cpu_um.pdf) (Zilog UM0080). Why does 1234h appear in the "wrong" order?

<details><summary>Solution</summary>

`21 34 12`, `7E`, `18 FE`. The Z80 stores the low byte first (*little endian*). `jr $` jumps to itself: the distance counts from the *next* instruction, so it is −2, which is FEh.
</details>

## ★ 2. Read a waveform

Run `sh fpga/sim/interface.sh wave` and open `out/sim/interface.ghw`. Find the first instruction after the reset. Measure the clock period. How many T states does the first instruction (`di`) take?

<details><summary>Solution</summary>

The period is 250 ns, 4 MHz. `di` takes 4 T states: fetch in T1 to T3, decoding and refresh in T3 and T4.
</details>

## ★ 3. Draw your name

Change [examples/hello.mac](../examples/hello.mac) so that it draws something of your own, for instance a house, a spiral of lines, or a text that moves diagonally. Run it with `sh fpga/sim/system.sh program yourfile.mac`.

You have 1024 bytes. Command 11h draws to the right and up, 13h to the left and up, 15h to the right and down, 17h to the left and down.

## ★ 4. Add a test

The [test program](../fpga/sim/test_program.mac) has six sections. Add a seventh, for something it does not test yet: `ex de,hl`, `cpir`, or the stack in bank 5. Give it the error number 7. Then make it fail on purpose, once, to see that it can.

## ★★ 5. The 8 MHz chip that cannot do 8 MHz

First on paper: the FPGA can place clock edges only on a grid of 25 ns. A period of 125 ns has to be split into a high and a low phase. The Z84C0008 needs at least 55 ns for each. Show that it does not work. Which is the shortest period that does?

Then let the simulation confirm it:

```sh
sh fpga/sim/interface.sh
out/sim/good/tb -gCPU_TYPE=Z84C0008 -gSPEED=2 -gTIMING=1 -gROM_FILE=out/sim/rom.txt | head
```

<details><summary>Solution</summary>

125 ns are 5 steps: 2 + 3 = 50 ns + 75 ns, and 50 ns is too short. At least 3 + 3 steps are needed: 150 ns, which is 6.67 MHz. The simulation reports `Clock high phase too short`.
</details>

## ★★ 6. Switch off the crystal ball

In [z80_bus_interface.vhd](../fpga/rtl/z80_bus_interface.vhd), the state `HIGH_ON` starts reading the address in two cases: ahead of time after a falling edge, or late, when the bus is already active. Remove the first case. Do the tests still pass? What does `sh fpga/sim/interface.sh speed` say before and after?

<details><summary>Solution</summary>

Everything still passes, only slower. With the slowest signals and a Z84C0010 at 8 MHz the mean clock drops from about 7.0 to 6.3 MHz. At 4 MHz there is hardly a difference. Reading ahead is an optimisation, not a necessity.
</details>

## ★★ 7. Which numbers are really needed?

Try these changes in the interface, one at a time, and run `sh fpga/sim/interface.sh`:

| Constant | from | to |
|---|---|---|
| `IO_CYCLES_g` | 6 | 2 |
| `IO_CYCLES_g` | 6 | 1 |
| `MEM_MIN_g` | 1 | 0 |
| `SETTLE_c`, first value | 3 | 2 |

Some of them break the computer, others do not. For the harmless ones: would you make the change permanent?

<details><summary>What we found</summary>

`IO_CYCLES_g` = 1 and `MEM_MIN_g` = 0 fail at once. `IO_CYCLES_g` = 2 and `SETTLE_c` = 2 pass all 27 runs.

That does not make them right. The settling time covers a difference of about 10 ns between the way of the data and the way of the clock on the real board. The simulation gives both ways the same delay, so it *cannot* see the problem. We keep our margins until a measurement tells us otherwise. If you can extend the test bench to show the danger, we would like to have it.
</details>

## ★★ 8. Invent a mutant

Add a fault of your own to [mutate.py](../fpga/sim/mutate.py) and try to get it past the test bench. The best ones are those that someone could really make. If yours survives, you have found a gap in our tests. Please report it!

## ★★★ 9. A new card

The original computer grew by plugging in cards. Add one: a chip on the Z80 bus at port 32h, outside the FPGA. Model it in [z80_board.vhd](../fpga/sim/z80_board.vhd) next to the register at port 30h, and extend the test program to use it. Ideas: a counter, a random number generator, an 8 × 8 bit multiplier.

Then the hard part: which chips would you need on the board, and where in [sheet_ioe.py](../hw/gen/sheet_ioe.py) would they go?

## ★★★ 10. The road not taken

Build the interface with `/WAIT`, as the Z80 designers intended, instead of holding the clock. The signal is already wired. Compare speed, size and complexity. The data sheet shows when the Z80 samples `/WAIT`.

## ★★★ 11. Digital archaeology

On [nkcforum.de](https://nkcforum.de/) you can find Rolf-Dieter Klein's original source code of the Grundprogramm 2.0 and the matching ROM image. Assemble the source and compare it with the ROM:

```sh
python3 tools/z80asm.py GRUNDTX.MAC --compare grund.bin
```

We got 8191 of 8191 bytes identical, after repairing a single flipped bit in the old floppy disk image. Can you find it? The programs are protected by copyright, so please use them for yourself and do not pass them on.

## ★★★ 12. Real hardware

With a Tang Nano 20K, a Z80 and four level shifters on a breadboard you could be the first person to run this design. Start with the [open points](open-points.md).
