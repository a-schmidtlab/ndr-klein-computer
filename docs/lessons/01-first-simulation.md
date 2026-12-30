# Lesson 1: run a computer that does not exist

**You learn:** what a simulation of hardware is, how to run one, and how a test decides between pass and fail.
**You need:** a PC with Linux, macOS or Windows with WSL. No electronics, no FPGA board.
**Time:** about 30 minutes, most of it installation.

## Why simulate?

A mistake in a program costs you a minute: change a line, run it again. A mistake on a circuit board costs weeks and money, because the board has to be made again. So hardware designers run their circuits as a program first. The language for this is a *hardware description language*, here **VHDL**. The same source text can be simulated on your PC and translated into a configuration for an FPGA, a chip whose logic can be rewired.

The free simulator we use is called **GHDL**.

## Set up

1. Install Python 3, Git and GHDL. GHDL 6 is what we test with. Packages for Linux, macOS and Windows are on the [GHDL release page](https://github.com/ghdl/ghdl/releases). Older versions that come with a Linux distribution may work, but we have not tried them.
2. Get the repository and the design it builds on:

```sh
git clone https://github.com/a-schmidtlab/ndr-klein-computer
cd ndr-klein-computer
sh tools/fetch_external.sh
```

The second step downloads the FPGA design by *avg67*, a hobbyist who rebuilt the NKC in an FPGA. It contains the graphics, the sound and also a model of a Z80, which we use as our test subject.

## Run it

```sh
sh fpga/sim/interface.sh
```

After a few seconds you see 27 lines like this one:

```
PASSED Z84C0008 speed=0 timing=1, mean clock 3744 kHz, longest phase 125 ns high, 1050 ns low, hold time port 30h 127 ns
```

and finally `27 of 27 runs passed`.

## What just happened

You ran a small computer 27 times. It consists of:

- a **Z80** processor whose outputs are as slow as its data sheet allows ([z80_board.vhd](../../fpga/sim/z80_board.vhd)),
- the **bus interface**, the part we designed ([z80_bus_interface.vhd](../../fpga/rtl/z80_bus_interface.vhd)),
- a **memory** that answers after a random delay ([tb_z80_bus_interface.vhd](../../fpga/sim/tb_z80_bus_interface.vhd)).

The Z80 executes a real machine program, [test_program.mac](../../fpga/sim/test_program.mac). It writes to all 16 memory banks and reads the values back, copies blocks, uses ports, handles interrupts. If everything is right, it writes the value A5h to port FEh. The test bench waits for exactly that. If a comparison fails, the program writes the number of the failed test instead.

While the program runs, monitors watch the wires: Are the data stable early enough before the clock edge? Do two chips ever drive the same wire? Does the clock ever stop too long? A run only passes if the program is happy *and* the monitors saw nothing.

The 27 runs are combinations: four types of Z80, three clock speeds, three assumptions about how fast the signals are. Slow signals are not always the worst case. A signal that vanishes too early is just as bad.

## See it

Numbers are fine, but a picture is better:

```sh
sh fpga/sim/interface.sh wave
```

This writes `out/sim/interface.ghw`. Open it with [GTKWave](https://gtkwave.github.io/gtkwave/) or [Surfer](https://surfer-project.org/) and add the signals under `z80`: `clk_z`, `a_z`, `mreq_z`, `rd_z`, `d_z`. You are looking at the wires of a Z80. [Lesson 2](02-z80-bus-cycles.md) explains what they say.

## Now draw something

The big simulation contains the whole computer including the graphics. It runs any Z80 program you give it:

```sh
sh fpga/sim/system.sh program examples/hello.mac
```

This takes a few minutes, because your PC calculates every wire of the computer 40 million times per simulated second. The result is the picture that the HDMI output would show: `out/system/screen.png`.

![Text and two fans of lines](../figures/hello.png)

Change the text in [examples/hello.mac](../../examples/hello.mac) and run it again. You are now programming a computer from 1984 that has never been built.

**Next:** [Lesson 2: how a Z80 talks](02-z80-bus-cycles.md)
