"""Areas laid out by hand: HDMI, high-speed USB, 5 V input, switching regulators, FPGA core supply."""

import pcbnew

GND, P5 = "GND", "+5V"


def regulator(p, u, sgn, sw, fb, out):
    """TLV62569: local coordinates of the IC as drawn; sgn = 1 or -1 (rotated by 180°). The parts are placed in placement.py."""
    x0, y0 = p.pad(u, "2")[0] + sgn * 1.1375, p.pad(u, "2")[1]
    g = lambda x, y: (round(x0 + sgn * x, 4), round(y0 + sgn * y, 4))
    G = lambda *pk: [g(*q) for q in pk]
    p.zone(sw, "F", G((-1.9, 0.55), (-0.4, 0.55), (-0.4, 1.35), (-2.3, 1.35), (-2.3, 3.1), (-3.6, 3.1), (-3.6, -0.7), (-2.4, -0.7), (-2.4, 0.55)), priority=40, full=True)
    p.zone(P5, "F", G((0.45, 0.6), (3.5, 0.6), (3.5, 1.25), (2.5, 1.35), (2.5, 3.5), (0.7, 3.5), (0.7, 1.4), (0.45, 1.4)), priority=30, full=True)
    p.vias(P5, G((2.1, 1.75), (2.1, 2.45), (2.1, 3.15)), 0.6, 0.3)
    p.track(P5, G((-1.1375, -0.95), (-1.1375, -1.85)), 0.3)
    p.via(P5, *g(-1.1375, -1.85), 0.6, 0.3)
    # ground: input capacitor, IC and output capacitor over a short path (this loop carries the switching current)
    p.track(GND, G((-1.1375, 0), (0.02, 0), (0.02, 2.3), (-0.42, 2.75)), 0.35)
    p.via(GND, *g(0.1, 0), 0.5, 0.3)
    p.zone(GND, "F", G((-4.6, 2.2), (0.6, 2.2), (0.6, 5.7), (-4.6, 5.7)), priority=20, full=True)
    p.vias(GND, G((-0.4, 3.75), (-1.2, 3.75), (-1.2, 2.9), (-2.6, 4.5), (-2.6, 5.2), (-1.9, 4.5)))
    # output, and feedback taken after the output capacitor behind the inductor
    p.zone(out, "F", G((-6.6, -0.7), (-5.4, -0.7), (-5.4, 3.6), (-5.05, 3.8), (-5.05, 5.8), (-4.5, 5.8), (-4.5, 6.6), (-6.7, 6.6), (-6.7, 4.0), (-6.6, 4.0)), priority=40, full=True)
    p.vias(out, G((-6.3, 6.2), (-5.6, 6.2), (-4.9, 6.2)), 0.6, 0.3)
    p.track(out, G((-0.42, -2.8), (-5.6, -2.8), (-6.0, -2.4), (-6.0, 0.0)), 0.25)
    p.track(fb, G((1.1375, -0.95), (1.1375, -2.7)), 0.2)
    p.track(fb, G((1.1375, -1.05), (1.5, -1.4), (2.875, -1.4)), 0.2)


