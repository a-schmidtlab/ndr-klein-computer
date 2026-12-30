"""Frame of the board: outline, fiducials, net classes, supply planes on In2.

Coordinates in mm, seen from the component side, origin at the top left, x to the right, y downwards (KiCad).
100 × 100 mm: the largest size that JLCPCB makes with four layers at the reduced price.
"""
WIDTH, HEIGHT = 100.0, 100.0
CORNER_RADIUS = 3.0
HOLE_CLEAR_D = 7.0
FIDUCIALS = {"FID1": (9.0, 97.5), "FID2": (91.0, 2.5), "FID3": (91.0, 97.5)}

# Supply on In2: +5 V everywhere, with an island for +3.3 V and, under the FPGA, one for +1.0 V. (net, priority, polygon)
E = 0.5
PLANES_IN2 = [
    ("+5V", 1, [(E, E), (WIDTH - E, E), (WIDTH - E, HEIGHT - E), (E, HEIGHT - E)]),
    ("+3V3", 3, [(19, 14.5), (89.5, 14.5), (89.5, 48.3), (22, 48.3), (22, 66), (11.5, 66), (11.5, 45.2), (17.8, 45.2), (17.8, 33.5), (10, 33.5), (10, 25), (13, 25), (13, 21), (19, 21)]),
    ("+1V0", 5, [(11.5, 34.2), (21.75, 34.2), (21.75, 26.45), (30.85, 26.45), (30.85, 35.55), (22.9, 35.55), (19.6, 38), (11.5, 38)]),
]

# House brand, only with generate_layout.py --brand (see hw/README.md): footprint, x, y, seen from the component side, back side?
BRAND = [("SL_Logo_Horizontal_20mm_ENIG", 87.6, 74.4, False), ("SL_BoardID_18mm", 86.8, 41.4, True)]

# Net classes: input for the DRC, same values in router.cpp (clearance, width, via, drill in mm)
CLASSES = {
    "Default":  dict(clearance=0.127, track=0.13, via=0.45, drill=0.3, nets=[]),
    "HDMI":     dict(clearance=0.127, track=0.13, via=0.5, drill=0.3, dp_width=0.13, dp_gap=0.2, nets=["T_D*", "T_CK*", "H_D*", "H_CK*"]),
    "Rail":  dict(clearance=0.127, track=0.2, via=0.5, drill=0.3, nets=["+3V3", "+1V0", "VCC*", "FT_V*", "FT_1V8", "RP_1V1", "GND"]),
    "Power": dict(clearance=0.15, track=0.4, via=0.6, drill=0.3, nets=["+5V", "+5V_USB", "+5V_IO", "HDMI_5V", "SPK_P", "SPK_N"]),
    "Input":  dict(clearance=0.15, track=0.6, via=0.6, drill=0.3, nets=["VBUS", "SW_*"]),
}
