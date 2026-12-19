"""One-piece 3D printable snap-fit case for the MidiController PCB.

Reads the board outline and bottom-side parts from ../MidiController.kicad_pcb.
The board is pressed in from the top, sits on a 2 mm ledge and is held by small
bumps on the inside of the closed wall that hook over the PCB's top surface. No screws.

  pip install build123d      # or: cad run shell.py  (text-to-cad)
  python3 shell.py --export  # writes ./case.step, case.stl

Coordinates: X/Y centred on the board, +Z up, z=0 = underside of the case.
Print as is (floor on the bed); the bumps have a 45 deg lead-in, no supports.
"""
import math, os, re
import build123d as bd

HERE = os.path.dirname(os.path.abspath(__file__))
PCB_FILE = os.path.join(HERE, "..", "MidiController.kicad_pcb")

# ---------------------------------------------------------------- parameters
PCB_T = 1.6          # board thickness
WALL = 1.8           # side wall thickness (outside = board edge + FIT + WALL)
FIT = 0.3            # gap board edge <-> wall
LEDGE = 2.0          # width of the support border under the board
FLOOR = 2.5          # floor under the cavity (thick enough under the USB-C opening)
CAVITY = 4.0         # free height under the board (USB-C ~3.2 mm is tallest)
RIM = 4.0            # wall rises this far above the PCB top
KEEPOUT = 0.5        # clearance around bottom-side parts that reach the ledge
NOT_FITTED = {"J2"}  # ISP header is not populated (not in the BOM)
TOP_FILLET = 0.8     # rounding of the rim's outer top edge

# snap bumps: small hooks on the inside of the solid wall, just above the PCB top.
# The wall flexes a little as the board is pressed in; the board is not meant to come out.
CLIP_W = 6.0         # bump length along the wall
CLIP_HOOK = 0.6      # bump reaches this far in from the wall (overlaps board by HOOK - FIT)
CLIP_PLAY = 0.1      # gap between PCB top and bump underside
# (side, position along that side in mm from the board centre)
CLIPS = [("top", -45), ("top", 0), ("top", 45),
         ("bottom", -45), ("bottom", 0), ("bottom", 45)]

USB_W, USB_H = 13.0, 6.9   # opening for the plug overmold (spec max 12.35 x 6.5)
USB_RECEPTACLE_H = 3.2

# ---------------------------------------------------------------- KiCad parse
def _sexpr(text):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    st = [[]]
    for t in tok:
        if t == "(":
            st.append([])
        elif t == ")":
            x = st.pop(); st[-1].append(x)
        else:
            st[-1].append(t.strip('"'))
    return st[0][0]

def _get(e, k):
    for c in e:
        if isinstance(c, list) and c and c[0] == k:
            return c

