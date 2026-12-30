"""Generate the project library hw/lib/nkc.kicad_sym.

    python3 hw/lib/symbols.py

Z80:           DIP-40 according to PS0178 fig. 2 (p. 5)
GW2AR-18_QN88: pin names from the Tang Nano 20K schematic (Sipeed 3923, sheet 1); QN88 pins 1 ... 88, pad 89 = VSS
74AHCT125_1:   four drivers in one symbol, pins from the SN74AHCT125 datasheet (TSSOP-14)
TPS25200:      pins from the data sheet SLVSCJ0F, table 4-1 (WSON-6, pad 7 = thermal pad)
All pins are grouped by function, not by their position on the package.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gen"))
from sexp import Sym, dump, parse  # noqa: E402

TARGET = Path(__file__).resolve().parent / "nkc.kicad_sym"
R = 2.54


def box(name: str, attrs: dict, left: list, right: list, half_w: float) -> list:
    """left/right: list of (number, name, type) or None (gap)."""
    n = max(len(left), len(right))
    top = round(n / 2) * R
    text = lambda k, w, y, hide: parse(f'(property "{k}" "{w}" (at 0 {y} 0) ' + ("(hide yes) " if hide else "") + "(effects (font (size 1.27 1.27))))")
    s = [Sym("symbol"), name, parse("(pin_names (offset 1.016))"), parse("(exclude_from_sim no)"), parse("(in_bom yes)"), parse("(on_board yes)"),
         text("Reference", attrs.get("Reference", "U"), top + 3.81, False), text("Value", attrs["Value"], top + 1.27, False)]
    s += [text(k, attrs[k], 0, True) for k in ("Footprint", "Datasheet", "Description")]
    bottom = top - (n + 0.0) * R
    s.append([Sym("symbol"), f"{name}_0_1", parse(f"(rectangle (start {-half_w} {top + R / 2}) (end {half_w} {bottom + R / 2}) "
                                                   "(stroke (width 0.254) (type default)) (fill (type background)))")])
    ps = []
    for rows, x, w in ((left, -half_w - R, 0), (right, half_w + R, 180)):
        for i, p in enumerate(rows):
            if p:
                nr, nm, etype = p
                ps.append(parse(f'(pin {etype} line (at {x} {round(top - i * R, 2)} {w}) (length 2.54) (name "{nm}" (effects (font (size 1.27 1.27)))) '
                                f'(number "{nr}" (effects (font (size 1.27 1.27)))))'))
    s.append([Sym("symbol"), f"{name}_1_1"] + ps)
    return s


def z80():
    a = {0: 30, 1: 31, 2: 32, 3: 33, 4: 34, 5: 35, 6: 36, 7: 37, 8: 38, 9: 39, 10: 40, 11: 1, 12: 2, 13: 3, 14: 4, 15: 5}
    d = {0: 14, 1: 15, 2: 12, 3: 8, 4: 7, 5: 9, 6: 10, 7: 13}
    n = lambda x: f"~{{{x}}}"
    left = [(6, "CLK", "input"), (26, n("RESET"), "input"), (24, n("WAIT"), "input"), (16, n("INT"), "input"), (17, n("NMI"), "input"),
             (25, n("BUSREQ"), "input"), None, (19, n("MREQ"), "tri_state"), (20, n("IORQ"), "tri_state"), (21, n("RD"), "tri_state"),
             (22, n("WR"), "tri_state"), None, (27, n("M1"), "output"), (28, n("RFSH"), "output"), (18, n("HALT"), "output"),
             (23, n("BUSACK"), "output"), None, None, None, None, None, None, None, (11, "VCC", "power_in"), (29, "GND", "power_in")]
    right = [(a[i], f"A{i}", "tri_state") for i in range(16)] + [None] + [(d[i], f"D{i}", "bidirectional") for i in range(8)]
    return box("Z80_DIP40", {"Value": "Z80", "Footprint": "Package_DIP:DIP-40_W15.24mm_Socket", "Datasheet": "https://www.zilog.com/docs/z80/ps0178.pdf",
                                "Description": "Z80 CPU in DIP-40 socket"}, left, right, 12.7)


FPGA = {4: "IOL7A", 5: "TMS", 6: "TCK", 7: "TDI", 8: "TDO", 9: "RECONFIG_N", 10: "IOL29A", 11: "IOL29B", 13: "IOL45A", 15: "IOL47A", 16: "IOL47B",
        17: "IOL49A", 18: "IOL49B", 19: "IOL51A", 20: "IOL51B", 25: "IOB6A", 26: "IOB6B", 27: "IOB8A", 28: "IOB8B", 29: "IOB14A", 30: "IOB14B",
        31: "IOB18A", 32: "IOB18B", 33: "IOB24A", 34: "IOB24B", 35: "IOB30A", 36: "IOB30B", 37: "IOB34A", 38: "IOB34B", 39: "IOB40A", 40: "IOB40B",
        41: "IOB43A", 42: "IOB42B", 47: "EXTR", 48: "IOR49B", 49: "IOR49A", 51: "IOR45A", 52: "IOR39A", 53: "IOR38B", 54: "IOR38A", 55: "IOR36B",
        56: "IOR36A", 57: "IOR35A", 59: "MCLK", 60: "MCS_N", 61: "MO", 62: "MI", 63: "IOR29A", 69: "IOT50A", 70: "IOT44B", 71: "IOT44A",
        72: "IOT40B", 73: "IOT40A", 74: "IOT34B", 75: "IOT34A", 76: "IOT30B", 77: "IOT30A", 79: "IOT27B", 80: "IOT27A", 81: "IOT17B", 82: "IOT17A",
        83: "IOT6B", 84: "IOT6A", 85: "IOT4B", 86: "IOT4A", 87: "MODE1", 88: "MODE0"}
FPGA_SUPPLY = {1: "VCORE", 22: "VCORE", 45: "VCORE", 66: "VCORE", 14: "VCCPLLL", 50: "VCCPLLR", 3: "VCCX", 12: "VCCX", 64: "VCCX",
                   78: "VCCO_0", 67: "VCCO_1", 58: "VCCO_3", 44: "VCCO_4", 23: "VCCO_5",
                   2: "VSS", 21: "VSS", 24: "VSS", 43: "VSS", 46: "VSS", 65: "VSS", 68: "VSS", 89: "EPAD"}


def fpga():
    assert not set(FPGA) & set(FPGA_SUPPLY) and set(FPGA) | set(FPGA_SUPPLY) == set(range(1, 90))
    etype = {8: "bidirectional", 47: "passive"}
    io = [(k, v, etype.get(k, "bidirectional")) for k, v in sorted(FPGA.items())]
    half = 34
    left = io[:half] + [None] + [(k, v, "power_in") for k, v in list(FPGA_SUPPLY.items())[:14]]
    right = io[half:] + [None] + [(k, v, "power_in") for k, v in list(FPGA_SUPPLY.items())[14:]]
    return box("GW2AR-18_QN88", {"Value": "GW2AR-LV18QN88C8/I7", "Footprint": "nkc:QFN-88-1EP_10x10mm_P0.4mm_EP6.74x6.74mm_Vias",
                                    "Datasheet": "https://www.gowinsemi.com/en/product/detail/38/", "Description": "Gowin FPGA GW2AR-18, SDRAM 64 Mbit, QN88"},
                  left, right, 17.78)


def ahct125():
    left = [(2, "1A", "input"), (1, "~{1OE}", "input"), None, (5, "2A", "input"), (4, "~{2OE}", "input"), None,
             (9, "3A", "input"), (10, "~{3OE}", "input"), None, (12, "4A", "input"), (13, "~{4OE}", "input"), None, (14, "VCC", "power_in")]
    right = [(3, "1Y", "tri_state"), None, None, (6, "2Y", "tri_state"), None, None, (8, "3Y", "tri_state"), None, None, (11, "4Y", "tri_state"),
              None, None, (7, "GND", "power_in")]
    return box("74AHCT125_1", {"Value": "SN74AHCT125PWR", "Footprint": "Package_SO:TSSOP-14_4.4x5mm_P0.65mm",
                                  "Datasheet": "https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf", "Description": "4 drivers, TTL inputs, 5 V"}, left, right, 7.62)


def tps25200():
    left = [(6, "IN", "power_in"), None, (4, "EN", "input"), None, (2, "ILIM", "passive")]
    right = [(1, "OUT", "power_out"), None, (3, "~{FAULT}", "open_collector"), (5, "GND", "power_in"), (7, "EPAD", "power_in")]
    return box("TPS25200", {"Value": "TPS25200DRVR", "Footprint": "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
                            "Datasheet": "https://www.ti.com/lit/ds/symlink/tps25200.pdf", "Description": "Electronic fuse 5 V with current limit and overvoltage clamp"},
               left, right, 7.62)


def main():
    lib = [Sym("kicad_symbol_lib"), [Sym("version"), Sym("20251024")], [Sym("generator"), "symbols_py"], [Sym("generator_version"), "10.0"],
           z80(), fpga(), ahct125(), tps25200()]
    TARGET.write_text(dump(lib) + "\n", encoding="utf-8")
    print(f"{TARGET.name}: 4 symbols")


if __name__ == "__main__":
    main()
