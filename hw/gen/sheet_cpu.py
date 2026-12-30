"""Sheet 2 cpu: Z80 in its socket, level shifters to the FPGA, drivers to the Z80.

A0-A7 and A8-A15 reach the FPGA one after the other over F_A0-F_A7 (docs/design-decisions.md, D5). All enables have pull-ups:
until the FPGA has loaded its configuration, the shifters are disabled. /RESET and CLK have 2.2 kΩ pull-downs; they also win against
the weak pull-ups that FPGA pins may have before configuration (assumed up to 0.21 mA: 0.46 V, safely below 0.8 V).
The clock input of the Z80 needs Vcc - 0.6 V (PS0178), hence a 74AHCT125 at 5 V.
Data shifter: its Z80 side runs from 3.3 V as well. From 5 V it would need 3.5 V for a High (0.7 · VCCB, datasheet p. 7), but an NMOS Z80
guarantees only 2.4 V (PS0178 p. 37). From 3.3 V it needs just 2.0 V; its pins tolerate 5 V, and 3.3 V is a valid High for the Z80 (2.0/2.2 V) and the 74HCT.
"""
from blocks import C, LED, R, RN, TP, chosen


def buffer(b, value, inputs, out, oe, **kw):
    chosen(b, "lvc245", value, {"A->B": "+3V3", "CE": oe, "VCC": "+3V3", "GND": "GND",
                                 **{f"A{i}": inputs[i] for i in range(8)}, **{f"B{i}": out[i] for i in range(8)}}, **kw)
    C(b, "C0603 100n 50V", "+3V3", "GND", **kw)


def draw(b):
    a, d = [f"A{i}" for i in range(16)], [f"D{i}" for i in range(8)]
    fa, fd = [f"F_A{i}" for i in range(8)], [f"F_D{i}" for i in range(8)]
    chosen(b, "z80_socket", "Z80", {**{x: x for x in a}, **{x: x for x in d}, "CLK": "ZCLK", "~{RESET}": "ZRESET_N", "~{WAIT}": "ZWAIT_N",
             "~{INT}": "ZINT_N", "~{NMI}": "NMI_N", "~{BUSREQ}": "BUSREQ_N", "~{MREQ}": "MREQ_N", "~{IORQ}": "IORQ_N", "~{RD}": "RD_N",
             "~{WR}": "WR_N", "~{M1}": "M1_N", "~{RFSH}": "NC", "~{HALT}": "HALT_N", "~{BUSACK}": "NC", "VCC": "+5V", "GND": "GND"}, group="cpu")
    C(b, "C0603 100n 50V", "+5V", "GND", group="cpu")
    C(b, "C0603 10u 10V", "+5V", "GND", group="cpu")

    buffer(b, "74LVC245APW", a[:8], fa, "F_OE_AL_N", group="w1")
    buffer(b, "74LVC245APW", a[8:], fa, "F_OE_AH_N", group="w1")
    buffer(b, "74LVC245APW", ["MREQ_N", "IORQ_N", "RD_N", "WR_N"] + ["GND"] * 4, ["F_MREQ_N", "F_IORQ_N", "F_RD_N", "F_WR_N"] + ["NC"] * 4,
            "F_OE_ST_N", group="w1")
    chosen(b, "lvc8t245", "SN74LVC8T245PWR", {"V_{CCA}": "+3V3", "V_{CCB}": "+3V3", "GND": "GND", "DIR": "F_DIR_D", "~{OE}": "F_OE_D_N",
             **{f"A{i + 1}": fd[i] for i in range(8)}, **{f"B{i + 1}": d[i] for i in range(8)}}, group="w2")
    C(b, "C0603 100n 50V", "+3V3", "GND", group="w2")
    C(b, "C0603 100n 50V", "+3V3", "GND", group="w2")
    chosen(b, "ahct125", "SN74AHCT125PWR", {"1A": "F_CLK", "1Y": "ZCLK_R", "2A": "F_RESET_N", "2Y": "ZRESET_N", "3A": "F_WAIT_N", "3Y": "ZWAIT_N",
             "4A": "F_INT_N", "4Y": "ZINT_N", "~{1OE}": "GND", "~{2OE}": "GND", "~{3OE}": "GND", "~{4OE}": "GND", "VCC": "+5V", "GND": "GND"}, group="w2")
    C(b, "C0603 100n 50V", "+5V", "GND", group="w2")
    R(b, "R0603 33R", "ZCLK_R", "ZCLK", group="w2")      # series resistor at the driver: damps reflections, so the Z80 sees one clean clock edge

    RN(b, "rn10k", ["F_OE_AL_N", "F_OE_AH_N", "F_OE_ST_N", "F_OE_D_N"], "+3V3", group="r")
    R(b, "R0603 2k2", "F_CLK", "GND", group="r")
    R(b, "R0603 2k2", "F_RESET_N", "GND", group="r")
    R(b, "R0603 2k2", "F_DIR_D", "GND", group="r")
    R(b, "R0603 10k", "F_WAIT_N", "+3V3", group="r")
    R(b, "R0603 10k", "F_INT_N", "+3V3", group="r")
    R(b, "R0603 10k", "NMI_N", "+5V", group="r")
    R(b, "R0603 10k", "BUSREQ_N", "+5V", group="r")
    RN(b, "rn10k", ["MREQ_N", "IORQ_N", "RD_N", "WR_N"], "+5V", group="r")
    for g in (d[:4], d[4:], a[:4], a[4:8], a[8:12], a[12:]):
        RN(b, "rn10k", g, "+5V", group="rn")

    R(b, "R0603 2k2", "+5V", "LED_HALT", group="led")          # 1.2 mA; /HALT may sink 2 mA (PS0178, IOL)
    LED(b, "LED0603 red", "LED_HALT", "HALT_N", group="led")
    R(b, "R0603 2k2", "ZRESET_N", "LED_RUN", group="led")
    LED(b, "LED0603 green", "LED_RUN", "GND", group="led")
    for n in ("ZCLK", "ZRESET_N", "M1_N", "MREQ_N", "IORQ_N", "RD_N", "WR_N"):
        TP(b, n, group="tp")
    b.note("Running avg67's ready-made bitstream (Z80 inside the FPGA): leave the socket empty. In that file pin 20 is fixed at 1, 32 and 79 are unused,\n"
            "so the pull-ups keep the three address and control shifters disabled. A Z80 in the socket would get no clock.\n"
            "First power-up: insert the Z80 only once the FPGA boots from flash (RUN LED is on).")
