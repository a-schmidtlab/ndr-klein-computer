# Lesson 6: from code to circuit board

**You learn:** which steps lie between an idea and a manufactured board, and where mistakes hide.
**You need:** curiosity. KiCad 10 if you want to look around in the files.

Lessons 1 to 5 dealt with the inside of the FPGA. Now we need something to solder it to.

![The board, rendered](../figures/board_top.png)

## The chain

| Step | Question it answers | Here |
|---|---|---|
| Requirements | What must it do? What may it cost? | [design decisions](../design-decisions.md) |
| Schematic | Which pin is connected to which? | [hw/gen/](../../hw/gen/) |
| Rules check | Does the schematic contradict itself or the data sheets? | [checks/](../../checks/) |
| Placement | Where does each part go? | [placement.py](../../hw/layout/placement.py) |
| Routing | Which way does each connection take? | [hw/layout/](../../hw/layout/) |
| Production data | What does the factory get? | [fabrication.py](../../hw/scripts/fabrication.py) |

Each step can only be as good as the one before it. A wrong connection in the schematic becomes a perfectly manufactured wrong connection in copper.

## A schematic you can test

Our schematic is a program. It takes getting used to, but there is a reward: whatever is data can be checked automatically. Some rules that run after each change:

- Every pin is either connected or explicitly marked as unused. "Forgotten" is not possible.
- Every FPGA pin matches the pin list of the FPGA design. A swap would be nearly impossible to repair on the finished board.
- Every control signal has a defined level while the FPGA is still empty (lesson 3, problem 4).
- The resistors at the voltage regulators are recalculated: do they really give 3.3 V and 1.0 V?

And because of [lesson 5](05-can-your-test-fail.md) there is a counter-check: `run_checks.py --mutate` builds in faults and expects the rules to object.

## Copper has properties

On paper a connection is a line. On the board it is a strip of copper with resistance, capacitance and inductance. Three places where this decides whether the thing works:

- **HDMI** transports 400 million bits per second on each of three pairs of wires (this picture format). Both wires of a pair must be equally long and keep an exact distance to each other and to the ground layer below. These tracks were laid by hand.
- **Capacitors at the supply pins.** When a chip switches, it needs current within a nanosecond. The power supply is too far away, so a small capacitor next to each pin helps out. "Next to" is the important part.
- **Ground.** Every current flows in a circle. The way back is as important as the way there. One complete layer of the board is nothing but ground.

[hw/README.md](../../hw/README.md) shows the layers and explains all seven sheets.

## What it costs

Calculated on 30 December 2026 for the smallest order, two boards with all parts soldered on, prices in US dollars:

| Item | Amount |
|---|---|
| Parts (FPGA 87, USB chip 24) | 152 |
| Setup and solder stencil | 10 |
| Loading 38 types of parts that are not in the standard stock, 3 each | 114 |
| Soldering by hand, about 110 joints per board | 7 |
| **Total** | **about 280** |

The board itself, shipping, import tax and the Z80 come on top. Note the third line: *the number of different parts* costs nearly as much as the parts. A designer who uses the same resistor value twice saves 3 dollars.

## Before you order

A script finds rule violations. It does not find everything. This was found by reading once more with fresh eyes, after all automatic checks had passed:

- capacitors too far away from the chips they were meant for,
- a sensitive clock line on an unfortunate route,
- a 5 V supply that was too narrow in one place.

Later still, a [comparison with the published faults of other boards](../do-ai-designs-work.md#we-applied-this-to-our-own-board) brought up two things that everybody had overlooked:

- **A voltage spike when plugging in USB.** The remedy is one more chip for 42 cents. On a finished board the spike might have cost the voltage regulators.
- **Capacitors that are smaller than their label.** A ceramic capacitor of 10 µF in the small size 0603 has only 2.8 µF left when 5 V are applied. The value on the label is measured without voltage. A larger one of 22 µF in size 0805 keeps 10.7 µF.

Both now have a check of their own in [net_rules.py](../../checks/net_rules.py).

So review is a step of its own, preferably by somebody who did not design the thing. And there remains a list of [open points](../open-points.md) that no simulation can answer.

## Questions

1. The Z80 sits in a socket and is not soldered by the factory. Give two reasons.
2. Why does the board have four copper layers, although two would be cheaper?
3. The FPGA is about 60 % of the parts cost. What would you have to give up to get rid of it?

**Next:** [the exercises](../exercises.md)
