"""Net rules for the NKC single-board computer. Each rule receives the netlist and returns a list of messages (empty = passed).

The ERC of KiCad only knows pin types. These rules know what the circuit is meant to do."""
import re
from math import isclose

from netlist import ROOT, si_value

CST = ROOT / "external/avg67-nkc/tang_nano_20k/NKC_68k16_Z80/VHDL/GDP936X/syn_z80/Z80_SOC.cst"
RULES = {}


def rule(name):
    def decorator(f):
        RULES[name] = f
        return f
    return decorator


def with_value(nl, w):
    return sorted((b for b in nl.components.values() if b.value == w), key=lambda b: b.ref)


def single(nl, w):
    b = with_value(nl, w)
    assert len(b) == 1, f"{w}: {len(b)} found"
    return b[0]


def pin(nl, b, name):
    """Nets of the pins with this name."""
    return {n for n, ks in nl.nets.items() for k in ks if k.ref == b.ref and k.name == name}


def pin1(nl, b, name):
    n = pin(nl, b, name)
    assert len(n) == 1, f"{b.ref} {name}: {n}"
    return next(iter(n))


FPGA, Z80 = "GW2AR-LV18QN88C8/I7", "Z80"


def pulls(nl, net):
    """Resistors from this net to other nets, including resistor arrays: [(ohms, net)]."""
    out = []
    for b in {b.ref: b for b in nl.on_net(net)}.values():
        if b.value in ("4x10k", "4x100"):
            for i in range(1, 5):
                a, c = b.pins[str(i)], b.pins[str(9 - i)]
                if net in (a, c) and a != c:
                    out.append((1e4 if b.value == "4x10k" else 100.0, c if a == net else a))
        elif re.fullmatch(r"R\d+", b.ref) and len(b.pins) == 2:
            out.append((si_value(b.value), b.other_net(net)))
    return out


@rule("FPGA pins")
def fpga_pins(nl):
    """Assignment compared with avg67's pin list: same function on the same pin."""
    loc = {}
    for z in CST.read_text().splitlines():
        m = re.match(r'IO_LOC "([^"]+)"\s+(\d+)(?:,(\d+))?;', z)
        if m:
            loc[m[1]] = (m[2], m[3])
    fp = single(nl, FPGA).pins
    expected = {"refclk_i": "CLK27", "reset_i": "RESET_BTN", "Ps2Dat_io": "KB_DAT", "Ps2Clk_io": "KB_CLK", "Ps2MouseDat_io": "MS_DAT", "Ps2MouseClk_io": "MS_CLK",
            "nIRQ_i": "F_INT_N", "PWM_OUT_o": "PWM", "RxD_i": "UART_FPGA_RX", "TxD_o": "UART_FPGA_TX", "SD_SCK_o": "SD_CLK_R", "SD_nCS_o[0]": "SD_CS_N",
            "SD_MOSI_o": "SD_CMD", "SD_MISO_i": "SD_D0", "nkc_nRD_o": "F_RD_N", "nkc_nWR_o": "F_WR_N", "nkc_nIORQ_o": "F_IORQ_N", "driver_nEN_o": "F_OE_D_N",
            "driver_DIR_o": "F_DIR_D", "driver_DIR1_o": "F_OE_AL_N", "nkc_nreset_o": "F_RESET_N",
            **{f"nkc_DB[{i}]": f"F_D{i}" for i in range(8)}, **{f"nkc_ADDR_o[{i}]": f"F_A{i}" for i in range(8)}}
    out = [f"{s}: Pin {loc[s][0]} is on {fp[loc[s][0]]}, expected {n}" for s, n in expected.items() if fp[loc[s][0]] != n]
    for s, n in (("tmds_clk_p", "T_CK"), ("tmds_d_p[0]", "T_D0"), ("tmds_d_p[1]", "T_D1"), ("tmds_d_p[2]", "T_D2")):
        if (fp[loc[s][0]], fp[loc[s][1]]) != (n + "_P", n + "_N"):
            out.append(f"{s}: {fp[loc[s][0]]}/{fp[loc[s][1]]}")
    new = {"F_CLK": "10", "F_WAIT_N": "11", "F_MREQ_N": "13", "F_OE_AH_N": "32", "F_OE_ST_N": "79"}      # docs/reference.md
    out += [f"{n}: Pin {p} is on {fp[p]}" for n, p in new.items() if fp[p] != n]
    used = {p for v in loc.values() for p in v if p}
    out += [f"{n}: Pin {p} is already used by avg67" for n, p in new.items() if p in used]
    return out


