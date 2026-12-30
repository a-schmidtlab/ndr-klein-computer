"""Connect the supply pads: next to every SMD pad on GND, +3V3, +5V, +1V0 place a via to the inner layer, with a short track and checked clearances.

Runs after placement and the hand-made tracks, so only signals are left for the autorouter. All pads sit at multiples of 90°,
which is why axis-parallel rectangles are sufficient.
"""
import math

import pcbnew

import outline

MM = pcbnew.ToMM
CLEARANCE = 0.15                                                     # clearance to copper of other nets
HOLE = 0.26                                                     # hole to hole
NETS = ("+1V0", "+3V3", "+5V", "GND")


def inside(poly, x, y):
    within = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            within = not within
    return within


def in_plane(net, x, y, margin=0.45):
    """Does the via including its margin lie in the plane of its net on In2 (highest priority wins)? GND uses In1."""
    if not (0.8 < x < outline.WIDTH - 0.8 and 0.8 < y < outline.HEIGHT - 0.8):
        return False
    if net == "GND":
        return True
    for dx, dy in ((0, 0), (margin, 0), (-margin, 0), (0, margin), (0, -margin)):
        top = max(((priority, n) for n, priority, poly in outline.PLANES_IN2 if inside(poly, x + dx, y + dy)), default=(0, ""))
        if top[1] != net:
            return False
    return True


def d_rect(x, y, r):
    return math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3]))


def d_segment(x, y, s):
    (x1, y1), (x2, y2) = s
    l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
    t = 0 if l2 == 0 else max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / l2))
    return math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1))


