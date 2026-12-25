"""Laser-cut acrylic box, glued (straight edges, no finger joints).

Wet room for the mushrooms on the left, dry room for the boards on the right.
Base 5 mm, every other plate 3 mm. The walls stand on the base; the lids lie loose on top.
Run: .venv/Scripts/python hardware/enclosure/make_box.py
Sizes in mm. x = left to right, y = front to back, z = up. Heights of holes are from the floor.
"""
from pathlib import Path
import ezdxf
from ezdxf import bbox
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from shapely.affinity import translate
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

T, TB = 3, 5               # plates, base
WET, DRY, DEEP, HIGH = 210, 155, 180, 214      # inside sizes
L, D, H = WET + DRY + 3 * T, DEEP + 2 * T, TB + HIGH + T
XD = T + WET               # divider is XD..XD+T
SPLIT = XD + 1             # the two lids meet on top of the divider
OUT = Path(__file__).parent


def circ(x, y, d): return ("c", x, y, d)
def rect(x0, y0, x1, y1): return ("r", x0, y0, x1, y1)
def shape(h): return Point(h[1], h[2]).buffer(h[3] / 2, 32) if h[0] == "c" else box(*h[1:])
def four(cx, cy, w, h, d): return [circ(cx + i * w / 2, cy + j * h / 2, d) for i in (-1, 1) for j in (-1, 1)]


long_wall, short_wall = box(0, 0, L, HIGH), box(T, 0, D - T, HIGH)
inlet = [circ(x, z, 8) for x in range(140, 201, 12) for z in (27, 39)]
vents = [rect(x, z, x + 4, z + 35) for x in range(253, 334, 14) for z in (27, 152)]
# name -> outline, holes, axis, position, thickness (assembled coordinates; wall heights start at the floor)
P = {
    "1 MAT TRUOC": (long_wall, four(293, 162, 75, 31, 3.4), "y", 0, T),                       # LCD 1602
    "2 MAT SAU": (long_wall, inlet + vents, "y", D - T, T),
    "3 VACH TRAI (quat)": (short_wall, [circ(93, 177, 25)] + four(93, 177, 24, 24, 3.2), "x", 0, T),
    "4 VACH PHAI (day nguon)": (short_wall, [rect(70, 12, 110, 28)] + four(130, 127, 37, 37, 3.4)   # cables, L298N
                                + [rect(y, z, y + 5, z + 3) for y in (45, 65) for z in (105, 142)], "x", L - T, T),  # relay
    "5 DAY (5mm)": (box(0, 0, L, D), four(254.5, 148, 58, 49, 2.8)                            # Pi 4, YoloUNO ties
                    + [rect(x, y, x + 5, y + 3) for x in (236, 270) for y in (9, 69)], "z", 0, TB),
    "6 NAP NGAN UOT": (box(0, 0, SPLIT, D), [], "z", H - T, T),
    "7 NAP NGAN KHO": (box(SPLIT, 0, L, D), [], "z", H - T, T),
    "8 VACH GIUA": (short_wall, [circ(115, 167, 20), circ(145, 167, 20), circ(50, 97, 3.4), circ(50, 119, 3.4)], "x", XD, T),
}
# Strips glued under each lid, 1 mm clear of the walls, so that the loose lid cannot slide.
zs = H - 2 * T
P["N1"] = (box(T + 15, T + 1, XD - 15, T + 11), [], "z", zs, T)
P["N2"] = (box(T + 15, D - T - 11, XD - 15, D - T - 1), [], "z", zs, T)
P["N3"] = (box(T + 1, 23, T + 11, D - 23), [], "z", zs, T)
P["N4"] = (box(XD - 11, 23, XD - 1, D - 23), [], "z", zs, T)
P["K1"] = (box(XD + T + 15, T + 1, L - T - 15, T + 11), [], "z", zs, T)
P["K2"] = (box(XD + T + 15, D - T - 11, L - T - 15, D - T - 1), [], "z", zs, T)
P["K3"] = (box(XD + T + 1, 23, XD + T + 11, D - 23), [], "z", zs, T)
P["K4"] = (box(L - T - 11, 23, L - T - 1, D - 23), [], "z", zs, T)

