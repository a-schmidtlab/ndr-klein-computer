#!/usr/bin/env python3
"""How high does the 5 V rail jump when a USB cable that already carries 5 V is plugged in?

    python3 checks/usb_hotplug.py         the board as it is, with the electronic fuse U103 (needs the Python package numpy)
    python3 checks/usb_hotplug.py --old   the first version of the board, with a simple fuse: 486 combinations (needs ngspice)

The inductance of the cable and the capacitors on the board form a resonant circuit. A sudden 5 V makes it overshoot, in the worst case to
nearly twice the voltage. The regulators U101 and U102 (TLV62569, data sheet SLVSDG1C p. 3) and the amplifier U603 (PAM8302A) allow 6.0 V at most.
A USB-C charger switches its 5 V on softly, after the plug is in. A USB-A charger with an A-to-C cable has them on the contacts all the time.

U103 (TPS25200, data sheet SLVSCJ0F) separates the board from the cable. Two cases are examined:
  1. Plugging in. U103 is still off and needs milliseconds to switch on (p. 6). The spike stays in front of it, where 20 V are allowed.
  2. A bad contact: the plug loses contact for a moment, the rail sinks, and the 5 V return while U103 is still on. Then U103 has to limit
     current and voltage. How fast it does so is stated only for a short circuit (3.5 us typically, p. 6). We assume the same time for the voltage.

This check is not part of run_checks.py: its result depends on assumptions (marked below) that only a measurement can settle.
The idea comes from a published review of another board that was designed with an AI, see docs/do-ai-designs-work.md.
"""
import itertools
import math
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LIMIT = 6.0                                    # V, absolute maximum of U101, U102, U603
FOLDER = Path(__file__).resolve().parents[1] / "out" / "hotplug"

# Values that are not known exactly are varied:
SOURCE = (5.0, 5.25, 5.5)                      # V, voltage on the cable
CABLE_UH = (0.5, 1, 2)                         # assumption: 0.5 to 1 uH per metre
CABLE_OHM = (0.05, 0.1, 0.2)                   # assumption: both wires and the contacts
FUSE_OHM = (0.02, 0.05, 0.08)                  # fuse of the first version, at most 0.08
REMAINING = (0.4, 0.6, 1.0)                    # assumption for the first version: this part of the capacitance is left under voltage
LEFT = (0.3, 0.45, 1.0)                        # new version: worst case, typical value from the manufacturer's curves (see checks/net_rules.py), no loss
CLAMP = (6.4, 7.0)                             # V, breakdown voltage of the protection diode D101 (SMF5.0A)


def simulate(number, v, uh, r_cable, r_fuse, k, clamp, simple=False):
    """First version of the board, with ngspice. Return the peak on +5V in volts and how long the rail stays above LIMIT in microseconds."""
    board = f"C1 p5 0 {22 * k}u" if simple else f"""C1 p5 e1 {22 * k}u
Re1 e1 0 4m
C2 p5 e2 {41 * k}u
Re2 e2 0 6m
C3 p5 0 1.4u
Rf5 p5 kb 0.3
C5 kb 0 {22 * k}u
Rf7 p5 io 0.3
C7 io 0 {10 * k}u
D1 0 p5 clamp
.model clamp D(BV={clamp} IBV=10m RS=0.15 IS=1e-12)"""
    #  C1 = C101, C2 = C102 C105 C202 C616 C617, C3 = the 100 nF capacitors, Rf5/C5 = F501 C517, Rf7/C7 = F701 C707
    file = FOLDER / f"run{number}.cir"
    file.write_text(f"""USB hot plug
V1 s 0 PWL(0 0 1u 0 1.05u {v})
R1 s a {r_cable}
L1 a vbus {uh}u
Rfuse vbus p5 {r_fuse}
{board}
.tran 20n 120u 0 20n
.meas tran peak MAX v(p5)
.meas tran above TRIG v(p5) VAL={LIMIT} RISE=1 TARG v(p5) VAL={LIMIT} FALL=1
.end
""", encoding="utf-8")
    text = subprocess.run(["ngspice", "-b", str(file)], capture_output=True, text=True).stdout
    file.unlink()
    peak, above = re.search(r"^peak\s*=\s*(\S+)", text, re.M), re.search(r"^above\s*=\s*(\S+)", text, re.M)
    if not peak:
        raise SystemExit("ngspice gave no result. Is it installed?")
    return float(peak.group(1)), float(above.group(1)) * 1e6 if above else 0.0