def read_board(path):
    b = _sexpr(open(path).read())
    xs, ys = [], []
    for e in b:
        if isinstance(e, list) and e[0] in ("gr_line", "gr_arc", "gr_rect") and _get(e, "layer")[1] == "Edge.Cuts":
            for k in ("start", "end", "mid"):
                p = _get(e, k)
                if p: xs.append(float(p[1])); ys.append(float(p[2]))
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    board = dict(cx=(x0 + x1) / 2, cy=(y0 + y1) / 2, w=x1 - x0, h=y1 - y0)
    # corner radius from the arcs
    radius = 0
    for e in b:
        if isinstance(e, list) and e[0] == "gr_arc" and _get(e, "layer")[1] == "Edge.Cuts":
            s, m = _get(e, "start"), _get(e, "mid")
            en = _get(e, "end")
            sx, sy, ex, ey = float(s[1]), float(s[2]), float(en[1]), float(en[2])
            radius = max(radius, max(abs(sx - ex), abs(sy - ey)))
    board["r"] = radius or 0.5

    def to_xy(x, y):  # KiCad (y down) -> model (y up, centred)
        return x - board["cx"], board["cy"] - y

    keys, keepouts = [], []
    for e in b:
        if not (isinstance(e, list) and e[0] == "footprint"):
            continue
        lib = e[1]
        at = _get(e, "at")
        fx, fy = float(at[1]), float(at[2])
        rot = math.radians(float(at[3])) if len(at) > 3 else 0.0
        layer = _get(e, "layer")[1]
        ref = next((c[2] for c in e if isinstance(c, list) and c[0] == "property" and c[1] == "Reference"), "?")
        if layer == "F.Cu" and ("Mx" in lib or "MX" in lib):
            keys.append((ref, *to_xy(fx, fy)))
            continue
        if layer != "B.Cu":
            continue
        pts = []
        for c in e:
            if not isinstance(c, list):
                continue
            if c[0] in ("fp_line", "fp_rect"):
                L = _get(c, "layer")[1]
                if L in ("B.CrtYd", "F.CrtYd", "User.2", "B.Fab"):
                    for k in ("start", "end"):
                        p = _get(c, k); pts.append((float(p[1]), float(p[2])))
            elif c[0] == "pad":
                pa, sz = _get(c, "at"), _get(c, "size")
                px, py = float(pa[1]), float(pa[2])
                hw = max(float(sz[1]), float(sz[2])) / 2
                pts += [(px - hw, py - hw), (px + hw, py + hw)]
        if not pts:
            continue
        g = []
        for lx, ly in pts:  # KiCad rotation: CCW on screen with y down
            gx = fx + lx * math.cos(rot) + ly * math.sin(rot)
            gy = fy - lx * math.sin(rot) + ly * math.cos(rot)
            g.append(to_xy(gx, gy))
        gx_, gy_ = [p[0] for p in g], [p[1] for p in g]
        keepouts.append((ref, min(gx_), min(gy_), max(gx_), max(gy_)))
    return board, keys, keepouts

BOARD, KEYS, KEEPOUTS = read_board(PCB_FILE)
BW, BH, BR = BOARD["w"], BOARD["h"], BOARD["r"]
J1 = next(k for k in KEEPOUTS if k[0] == "J1")   # USB-C (on bottom, left edge)
USB_Y = (J1[2] + J1[4]) / 2

Z_LEDGE = FLOOR + CAVITY
Z_PCB_TOP = Z_LEDGE + PCB_T
Z_TOP = Z_PCB_TOP + RIM
Z_USB = Z_LEDGE - USB_RECEPTACLE_H / 2

SEAT_W, SEAT_H, SEAT_R = BW + 2 * FIT, BH + 2 * FIT, BR + FIT
OUT_W, OUT_H, OUT_R = SEAT_W + 2 * WALL, SEAT_H + 2 * WALL, SEAT_R + WALL

def rrect(w, h, r, z0, z1):
    return bd.extrude(bd.Plane.XY.offset(z0) * bd.RectangleRounded(w, h, max(r, 0.01)), z1 - z0)

def box(x0, y0, x1, y1, z0, z1):
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)

def _clip_frame(side, pos):
    """Location whose +X points outward through the wall, origin on the seat line."""
    if side == "top":    return bd.Location((pos, SEAT_H / 2, 0), (0, 0, 90))
    if side == "bottom": return bd.Location((pos, -SEAT_H / 2, 0), (0, 0, -90))
    if side == "right":  return bd.Location((SEAT_W / 2, pos, 0), (0, 0, 0))
    return bd.Location((-SEAT_W / 2, pos, 0), (0, 0, 180))

def clip_hook(side, pos):
    """Hook on the tongue's inner face: flat underside over the PCB, 45 deg lead-in."""
    L = _clip_frame(side, pos)
    z0 = Z_PCB_TOP + CLIP_PLAY
    h = CLIP_HOOK
    prof = bd.Polyline((0.01, z0), (-h, z0), (-h, z0 + 0.4), (0.01, z0 + 0.4 + h + 0.01), close=True)
    face = bd.make_face(bd.Plane.XZ * prof)
    hook = bd.extrude(face, amount=CLIP_W / 2, both=True)
    return L * hook