SMALL = {f"C{i}": (Point(10, 10).buffer(10, 64), []) for i in range(1, 13)}     # 8 for feet, 4 for knobs
SMALL |= {f"D{i}": (Point(15, 15).buffer(15, 64), []) for i in (1, 2)}          # knob tops
SMALL |= {f"E{i}": (Polygon([(8, 0), (60, 0), (0, 60), (0, 8)]), []) for i in (1, 2)}   # squares to hold corners at 90 deg
DISC = {"C": 20, "D": 30}

SHEET3, SHEET5 = (600, 900), (400, 210)
PLACE = {"1 MAT TRUOC": (10, 10), "2 MAT SAU": (10, 230), "6 NAP NGAN UOT": (10, 450), "7 NAP NGAN KHO": (230, 450),
         "3 VACH TRAI (quat)": (400, 10), "4 VACH PHAI (day nguon)": (400, 230), "8 VACH GIUA": (400, 450),
         "N1": (10, 645), "N2": (10, 661), "K1": (200, 645), "K2": (200, 661), "N3": (10, 677), "N4": (160, 677),
         "K3": (10, 693), "K4": (160, 693), "D1": (340, 645), "D2": (340, 681), "E1": (400, 675), "E2": (470, 675),
         "5 DAY (5mm)": (13, 12)}
PLACE |= {f"C{i + 1}": (10 + 26 * i, 712) for i in range(12)}
TURN = {"N3", "N4", "K3", "K4"}

PARTS3D = [(222, 120, 10, 85, 56, 18, "Pi 4", "#2f9e44"), (222, 14, 10, 69, 53, 14, "YoloUNO", "#1971c2"),
           (339, 108, 110, 27, 43, 43, "L298N", "#c92a2a"), (350, 45, 113, 20, 26, 34, "Relay", "#5f3dc4"),
           (253, 5, 149, 80, 20, 36, "LCD", "#e67700"), (60, 60, 5, 80, 70, 50, "Binh nuoc + phun", "#4dabf7"),
           (4, 78, 167, 10, 30, 30, "Quat", "#495057"), (203, 40, 105, 9, 20, 16, "DHT20", "#e64980")]


def check():
    for n, (a, holes, *_) in {**P, **SMALL}.items():
        s = [shape(h) for h in holes]
        for i, h in enumerate(s):
            assert a.contains(h) and a.exterior.distance(h) >= 2.5, (n, holes[i], "too close to the edge")
            for j in range(i):
                assert h.distance(s[j]) >= 2.5, (n, holes[i], holes[j], "too close")
    full = np.zeros((L, D, H), np.uint8)           # one cell per mm3
    for n, (a, _, ax, pos, t) in P.items():
        u0, v0, u1, v1 = map(int, a.bounds)
        z0 = 0 if ax == "z" else TB
        sl = {"x": np.s_[pos:pos + t, u0:u1, z0 + v0:z0 + v1], "y": np.s_[u0:u1, pos:pos + t, z0 + v0:z0 + v1],
              "z": np.s_[u0:u1, v0:v1, pos:pos + t]}[ax]
        assert full[sl].size == (u1 - u0) * (v1 - v0) * t, (n, "outside the box")
        full[sl] += 1
    shell = np.ones(full.shape, bool)
    shell[T:XD, T:D - T, TB:H - T] = False
    shell[XD + T:L - T, T:D - T, TB:H - T] = False
    print("overlap mm3:", int((full > 1).sum()), " gaps in the shell mm3:", int((shell & (full == 0)).sum()))
    assert full.max() == 1 and full[shell].all()
    for x, y, z, w, d, h, name, _ in PARTS3D:
        assert not full[x:x + w, y:y + d, z:z + h].any(), (name, "hits a plate")
        full[x:x + w, y:y + d, z:z + h] = 1
    print("the 8 components fit without touching a plate or each other")


def sheet(names):
    out = []
    for n in names:
        a, holes = ({**P, **SMALL}[n])[:2]
        if n in TURN:
            x0, y0, x1, y1 = a.bounds
            a = box(0, 0, y1 - y0, x1 - x0)
        dx, dy = PLACE[n][0] - a.bounds[0], PLACE[n][1] - a.bounds[1]
        out.append((n, translate(a, dx, dy), [("c", h[1] + dx, h[2] + dy, h[3]) if h[0] == "c" else
                                              ("r", h[1] + dx, h[2] + dy, h[3] + dx, h[4] + dy) for h in holes]))
    return out


