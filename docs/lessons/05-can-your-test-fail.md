# Lesson 5: can your test fail?

**You learn:** why green tests prove little on their own, and how to test a test.
**You need:** lesson 1. Lesson 4 helps.

## A smoke detector without a battery

A smoke detector that stays silent tells you one of two things: there is no fire, or the battery is empty. Tests are the same. "27 of 27 passed" is good news only if a faulty design would have failed.

So hold a match under it. We take the working design, build in a fault on purpose, and check that the test bench notices. This is called **mutation testing**, and the faulty copies are *mutants*.

```sh
sh fpga/sim/interface.sh mutants
```

```
caught:   address_high_byte_wrong
caught:   address_stale
...
All 17 faults were caught
```

The faults are in [mutate.py](../../fpga/sim/mutate.py). They are small and mean, like real mistakes:

- `edge_counted_wrong`: allows one clock edge too many in a rare situation.
- `both_shifters_on`: forgets to switch off one level shifter.
- `foreign_port_answered`: the FPGA answers for a port that belongs to another chip.
- `clock_stops_in_reset`: harmless for a modern Z80, fatal for an old one.

## The one that got away

It did not work at first try. The mutant `port_read_too_short` shortens the time for reading a port inside the FPGA. It should break the computer, but the test bench said: passed.

It turned out that our *test bench* was too kind. The imitated port register delivered its value immediately. In the real design it takes a read pulse and two more cycles. We corrected the imitation, and the mutant was caught.

Notice what happened: the mutant did not reveal a fault in the design. It revealed a fault in our picture of the design. No number of additional green runs would have shown that.

## A passed test and a black picture

Our example program draws lines and a greeting. At its first run the simulation reported `PASSED`. A second script even listed the text HELLO FROM 1984. The picture was completely black.

The reason was one wrong order of two instructions. The program put the pen down and then cleared the screen. But the "clear" command 7 also resets all registers of the graphics processor, including the pen. Everything was drawn with the pen in the air.

Both checks were right about what they checked. `PASSED` meant that the program had reached its end. The script saw the commands for the letters, but knew nothing about the pen. Nobody had asked whether anything was *visible*, until somebody looked. The script knows the pen by now. The lesson remains: **look at the result with your own eyes** at least once.

## Three more ways a test can lie

**It looks for something that is not there.** "No capacitor has the wrong value" is true if the script did not find any capacitors. Our rule checks for the circuit diagram ([checks/net_rules.py](../../checks/net_rules.py)) fail if the part they ask for does not exist. They have a mutation run, too.

**It only tries the extremes.** Slowest and fastest signals pass, so everything in between passes as well? Not necessarily. Signals depend on each other, and the worst case may hide in the middle:

```sh
sh fpga/sim/interface.sh sweep      # 270 runs with values in between
```

**It uses the same wrong assumption as the design.** The person who misreads a data sheet will build the mistake into the circuit *and* into the test. Against this only a second pair of eyes helps, or the real hardware.

## What our tests do not prove

- The design has never run on a real FPGA.
- The Z80 in the simulation is a model. It follows the data sheet as we understood it.
- Data sheets give maximum delays, but hardly any minimum. We assume 5 ns.
- SD card, sound and serial port are not simulated at all.

Such a list belongs to every test report. If somebody shows you test results without one, ask.

## Questions

1. Two of the changes in [exercise 7](../exercises.md) survive all tests. Is the test bench weak, or is the design more careful than necessary? How would you decide?
2. A mutant that changes only the speed, not the function, is called *equivalent* as far as our pass/fail test is concerned. How could you make the test catch it?

**Next:** [Lesson 6: from code to circuit board](06-from-code-to-board.md)
