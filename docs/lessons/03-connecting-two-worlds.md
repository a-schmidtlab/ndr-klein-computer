# Lesson 3: connecting two worlds

**You learn:** why you cannot simply wire an old chip to a new one, how to get 16 signals through 8 pins, and what a bus conflict is.
**You need:** lesson 2. A look at the [block diagram](../figures/block_diagram.png).

## Problem 1: they speak different voltages

The Z80 works with 5 V. The pins of the FPGA work with 3.3 V and are damaged by 5 V. The translators between them are called **level shifters**, small cheap chips such as the 74LVC245.

It also matters in the other direction. Is 3.3 V enough for the Z80 to see a "1"? The data sheet answers for each pin:

| Z80 input | needs at least | is 3.3 V enough? |
|---|---|---|
| data, control | 2.0 to 2.2 V | yes |
| **clock** | supply − 0.6 V, so 4.4 V | **no** |

That is why the clock goes through a 74AHCT125 that runs on 5 V. Miss this line in the data sheet, and the board works on Monday and fails on Tuesday, depending on the temperature.

A subtle one: the shifter for the data bus is supplied with 3.3 V on *both* sides, although one side faces the 5 V Z80. Run on 5 V it would want to see 3.5 V for a "1", but an old Z80 only guarantees 2.4 V. Its pins accept 5 V signals anyway. More supply voltage would have made the circuit worse.

## Problem 2: not enough pins

Count the wires of a Z80 connection: 16 address, 8 data, 8 control and clock signals. That makes 32. The FPGA design we build on already uses 49 of the 66 available pins, and 9 of the remaining 17 are needed to load the FPGA. A full address bus does not fit.

The solution is **multiplexing**: the upper half and the lower half of the address use the same 8 pins, one after the other. Each half has its own level shifter with an enable signal. Look at the diagram of lesson 2 again:

![Instruction fetch](../figures/bus_fetch.svg)

"Shifter A8–A15 on" is active first, and the shared pins show 01h. Then "shifter A0–A7 on", and they show 77h. Together: 0177h.

It costs time, about 100 ns for both halves. We pay with time because we cannot pay with pins. Trades like this are the daily work of an engineer.

## Problem 3: never talk at the same time

What if both shifters were on at once? One pulls a wire to 3.3 V, the other to 0 V. A large current flows, the level on the wire is undefined, and in the long run the chips are damaged. This is a **bus conflict**.

Look closely at the diagram: between the two enable signals there is always a small gap where the pins show a grey line. That is on purpose. Switching off takes time too, so the interface waits one cycle (25 ns) before it enables the other shifter. In the code these are the states `PAUSE1` and `PAUSE2`:

```vhdl
when PAUSE1 =>
  z_adr_lo_n_o <= '0';      -- the other shifter was switched off one cycle ago
  addr_state   <= LOW1;
```

The data bus has the same problem, only in both directions. When the Z80 ends a read, it may start driving the bus itself soon after. So the FPGA must let go quickly. The last two lines of the interface do that *without* the clock, by plain logic directly from the pin:

```vhdl
z_d_dir_o <= drive and not z_rd_n_i;
```

## Problem 4: nobody is in charge yet

When you switch on the power, the FPGA is empty. It takes a moment to load its configuration. What do the wires do until then? Without precaution they float, and each chip sees what it wants to see.

The cure is a handful of resistors that cost a fraction of a cent each. **Pull-ups** keep the shifters switched off until the FPGA wakes up. **Pull-downs** hold `/RESET` low, so the Z80 sleeps. "What happens in the first 100 milliseconds?" is a question to ask about every circuit.

## Problem 5: different clocks

The Z80's signals change at moments that have nothing to do with the 40 MHz clock inside the FPGA. If a flip-flop samples a signal at the very moment it changes, its output can hang between 0 and 1 for a while. This is called **metastability**. It cannot be avoided, only made harmless: sample the signal, wait a cycle, sample the result again. You find these pairs in the code as `mreq1` and `mreq`, `rd1` and `rd`.

The price: the FPGA learns about everything two to three cycles late, that is 50 to 75 ns. Remember that number for the next lesson.

## Questions

1. We could have taken an FPGA with more pins. What speaks against it? (Hint: [design decision D3 and D4](../design-decisions.md).)
2. Find the pull-up and pull-down resistors in [the CPU sheet](../../hw/gen/sheet_cpu.py). Why do `CLK` and `/RESET` have pull-*downs* while the enable signals have pull-*ups*?
3. The clock signal *to* the Z80 does not go through a synchroniser. Why not?

**Next:** [Lesson 4: the speed problem](04-the-speed-problem.md)
