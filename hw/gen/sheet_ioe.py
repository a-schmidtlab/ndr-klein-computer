"""Sheet 7 ioe: inputs and outputs like the historical IOE card. Reading 30h/31h: 2 × 8 inputs, writing 30h/31h: 2 × 8 outputs, directly on the Z80 bus.

Full address decoding with two 74AHCT138:
  U A: A7 = A6 = 0, A5 = 1, A3 = A2 = A1 = 0 → IOE_1_N
  U B: IOE_1_N = 0, A4 = 1, /IORQ = 0; selected by A0, /RD, /WR → outputs 2/3 = write 30h/31h, 4/5 = read 30h/31h
During interrupt acknowledge /RD and /WR are inactive, so /M1 is not needed.
Hold time when writing: after /WR the Z80 holds the data (no. 35) for at least 60 ns at 4 MHz, a Z84C0010 at 8 MHz (2 clocks high, 3 low) for about 35 ns;
the 74AHCT138 takes at most 13 ns (distributor figure), and the register needs almost no hold time after its clock. A 74HCT138 (34 ns) would be too slow at 8 MHz.
"""
from blocks import C, R, RN, chosen


def draw(b):
    d = [f"D{i}" for i in range(8)]
    y = lambda used: {f"~{{Y{i}}}": used.get(i, "NC") for i in range(8)}
    v5 = {"VCC": "+5V", "GND": "GND"}
    chosen(b, "ahct138", "SN74AHCT138PWR", {"A0": "A1", "A1": "A2", "A2": "A3", "~{E0}": "A6", "~{E1}": "A7", "E2": "A5", **y({0: "IOE_1_N"}), **v5}, group="dec")
    C(b, "C0603 100n 50V", "+5V", "GND", group="dec")
    chosen(b, "ahct138", "SN74AHCT138PWR", {"A0": "A0", "A1": "RD_N", "A2": "WR_N", "~{E0}": "IOE_1_N", "~{E1}": "IORQ_N", "E2": "A4",
             **y({2: "IOE_WR30_N", 3: "IOE_WR31_N", 4: "IOE_RD30_N", 5: "IOE_RD31_N"}), **v5}, group="dec")
    C(b, "C0603 100n 50V", "+5V", "GND", group="dec")
    for k in (0, 1):
        inputs = [f"IN{k}_{i}" for i in range(8)]
        chosen(b, "hct245", "SN74HCT245PWR", {"A->B": "+5V", "CE": f"IOE_RD3{k}_N", **v5, **{f"A{i}": inputs[i] for i in range(8)}, **{f"B{i}": d[i] for i in range(8)}},
                 group=f"port{k}")
        C(b, "C0603 100n 50V", "+5V", "GND", group=f"port{k}")
        chosen(b, "hct273", "SN74HCT273PWR", {"~{Mr}": "ZRESET_N", "Cp": f"IOE_WR3{k}_N", **v5, **{f"D{i}": d[i] for i in range(8)}, **{f"Q{i}": f"Q{k}_{i}" for i in range(8)}},
                 group=f"port{k}")
        C(b, "C0603 100n 50V", "+5V", "GND", group=f"port{k}")
        RN(b, "rn10k", inputs[:4], "+5V", group=f"port{k}")
        RN(b, "rn10k", inputs[4:], "+5V", group=f"port{k}")
    for k, h in ((0, 0), (0, 4), (1, 0), (1, 4)):                 # 100 Ω in each output against short circuits and external voltage
        chosen(b, "rn100", "4x100", {**{str(i + 1): f"OUT{k}_{h + i}" for i in range(4)}, **{str(8 - i): f"Q{k}_{h + i}" for i in range(4)}}, group="out")
    header = {1: "+5V_IO", 2: "+5V_IO", 19: "GND", 20: "GND", 39: "GND", 40: "GND", 37: "STROBE0_N", 38: "STROBE1_N"}
    for i in range(8):
        header |= {3 + i: f"IN0_{i}", 11 + i: f"IN1_{i}", 21 + i: f"OUT0_{i}", 29 + i: f"OUT1_{i}"}
    chosen(b, "fuse05a", "0.5 A", {"1": "+5V", "2": "+5V_IO"}, group="conn")
    C(b, "C0603 10u 10V", "+5V_IO", "GND", group="conn")
    R(b, "R0603 120R", "IOE_WR30_N", "STROBE0_N", group="conn")
    R(b, "R0603 120R", "IOE_WR31_N", "STROBE1_N", group="conn")
    chosen(b, "header2x20", "I/O header", header, group="conn")
    b.note("Pin header (own pinout, not that of the IOE card): 1/2 +5 V, 3-10 inputs port 30h, 11-18 inputs port 31h, 19/20 ground,\n"
            "21-28 outputs port 30h, 29-36 outputs port 31h, 37/38 write strobe 30h/31h, 39/40 ground. After reset all outputs are 0.\n"
            "5 V levels, at most 4 mA per output. Do not drive the inputs while the board is switched off.")
