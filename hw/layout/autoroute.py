"""Route the remaining nets with our own grid router (router.cpp); the result is stored in routing.txt and read back when the board is built."""
import math
import subprocess
import time
from pathlib import Path

import pcbnew

import outline

HERE = Path(__file__).resolve().parent
RESULT = HERE / "routing.txt"
MM = pcbnew.ToMM
VARIANTS = [(2, 1.5), (1, 1.5), (2, 2.5), (1, 2.0), (2, 1.2), (3, 6.0), (1, 1.0), (3, 1.5), (2, 1.8), (1, 1.2), (2, 1.0), (1, 2.5)]   # (every, penalty): different settings race against each other, the first one without conflicts wins
PLANE_NETS = ("GND", "+5V", "+3V3", "+1V0")
POWER_NETS = ("+5V", "+5V_USB", "+5V_IO", "HDMI_5V", "SPK_P", "SPK_N", "VBUS", "SW_3V3", "SW_1V0")
WIDE = {"+5V_USB": 2, "+5V_IO": 2, "SPK_P": 2, "SPK_N": 2, "+5V": 2, "HDMI_5V": 2, "+3V3": 1, "+1V0": 1, "VCCPLL_L": 1, "VCCPLL_R": 1, "VCCO_4": 1, "VCCO_5": 1,
         "FT_VPHY": 1, "FT_VPLL": 1, "FT_1V8": 1, "RP_1V1": 1, "GND": 1}


def distance(a, b):
    """Smallest distance between two shapes ('r', x1, y1, x2, y2) or ('s', x1, y1, x2, y2, half width), by sampling the segment."""
    if a[0] == "r" and b[0] == "r":
        return math.hypot(max(a[1] - b[3], b[1] - a[3], 0), max(a[2] - b[4], b[2] - a[4], 0))
    if a[0] == "r":
        a, b = b, a
    n = max(1, int(math.hypot(a[3] - a[1], a[4] - a[2]) / 0.05))
    values = []
    for i in range(n + 1):
        x, y = a[1] + (a[3] - a[1]) * i / n, a[2] + (a[4] - a[2]) * i / n
        if b[0] == "r":
            values.append(math.hypot(max(b[1] - x, 0, x - b[3]), max(b[2] - y, 0, y - b[4])) - a[5])
        else:
            l2 = (b[3] - b[1]) ** 2 + (b[4] - b[2]) ** 2
            t = 0 if l2 == 0 else max(0, min(1, ((x - b[1]) * (b[3] - b[1]) + (y - b[2]) * (b[4] - b[2])) / l2))
            values.append(math.hypot(x - b[1] - t * (b[3] - b[1]), y - b[2] - t * (b[4] - b[2])) - a[5] - b[5])
    return min(values)


def in_plane(n, x, y):
    """Is this point inside the inner-layer plane of the net? GND: In1 has no gaps; for the others the polygon with the highest priority on In2 counts."""
    if n == "GND":
        return True
    hits = [(rang, net) for net, rang, p in outline.PLANES_IN2
               if sum((y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1 for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1])) % 2]
    return bool(hits) and max(hits)[1] == n


def center(f):
    return (f[1] + f[3]) / 2, (f[2] + f[4]) / 2


def text(f):
    return f"p {len(f[1])} " + " ".join(f"{x:.4f} {y:.4f}" for x, y in f[1]) if f[0] == "p" else f[0] + " " + " ".join(f"{v:.4f}" for v in f[1:])


