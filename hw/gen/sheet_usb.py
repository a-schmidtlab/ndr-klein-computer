"""Sheet 4 usb: USB-C with FT2232HL. Channel A = JTAG to the FPGA, channel B = serial port.

Wiring follows the FT2232H datasheet 2.6, fig. 6.1 (p. 50) and fig. 7.1 (p. 55). JTAG on ADBUS0-3 = TCK, TDI, TDO, TMS (MPSSE).
"""
from blocks import C, FB, R, flag, chosen


def draw(b):
    chosen(b, "usb_c", "USB-C power and PC", {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
             "CC1": "CC1", "CC2": "CC2", "D+": "USB_DP", "D-": "USB_DM", "SBU1": "NC", "SBU2": "NC", "SHIELD": "GND"}, group="usb")
    R(b, "R0603 5k1", "CC1", "GND", group="usb")
    R(b, "R0603 5k1", "CC2", "GND", group="usb")
    chosen(b, "usb_esd", "USBLC6-2SC6", {"1": "USB_DP", "6": "USB_DP", "3": "USB_DM", "4": "USB_DM", "2": "GND", "5": "VBUS"}, group="usb")
    pending = [f"ADBUS{i}" for i in range(4, 8)] + [f"ACBUS{i}" for i in range(8)] + [f"BDBUS{i}" for i in range(2, 8)] + [f"BCBUS{i}" for i in range(8)]
    chosen(b, "ft2232", "FT2232HL", {**{p: "NC" for p in pending}, "GND": "GND", "AGND": "GND", "TEST": "GND", "OSCI": "FT_XI", "OSCO": "FT_XO", "VPHY": "FT_VPHY",
             "VPLL": "FT_VPLL", "REF": "FT_REF", "DM": "USB_DM", "DP": "USB_DP", "VCORE": "FT_1V8", "VREGOUT": "FT_1V8", "VREGIN": "+3V3", "VCCIO": "+3V3",
             "~{RESET}": "FT_RESET_N", "ADBUS0": "JTAG_TCK", "ADBUS1": "JTAG_TDI", "ADBUS2": "JTAG_TDO", "ADBUS3": "JTAG_TMS", "BDBUS0": "UART_FPGA_RX",
             "BDBUS1": "UART_FPGA_TX", "~{SUSPEND}": "NC", "~{PWREN}": "NC", "EEDATA": "EE_DATA", "EECLK": "EE_CLK", "EECS": "EE_CS"}, group="ft")
    R(b, "R0603 12k", "FT_REF", "GND", group="ftr")
    R(b, "R0603 1k", "FT_RESET_N", "+3V3", group="ftr")
    chosen(b, "crystal12", "12 MHz", {"1": "FT_XI", "3": "FT_XO", "2": "GND", "4": "GND"}, group="ftr")
    C(b, "C0603 15p 50V", "FT_XI", "GND", group="ftr")
    C(b, "C0603 15p 50V", "FT_XO", "GND", group="ftr")
    for n in ("FT_VPHY", "FT_VPLL"):
        FB(b, "FB0603 120R 2A", "+3V3", n, group="ftc")
        C(b, "C0603 4u7 16V", n, "GND", group="ftc")
        C(b, "C0402 100n 16V", n, "GND", group="ftc")
        flag(b, n)
    C(b, "C0603 4u7 16V", "FT_1V8", "GND", group="ftc")
    for _ in range(3):
        C(b, "C0402 100n 16V", "FT_1V8", "GND", group="ftc")
    for _ in range(5):
        C(b, "C0402 100n 16V", "+3V3", "GND", group="ftc")
    chosen(b, "eeprom", "93LC56BT-I/OT", {"CS": "EE_CS", "CLK": "EE_CLK", "DI": "EE_DATA", "DO": "EE_DO", "VCC": "+3V3", "GND": "GND"}, group="ee")
    C(b, "C0402 100n 16V", "+3V3", "GND", group="ee")
    R(b, "R0603 2k2", "EE_DO", "EE_DATA", group="ee")
    for n in ("EE_CS", "EE_CLK", "EE_DO"):
        R(b, "R0603 10k", n, "+3V3", group="ee")
    b.note("12 MHz crystal with CL = 10 pF: 2 × 15 pF give 7.5 pF, plus about 3 pF from the tracks.\n"
            "With a blank EEPROM the chip enumerates as 0403:6010 (datasheet p. 55); openFPGALoader works with that.")