def write(names, size, stem, pdf):
    parts = sheet(names)
    for i, (n, a, _) in enumerate(parts):
        x0, y0, x1, y1 = a.bounds
        assert x0 >= 5 and y0 >= 5 and x1 <= size[0] - 5 and y1 <= size[1] - 5, (n, a.bounds)
        for m, c, _ in parts[:i]:
            assert a.distance(c) >= 4, (n, m, a.distance(c))
    doc = ezdxf.new("R2000", units=ezdxf.units.MM)
    doc.layers.add("CUT", color=1)
    ms, att = doc.modelspace(), {"layer": "CUT"}
    def ring(pts): ms.add_lwpolyline(pts, close=True, dxfattribs=att)
    for n, a, holes in parts:
        if n[0] in DISC:
            ms.add_circle((a.centroid.x, a.centroid.y), DISC[n[0]] / 2, att)
        else:
            ring(list(a.exterior.coords)[:-1])
        for h in holes:
            if h[0] == "c":
                ms.add_circle(h[1:3], h[3] / 2, att)
            else:
                ring([(h[1], h[2]), (h[3], h[2]), (h[3], h[4]), (h[1], h[4])])
    doc.saveas(OUT / f"{stem}.dxf")
    d = ezdxf.readfile(OUT / f"{stem}.dxf")
    e = bbox.extents(d.modelspace()).size
    bad = [q for q in d.modelspace().query("LWPOLYLINE") if not q.closed]
    assert d.units == 4 and not bad and not d.audit().errors
    print(f"{stem}.dxf re-read: {len(d.modelspace())} shapes, mm, all closed, {e.x:.0f} x {e.y:.0f}, sheet {size[0]} x {size[1]}")

    fig = plt.figure(figsize=(size[0] / 25.4, size[1] / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, size[0]); ax.set_ylim(0, size[1]); ax.axis("off")
    ax.plot([0, size[0], size[0], 0, 0], [0, 0, size[1], size[1], 0], color="#bbb", lw=1)
    for n, a, holes in parts:
        for g in [a] + [shape(h) for h in holes]:
            ax.plot(*g.exterior.xy, color="red", lw=1)
        x0, y0, x1, y1 = a.bounds
        big = y1 - y0 > 100
        c = a.representative_point() if n[0] == "E" else Point((x0 + x1) / 2, (y0 + y1) / 2)
        ax.text(c.x, c.y - (20 if big else 0), n, ha="center", va="center", fontsize=32 if big else 13, color="#1555aa")
        if big:
            ax.text(c.x, c.y - 36, f"{x1 - x0:g} x {y1 - y0:g} mm", ha="center", va="center", fontsize=22, color="#1555aa")
    pdf.savefig(fig); fig.savefig(OUT / f"{stem}.png", dpi=45); plt.close(fig)


def picture():
    fig = plt.figure(figsize=(12, 8)); ax = fig.add_subplot(projection="3d")
    for n, (a, holes, axis, pos, t) in P.items():
        for g, col in [(a, "#7fc4e8")] + [(shape(h), "#d9480f") for h in holes]:
            m = pos + t / 2
            pts = [{"x": (m, u, v + TB), "y": (u, m, v + TB), "z": (u, v, m)}[axis] for u, v in g.exterior.coords]
            ax.add_collection3d(Poly3DCollection([pts], facecolor=col, alpha=.13 if col[1] == "7" else .55, edgecolor="#234", lw=.6))
    for x, y, z, w, d, h, t, c in PARTS3D:
        ax.bar3d(x, y, z, w, d, h, color=c, alpha=.45); ax.text(x + w / 2, y, z + h + 6, t, fontsize=11, ha="center", weight="bold")
    ax.set_xlim(0, L); ax.set_ylim(0, D); ax.set_zlim(0, H); ax.set_box_aspect((L, D, H)); ax.view_init(22, -68); ax.set_axis_off()
    fig.tight_layout(); fig.savefig(OUT / "assembled.png", dpi=90); plt.close(fig)


print("outside size", L, D, H)
check()
with PdfPages(OUT / "labelled_plates.pdf") as pdf:
    write(["5 DAY (5mm)"], SHEET5, "cut_5mm_base", pdf)
    write([n for n in [*P, *SMALL] if n != "5 DAY (5mm)"], SHEET3, "cut_3mm", pdf)
picture()