def through(nl, b, net):
    """74x245 with pin names A0...A7/B0...B7: net on the other side."""
    for i in range(8):
        if pin1(nl, b, f"A{i}") == net:
            return pin1(nl, b, f"B{i}")
    return None


@rule("Addresses")
def addresses(nl):
    """Z80 A0-A15 reach F_A(i mod 8) through exactly one shifter; the enable matches the half; direction towards the FPGA."""
    z, out = single(nl, Z80), []
    for i in range(16):
        net = pin1(nl, z, f"A{i}")
        targets = [(pin1(nl, w, "CE"), through(nl, w, net)) for w in with_value(nl, "74LVC245APW") if through(nl, w, net)]
        expected = [("F_OE_AL_N" if i < 8 else "F_OE_AH_N", f"F_A{i % 8}")]
        if targets != expected:
            out.append(f"A{i}: {targets}, expected {expected}")
    for w in with_value(nl, "74LVC245APW"):
        if pin1(nl, w, "A->B") != "+3V3":
            out.append(f"{w.ref}: direction not fixed towards the FPGA")
    for s in ("MREQ", "IORQ", "RD", "WR"):
        net = pin1(nl, z, f"~{{{s}}}")
        targets = [(pin1(nl, w, "CE"), through(nl, w, net)) for w in with_value(nl, "74LVC245APW") if through(nl, w, net)]
        if targets != [("F_OE_ST_N", f"F_{s}_N")]:
            out.append(f"/{s}: {targets}")
    return out


@rule("Data")
def data(nl):
    z, w, out = single(nl, Z80), single(nl, "SN74LVC8T245PWR"), []
    for i in range(8):
        n = pin1(nl, z, f"D{i}")
        hits = [pin1(nl, w, f"A{k}") for k in range(1, 9) if pin1(nl, w, f"B{k}") == n]
        if hits != [f"F_D{i}"]:
            out.append(f"D{i}: {hits}")
        for t in with_value(nl, "SN74HCT245PWR"):
            if pin1(nl, t, f"B{i}") != n or not pin1(nl, t, f"A{i}").endswith(f"_{i}"):
                out.append(f"{t.ref}: bit {i} is wrong")
        for t in with_value(nl, "SN74HCT273PWR"):
            if pin1(nl, t, f"D{i}") != n or not pin1(nl, t, f"Q{i}").endswith(f"_{i}"):
                out.append(f"{t.ref}: bit {i} is wrong")
    # VCCB = 3.3 V: from 5 V it would need 3.5 V for a High, but an NMOS Z80 guarantees only 2.4 V.
    # DIR = 1 means A → B (datasheet); A = FPGA, so 1 = towards the Z80, like driver_DIR_o in avg67's design
    if (w.pins["2"], w.pins["22"], w.pins["1"], w.pins["23"]) != ("F_DIR_D", "F_OE_D_N", "+3V3", "+3V3"):
        out.append(f"{w.ref}: DIR/OE/VCCA/VCCB = {[w.pins[p] for p in ('2', '22', '1', '23')]}")
    return out


@rule("Idle levels")
def idle_levels(nl):
    """Before the FPGA is configured: enables high, reset and clock low, even against an FPGA pull-up of 0.21 mA (assumption)."""
    out = []
    for n in ("F_OE_AL_N", "F_OE_AH_N", "F_OE_ST_N", "F_OE_D_N", "F_WAIT_N", "F_INT_N", "FL_CS_N", "RP_SS_N", "RECONFIG_N"):
        if not [r for r, z in pulls(nl, n) if z == "+3V3"]:
            out.append(f"{n}: no pull-up to 3.3 V")
    for n in ("F_RESET_N", "F_CLK", "F_DIR_D", "MODE0", "RESET_BTN"):
        r = [r for r, z in pulls(nl, n) if z == "GND"]
        if not r or min(r) * 0.21e-3 > 0.8:
            out.append(f"{n}: pull-down missing or too weak {r}")
    for n in ("MREQ_N", "IORQ_N", "RD_N", "WR_N", "NMI_N", "BUSREQ_N", *[f"D{i}" for i in range(8)], *[f"A{i}" for i in range(16)]):
        if not [r for r, z in pulls(nl, n) if z == "+5V"]:
            out.append(f"{n}: no pull-up to 5 V")
    return out


