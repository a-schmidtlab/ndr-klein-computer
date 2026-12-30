"""Sheet 1 power: 5 V from the USB-C socket, converted to 3.3 V and 1.0 V.

TLV62569 (datasheet section 8.2): L 2.2 µH, output C 22 µF, FB 0.6 V, V = 0.6 V · (1 + R1/R2).
Input: electronic fuse TPS25200 (data sheet SLVSCJ0F). A USB cable that already carries 5 V makes the input voltage ring up to twice its value when it is
plugged in. The TPS25200 withstands 20 V there, stays off for about 5 ms and then switches on softly; its output never exceeds 5.55 V. The regulators and
the amplifier tolerate 6.0 V. EN tolerates only 7 V, so it is connected through 300 kΩ (p. 11). Current limit with 43 kΩ: 2.09 to 2.43 A (equation 1, p. 16).
Ceramic capacitors lose capacitance under voltage. For the input of the regulator, 4.7 µF are sufficient in most applications (p. 10); it tolerates a loss of 50 % at its output (table 4);
the rule "Capacitance under voltage" in checks/net_rules.py calculates what is left.
Dividers as on the Tang Nano 20K (sheet POWER): 68k/15k → 3.32 V, 10k/15k → 1.00 V.
"""
from blocks import C, LED, R, TP, flag, chosen, part


def regulator(b, name, net, r1):
    chosen(b, "buck", "TLV62569DBVR", {"VIN": "+5V", "EN": "+5V", "GND": "GND", "SW": f"SW_{name}", "FB": f"FB_{name}"}, group=name)
    chosen(b, "inductor", "2.2 µH", {"1": f"SW_{name}", "2": net}, group=name, fields={"Rail": net})
    R(b, r1, net, f"FB_{name}", group=name)
    R(b, "R0603 15k", f"FB_{name}", "GND", group=name)
    C(b, "C0805 22u 25V", "+5V", "GND", group=name)             # 10.7 µF left at 5 V; a 10 µF capacitor in size 0603 would keep only 2.8 µF
    C(b, "C0402 100n 16V", "+5V", "GND", group=name)
    for _ in range(2 if name == "1V0" else 1):                 # table 4: below 1.2 V, 2.2 µH is approved with 2 × 22 µF
        C(b, "C0805 22u 25V", net, "GND", group=name)
    flag(b, net)


def draw(b):
    chosen(b, "tvs", "SMF5.0A", {"K": "VBUS", "A": "GND"}, group="in")
    chosen(b, "efuse", "TPS25200DRVR", {"IN": "VBUS", "OUT": "+5V", "EN": "EFUSE_EN", "ILIM": "EFUSE_ILIM", "~{FAULT}": "NC", "GND": "GND", "EPAD": "GND"}, group="in", ref="U103",
           fields={"Rail": "+5V"})
    C(b, "C0603 1u 50V", "VBUS", "GND", group="in", ref="C109")
    R(b, "R0603 300k", "VBUS", "EFUSE_EN", group="in", ref="R107")
    R(b, "R0603 43k", "EFUSE_ILIM", "GND", group="in", ref="R106")
    C(b, "C0805 22u 25V", "+5V", "GND", group="in")
    R(b, "R0603 2k2", "+5V", "LED_5V", group="in")
    LED(b, "LED0603 red", "LED_5V", "GND", group="in")
    regulator(b, "3V3", "+3V3", "R0603 68k")
    regulator(b, "1V0", "+1V0", "R0603 10k")
    for n in ("+5V", "+3V3", "+1V0", "GND", "GND"):
        TP(b, n, group="tp")
    for _ in range(4):
        part(b, "Mechanical:MountingHole", "M3", {}, footprint="MountingHole:MountingHole_3.2mm_M3", in_bom=False, group="tp")
    for n in ("GND", "VBUS"):
        flag(b, n)
    b.note("Electronic fuse U103, 2.1 A, at most 99 mΩ: 99 mV drop at 1 A. It keeps voltage spikes from the USB cable away from the board. An NMOS Z80 needs at least 4.75 V (PS0178):\n"
            "use a short USB cable and a supply rated for 2 A or more; on a PC port use a CMOS Z80 only.")
