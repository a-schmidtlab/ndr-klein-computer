"""Sheet 5 keyboard: RP2040 converting USB to PS/2 with the firmware ps2x2pico (MIT licence).

Pins used by the firmware (CMakeLists.txt): keyboard data GPIO11, clock GPIO12; mouse data GPIO14, clock GPIO15; PS/2 inputs GPIO3, 4, 6, 7
(unused here, pull-ups). The outputs work as open drain, so they fit the 3.3 V pins of the FPGA directly.
Wiring follows "Hardware design with RP2040", including the crystal: 1 kΩ is valid for at most 50 Ω series resistance (p. 11), hence ABM8 with 2 × 15 pF.
Loading the firmware: hold BOOTSEL, power up, connect the PC to the SERVICE socket (USB-C).
"""
from blocks import C, R, RN, TP, flag, chosen


def draw(b):
    used = {11: "KB_DAT", 12: "KB_CLK", 14: "MS_DAT", 15: "MS_CLK", 3: "RP_IN3", 4: "RP_IN4", 6: "RP_IN6", 7: "RP_IN7", 0: "RP_DEBUG"}
    gpio = {f"GPIO{i}" + (f"/ADC{i - 26}" if i > 25 else ""): used.get(i, "NC") for i in range(30)}
    chosen(b, "rp2040", "RP2040", {**gpio, "IOVDD": "+3V3", "USB_VDD": "+3V3", "ADC_AVDD": "+3V3", "VREG_VIN": "+3V3", "VREG_VOUT": "RP_1V1", "DVDD": "RP_1V1",
             "GND": "GND", "TESTEN": "GND", "XIN": "RP_XI", "XOUT": "RP_XO", "SWCLK": "RP_SWCLK", "SWDIO": "RP_SWDIO", "RUN": "RP_RUN",
             "USB_DM": "RP_DM", "USB_DP": "RP_DP", "QSPI_SD0": "RP_SD0", "QSPI_SD1": "RP_SD1", "QSPI_SD2": "RP_SD2", "QSPI_SD3": "RP_SD3",
             "QSPI_SCLK": "RP_SCLK", "~{QSPI_SS}": "RP_SS_N"}, group="rp")
    chosen(b, "flash64", "W25Q64JVSSIQ", {"~{CS}": "RP_SS_N", "DO/IO_{1}": "RP_SD1", "~{WP}/IO_{2}": "RP_SD2", "GND": "GND", "DI/IO_{0}": "RP_SD0",
             "CLK": "RP_SCLK", "~{HOLD}/~{RESET}/IO_{3}": "RP_SD3", "VCC": "+3V3"}, group="rp")
    C(b, "C0402 100n 16V", "+3V3", "GND", group="rp")
    chosen(b, "crystal12", "12 MHz", {"1": "RP_XI", "3": "RP_XO_Q", "2": "GND", "4": "GND"}, group="rpx")
    R(b, "R0603 1k", "RP_XO", "RP_XO_Q", group="rpx")
    C(b, "C0603 15p 50V", "RP_XI", "GND", group="rpx")
    C(b, "C0603 15p 50V", "RP_XO_Q", "GND", group="rpx")
    R(b, "R0603 10k", "RP_SS_N", "+3V3", group="rpx")
    R(b, "R0603 1k", "RP_SS_N", "RP_BOOT", group="rpx")
    chosen(b, "button", "BOOTSEL", {"1": "RP_BOOT", "2": "GND"}, group="rpx")
    R(b, "R0603 10k", "RP_RUN", "+3V3", group="rpx")
    for _ in range(9):
        C(b, "C0402 100n 16V", "+3V3", "GND", group="rpc")
    C(b, "C0603 1u 50V", "+3V3", "GND", group="rpc")
    C(b, "C0603 1u 50V", "RP_1V1", "GND", group="rpc")
    for _ in range(2):
        C(b, "C0402 100n 16V", "RP_1V1", "GND", group="rpc")

    R(b, "R0603 27R", "RP_DP", "KB_USB_DP", group="usb")
    R(b, "R0603 27R", "RP_DM", "KB_USB_DM", group="usb")
    chosen(b, "usb_esd", "USBLC6-2SC6", {"1": "KB_USB_DP", "6": "KB_USB_DP", "3": "KB_USB_DM", "4": "KB_USB_DM", "2": "GND", "5": "+5V"}, group="usb")
    chosen(b, "fuse05a", "0.5 A", {"1": "+5V", "2": "+5V_USB"}, group="usb")
    flag(b, "+5V_USB")
    C(b, "C0805 22u 25V", "+5V_USB", "GND", group="usb")
    C(b, "C0603 100n 50V", "+5V_USB", "GND", group="usb")
    chosen(b, "usb_a", "USB-A keyboard", {"VBUS": "+5V_USB", "D-": "KB_USB_DM", "D+": "KB_USB_DP", "GND": "GND", "Shield": "GND"}, group="usb")
    chosen(b, "usb_c", "USB-C service", {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "A4": "NC", "A9": "NC", "B4": "NC", "B9": "NC",
             "CC1": "SV_CC1", "CC2": "SV_CC2", "D+": "KB_USB_DP", "D-": "KB_USB_DM", "SBU1": "NC", "SBU2": "NC", "SHIELD": "GND"}, group="usb")
    R(b, "R0603 5k1", "SV_CC1", "GND", group="usb")
    R(b, "R0603 5k1", "SV_CC2", "GND", group="usb")

    RN(b, "rn10k", ["RP_IN3", "RP_IN4", "RP_IN6", "RP_IN7"], "+3V3", group="ps2")
    for n in ("KB_DAT", "KB_CLK", "MS_DAT", "MS_CLK"):
        R(b, "R0603 4k7", n, "+3V3", group="ps2")
    for n in ("KB_DAT", "KB_CLK"):
        R(b, "R0603 120R", n, f"PS2_{n[3:]}", group="ps2")
        chosen(b, "bat54s", "BAT54S", {"A": "GND", "K": "+3V3", "COM": n}, group="ps2")
    chosen(b, "header1x4", "PS/2 spare", {"1": "+5V_USB", "2": "PS2_DAT", "3": "PS2_CLK", "4": "GND"}, group="ps2")
    for n in ("RP_SWCLK", "RP_SWDIO", "RP_DEBUG", "RP_RUN"):
        TP(b, n, group="tp")
    b.note("USB-A and USB-C SERVICE share the single USB port of the RP2040: never use both sockets at the same time.\n"
            "The SERVICE socket supplies no power; the board is then powered through the other USB-C socket.\n"
            "PS/2 header: spare, for a real PS/2 keyboard; do not use it together with a USB keyboard.")
