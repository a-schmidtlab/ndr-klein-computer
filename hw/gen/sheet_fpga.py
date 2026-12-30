"""Sheet 3 fpga: GW2AR-18 with SPI flash, oscillator and supply. Wiring follows the Tang Nano 20K schematic (Sipeed 3923, sheet 1 and POWER).

Pin assignment: Z80_SOC.cst by avg67, new signals on pins that are free there (docs/reference.md).
Differences from the Tang Nano: VCCO_4/VCCO_5 through a ferrite bead instead of their own regulators; pull-up on RECONFIG_N.
"""
from blocks import C, FB, R, TP, flag, chosen, part

PINS = {   # FPGA pin → net; checks/net_rules.py compares it with Z80_SOC.cst
    4: "CLK27", 5: "JTAG_TMS", 6: "JTAG_TCK", 7: "JTAG_TDI", 8: "JTAG_TDO", 9: "RECONFIG_N", 10: "F_CLK", 11: "F_WAIT_N", 13: "F_MREQ_N",
    15: "F_RESET_N", 16: "F_OE_D_N", 17: "F_INT_N", 18: "KB_DAT", 19: "KB_CLK", 20: "F_OE_AL_N", 25: "F_WR_N", 26: "F_IORQ_N", 27: "F_A7",
    28: "F_RD_N", 29: "F_A5", 30: "F_DIR_D", 31: "F_A6", 32: "F_OE_AH_N", 33: "T_CK_P", 34: "T_CK_N", 35: "T_D0_P", 36: "T_D0_N", 37: "T_D1_P",
    38: "T_D1_N", 39: "T_D2_P", 40: "T_D2_N", 41: "F_D3", 42: "F_D2", 47: "EXTR", 48: "F_D7", 49: "F_D5", 51: "F_D6", 52: "MS_CLK", 53: "MS_DAT",
    54: "F_A0", 55: "F_A3", 56: "F_D1", 57: "FL_WP_N", 59: "FL_CLK", 60: "FL_CS_N", 61: "FL_DI", 62: "FL_DO", 63: "FL_HOLD_N", 69: "UART_FPGA_TX",
    70: "UART_FPGA_RX", 71: "SPARE1", 72: "PWM", 73: "SPARE2", 74: "F_A1", 75: "F_A2", 76: "F_D0", 77: "F_A4", 79: "F_OE_ST_N", 80: "SD_D2",
    81: "SD_CS_N", 82: "SD_CMD", 83: "SD_CLK_R", 84: "SD_D0", 85: "SD_D1", 86: "F_D4", 87: "RESET_BTN", 88: "MODE0"}


def draw(b):
    v = {**{p: "+1V0" for p in (1, 22, 45, 66)}, **{p: "+3V3" for p in (3, 12, 64, 78, 67, 58)}, 44: "VCCO_4", 23: "VCCO_5",
         14: "VCCPLL_L", 50: "VCCPLL_R", **{p: "GND" for p in (2, 21, 24, 43, 46, 65, 68, 89)}}
    chosen(b, "fpga", "GW2AR-LV18QN88C8/I7", {**PINS, **v}, group="fpga")
    R(b, "R0603 10k", "EXTR", "GND", group="r")
    for n, w, z in (("FL_CLK", "1k", "GND"), ("JTAG_TCK", "4k7", "GND"), ("MODE0", "1k", "GND"), ("RESET_BTN", "1k", "GND"),
                    ("JTAG_TDO", "4k7", "+3V3"), ("JTAG_TMS", "4k7", "+3V3"), ("RECONFIG_N", "4k7", "+3V3"),
                    ("FL_CS_N", "4k7", "+3V3"), ("FL_WP_N", "4k7", "+3V3"), ("FL_HOLD_N", "4k7", "+3V3")):
        R(b, f"R0603 {w}", n, z, group="r")
    chosen(b, "button", "Reset", {"1": "RESET_BTN_R", "2": "RESET_BTN"}, group="button")
    R(b, "R0603 330R", "+3V3", "RESET_BTN_R", group="button")
    C(b, "C0603 100n 50V", "RESET_BTN", "GND", group="button")
    chosen(b, "flash64", "W25Q64JVSSIQ", {"~{CS}": "FL_CS_N", "DO/IO_{1}": "FL_DO", "~{WP}/IO_{2}": "FL_WP_N", "GND": "GND", "DI/IO_{0}": "FL_DI",
             "CLK": "FL_CLK", "~{HOLD}/~{RESET}/IO_{3}": "FL_HOLD_N", "VCC": "+3V3"}, group="flash")
    C(b, "C0603 100n 50V", "+3V3", "GND", group="flash")
    chosen(b, "osc27", "27 MHz", {"EN": "+3V3", "GND": "GND", "OUT": "CLK27_R", "Vdd": "+3V3"}, group="flash")
    R(b, "R0603 22R", "CLK27_R", "CLK27", group="flash")
    C(b, "C0603 100n 50V", "+3V3", "GND", group="flash")
    for net, source in (("VCCPLL_L", "+1V0"), ("VCCPLL_R", "+1V0"), ("VCCO_4", "+3V3"), ("VCCO_5", "+3V3")):
        FB(b, "FB0603 120R 2A", source, net, group="pll")
        C(b, "C0603 4u7 16V", net, "GND", group="pll")
        C(b, "C0402 100n 16V", net, "GND", group="pll")
        flag(b, net)
    for _ in range(4):
        C(b, "C0402 100n 16V", "+1V0", "GND", group="c")
    C(b, "C0603 4u7 16V", "+1V0", "GND", group="c")
    for _ in range(6):
        C(b, "C0402 100n 16V", "+3V3", "GND", group="c")
    C(b, "C0603 4u7 16V", "+3V3", "GND", group="c")
    C(b, "C0603 4u7 16V", "+3V3", "GND", group="c")
    chosen(b, "header1x4", "Spare", {"1": "+3V3", "2": "SPARE1", "3": "SPARE2", "4": "GND"}, group="tp")
    for n in ("JTAG_TCK", "JTAG_TDI", "JTAG_TDO", "JTAG_TMS", "RECONFIG_N"):
        TP(b, n, group="tp")
    b.note("The reset button is on MODE1 (as on the Tang Nano 20K): do not press it while powering up, or the FPGA will not boot from flash.")
