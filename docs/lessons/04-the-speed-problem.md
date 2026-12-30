# Lesson 4: the speed problem

**You learn:** how to find out why something is slow, and how three small ideas won back nearly all of the lost time, without a single additional part.
**You need:** lessons 2 and 3.

This is a true story from this project, including the wrong turns.

## The situation

The memory of our computer is an SDRAM inside the FPGA. It is fast on average, but it has to share: the picture on the screen is read from it 60 times a second, the graphics processor draws into it, and it needs refresh pauses. Whoever comes at a bad moment waits, in the simulation up to 550 ns. The Z80 expects its data after 285 ns.

The classic answer is the pin `/WAIT`: the memory asks the Z80 to insert idle T states. But we have a stronger tool. **The FPGA makes the clock of the Z80.** If the data are not ready, we simply do not deliver the next clock edge. Time stands still for the Z80, and it never finds out.

The first version of the interface did exactly this. Whenever the Z80 started an access, it stopped the clock, read the address in two halves, fetched the data, let the clock go. Simple, correct, all tests green.

## Measure first

How fast is it? The honest measure is not a formula. We let the simulated computer start with its original software and counted clock edges:

> set to 4 MHz, reached **3.29 MHz**

18 % of the time was gone. Set to 8 MHz, the interface alone reached only about 5 MHz.

Where does it go? The clock stopped at *every* access, even when the data came from the fast ROM. Each stop was short, but a Z80 accesses memory all the time.

## Three ideas

**1. Know the future.** The interface waited for `/MREQ` before it read the address. But the Z80 puts the address on the bus *earlier*, and we know when: we make the clock! So the new interface reads the address after every falling clock edge, on suspicion. When `/MREQ` arrives, the address is already there. If it was not a memory access, nothing is lost.

**2. Stop as late as possible.** For an instruction, the Z80 needs the data at the rising edge of T3, not earlier. (For other reads it is even half a clock later, but we treat both alike.) So let the clock run through T2 and stop it only right before that edge, and only if the data are missing by then.

![Read from SDRAM](../figures/bus_held.svg)

This is such a read. The clock runs normally until the low phase of T2. The data are not ready yet, and the low phase gets longer, here by 350 ns. Before that the data bus shows an old value, D1h; at the right end you see 34h, the correct one. Then the clock continues as if nothing had happened. When the data come in time, there is no shaded area at all.

**3. Do not wait for writes.** When the Z80 writes, it does not need an answer. The FPGA takes the value, and the Z80 may continue while the memory is still busy storing it. Only if the next access comes too soon does it have to wait. This is called a *posted write*. Your PC does the same.

## The traps

*Counting edges.* When the interface notices an access, how many clock edges may still go out before it must stop? Exactly one. But the synchroniser reports the access 3 to 6 cycles late. If the report arrives right after a clock edge, that edge was already the permitted one. Getting this wrong by one gives a computer that works nearly always. In the code it is the signal `edge_ok`, with a long comment.

*Rubbish on the bus.* The first version of the new interface passed the value from the memory on to the Z80 before the memory had finished. The final value was right, but on the way the bus showed undefined levels. The monitors reported 194 bus conflicts per run. The test bench had earned its keep.

*Old chips need their clock.* Stopping the clock is not always allowed. The Z80 types from the 1970s and 80s keep their registers in tiny capacitors that leak. After 2000 ns without a clock edge they may forget. The longest stop we measured is 1225 ns, with a memory slower than the real one. That is also why the clock keeps running during reset.

## The result

Measured the same way as before, with the original software and a Z80 as slow as its data sheet permits:

| Clock set to | Z80 | before | after |
|---|---|---|---|
| 4 MHz | Z84C0008 | 3.29 MHz | **4.00 MHz** |
| 6.67 MHz | Z84C0008 | not available | **5.83 MHz** |
| 8 MHz | Z84C0010 | about 5 MHz (interface alone) | **7.03 MHz** |

At 4 MHz the clock now stands still for 0.1 % of the time.

The setting of 6.67 MHz was a gift of careful reading. A Z84C0008 is sold as an "8 MHz" chip, and we wanted to use it at that speed. Its data sheet asks for at least 55 ns high and 55 ns low. Our clock edges lie on a grid of 25 ns, and you cannot cut 125 ns into two such pieces. So we added a step that fits.

## What you can take away

1. Measure before you improve. The surprise was not the slow memory but the many short stops.
2. Ask what the other side *really* needs, and when.
3. Faster usually means "start earlier" or "do not wait", not "hurry up".
4. An optimisation adds special cases. Without a good test bench we would not have dared to do it.

And a caveat: all of this is simulated. The new version relies more on signals arriving on time, with a calculated margin of 10 to 20 ns. The first test on real hardware will show whether the calculation was right.

**Try it:** [exercises 5 to 8](../exercises.md) let you break and measure these ideas yourself.

**Next:** [Lesson 5: can your test fail?](05-can-your-test-fail.md)
