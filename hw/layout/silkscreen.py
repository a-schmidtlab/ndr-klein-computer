"""Silkscreen: sockets, buttons, LEDs, pin headers, test points, operating hints. All other references appear on F.Fab only."""

TEXTS = [   # text, x, y, rotation, height
    ("LINE", 15.6, 3.2, 90, 1.0), ("HDMI", 37.0, 4.0, 90, 1.2), ("KEYBOARD", 56.7, 5.0, 90, 1.0), ("SERVICE", 69.7, 4.2, 90, 1.0),
    ("5 V + PC", 72.3, 4.2, 90, 1.0), ("SPEAKER", 4.3, 12.7, 0, 1.0), ("SD", 1.8, 48.6, 0, 1.2),
    ("RESET", 84.0, 89.5, 0, 1.2), ("BOOTSEL", 66.5, 34.8, 0, 1.0), ("HALT", 75.2, 62.6, 90, 1.0), ("RUN", 77.0, 62.6, 90, 1.0), ("5 V", 78.8, 63.0, 90, 1.0),
    ("5V", 24.0, 98.3, 0, 1.0), ("IN 30h", 30.4, 98.3, 0, 1.0), ("IN 31h", 40.5, 98.3, 0, 1.0), ("GND", 46.9, 98.3, 0, 1.0),
    ("OUT 30h", 53.2, 98.3, 0, 1.0), ("OUT 31h", 63.4, 98.3, 0, 1.0), ("WR", 69.7, 98.3, 0, 1.0), ("GND", 73.0, 98.3, 0, 1.0),
    ("3V3 71 73 GND", 5.3, 72.3, 270, 1.0), ("PS/2", 69.6, 28.5, 0, 1.0), ("Z80", 48.1, 62.6, 0, 3.0),
    ("NKC", 89.6, 62.4, 0, 4.0), ("Single-Board Computer", 89.6, 66.8, 0, 1.0), ("REV 0.1  12/2026", 89.6, 68.8, 0, 1.0),
    ("Supply 5 V, 2 A", 12.0, 82.0, 0, 1.0), ("Insert the Z80 only", 12.0, 84.4, 0, 1.0), ("once the FPGA runs", 12.0, 86.0, 0, 1.0),
]
TEST_POINTS = {"TP201": "CLK", "TP202": "RESET", "TP203": "M1", "TP204": "MREQ", "TP205": "IORQ", "TP206": "RD", "TP207": "WR", "TP104": "GND", "TP105": "GND",
              "TP101": "+5V", "TP102": "3V3", "TP103": "1V0"}
OFFSET = {"TP101": (-0.3, -1.9), "TP102": (1.9, -1.6)}            # name beside the test point instead of above it


def draw(p, branded=False):
    import pcbnew
    for t, x, y, rot, h in TEXTS:
        p.text(t, x, y, rot, h)
    p.text("Never use the sockets KEYBOARD and SERVICE at the same time", 50, 62.6, 0, 1.2, layer=pcbnew.B_SilkS)
    if not branded:                                            # the brand comes with its own board identification
        p.text("NKC Single-Board Computer  REV 0.1", 50, 60.2, 0, 1.5, layer=pcbnew.B_SilkS)
    for ref, name in TEST_POINTS.items():
        x, y = p.pad(ref, "1")
        dx, dy = OFFSET.get(ref, (0, -1.9))
        p.text(name, x + dx, y + dy, 0, 1.0)