def connect(p):
    pads, tracks, vias, holes = [], [], [], []                # (net, rectangle), (net, segment, half width, layer), (net, x, y, r), (x, y, r)
    target = []
    zones = [(z.GetNetname(), z.Outline()) for z in p.b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() >= 30 and z.GetLayer() == pcbnew.F_Cu]
    keepouts = [z.Outline() for z in p.b.Zones() if z.GetIsRuleArea()]
    for ref, fp in p.fp.items():
        for pad in fp.Pads():
            b = pad.GetBoundingBox()
            r = tuple(round(MM(v), 3) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
            if not pad.IsOnLayer(pcbnew.F_Cu) and not pad.GetDrillSizeX():
                continue
            pads.append((pad.GetNetname(), r))
            if pad.GetDrillSizeX():
                holes.append((MM(pad.GetPosition().x), MM(pad.GetPosition().y), max(MM(pad.GetDrillSizeX()), MM(pad.GetDrillSizeY())) / 2))
            elif pad.GetNetname() in NETS:
                target.append((ref, pad, r))
    for t in p.b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            x, y = MM(t.GetPosition().x), MM(t.GetPosition().y)
            vias.append((t.GetNetname(), x, y, MM(t.GetWidth(pcbnew.F_Cu)) / 2))
            holes.append((x, y, MM(t.GetDrill()) / 2))
        else:
            tracks.append((t.GetNetname(), ((MM(t.GetStart().x), MM(t.GetStart().y)), (MM(t.GetEnd().x), MM(t.GetEnd().y))), MM(t.GetWidth()) / 2, t.GetLayer()))

    obstacles = pads, tracks, vias, holes

    def nearby(x, y, radius=4.5):
        """Look only at obstacles in the neighbourhood."""
        return ([q for q in obstacles[0] if d_rect(x, y, q[1]) < radius], [q for q in obstacles[1] if d_segment(x, y, q[1]) < radius],
                [q for q in obstacles[2] if abs(q[1] - x) < radius and abs(q[2] - y) < radius], [q for q in obstacles[3] if abs(q[0] - x) < radius and abs(q[1] - y) < radius])

    def via_clear(net, x, y, r):
        if any(d_rect(x, y, q) < r + (CLEARANCE if n != net else 0.08) for n, q in pads):      # not into pads of the same net either (the solder would drain away)
            return False
        if any(n != net and d_segment(x, y, s) < r + w + CLEARANCE for n, s, w, _ in tracks):
            return False
        if any(math.hypot(x - a, y - b) < c + 0.15 + HOLE for a, b, c in holes):
            return False
        if any(n != net and math.hypot(x - a, y - b) < r + c + CLEARANCE for n, a, b, c in vias):
            return False
        v = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
        if any(n != net and o.Collide(v, pcbnew.FromMM(r + 0.25)) for n, o in zones):
            return False
        return not any(o.Collide(v, pcbnew.FromMM(r)) for o in keepouts)

    def track_clear(net, a, b, w):
        n = max(2, int(math.dist(a, b) / 0.05))
        for i in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
            if any(m != net and d_rect(x, y, q) < w + 0.13 for m, q in pads):
                return False
            if any(m != net and l == pcbnew.F_Cu and d_segment(x, y, s) < w + h + 0.13 for m, s, h, l in tracks):
                return False
            if any(m != net and math.hypot(x - c, y - d) < w + r + CLEARANCE for m, c, d, r in vias):
                return False
        return True

    # tight chips first, capacitors afterwards
    target.sort(key=lambda t: (min(t[2][2] - t[2][0], t[2][3] - t[2][1]), t[0], t[1].GetNumber()))
    pending, new = [], 0
    for ref, pad, r in target:
        net = pad.GetNetname()
        x, y = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        pads, tracks, vias, holes = nearby(x, y)
        if pad.GetNumber() == "89" and ref == "U301" or pad.GetNumber() == "57" and ref == "U501":
            continue                                            # thermal pads have their own vias
        pos = pad.GetPosition()
        if any(n == net and (math.dist((MM(pos.x), MM(pos.y)), e) < 0.05) for n, s, _, _ in tracks for e in s):
            if not (ref == "U301" and net == "GND"):
                continue                                        # already connected by hand
            continue
        if any(n == net and o.Collide(pos) for n, o in zones):
            continue
        cx, cy = MM(p.fp[ref].GetPosition().x), MM(p.fp[ref].GetPosition().y)
        ic = ref[0] in "UJ"
        pad_width = min(r[2] - r[0], r[3] - r[1])
        w = min(pad_width, 0.4) / 2 if pad_width > 0.25 else 0.1
        rv = 0.25 if net != "+5V" else 0.3
        best = None
        half = ((r[2] - r[0]) / 2, (r[3] - r[1]) / 2)
        for k in range(32):
            wi = math.pi * k / 16
            c, s = math.cos(wi), math.sin(wi)
            margin = min(half[0] / abs(c) if abs(c) > 1e-6 else 9, half[1] / abs(s) if abs(s) > 1e-6 else 9)
            for step in range(28):
                d = margin + rv + 0.1 + 0.08 * step
                vx, vy = round(x + c * d, 3), round(y + s * d, 3)
                cost = d - margin + (0.25 if k % 8 else 0)
                if ic and pad_width < 0.5 and k % 8:                # row of pins: straight out, otherwise the via blocks the neighbours
                    cost += 0.5
                if best and cost >= best[0]:
                    break
                if in_plane(net, vx, vy) and via_clear(net, vx, vy, rv) and track_clear(net, (x, y), (vx, vy), w):
                    best = (cost, vx, vy, True)
                    break
        for n, a, b, c in vias:                                 # share an existing via of the same net nearby
            d = math.dist((x, y), (a, b))
            if n == net and d < 2.2 and (best is None or d - max(half) + 0.35 < best[0]) and track_clear(net, (x, y), (a, b), w):
                best = (d - max(half) + 0.35, a, b, False)
        if best is None:
            pending.append(f"{ref}.{pad.GetNumber()} {net}")
            continue
        _, vx, vy, is_new = best
        p.track(net, [(x, y), (vx, vy)], round(2 * w, 3))
        obstacles[1].append((net, ((x, y), (vx, vy)), w, pcbnew.F_Cu))
        if is_new:
            p.via(net, vx, vy, 2 * rv, 0.3)
            obstacles[2].append((net, vx, vy, rv))
            obstacles[3].append((vx, vy, 0.15))
            new += 1
    print(f"  Supply pads: {new} vias placed, without via: {' '.join(pending) or 'none'}")
