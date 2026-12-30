# Lesson 2: how a Z80 talks

**You learn:** what a bus is, what happens on the wires while a processor reads one instruction, and how to read a timing diagram.
**You need:** lesson 1.

## Forty legs, three buses

The Z80 has 40 pins. Most of them belong to three groups:

- **Address bus, A0–A15.** The Z80 says *where*. 16 wires give 65,536 addresses.
- **Data bus, D0–D7.** Here the value travels, in both directions. It is a shared wire: whoever is addressed may speak, everyone else must be silent.
- **Control signals.** They say *what* and *when*: `/MREQ` (I mean memory), `/IORQ` (I mean a port), `/RD` (I want to read), `/WR` (I want to write).

The slash means *active low*: the signal is 0 when it says "yes".

The **clock** sets the pace. One clock period is called a T state. At 4 MHz it lasts 250 ns; light travels 75 metres in that time.

## One instruction, wire by wire

This diagram was not drawn by hand. [A script](../figures/timing_diagram.py) made it from a simulation run.

![Instruction fetch](../figures/bus_fetch.svg)

Follow it from left to right.

1. **T1, rising edge.** The Z80 starts an instruction fetch. It puts the address 0177h on the address bus. That takes up to 80 ns here, the Z84C0008 is not faster.
2. **T1, falling edge.** Now the address is stable, so the Z80 pulls `/MREQ` and `/RD` low: "Memory, please give me the byte at this address."
3. **T2.** The memory answers. The data lines were floating (grey line); now the value 79h appears.
4. **T3, rising edge.** This is the moment that counts. The Z80 looks at the data bus exactly here and takes what it finds. If the value came too late, the Z80 would execute some other instruction. It does not notice and does not complain.
5. **T3 and T4.** The Z80 decodes the instruction and meanwhile puts another address on the bus, 0015h. This is a *refresh*, a courtesy to the dynamic memory chips of the 1970s, which forget their contents unless someone touches them regularly.

What is 79h? Look it up in the test program:

```sh
python3 tools/z80asm.py fpga/sim/test_program.mac --list | grep 0177
```

It is `ld a,c`: copy register C to register A.

## The two deadlines

The data sheet [PS0178](https://faculty-web.msoe.edu/meier/ce1921/datasheets/z80.pdf) turns this story into numbers. Two of them matter for whoever builds the memory:

- **Setup time:** the data must be stable some time *before* the edge, 30 ns for this type.
- **Hold time:** when the Z80 writes, it keeps the data on the bus for a guaranteed time *after* `/WR` ends. If your circuit needs longer, it is out of luck.

Almost every timing problem in digital electronics is one of these two.

## A budget

How long does the memory have at 4 MHz? From the rising edge of T1 to the rising edge of T3 it is 2 × 250 = 500 ns. The Z80 itself uses up part of it: up to 60 ns after the falling edge of T1 until `/MREQ` is low, and 30 ns setup time at the end. From `/MREQ` to the data, that leaves

> 500 − 125 − 60 − 30 = **285 ns**

A comfortable time for a chip of 1984. At 8 MHz with a faster Z80 it is only 108 ns. And our memory sometimes needs more than 500 ns. [Lesson 4](04-the-speed-problem.md) is about that conflict.

## Questions

1. In the diagram, how much time passes between the falling edge of `/RD` and the valid data 79h? Use the 100 ns scale.
2. Why does the Z80 wait for the falling edge of T1 before it activates `/MREQ`, instead of doing it together with the address?
3. The row "8 shared FPGA pins" shows 01h, then 77h. Compare with the address 0177h. What is going on? (Answer in the next lesson.)

**Next:** [Lesson 3: connecting two worlds](03-connecting-two-worlds.md)
