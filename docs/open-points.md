# Open points

What we do not know yet. Numbers that are missing have been solved.

| No. | Point | How to settle it |
|---|---|---|
| O1 | Finding a Z80. The classic chip is no longer made. For 4 MHz a Z84C0006/08, Z8400A or UA880D will do, for 8 MHz a Z84C0010/20. NMOS types draw up to 200 mA and need at least 4.75 V. | Buy two or three from different sellers; relabelled chips are common. Mind the voltage drop on fuse and cable |
| O3 | FPGA pin 4 carries the 27 MHz clock. According to UG115 it is also MODE2; according to UG229 this package has no MODE2. If it is read as 1 at power-up, the FPGA does not load from flash. | The Tang Nano 20K is wired the same way; start it from flash many times |
| O4 | Does avg67's ready-made file run on our board without a Z80? | Derived from the source code, to be checked on the hardware |
| O7 | Grundprogramm 2.0 can save only to cassette, 3.x also to a USB stick. We have neither. | Adapt the software. Until then the SD card works only under CP/M |
| O9 | The speed is solved in simulation (4.0, 5.8 and 7.0 MHz). The margin on real pins is calculated, not measured. | Start at 4 MHz on the Tang Nano, then raise `z80_speed_g` |
| O10 | The rotation of 46 parts in the assembly file is assumed. | Look at the manufacturer's preview when uploading |
| O11 | Dimension drawings of a few connectors are missing. The pads of the HDMI socket are 1.6 mm long instead of 2.6 mm. | Compare before ordering |
| O12 | Does the manufacturer solder the metal tabs of the sockets? | Ask, otherwise solder by hand |
| O13 | Plugging in a USB cable that already carries 5 V makes the voltage ring up to nearly 8 V. The electronic fuse U103 keeps this away from the board: in [simulation](../checks/usb_hotplug.py) the 5 V rail stays below 5.7 V, and 6.0 V are allowed. But its reaction time is stated only as a typical value, and for a short circuit only. Up to twice that time all is well; at three times, 4 of 972 combinations slightly exceed the limit. | Measure with an oscilloscope on the first board: plug in and wiggle a USB-A-to-C cable on a live charger |
| O15 | Plugging in a USB keyboard while the computer is running charges the capacitors in the keyboard. A rough simulation shows the 5 V rail dropping to 4.8 V (keyboard with 1 µF) or 4.2 V (10 µF) for some microseconds. An NMOS Z80 needs 4.75 V. | Plug in the keyboard before switching on. Measure on the first board; if necessary add a larger capacitor at the keyboard socket |

## State on 30 December 2026

The work pauses here. Everything that can be done without hardware up to this point is finished:

- **Schematic and board**, revision 0.1: 17 of 17 rules passed, 26 of 26 injected faults found, no DRC errors. The last changes were the electronic fuse at the USB input (O13) and larger capacitors at the inputs of the voltage regulators.
- **FPGA design**: passes all simulations, which also run on GitHub after every push.
- **Not done**: nothing has been ordered, built or measured.

To continue, take the next steps below. Before an order, O10, O11 and O12 have to be settled with the manufacturer's preview and drawings. O13 and O15 are measurements on the first board. All commands for generating the production data again are in [hw/README.md](../hw/README.md#run-it-yourself).

## Next steps

1. Get a Tang Nano 20K and a Z80.
2. Run avg67's file `NKC_Z80_PS2_KEYB_ADD_ROMS_PCB.fs` on the Tang Nano: picture, keyboard, SD card, starting from flash (O3).
3. Connect the Z80 and the level shifters to the Tang Nano on a breadboard, with the FPGA design from this repository. This is the moment of truth for lesson 4.
4. Only then order the board.

Did you try one of these steps? Please [open an issue](https://github.com/a-schmidtlab/ndr-klein-computer/issues) and tell us, above all if it did not work.