def hdmi(p):
    """Four pairs from the FPGA (top, order D2- D2+ D1- ...) to the socket (D2+ D2- D1+ ...): each pair crosses once with two vias."""
    b = 0.13
    c = [round(21.0 + 1.2 * i, 3) for i in range(8)]                       # columns of R and C
    gap = [c[0] - 0.6, c[1] - 0.6] + [x + 0.6 for x in c[2:]]           # the track to the ESD diode runs beside it
    pairs = ["D2", "D1", "D0", "CK"]
    nets = [f"{q}_{v}" for q in pairs for v in "PN"]                      # order at the socket
    p.place("U601", 23.7, 13.9, 90)
    p.place("U602", 26.85, 13.9, 90)
    for i, n in enumerate(nets):
        ci = c[i]
        nr = 601 + i
        p.place(f"R{nr}", ci, 18.1, 90)                                    # pad 1 (signal) at the bottom, ground at the top
        p.place(f"C{nr}", ci, 20.1, 90)                                    # pad 1 (FPGA) at the bottom
        assert p.fp[f"C{nr}"].Pads()[1].GetNetname() == f"H_{n}"
        st = {"D2_P": "1", "D2_N": "3", "D1_P": "4", "D1_N": "6", "D0_P": "7", "D0_N": "9", "CK_P": "10", "CK_N": "12"}[n]
        esd = "U601" if i < 4 else "U602"
        bottom, top = [("1", "10"), ("2", "9"), ("4", "7"), ("5", "6")][i % 4]
        a, e = sorted((p.pad(esd, bottom), p.pad(esd, top)), key=lambda q: q[1])
        s = p.pad("J601", st)
        p.track(f"H_{n}", [s, (s[0], 11.95), (a[0], 12.6), a, e, (e[0], 14.65), (gap[i], 16.4), (gap[i], 18.3), (ci, 18.58), (ci, 19.62)], b)
        p.track(GND, [(ci, 17.62), (ci, 16.95)], 0.25)
        p.via(GND, ci, 16.95, 0.5, 0.3)
    for esd in ("U601", "U602"):
        a, e = p.pad(esd, "3"), p.pad(esd, "8")
        x = a[0]
        p.track(GND, [(x, max(a[1], e[1])), (x, 12.75)], 0.25)
        p.via(GND, x, 12.75, 0.5, 0.3)
    for st in ("2", "5", "8", "11"):
        x, y = p.pad("J601", st)
        p.track(GND, [(x, y), (x, 9.4)], 0.25)
        p.via(GND, x, 9.4, 0.5, 0.3)
    for k, q in enumerate(pairs):
        left, right = c[2 * k], c[2 * k + 1]
        pin = {"D2": ("39", "40"), "D1": ("37", "38"), "D0": ("35", "36"), "CK": ("33", "34")}[q]
        xp, y = p.pad("U301", pin[0])
        xn, _ = p.pad("U301", pin[1])
        p.track(f"T_{q}_N", [(xn, y), (xn, 25.5), (left, 22.9), (right, 21.2), (right, 20.58)], b)
        p.track(f"T_{q}_P", [(xp, y), (xp, 25.5), (right, 22.9)], b)
        p.via(f"T_{q}_P", right, 22.9, 0.5, 0.3)
        p.track(f"T_{q}_P", [(right, 22.9), (left, 21.45)], b, "B")
        p.via(f"T_{q}_P", left, 21.45, 0.5, 0.3)
        p.track(f"T_{q}_P", [(left, 21.45), (left, 20.58)], b)


def fpga_core(p):
    """1.0 V: at each corner one via in the ring between the pads and the ground area, with the capacitor outside."""
    mx, my = 26.3, 31.0
    for pin, c in (("1", "C315"), ("22", "C312"), ("45", "C313"), ("66", "C314")):
        x, y = p.pad("U301", pin)
        vx = -1 if x < mx else 1
        vy = -1 if y < my else 1
        v = (round(mx + vx * 3.98, 3), round(my + vy * 3.98, 3))
        p.track("+1V0", [(x, y), (v[0] + vx * 0.2, y), v], 0.2)
        p.via("+1V0", *v, 0.5, 0.3)
        q = p.pad(c, "1")
        p.track("+1V0", [(x, y), (x + vx * 0.6, y), (x + vx * 0.6 + vx * (abs(q[0] - x) - 0.6), y + vy * (abs(q[0] - x) - 0.6)), q], 0.2)


    # ground pins: connected to the zone without thermal relief, plus a short path inwards to the thermal pad
    for pad in p.fp["U301"].Pads():
        if pad.GetNetname() != GND or pad.GetNumber() == "89":
            continue
        x, y = p.pad("U301", pad.GetNumber())
        dx, dy = x - mx, y - my
        s = lambda v: 1 if v > 0 else -1
        if abs(dx) > abs(dy):
            route = [(x, y), (mx + s(dx) * 4.6, y), (mx + s(dx) * 4.17, my + s(dy) * 3.37), (mx + s(dx) * 3.9, my + s(dy) * 3.1), (mx + s(dx) * 3.2, my + s(dy) * 3.1)]
        else:
            route = [(x, y), (x, my + s(dy) * 4.6), (mx + s(dx) * 3.37, my + s(dy) * 4.17), (mx + s(dx) * 3.1, my + s(dy) * 3.9), (mx + s(dx) * 3.1, my + s(dy) * 3.2)]
        p.track(GND, route, 0.15)