@rule("Decoding")
def decoding(nl):
    """Simulate both 74AHCT138 from the netlist: all 256 ports, read/write/none, /IORQ."""
    u, out = with_value(nl, "SN74AHCT138PWR"), []
    inputs = {b.ref: {k: pin1(nl, b, k) for k in ("A0", "A1", "A2", "~{E0}", "~{E1}", "E2")} for b in u}
    outputs = {b.ref: {pin1(nl, b, f"~{{Y{i}}}"): i for i in range(8)} for b in u}
    target = {"IOE_WR30_N": (0x30, "w"), "IOE_WR31_N": (0x31, "w"), "IOE_RD30_N": (0x30, "r"), "IOE_RD31_N": (0x31, "r")}
    for port in range(256):
        for kind in "rw-":
            for iorq in (0, 1):
                p = {f"A{i}": port >> i & 1 for i in range(8)} | {"RD_N": int(kind != "r"), "WR_N": int(kind != "w"), "IORQ_N": iorq}
                p |= {f"A{i}": 1 for i in range(8, 16)} | {"+5V": 1, "GND": 0}
                for _ in range(2):                       # two passes, because one chip enables the other
                    for b in u:
                        e = {k: p.get(n, 1) for k, n in inputs[b.ref].items()}
                        enabled = e["E2"] and not e["~{E0}"] and not e["~{E1}"]
                        nr = e["A0"] + 2 * e["A1"] + 4 * e["A2"]
                        for n, i in outputs[b.ref].items():
                            p[n] = 0 if enabled and i == nr else 1
                for n, (expected, want_kind) in target.items():
                    want = 0 if (port, kind, iorq) == (expected, want_kind, 0) else 1
                    if p[n] != want:
                        out.append(f"{n}: port {port:02X}h {kind} /IORQ={iorq} → {p[n]}")
    for k in (0, 1):
        t = [b for b in with_value(nl, "SN74HCT245PWR") if pin1(nl, b, "CE") == f"IOE_RD3{k}_N"]
        q = [b for b in with_value(nl, "SN74HCT273PWR") if pin1(nl, b, "Cp") == f"IOE_WR3{k}_N"]
        if len(t) != 1 or len(q) != 1 or pin1(nl, t[0], "A->B") != "+5V" or pin1(nl, q[0], "~{Mr}") != "ZRESET_N":
            out.append(f"Port 3{k}h: chip not connected correctly")
    return out


@rule("Voltages")
def voltages(nl):
    out = []
    for net, fb, expected in (("+3V3", "FB_3V3", 3.3), ("+1V0", "FB_1V0", 1.0)):
        r = {z: x for x, z in pulls(nl, fb)}
        u = 0.6 * (1 + r[net] / r["GND"])
        if abs(u / expected - 1) > 0.02:
            out.append(f"{net}: {u:.3f} V")
    return out


