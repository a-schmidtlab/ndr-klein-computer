#!/usr/bin/env python3
"""Check the schematic: ERC report and net rules.

    python3 checks/run_checks.py                out/erc.json and out/netlist.xml (first run: python3 hw/gen/generate.py)
    python3 checks/run_checks.py out/gen        other directory
    python3 checks/run_checks.py --mutate       puts faults into the netlist; every rule must find its fault

The --mutate run answers the question "would the check notice?" - a check that never fails proves nothing.
Exit code 0 only if everything passed.
"""
import copy
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import net_rules as nr  # noqa: E402
from netlist import ROOT, Netlist  # noqa: E402

# (type, text in the report, reason)
ERC_ALLOWED = [("pin_to_pin", "Symbol U204 Pin", "unused inputs of the control shifter tied to GND; the direction A→B is hard-wired")]


def erc(path: Path) -> list[str]:
    out = []
    for sheet in json.loads(path.read_text(encoding="utf-8"))["sheets"]:
        for v in sheet["violations"]:
            text = "; ".join(i["description"] for i in v.get("items", []))
            if v["severity"] == "error" or not any(v["type"] == t and x in text for t, x, _ in ERC_ALLOWED):
                out.append(f"{v['severity']} {v['type']}: {text[:140]}")
    return out


def run_rules(nl) -> dict[str, list[str]]:
    results = {}
    for name, f in nr.RULES.items():
        try:
            results[name] = f(nl)
        except Exception as e:  # a rule that cannot be evaluated has not passed
            results[name] = [f"could not be evaluated: {type(e).__name__}: {e}"]
    return results


def move_pin(nl, ref_value: str, pin: str, net: str, number=0):
    """Move a pin of the number-th component with this value to another net."""
    b = sorted((b for b in nl.components.values() if b.value == ref_value), key=lambda b: b.ref)[number]
    old = b.pins[pin]
    k = next(k for k in nl.nets[old] if k.ref == b.ref and k.pin == pin)
    nl.nets[old].remove(k)
    nl.nets.setdefault(net, []).append(k)
    b.pins[pin] = net


def swap(nl, value, p1, p2, number=0):
    b = sorted((b for b in nl.components.values() if b.value == value), key=lambda b: b.ref)[number]
    n1, n2 = b.pins[p1], b.pins[p2]
    move_pin(nl, value, p1, n2, number)
    move_pin(nl, value, p2, n1, number)


def set_value(nl, net, prefix, value):
    for b in nl.on_net(net):
        if b.ref.startswith(prefix):
            b.value = value


def pullup_to(nl, net, target):
    b = next(b for b in nl.on_net(net) if b.ref.startswith("R") and b.other_net(net) == "+3V3")
    p = next(p for p, n in b.pins.items() if n == "+3V3")
    k = next(k for k in nl.nets["+3V3"] if (k.ref, k.pin) == (b.ref, p))
    nl.nets["+3V3"].remove(k)
    nl.nets[target].append(k)
    b.pins[p] = target


def small_capacitor(nl, ref):
    b = nl.components[ref]
    b.value, b.fields["MPN"] = "10u", "CL10A106KP8NNNC"


MUTATIONS = [
    ("address lines swapped at the shifter", "Addresses", lambda n: swap(n, "74LVC245APW", "3", "4")),
    ("data lines swapped at the Z80", "Data", lambda n: swap(n, "Z80", "14", "15")),
    ("data shifter the wrong way round", "Data", lambda n: move_pin(n, "SN74LVC8T245PWR", "2", "+3V3")),
    ("data shifter at 5 V, NMOS level is not enough", "Data", lambda n: move_pin(n, "SN74LVC8T245PWR", "23", "+5V")),
    ("outputs swapped on the pin header", "Connectors", lambda n: swap(n, "I/O header", "21", "23")),
    ("only 22 µF at the 1.0 V regulator", "Decoupling", lambda n: move_pin(n, "22u", "1", "GND", 4)),
    ("FPGA pins 30 and 31 swapped", "FPGA pins", lambda n: swap(n, "GW2AR-LV18QN88C8/I7", "30", "31")),
    ("pull-up missing on an enable", "Idle levels", lambda n: move_pin(n, "4x10k", "1", "+3V3")),
    ("pull-down on reset 10k instead of 2k2", "Idle levels", lambda n: set_value(n, "F_RESET_N", "R", "10k")),
    ("decoder input A5 on A8", "Decoding", lambda n: move_pin(n, "SN74AHCT138PWR", "6", "A8")),
    ("/RD and /WR swapped at the decoder", "Decoding", lambda n: swap(n, "SN74AHCT138PWR", "2", "3", 1)),
    ("3.3 V divider wrong", "Voltages", lambda n: set_value(n, "FB_3V3", "R", "15k")),
    ("FPGA core supply on 3.3 V", "Power supply", lambda n: move_pin(n, "GW2AR-LV18QN88C8/I7", "22", "+3V3")),
    ("amplifier connected before the electronic fuse", "Input protection", lambda n: move_pin(n, "PAM8302AASCR", "6", "VBUS")),
    ("enable pin directly on the USB voltage", "Input protection", lambda n: move_pin(n, "TPS25200DRVR", "4", "VBUS")),
    ("current limit too low", "Input protection", lambda n: set_value(n, "EFUSE_ILIM", "R", "80.6k")),
    ("decoupling missing", "Decoupling", lambda n: [move_pin(n, "100n", "1", "GND", i) for i in range(20)]),
    ("small capacitor at a regulator input", "Capacitance under voltage", lambda n: small_capacitor(n, "C102")),
    ("small capacitor at the 3.3 V output", "Capacitance under voltage", lambda n: small_capacitor(n, "C104")),
    ("5 V pull-up on an FPGA pin", "Levels", lambda n: pullup_to(n, "KB_DAT", "+5V")),
    ("connector without ground", "Connectors", lambda n: move_pin(n, "PS/2 spare", "4", "NOWHERE")),
    ("HDMI pair with wrong polarity", "HDMI", lambda n: swap(n, "HDMI-019S", "1", "3")),
    ("open net", "Single pins", lambda n: move_pin(n, "Z80", "18", "HALT_X")),
    ("part without order number", "Order numbers", lambda n: n.components[sorted(n.components)[0]].fields.pop("LCSC")),
    ("UART crossed twice", "Interfaces", lambda n: swap(n, "FT2232HL", "38", "39")),
    ("TDI and TDO swapped", "Interfaces", lambda n: swap(n, "FT2232HL", "17", "18")),
]


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    folder = (ROOT / args[0]) if args else ROOT / "out"
    nl = Netlist(folder / "netlist.xml")
    if "--mutate" in sys.argv:
        good, before = 0, run_rules(nl)
        for text, rule, f in MUTATIONS:
            n = copy.deepcopy(nl)
            f(n)
            ok = not before[rule] and bool(run_rules(n)[rule])
            good += ok
            print(f"  {'found' if ok else 'NOT FOUND'}  {text} ({rule})")
        print(f"{good}/{len(MUTATIONS)} injected faults found")
        return 0 if good == len(MUTATIONS) else 1
    results = {"ERC": erc(folder / "erc.json"), **run_rules(nl)}
    for name, m in results.items():
        print(f"  {'ok    ' if not m else 'FAILED'}  {name}")
        for x in m[:12]:
            print(f"            {x}")
    n = sum(bool(m) for m in results.values())
    print(f"{len(results) - n}/{len(results)} passed, {len(nl.components)} components, {len(nl.nets)} nets")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