def usb(p):
    b = 0.16
    d, m = "USB_DP", "USB_DM"
    a6, a7, b6, b7 = (p.pad("J401", n) for n in ("A6", "A7", "B6", "B7"))
    p.track(m, [a7, (a7[0], 6.3), (b7[0], 6.3), b7], b)
    p.track(d, [a6, (a6[0], 8.4), (a6[0] - 0.2, 8.6), (b6[0], 8.6)], b)
    p.track(d, [b6, (b6[0], 9.4), p.pad("U401", "6"), p.pad("U401", "1"), (78.05, 12.9), (79.25, 14.1), (79.25, 21.0), p.pad("U402", "8")], b)
    p.track(m, [b7, (b7[0], 9.4), p.pad("U401", "4"), p.pad("U401", "3"), (79.95, 13.6), (79.61, 13.94), (79.61, 20.7), (79.75, 20.84), p.pad("U402", "7")], b)
    # VBUS: right-hand contacts straight to the electronic fuse U103, left-hand contacts and ESD diode over B.Cu
    p.zone("VBUS", "F", [(81.1, 7), (81.7, 7), (81.7, 8.4), (85.5, 8.4), (85.5, 5.2), (86.9, 5.2), (86.9, 7.7), (89.5, 7.7), (89.5, 8.9), (89.2, 9.3), (89.2, 10.8), (89.95, 10.8),
                       (89.95, 11.35), (89.5, 11.7), (88.9, 12.8), (88.0, 12.8), (88.0, 11.6), (87.0, 11.6), (87.0, 9.7), (80.9, 9.7), (80.9, 8.4), (81.1, 8.4)], priority=40, full=True)
    p.zone("VBUS", "F", [(76.3, 7), (76.9, 7), (76.9, 8.4), (77.4, 8.4), (77.4, 9.5), (75.8, 9.5), (75.8, 8.4), (76.3, 8.4)], priority=40, full=True)
    p.vias("VBUS", [(81.4, 9.1), (82.2, 9.1), (76.2, 9.1), (77.0, 9.1)], 0.6, 0.3)
    p.track("VBUS", [(76.2, 9.1), (82.2, 9.1)], 1.0, "B")
    p.via("VBUS", 79.0, 9.2, 0.6, 0.3)
    p.track("VBUS", [(79.0, 9.2), p.pad("U401", "5")], 0.4)
    # +5 V behind the fuse down to In2
    p.zone(P5, "F", [(91.25, 10.8), (95.2, 10.8), (95.2, 8.4), (97.1, 8.4), (97.1, 13.6), (94.4, 13.6), (94.4, 14.4), (92.4, 14.4), (92.4, 12.4), (91.25, 12.4)], priority=30, full=True)
    p.vias(P5, [(x, y) for x in (95.6, 96.6) for y in (9.2, 10.4, 11.6, 12.8)] + [(94.5, 11.6), (94.5, 12.8)], 0.6, 0.3)
    # electronic fuse: enable, current limit, and heat from the thermal pad into the ground planes
    p.track("EFUSE_EN", [p.pad("U103", "4"), (p.pad("U103", "4")[0], 9.35), (90.7, 8.75), p.pad("R107", "2")], 0.2)
    p.track("EFUSE_ILIM", [p.pad("U103", "2"), (91.9, 10.4), p.pad("R106", "1")], 0.2)
    p.track(GND, [p.pad("U103", "5"), (90.6, 10.4)], 0.3)
    p.vias(GND, [(90.6, 9.95), (90.6, 10.85)], 0.5, 0.3)


def draw(p):
    for ref in ("U301", "U501", "J401", "J502"):                       # tight pads: solid connection to ground instead of thermal relief
        for pad in p.fp[ref].Pads():
            if pad.GetNetname() == GND and (not pad.GetDrillSizeX() or ref in ("U301", "U501")):
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    # +5 V for keyboard, HDMI and PS/2: vias next to the fuse; the plane on In2 ends at y = 14.5
    p.track(P5, [(40.2, 14.6), (40.2, 13.2)], 0.6)
    p.vias(P5, [(39.7, 13.2), (40.7, 13.2)], 0.6, 0.3)
    p.track(P5, [(39.7, 13.2), (40.7, 13.2)], 0.6)
    p.track("RP_1V1", [(57.8, 24.7), (57.8, 23.4)], 0.2)          # 1 µF right at the regulator output of the RP2040
    hdmi(p)
    fpga_core(p)
    usb(p)
    regulator(p, "U101", 1, "SW_3V3", "FB_3V3", "+3V3")
    regulator(p, "U102", -1, "SW_1V0", "FB_1V0", "+1V0")
    p.zone("+1V0", "F", [(12.5, 38.9), (16.4, 38.9), (16.4, 40.6), (12.5, 40.6)], priority=40, full=True)       # second 22 µF capacitor
    p.track(GND, [("C108", "2"), (17.4, 37.65)], 0.5)
    p.via(GND, 17.4, 37.65, 0.6, 0.3)