EXPECTED_SUPPLY = {  # chip: {pin name or number: net}
    FPGA: {"VCORE": "+1V0", "VCCX": "+3V3", "VCCO_0": "+3V3", "VCCO_1": "+3V3", "VCCO_3": "+3V3", "VCCO_4": "VCCO_4", "VCCO_5": "VCCO_5", "VSS": "GND", "EPAD": "GND",
           "VCCPLLL": "VCCPLL_L", "VCCPLLR": "VCCPLL_R"},
    Z80: {"VCC": "+5V", "GND": "GND"}, "74LVC245APW": {"VCC": "+3V3", "GND": "GND"}, "SN74AHCT125PWR": {"VCC": "+5V", "GND": "GND"},
    "SN74AHCT138PWR": {"VCC": "+5V", "GND": "GND"}, "SN74HCT245PWR": {"VCC": "+5V", "GND": "GND"}, "SN74HCT273PWR": {"VCC": "+5V", "GND": "GND"},
    "FT2232HL": {"VCCIO": "+3V3", "VREGIN": "+3V3", "VCORE": "FT_1V8", "VREGOUT": "FT_1V8", "GND": "GND", "AGND": "GND", "TEST": "GND"},
    "RP2040": {"IOVDD": "+3V3", "USB_VDD": "+3V3", "ADC_AVDD": "+3V3", "VREG_VIN": "+3V3", "DVDD": "RP_1V1", "VREG_VOUT": "RP_1V1", "GND": "GND", "TESTEN": "GND"},
    "TPS25200DRVR": {"IN": "VBUS", "OUT": "+5V", "GND": "GND", "EPAD": "GND"}, "W25Q64JVSSIQ": {"VCC": "+3V3", "GND": "GND"}, "PAM8302AASCR": {"VDD": "+5V", "GND": "GND"},
    "TLV62569DBVR": {"VIN": "+5V", "EN": "+5V", "GND": "GND"}, "TF-01A": {"VDD": "+3V3", "VSS": "GND"}, "27 MHz": {"Vdd": "+3V3", "GND": "GND", "EN": "+3V3"},
    "93LC56BT-I/OT": {"VCC": "+3V3", "GND": "GND"}}


@rule("Power supply")
def supply(nl):
    out = []
    for w, expected in EXPECTED_SUPPLY.items():
        parts = with_value(nl, w)
        if not parts:
            out.append(f"{w} is missing")
        for b in parts:
            for name, net in expected.items():
                actual = pin(nl, b, name)
                if actual != {net}:
                    out.append(f"{b.ref} {name}: {actual}, expected {net}")
    return out


@rule("Input protection")
def input_protection(nl):
    """Voltage spikes from the USB cable end at the electronic fuse: nothing sensitive is connected before it, and it is wired as in its data sheet."""
    fuse, out = single(nl, "TPS25200DRVR"), []
    allowed = {"TPS25200DRVR", "SMF5.0A", "USBLC6-2SC6", "USB-C power and PC"}
    for b in nl.on_net("VBUS"):
        if b.value not in allowed and not (b.is_two_pin and b.ref[0] in "RC"):
            out.append(f"{b.ref} ({b.value}) is connected before the electronic fuse")
    if not any(b.value == "SMF5.0A" for b in nl.on_net("VBUS")):
        out.append("no protection diode at the USB input")
    en = pulls(nl, pin1(nl, fuse, "EN"))
    if len(en) != 1 or en[0][1] != "VBUS" or en[0][0] < 3e5:
        out.append(f"EN tolerates 7 V only and needs at least 300 kΩ to VBUS: {en}")
    limit = pulls(nl, pin1(nl, fuse, "ILIM"))
    if len(limit) != 1 or limit[0][1] != "GND" or not 33e3 <= limit[0][0] <= 1.1e6:
        out.append(f"resistor for the current limit: {limit}")
    elif (least := 97399 / (limit[0][0] * 1.01 / 1000) ** 1.015 - 30) < 2000:                 # data sheet equation 1, resistor 1 %
        out.append(f"current limit may act at {least:.0f} mA, the board needs 2000 mA")
    return out


@rule("Decoupling")
def decoupling(nl):
    """Every supply net has at least as many 100 nF capacitors as needed (one per IC pin; FPGA and RP2040 as in their reference designs)."""
    expected = {"+5V": 8, "+3V3": 26, "+1V0": 4, "RP_1V1": 2, "FT_1V8": 3, "VCCPLL_L": 1, "VCCPLL_R": 1, "VCCO_4": 1, "VCCO_5": 1, "FT_VPHY": 1, "FT_VPLL": 1}
    out = []
    for n, k in expected.items():
        actual = sum(1 for _, c in nl.capacitors(n, "GND") if isclose(c or 0, 1e-7))
        if actual < k:
            out.append(f"{n}: {actual} × 100 nF, expected {k}")
    c = sum(c or 0 for _, c in nl.capacitors("+1V0", "GND") if (c or 0) > 2e-5)
    if c < 43e-6:
        out.append(f"+1V0: {c * 1e6:.0f} µF at the regulator, TLV62569 table 4 requires 2 × 22 µF")
    return out


