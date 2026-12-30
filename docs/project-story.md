# The story of this project

The [history](history.md) tells what happened in 1984. This page tells how this repository came about, including the detours.

## The question

It began with a simple question in December 2026: could you build the NDR-Klein-Computer today, cheaply, on a single board? And is there still enough information to do it?

There was, but scattered. Some websites were gone, others survived only in the Internet Archive. The most valuable finds were the original manuals with their circuit diagrams, the source code of the main program, straight from the designer's floppy disk, and the work of *avg67*, who had rebuilt the computer in an FPGA.

We tested the find before we trusted it. We assembled the historical source code and compared the result with the contents of the original ROM chip. All 8191 bytes agreed, after one flipped bit in the old disk image had been repaired. Now we knew that the source was the real one.

## First concept, thrown away

The first plan was cautious: real chips for processor, memory and logic, and a ready-made FPGA module on top for the graphics. A complete concept existed, with memory map and timing calculation.

Then practice intervened. The module had a long delivery time. The memory chips needed a programming device that nobody had. And we wanted a board that arrives with its parts already soldered. Each of these reasons was small. Together they turned the plan upside down: put the FPGA itself on the board, move everything into it, and keep only the processor real.

The old concept went into a drawer. It was not wasted: its timing calculation showed where the difficulties would be.

## The missing piece

avg67's design contains everything except one thing: a way to attach a *real* Z80. That became our own contribution, the [bus interface](../fpga/rtl/z80_bus_interface.vhd), 300 lines of VHDL. Around it grew the test bench, and it is no accident that the test bench is three times as long.

The first version worked and was too slow. How it became faster is told in [lesson 4](lessons/04-the-speed-problem.md).

## The board

The schematic was written as a program from the start. The board was harder. A standard program for automatic routing did not manage the tight area around the FPGA, so we wrote our own, 260 lines of C++. It starts with a tangle in which wires are allowed to cross, and makes crossings more expensive in each round until none is left.

After all automatic checks were green, a review with fresh eyes still found capacitors in the wrong place and a supply line that was too thin. See [lesson 6](lessons/06-from-code-to-board.md).

## Who did the work

The design in this repository was developed with an AI: Claude, by the company Anthropic, working as a coding agent. A human set the goals, made the decisions about what to build and what to spend, and obtained documents the AI could not reach. The AI did the research, wrote the code, the schematic and the tests, and wrote most of these texts. The first complete design took two days.

You may find that impressive or worrying. For learning, two things matter:

- **The result needs checking all the more.** An AI makes mistakes, and it makes them in confident sentences. That is why there is so much emphasis here on data sheet pages, tests, and tests of the tests. Do not believe a claim in this repository because it is written there. Run it.
- **Reading is not understanding.** An AI can hand you a finished bus interface. It cannot hand you the moment when you see in the waveform *why* the clock stops there. That is what the [exercises](exercises.md) are for.

## Where it stands

| Part | State |
|---|---|
| FPGA design with bus interface | simulated, translated completely by the manufacturer's software; never run on a chip |
| Original software | boots in simulation and shows its menu |
| Schematic and board | finished, all checks passed; never manufactured |
| Real hardware | nothing yet |

The next step is a breadboard with a real Z80. Rolf-Dieter Klein's viewers of 1984 would have been further at this point: they would have soldered something. [Open points](open-points.md) lists what is still unknown.