def model(on, v, uh, r_cable, k, clamp, v0, r_on=0.06, delay=3.5e-6, limit=2.43, protected=True, dt=4e-9, duration=80e-6):
    """All combinations at once, calculated step by step. Returns the highest voltage before and behind U103.

    v0: voltage on both sides at the start. Pessimistic: no load, no series resistance in the capacitors, the capacitors behind F501 and F701 left out,
    and the shutdown of U103 above 7.6 V at its input ignored."""
    import numpy as np
    c_in, c_out = 1e-6 * k, (87e-6 * k + 1.4e-6)                      # C109; C101 C102 C105 C202 C616 C617 and the 100 nF capacitors
    i, a, b = np.zeros_like(v), v0.copy(), v0.copy()                  # current in the cable, voltage before and behind U103
    peak_a, peak_b, tripped = a.copy(), b.copy(), np.full_like(v, np.inf)
    for step in range(int(duration / dt)):
        now = step * dt
        s = (a - b) / r_on if on else np.zeros_like(v)                # current through U103
        if on and protected:
            tripped = np.where(np.isinf(tripped) & ((s > limit) | (b > 5.55)), now, tripped)
            s = np.where(now > tripped + delay, np.where(b > 5.55, np.minimum(s, 0), np.minimum(s, limit)), s)
        i = i + dt * (v - r_cable * i - a) / (uh * 1e-6)
        a = a + dt * (i - s - np.maximum(a - clamp, 0) / 0.15) / c_in          # D101 conducts above its breakdown voltage
        b = b + dt * s / c_out
        peak_a, peak_b = np.maximum(peak_a, a), np.maximum(peak_b, b)
    return peak_a, peak_b


def new_board():
    import numpy as np
    # Test the test first: without U103 the model must reach the peak that can be calculated by hand (cable + U103 + capacitor in series)
    one = lambda x: np.array([float(x)])
    c, r = 87e-6 * 0.45 + 1.4e-6, 0.16
    d = r / 2 * math.sqrt(c / 1e-6)
    by_hand = 5 * (1 + math.exp(-math.pi * d / math.sqrt(1 - d * d)))
    simulated = model(True, one(5), one(1), one(0.1), one(0.45), one(99), one(0), protected=False)[1][0]
    print(f"Self-test, U103 without its protective functions: {by_hand:.2f} V by hand, {simulated:.2f} V simulated")
    if abs(by_hand - simulated) > 0.05:
        return 2
    cases = np.array(list(itertools.product(SOURCE, CABLE_UH, CABLE_OHM, LEFT, CLAMP))).T
    before, _ = model(False, *cases, np.zeros(cases.shape[1]))
    print(f"1. Plugging in, {cases.shape[1]} combinations: up to {before.max():.1f} V before U103 (20 V allowed), the 5 V rail is still off")
    cases = np.array(list(itertools.product(SOURCE, CABLE_UH, CABLE_OHM, LEFT, CLAMP, (2.4, 3.0, 3.5, 4.0, 4.5, 5.0)))).T
    before, behind = model(True, *cases)
    _, unprotected = model(True, *cases, protected=False)
    bad = int((behind > LIMIT).sum())
    print(f"2. Bad contact, {cases.shape[1]} combinations: up to {before.max():.1f} V before U103, up to {behind.max():.2f} V on the 5 V rail "
          f"(without its protective functions {unprotected.max():.2f} V)")
    print(f"{bad} of {cases.shape[1]} combinations exceed the limit of {LIMIT} V")
    return 1 if bad or before.max() > 20 else 0


def old_board():
    FOLDER.mkdir(parents=True, exist_ok=True)
    # Test the test first: for a plain resonant circuit the peak can be calculated by hand
    z, r = math.sqrt(1 / 13.2), 0.15
    d = r / (2 * z)
    by_hand = 5 * (1 + math.exp(-math.pi * d / math.sqrt(1 - d * d)))
    simulated, _ = simulate("_self_test", 5, 1, 0.1, 0.05, 0.6, 0, simple=True)
    print(f"Self-test, simple circuit: {by_hand:.2f} V by hand, {simulated:.2f} V simulated")
    if abs(by_hand - simulated) > 0.05:
        return 2
    cases = list(itertools.product(SOURCE, CABLE_UH, CABLE_OHM, FUSE_OHM, REMAINING, CLAMP))
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda c: simulate(c[0], *c[1]), enumerate(cases)))
    for v in SOURCE:
        some = [r for r, c in zip(results, cases) if c[0] == v]
        print(f"{v:.2f} V on the cable: peak {min(p for p, _ in some):.1f} to {max(p for p, _ in some):.1f} V, "
              f"above {LIMIT} V in {sum(p > LIMIT for p, _ in some)} of {len(some)} cases, for {max(t for _, t in some):.0f} us at most")
    bad = sum(p > LIMIT for p, _ in results)
    print(f"{bad} of {len(cases)} combinations exceed the limit of {LIMIT} V")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(old_board() if "--old" in sys.argv else new_board())