# Part of the capacitance that is left at a DC voltage, 25 °C. Read from the curves "DC Bias" of the manufacturer, product.samsungsem.com/mlcc, 30 Dec 2026
LEFT = {"CL21A226MAQNNNE": {"+1V0": 0.989, "+3V3": 0.677, "+5V": 0.487},           # 22 µF 25 V 0805
        "CL10A106KP8NNNC": {"+3V3": 0.443, "+5V": 0.283},                           # 10 µF 10 V 0603
        "CL10A475KO8NNNC": {"+1V0": 0.960, "+3V3": 0.696, "+5V": 0.501},            # 4.7 µF 16 V 0603
        "CL10A105KB8NNNC": {"+3V3": 0.816, "+5V": 0.656}}                           # 1 µF 50 V 0603


@rule("Capacitance under voltage")
def capacitance(nl):
    """TLV62569: 4.7 µF at the input is sufficient for most applications; at the output 22 µF (3.3 V) and 2 × 22 µF (1.0 V), of which half may be lost (data sheet table 4 and p. 10)."""
    def left(b, net):                                        # worst case: 20 % tolerance, 3.5 % for up to 60 °C
        return si_value(b.value) * LEFT.get(b.fields.get("MPN"), {}).get(net, 0) * 0.8 * 0.965
    large = {n: [left(b, n) for b, _ in nl.capacitors(n, "GND")] for n in ("+5V", "+3V3", "+1V0")}
    out = []
    k = sum(c >= 4.7e-6 for c in large["+5V"])
    if k < 3:
        out.append(f"+5V: {k} capacitors keep 4.7 µF, needed are 3 (USB input and both regulators)")
    for n, need in (("+3V3", 11e-6), ("+1V0", 22e-6)):
        c = sum(c for c in large[n] if c > 5e-6)             # only the large ones, they are placed at the regulator
        if c < need:
            out.append(f"{n}: {c * 1e6:.1f} µF left at the regulator, needed are {need * 1e6:.0f} µF")
    return out


@rule("Levels")
def levels(nl):
    """No 3.3 V chip sees a 5 V output or a pull-up to 5 V. Exceptions: the 5 V tolerant LVC245 inputs, dividers."""
    parts_3v3 = [FPGA, "RP2040", "FT2232HL", "W25Q64JVSSIQ", "TF-01A", "93LC56BT-I/OT"]
    outputs_5v = {"SN74AHCT125PWR", "SN74AHCT138PWR", "SN74HCT245PWR", "SN74HCT273PWR", Z80, "PAM8302AASCR"}
    out = []
    for n, ks in nl.nets.items():
        if n in ("GND", "+3V3") or n.startswith("+") or not any(nl.components[k.ref].value in parts_3v3 for k in ks if k.ref in nl.components):
            continue
        for r, z in pulls(nl, n):
            if z.startswith("+5V") or z == "VBUS":
                out.append(f"{n}: resistor {r:.0f} Ω to {z}")
        for k in ks:
            b = nl.components.get(k.ref)
            if b and b.value in outputs_5v and k.etype in ("output", "tri_state", "bidirectional"):
                out.append(f"{n}: 5 V output {k.ref}.{k.name}")
            if b and b.value == "SN74LVC8T245PWR" and k.name.startswith("B"):
                out.append(f"{n}: 5 V side of the data shifter")
    return out


@rule("Connectors")
def connectors(nl):
    """Every connector has ground; the outputs on the pin header are connected bit by bit to the register through 100 Ω."""
    out = [f"{b.ref} ({b.value}): no ground" for b in nl.components.values()
           if re.fullmatch(r"J\d+", b.ref) and "GND" not in b.pins.values()]
    j = single(nl, "I/O header")
    for k in (0, 1):
        for i in range(8):
            n = j.pins[str(21 + 8 * k + i)]
            if pulls(nl, n) != [(100.0, f"Q{k}_{i}")]:
                out.append(f"{n}: {pulls(nl, n)}")
    return out