def case_part():
    part = rrect(OUT_W, OUT_H, OUT_R, 0, Z_TOP)
    if TOP_FILLET:
        part = bd.fillet(part.edges().group_by(bd.Axis.Z)[-1], TOP_FILLET)
    part -= rrect(SEAT_W, SEAT_H, SEAT_R, Z_LEDGE, Z_TOP + 1)
    part -= rrect(BW - 2 * LEDGE, BH - 2 * LEDGE, max(BR - LEDGE, 1), FLOOR, Z_LEDGE + 0.01)
    ring = rrect(SEAT_W, SEAT_H, SEAT_R, FLOOR, Z_LEDGE + 0.01)
    inner = (-BW / 2 + LEDGE, -BH / 2 + LEDGE, BW / 2 - LEDGE, BH / 2 - LEDGE)
    for ref, x0, y0, x1, y1 in KEEPOUTS:
        x0, y0, x1, y1 = x0 - KEEPOUT, y0 - KEEPOUT, x1 + KEEPOUT, y1 + KEEPOUT
        inside = x0 > inner[0] and x1 < inner[2] and y0 > inner[1] and y1 < inner[3]
        if not inside and ref not in NOT_FITTED:
            part -= ring & box(x0, y0, x1, y1, FLOOR, Z_LEDGE + 0.01)
    # USB-C plug window through the left wall
    part -= box(-OUT_W / 2 - 1, USB_Y - USB_W / 2, -BW / 2 + 1, USB_Y + USB_W / 2,
                max(FLOOR, Z_USB - USB_H / 2), Z_USB + USB_H / 2)
    for side, pos in CLIPS:
        part += clip_hook(side, pos)
    part.label = "case"
    part.color = "#3b4252"
    return part

def pcb_dummy():
    p = rrect(BW, BH, BR, Z_LEDGE, Z_PCB_TOP)
    p.label = "pcb"; p.color = "#2e7d32"
    return p

def report():
    print(f"board {BW:.1f} x {BH:.1f} R{BR:.1f}; case {OUT_W:.1f} x {OUT_H:.1f} x {Z_TOP:.1f} mm, R{OUT_R:.1f}")
    print(f"board underside z={Z_LEDGE:.2f}, top z={Z_PCB_TOP:.2f}, rim to z={Z_TOP:.2f}")
    print(f"USB window z {max(FLOOR, Z_USB - USB_H/2):.2f}..{Z_USB + USB_H/2:.2f}")
    print(f"bumps: {len(CLIPS)} x {CLIP_W} mm, reach {CLIP_HOOK} mm, overlap board {CLIP_HOOK - FIT:.1f} mm")
    for side, pos in CLIPS:
        lim = (SEAT_W if side in ("top", "bottom") else SEAT_H) / 2 - SEAT_R - CLIP_W / 2
        assert abs(pos) <= lim, f"clip {side} {pos} runs into the corner"

try:
    from cad import model
except ImportError:
    model = lambda f: f

@model
def case():
    return case_part()

@model
def case_with_pcb():
    return bd.Compound(children=[case_part(), pcb_dummy()], label="midi_case")

if __name__ == "__main__":
    import sys
    report()
    if "--export" in sys.argv:
        out = HERE
        c = case_part()
        assert len(c.solids()) == 1, "case is not one solid"
        bd.export_step(c, os.path.join(out, "case.step"))
        bd.export_step(bd.Compound(children=[c, pcb_dummy()]), os.path.join(out, "case_with_pcb.step"))
        bd.export_stl(c, os.path.join(out, "case.stl"), tolerance=0.01, angular_tolerance=0.1)
        print("exported to", out)
    else:
        case(); case_with_pcb()