def route(p, rounds=80, folder=None):
    b = p.b
    ids, lines, nets = {}, [f"B {outline.WIDTH} {outline.HEIGHT}"], {}
    nid = lambda n: ids.setdefault(n, len(ids) + 1)
    no_net_id = 30000
    for pad in b.GetPads():
        bb = pad.GetBoundingBox()
        f = ("r", *(MM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())))
        hole = max(MM(pad.GetDrillSizeX()), MM(pad.GetDrillSizeY())) / 2
        n = pad.GetNetname()
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            lines.append(f"O x 3 0 0.255 {text(('s', (f[1] + f[3]) / 2, (f[2] + f[4]) / 2, (f[1] + f[3]) / 2, (f[2] + f[4]) / 2, hole))}")
            continue
        if not hole and not pad.IsOnLayer(pcbnew.F_Cu):
            continue                                            # solder paste only
        if not n:
            no_net_id += 1
        layers = 3 if hole else 1
        kind = "k" if hole else "p"
        lines.append(f"O {kind.upper() if n in POWER_NETS else kind} {layers} {nid(n) if n else no_net_id} {hole if hole < 0.5 or f[3] - f[1] == f[4] - f[2] else 0:.3f} {text(f)}")
        if n:
            if hole or pad.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:        # round: tracks must end in the core of the pad
                (x, y), k = center(f), 0.33 * min(f[3] - f[1], f[4] - f[2])
                f = ("r", x - k, y - k, x + k, y + k)
            nets.setdefault(n, []).append((f, layers, bool(hole)))
    for t in b.GetTracks():
        n = t.GetNetname()
        if t.Type() == pcbnew.PCB_VIA_T:
            x, y = MM(t.GetPosition().x), MM(t.GetPosition().y)
            f = ("s", x, y, x, y, MM(t.GetWidth(pcbnew.F_Cu)) / 2)
            lines.append(f"O {'V' if n in POWER_NETS else 'v'} 3 {nid(n)} {MM(t.GetDrill()) / 2:.3f} {text(f)}")
            nets.setdefault(n, []).append((f, 3, True))
        else:
            f = ("s", MM(t.GetStart().x), MM(t.GetStart().y), MM(t.GetEnd().x), MM(t.GetEnd().y), MM(t.GetWidth()) / 2)
            layer = 1 if t.GetLayer() == pcbnew.F_Cu else 2
            lines.append(f"O {'K' if n in POWER_NETS else 'k'} {layer} {nid(n)} 0 {text(f)}")
            nets.setdefault(n, []).append((f, layer, False))
    zones = []
    for z in b.Zones():
        o = z.Outline().Outline(0)
        poly = ("p", [(MM(o.CPoint(i).x), MM(o.CPoint(i).y)) for i in range(o.PointCount())])
        if z.GetIsRuleArea():
            lines.append(f"O x 3 0 0.02 {text(poly)}")
        elif z.GetAssignedPriority() >= 30 and z.GetLayer() == pcbnew.F_Cu:
            lines.append(f"O {'K' if z.GetNetname() in POWER_NETS else 'k'} 1 {nid(z.GetNetname())} 0 {text(poly)}")             # the 0.2 mm clearance around the zone appears when it is filled
            zones.append((z.GetNetname(), z.Outline()))
    count = 0
    for n, parts in sorted(nets.items()):
        # connected groups; vias and drilled pads of the plane nets are connected through the inner layer
        parent_of = list(range(len(parts)))
        def root(i):
            while parent_of[i] != i:
                i = parent_of[i]
            return i
        for i, (f, la, hole) in enumerate(parts):
            for k in range(i):
                g, lb, hole2 = parts[k]
                if (n in PLANE_NETS and hole and hole2 and in_plane(n, *center(f)) and in_plane(n, *center(g))) or (la & lb and distance(f, g) < 0.001):
                    parent_of[root(i)] = root(k)
        for zn, o in zones:
            if zn == n:
                within = [i for i, (f, la, _) in enumerate(parts) if la & 1 and o.Collide(pcbnew.VECTOR2I(pcbnew.FromMM((f[1] + f[3]) / 2), pcbnew.FromMM((f[2] + f[4]) / 2)))]
                for i in within[1:]:
                    parent_of[root(i)] = root(within[0])
        groups = {}
        for i, t in enumerate(parts):
            groups.setdefault(root(i), []).append(t)
        if len(groups) < 2:
            continue
        count += len(groups) - 1
        lines.append(f"N {n} {nid(n)} {WIDE.get(n, 0)} {len(groups)}")
        for g in groups.values():
            lines.append("G")
            lines += [f"T {la} {text(f)}" for f, la, _ in g]
    folder = Path(folder)
    (folder / "router_in.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    program = folder / "router"
    subprocess.run(["g++", "-O3", "-march=native", "-std=c++17", "-o", str(program), str(HERE / "router.cpp")], check=True)
    print(f"  Router: {count} connections", flush=True)
    runs = []
    for i, (every, penalty) in enumerate(VARIANTS):
        out = folder / f"router_out{i}.txt"
        log = open(folder / f"router{i}.log", "w", encoding="utf-8")
        runs.append((subprocess.Popen([str(program), str(folder / "router_in.txt"), str(out), str(rounds), str(every), "0.225", str(penalty)], stdout=log), out, i))
    pending, winner = list(runs), None
    while pending and winner is None:
        time.sleep(2)
        for q in list(pending):
            if q[0].poll() is not None:
                pending.remove(q)
                if q[0].returncode == 0:
                    winner = q
    for q in pending:
        q[0].terminate()
    for *_, i in runs:
        print(f"    variant {i} {VARIANTS[i]}: " + (folder / f"router{i}.log").read_text(encoding="utf-8").strip().splitlines()[-1].strip())
    if winner is None:
        return False
    RESULT.write_text(winner[1].read_text(encoding="utf-8"), encoding="utf-8")
    return True


def read_back(p):
    for z in RESULT.read_text(encoding="utf-8").splitlines():
        t = z.split()
        if t[0] == "V":
            p.via(t[1], float(t[2]), float(t[3]), float(t[4]), 0.3)
        else:
            p.track(t[1], [(float(t[3]), float(t[4])), (float(t[5]), float(t[6]))], float(t[7]), t[2])