@rule("HDMI")
def hdmi(nl):
    """FPGA pair → 100 nF → socket with correct polarity, 499 Ω to ground, ESD diode on the net."""
    h, out = single(nl, "HDMI-019S"), []
    for p in ("D2", "D1", "D0", "CK"):
        for v, z in (("P", "+"), ("N", "-")):
            n = pin1(nl, h, p + z)
            through_cap = [a for b, c in nl.capacitors(n) for a in [b.other_net(n)] if isclose(c or 0, 1e-7)]
            if through_cap != [f"T_{p}_{v}"]:
                out.append(f"{p}{z}: capacitor leads to {through_cap}")
            if [499.0, "GND"] != [x for t in pulls(nl, n) for x in t]:
                out.append(f"{p}{z}: termination {pulls(nl, n)}")
            if not any(b.value == "TPD4E05U06DQAR" for b in nl.on_net(n)):
                out.append(f"{p}{z}: no ESD protection")
    return out


@rule("Interfaces")
def interfaces(nl):
    """JTAG (ADBUS0-3 = TCK, TDI, TDO, TMS), crossed UART, flash, SD, keyboard according to the firmware."""
    f, ft, rp, out = single(nl, FPGA), single(nl, "FT2232HL"), single(nl, "RP2040"), []
    pairs = [(ft.pins["16"], f.pins["6"], "TCK"), (ft.pins["17"], f.pins["7"], "TDI"), (ft.pins["18"], f.pins["8"], "TDO"), (ft.pins["19"], f.pins["5"], "TMS"),
             (ft.pins["38"], f.pins["70"], "TXD → RxD_i"), (ft.pins["39"], f.pins["69"], "RXD ← TxD_o"),
             (rp.pins["14"], f.pins["18"], "GPIO11 → keyboard data"), (rp.pins["15"], f.pins["19"], "GPIO12 → keyboard clock"),
             (rp.pins["17"], f.pins["53"], "GPIO14 → mouse data"), (rp.pins["18"], f.pins["52"], "GPIO15 → mouse clock")]
    fl = next(b for b in with_value(nl, "W25Q64JVSSIQ") if b.pins["1"] == "FL_CS_N")        # the other one belongs to the RP2040
    pairs += [(fl.pins["1"], f.pins["60"], "flash CS"), (fl.pins["6"], f.pins["59"], "flash CLK"), (fl.pins["5"], f.pins["61"], "flash DI"), (fl.pins["2"], f.pins["62"], "flash DO")]
    sd = single(nl, "TF-01A")
    pairs += [(sd.pins["2"], f.pins["81"], "SD CS"), (sd.pins["3"], f.pins["82"], "SD CMD"), (sd.pins["7"], f.pins["84"], "SD D0")]
    out += [f"{t}: {a} ≠ {b}" for a, b, t in pairs if a != b]
    if f.pins["83"] not in [z for _, z in pulls(nl, sd.pins["5"])]:
        out.append("SD CLK does not reach the FPGA through a resistor")
    ah = single(nl, "SN74AHCT125PWR")
    z = single(nl, Z80)
    for fpin, inputs, out_, zpin in (("15", "5", "6", "26"), ("11", "9", "8", "24"), ("17", "12", "11", "16")):
        if f.pins[fpin] != ah.pins[inputs] or ah.pins[out_] != z.pins[zpin]:
            out.append(f"driver {inputs}→{out_}: FPGA {f.pins[fpin]}, Z80 {z.pins[zpin]}")
    if f.pins["10"] != ah.pins["2"] or z.pins["6"] not in [n for _, n in pulls(nl, ah.pins["3"])]:
        out.append("clock path to the Z80 is broken")
    return out


@rule("Single pins")
def single_pins(nl):
    return [f"{n}: only {ks[0].ref}.{ks[0].pin}" for n, ks in nl.nets.items() if len(ks) == 1 and not nl.unconnected(n)]


@rule("Order numbers")
def order_numbers(nl):
    return [f"{b.ref} {b.value}" for b in nl.components.values() if not b.not_in_bom and not re.fullmatch(r"C\d+", b.fields.get("LCSC", ""))]
