# Open points

What we do not know yet. Numbers that are missing have been solved.

| No. | Point | How to settle it |
|---|---|---|
| O1 | Finding a Z80. The classic chip is no longer made. For 4 MHz a Z84C0006/08, Z8400A or UA880D will do, for 8 MHz a Z84C0010/20. NMOS types draw up to 200 mA and need at least 4.75 V. | Buy two or three from different sellers; relabelled chips are common. Mind the voltage drop on fuse and cable |
| O3 | FPGA pin 4 carries the 27 MHz clock. According to UG115 it is also MODE2; according to UG229 this package has no MODE2. If it is read as 1 at power-up, the FPGA does not load from flash. | The Tang Nano 20K is wired the same way; start it from flash many times |
| O4 | Does avg67's ready-made file run on our board without a Z80? | Derived from the source code, to be checked on the hardware |
| O7 | Grundprogramm 2.0 can save only to cassette, 3.x also to a USB stick. We have neither. | Adapt the software. Until then the SD card works only under CP/M |
| O9 | The speed is solved in simulation (4.0, 5.8 and 7.0 MHz). The margin on real pins is calculated, not measured. | Start at 4 MHz on the Tang Nano, then raise `z80_speed_g` |
| O10 | The rotation of 45 parts in the assembly file is assumed. | Look at the manufacturer's preview when uploading |
| O11 | Dimension drawings of a few connectors are missing. The pads of the HDMI socket are 1.6 mm long instead of 2.6 mm. | Compare before ordering |
| O12 | Does the manufacturer solder the metal tabs of the sockets? | Ask, otherwise solder by hand |
| O13 | Plugging in a USB cable that already carries 5 V can lift the 5 V rail above 6.0 V, the limit of U101, U102 and U603. In [simulation](../checks/usb_hotplug.py) this happens in 160 of 486 combinations of cable, fuse and capacitors, with peaks up to 7.8 V. The protection diode D101 responds too late, at 6.4 V. | **Before ordering:** add a capacitor of 100 µF with 0.1 to 0.2 Ω series resistance at the 5 V input (then 28 or 12 combinations remain), or choose regulators with a higher limit. Until then connect the cable to the board first, then to the charger |
| O14 | Ceramic capacitors lose capacitance under voltage. Is enough left at the regulators? | Compare the manufacturer's curves with the data sheet of the TLV62569 |

## Next steps

1. Get a Tang Nano 20K and a Z80.
2. Run avg67's file `NKC_Z80_PS2_KEYB_ADD_ROMS_PCB.fs` on the Tang Nano: picture, keyboard, SD card, starting from flash (O3).
3. Connect the Z80 and the level shifters to the Tang Nano on a breadboard, with the FPGA design from this repository. This is the moment of truth for lesson 4.
4. Only then order the board.

Did you try one of these steps? Please [open an issue](https://github.com/a-schmidtlab/ndr-klein-computer/issues) and tell us, above all if it did not work.
