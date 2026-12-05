#!/usr/bin/env python3
"""
NAFSAN SPIDER V1 - parametric 3D model generator
================================================
4-legged walking robot: Arduino Nano on a Nano expansion (I/O shield) board, 8 x SG90 micro
servos (2 per leg: hip swing + leg lift), HC-05 Bluetooth, HC-SR04 ultrasonic "eyes",
2 x 18650 cells + 5 V / 3 A buck converter for the servos.

Run:   python spider_generator.py          (writes CAD/build/*.stl and Images/*.png)
Then:  python check_fit.py                  (fit / collision tests - must say ALL CHECKS PASSED)
       python bed_layouts.py                (200 x 200 mm combined print beds -> STL/)
Needs: pip install manifold3d numpy

All dimensions in millimetres.  Coordinate system of the assembled robot:
  x = forward, y = left, z = up, z = 0 is the UNDERSIDE of the body plate.

Printed parts (all legs are identical, all hips are identical - print 4 of each):
  body plate  - holds the 4 hip servos, the battery (underneath) and the Nano board (on top)
  body shell  - cover with the HC-SR04 "head", power switch and roof branding
  hip x4      - on the hip servo horn; carries the leg-lift (knee) servo
  leg x4      - on the knee servo horn; the curved spider leg down to the foot
"""
import math
import os
import struct
import zlib
from functools import lru_cache

import numpy as np
from manifold3d import CrossSection, FillRule, JoinType, Manifold, OpType

import text3d

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STL_DIR = os.path.join(HERE, "build")
IMG_DIR = os.path.join(ROOT, "Images")

# ============================ PARAMETERS ===================================
SEG = 64

# ---- SG90 micro servo (measure yours; values are typical TowerPro-style SG90) ----
SV_L = 22.8            # case length
SV_W = 12.2            # case width
SV_H = 22.7            # case height (bottom -> top of case, without the gear dome)
SV_SHAFT_END = 5.9     # shaft centre -> nearest end of the case
FL_L = 32.4            # flange (mounting ears) overall length
FL_T = 2.5             # flange thickness
FL_Z = 15.9            # case bottom -> underside of the flange
FL_HOLE = 27.8         # flange screw hole spacing
DOME_R, DOME_TOP = 5.9, 26.0       # round gear dome on top of the case
SPLINE_R = 2.4
HORN_TOP = 32.4        # case bottom -> top face of the fitted horn
HORN_T = 1.6           # single-arm horn: arm thickness
HORN_HUB_R, HORN_HUB_H = 3.6, 4.0
HORN_ARM = 15.0        # hub centre -> centre of the rounded arm tip
HORN_ROOT_W, HORN_TIP_W = 5.8, 4.0
HORN_FIT = 0.2         # clearance around the horn in the pockets
SV_FIT = 0.3           # clearance around a servo case
PILOT = 1.7            # pilot hole for the M2 self-tapping screws that come with the servo

# ---- body ----
PLATE_X, PLATE_Y, PLATE_R, PLATE_T = 61.0, 55.0, 15.0, 3.5
HIP_X, HIP_Y = 46.0, 40.0          # hip axes at (+-HIP_X, +-HIP_Y)
M3, M3_TAP = 3.4, 2.6

# ---- legs ----
ARM_BOT, ARM_TOP = -(HORN_T + 0.2), 3.0   # hip arm, relative to the hip horn's top face
R_KNEE = 28.0                     # hip axis -> knee axis
T_WALL = 7.0                      # knee servo flange sits on this face (tangential offset)
ELBOW = (26.0, 10.0)              # leg shape, in the leg's plane, from the knee axis
FOOT_U = 40.0
Z_GROUND = -40.0                  # ground height when standing at the neutral pose
LEG_OUT = 5.0                     # leg thickness outside the horn pocket

# ---- electronics (for the fit tests and the board pads) ----
SR04_PCB = (45.0, 20.0, 1.6)      # HC-SR04 board
SR04_EYE_R, SR04_EYE_DY, SR04_EYE_L = 8.0, 13.0, 12.0
BOARD = (60.0, 56.0)              # Nano expansion board used in the fit test (boards vary, 53..69 mm)
BOARD_CX = 0.0
PAD_H = 7.5                       # board rests on 4 pads (foam tape), clear of the hip servo tops
BATT = (77.0, 41.0, 21.0)         # 2 x 18650 holder
STRAP_X = 10.0

# ---- shell ----
SHELL_H = 54.0
WALL = 2.4
SHELL_BASE = dict(x0=-52.0, x1=52.0, y=40.0, cf=72.0, cr=72.0)   # cf/cr: |x|+|y| limit front/rear
SHELL_TOP = dict(x0=-40.0, x1=52.0, y=30.0, cf=66.0, cr=58.0)
HEAD = dict(x0=34.0, x1=52.0, y=25.5, z=27.5)                    # front "head" that holds the HC-SR04
SHELL_POSTS = [(20.0, 34.0), (20.0, -34.0), (-20.0, 34.0), (-20.0, -34.0)]
SWITCH = (-28.0, 0.0, 13.2, 19.2)  # KCD1 mini rocker cut-out (x, y, size x, size y)
SR04_X = 44.0                      # front face of the HC-SR04 board

BRAND, MODEL = "NAFSAN", "SPIDER V1"
ENGRAVE = 0.8

# ---- derived ----
Z_HIP_CASE = PLATE_T - FL_Z                   # hip servo case bottom
Z_HIP_HORN = Z_HIP_CASE + HORN_TOP            # coxa frame origin height
Z_KN = ARM_TOP + 0.2 + SV_W / 2               # knee axis height in the hip-arm frame
T_CASE = T_WALL - FL_Z                        # knee servo case bottom (tangential)
T_KHORN = T_CASE + HORN_TOP                   # knee horn top face (tangential)
Z_KNEE_W = Z_HIP_HORN + Z_KN                  # knee axis height in the robot
FOOT_R = 3.5
FOOT = (FOOT_U, Z_GROUND - Z_KNEE_W + FOOT_R)
CASE_X0, CASE_X1 = -(SV_L - SV_SHAFT_END), SV_SHAFT_END
CASE_CX = (CASE_X0 + CASE_X1) / 2
FL_X0, FL_X1 = CASE_CX - FL_L / 2, CASE_CX + FL_L / 2
FL_HOLES = (CASE_CX - FL_HOLE / 2, CASE_CX + FL_HOLE / 2)
LEGS = ["FL", "FR", "RL", "RR"]
PIVOT = {"FL": (HIP_X, HIP_Y), "FR": (HIP_X, -HIP_Y), "RL": (-HIP_X, HIP_Y), "RR": (-HIP_X, -HIP_Y)}
BASE_ANG = {k: math.degrees(math.atan2(y, x)) for k, (x, y) in PIVOT.items()}

# ============================ HELPERS ======================================


def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cyl_z(x, y, z0, z1, r, seg=SEG):
    return Manifold.cylinder(z1 - z0, r, r, seg).translate((x, y, z0))


def circle(x, y, r, seg=SEG):
    return CrossSection.circle(r, seg).translate((x, y))


def rrect(x0, x1, y0, y1, r):
    return CrossSection.square((x1 - x0, y1 - y0)).translate((x0, y0)).offset(-r, JoinType.Round).offset(
        r, JoinType.Round, circular_segments=SEG)


def hull2(*cs):
    return CrossSection.batch_hull(list(cs))


def extrude(cs, z0, z1):
    return cs.extrude(z1 - z0).translate((0, 0, z0))


def union(parts):
    parts = [p for p in parts if p is not None and not p.is_empty()]
    return Manifold.batch_boolean(parts, OpType.Add) if parts else Manifold()


def mat(R, t):
    return np.hstack([np.asarray(R, float), np.asarray(t, float).reshape(3, 1)])


def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def apply(m, T):
    """T = (R, t): x' = R x + t."""
    return m.transform(mat(*T))


def compose(A, B):
    """A after B."""
    return (A[0] @ B[0], A[0] @ B[1] + A[1])


def pt(T, p):
    return T[0] @ np.asarray(p, float) + T[1]


def flip_z(m):
    m = m.rotate((180, 0, 0))
    return m.translate((0, 0, -m.bounding_box()[2]))


def save_stl(m, name, folder=None):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float32)
    t = np.asarray(mesh.tri_verts).astype(np.int64)
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = (n / np.where(ln == 0, 1, ln)).astype(np.float32)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    path = os.path.join(folder or STL_DIR, name)
    with open(path, "wb") as f:
        f.write(b"NAFSAN SPIDER V1 - " + name.encode()[:60].ljust(61, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())
    bb = m.bounding_box()
    print(f"  {name:44s} {len(t):7d} tris  {bb[3]-bb[0]:6.1f} x {bb[4]-bb[1]:6.1f} x {bb[5]-bb[2]:5.1f} mm"
          f"  {m.volume()/1000:5.1f} cm3")
    return path


# ============================ SERVO + HORN =================================

def horn_cs(grow=0.0, ang=0.0):
    """Single-arm SG90 horn outline (arm along +x before rotating by ang degrees)."""
    arm = hull2(circle(0, 0, HORN_ROOT_W / 2 + grow), circle(HORN_ARM, 0, HORN_TIP_W / 2 + grow))
    return (arm + circle(0, 0, HORN_HUB_R + grow)).rotate(ang)


def sg90(horn_ang=0.0, horn=True):
    """SG90 in its own frame: shaft = +z through (0,0), case bottom at z = 0, case towards -x.
    Returns list of (name, Manifold)."""
    hw = SV_W / 2
    parts = [("case", box(CASE_X0, CASE_X1, -hw, hw, 0, SV_H)),
             ("flange", box(FL_X0, FL_X1, -hw, hw, FL_Z, FL_Z + FL_T)),
             ("dome", cyl_z(0, 0, SV_H, DOME_TOP, DOME_R)),
             ("spline", cyl_z(0, 0, DOME_TOP, HORN_TOP - HORN_HUB_H, SPLINE_R)),
             ("cable", box(CASE_X0 - 3.0, CASE_X0, -1.6, 1.6, 1.0, 4.0)),
             ("screws", union([cyl_z(x, 0, FL_Z + FL_T, FL_Z + FL_T + 1.4, 1.9) for x in FL_HOLES]))]
    if horn:
        parts.append(("horn", extrude(circle(0, 0, HORN_HUB_R), HORN_TOP - HORN_HUB_H, HORN_TOP) +
                      extrude(horn_cs(0.0), HORN_TOP - HORN_T, HORN_TOP).rotate((0, 0, horn_ang))))
    return parts


# ============================ FRAMES =======================================
# hip servo frame -> robot;  hip-arm ("coxa") frame -> robot;  knee servo / leg frames -> hip-arm

def T_hip_servo(leg):
    x, y = PIVOT[leg]
    return rot_z(BASE_ANG[leg]), np.array([x, y, Z_HIP_CASE])


def T_coxa(leg, hip=0.0):
    x, y = PIVOT[leg]
    return rot_z(BASE_ANG[leg] + hip), np.array([x, y, Z_HIP_HORN])


# knee servo: servo x -> arm r, servo z (shaft) -> arm t, servo y -> -z
T_KNEE_SERVO = (np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]]), np.array([R_KNEE, T_CASE, Z_KN]))
FEMUR_ANG = math.degrees(math.atan2(ELBOW[1], ELBOW[0]))


def T_leg(knee=0.0):
    """leg (u, v, w) -> arm frame. knee > 0 pushes the foot down (lifts the body)."""
    c, s = math.cos(math.radians(knee)), math.sin(math.radians(knee))
    return np.array([[c, s, 0], [0, 0, -1], [-s, c, 0.0]]), np.array([R_KNEE, T_KHORN, Z_KN])


# ============================ PRINTED PARTS ================================

@lru_cache(maxsize=None)
def body_plate():
    p = extrude(rrect(-PLATE_X, PLATE_X, -PLATE_Y, PLATE_Y, PLATE_R), 0, PLATE_T)
    # board pads (foam tape)
    pads = [extrude(rrect(BOARD_CX + sx * 26 - 5, BOARD_CX + sx * 26 + 5, sy * 12 - 3, sy * 12 + 3, 1.5),
                    PLATE_T - 0.5, PLATE_T + PAD_H) for sx in (1, -1) for sy in (1, -1)]
    p = union([p] + pads)
    cut = []
    for leg in LEGS:
        T = T_hip_servo(leg)
        w = SV_W / 2 + SV_FIT
        loc = [extrude(rrect(CASE_X0 - SV_FIT, CASE_X1 + SV_FIT, -w, w, 0.35), -1, PLATE_T + 1)]
        loc += [cyl_z(x, 0, -1, PLATE_T + 1, PILOT / 2) for x in FL_HOLES]
        loc.append(extrude(rrect(-29.5, -24.5, -4.6, 4.6, 2.4), -1, PLATE_T + 1))      # servo cable hole
        cut += [apply(m, (T[0], np.array([T[1][0], T[1][1], 0.0])))
                for m in loc]
    for sx in (1, -1):                                                                  # battery strap slots
        for sy in (1, -1):
            cut.append(extrude(rrect(sx * STRAP_X - 8.5, sx * STRAP_X + 8.5, sy * 22.75 - 1.25,
                                     sy * 22.75 + 1.25, 1.2), -1, PLATE_T + 1))
    cut.append(extrude(rrect(-47.5, -40.5, -7.0, 7.0, 3.4), -1, PLATE_T + 1))           # battery / power wires
    cut += [cyl_z(x, y, -1, PLATE_T + 1, M3 / 2) for x, y in SHELL_POSTS]
    return p - union(cut)


@lru_cache(maxsize=None)
def coxa():
    """Hip arm, in its own frame: origin = hip axis at the top face of the hip horn, x = outward (r),
    y = tangential (t), z = up. Printed as modelled (arm flat on the bed, uprights up)."""
    arm = hull2(circle(0, 0, 8.5), rrect(4.0, R_KNEE + FL_X1 + 1.5, -9.5, T_WALL, 3.0))
    m = extrude(arm, ARM_BOT, ARM_TOP)
    ztop = Z_KN + SV_W / 2 + 0.6
    inner = box(R_KNEE + FL_X0 - 1.5, R_KNEE + CASE_X0 - SV_FIT, -3.0, T_WALL, ARM_TOP - 0.5, ztop)
    outer = box(R_KNEE + CASE_X1 + SV_FIT, R_KNEE + FL_X1 + 1.5, -9.5, T_WALL, ARM_TOP - 0.5, ztop)
    # gusset under the outer upright towards -t (stiffer against the leg's side loads)
    m = union([m, inner, outer])
    holes = [extrude(horn_cs(HORN_FIT), ARM_BOT - 1, 0.0),                     # horn pocket (underside)
             cyl_z(0, 0, -5, 5, 1.15),                                         # horn screw
             cyl_z(0, 0, 1.4, ARM_TOP + 1, 2.9)]                               # screw head counterbore
    for x in FL_HOLES:                                                         # knee servo ear screws
        holes.append(Manifold.cylinder(20, PILOT / 2, PILOT / 2, 24).rotate((-90, 0, 0)).translate(
            (R_KNEE + x, -10.5, Z_KN)))
    return m - union(holes)


@lru_cache(maxsize=None)
def leg_part():
    """Leg in its own frame (u, v, w): knee axis at the origin, v = up when standing, w = 0 at the
    top face of the knee horn, +w towards the servo (the pocket side)."""
    c0, c1, c2 = circle(0, 0, 7.5), circle(*ELBOW, 5.0), circle(*FOOT, FOOT_R)
    shape = hull2(c0, c1) + hull2(c1, c2)
    m = extrude(shape, -LEG_OUT, HORN_T + 0.2)
    holes = [extrude(horn_cs(HORN_FIT, FEMUR_ANG), 0.0, HORN_T + 1.0),
             cyl_z(0, 0, -LEG_OUT - 1, 5, 1.15),
             cyl_z(0, 0, -LEG_OUT - 1, -1.0, 2.9)]
    return m - union(holes)


def _octagon(o, shrink=0.0):
    x0, x1, y, cf, cr = o["x0"] + shrink, o["x1"] - shrink, o["y"] - shrink, \
        o["cf"] - shrink * math.sqrt(2), o["cr"] - shrink * math.sqrt(2)
    pts = [(x1, -(cf - x1)), (x1, cf - x1), (cf - y, y), (y - cr, y), (x0, cr + x0), (x0, -(cr + x0)),
           (y - cr, -y), (cf - y, -y)]
    return CrossSection([pts]).offset(-3.0, JoinType.Round).offset(3.0, JoinType.Round, circular_segments=24)


def _lerp(a, b, t):
    return {k: a[k] + (b[k] - a[k]) * t for k in a}


def _hull_between(z0, z1, shrink, ext_lo=0.0):
    pts = []
    for z, zz in ((z0, z0 - ext_lo), (z1, z1)):
        o = _lerp(SHELL_BASE, SHELL_TOP, (z - PLATE_T) / SHELL_H)
        for poly in _octagon(o, shrink).to_polygons():
            pts += [(px, py, zz) for px, py in poly]
    return Manifold.hull_points(np.array(pts, float))


def _head(shrink, z_lo):
    h = HEAD
    y, z = h["y"] - shrink, h["z"] - shrink
    lo = box(h["x0"] - 6, h["x1"] - shrink, -y, y, z_lo, z)
    hi = box(h["x0"] - 6, h["x1"] - shrink, -(y - 10.5), y - 10.5, z_lo, z + 10.5)
    return Manifold.batch_hull([lo, hi])


def roof_badge():
    try:
        def place(base):
            return lambda u, v: (base + v, -u)
        cs = CrossSection([[place(14.0)(u, v) for u, v in c] for c in text3d.text_outline(BRAND, 8.0, "ariblk.ttf", 0.06)[0]],
                          FillRule.NonZero)
        cs = cs + CrossSection([[place(-2.0)(u, v) for u, v in c] for c in
                                text3d.text_outline(MODEL, 5.5, "arialbd.ttf", 0.25)[0]], FillRule.NonZero)
        return cs
    except (FileNotFoundError, ValueError, KeyError):
        return None


@lru_cache(maxsize=None)
def body_shell():
    top = PLATE_T + SHELL_H
    outer = union([_hull_between(PLATE_T, top, 0.0), _head(0.0, PLATE_T)])
    inner = union([_hull_between(PLATE_T, top - WALL, WALL, ext_lo=1.0), _head(WALL, PLATE_T - 1)])
    s = outer - inner
    # HC-SR04 holder: front lips, back lips and a top stop either side; board edge slides in a groove
    pcb_t = SR04_PCB[2]
    gx0, gx1 = SR04_X - pcb_t - 0.25, SR04_X + 0.25
    yin = HEAD["y"] - WALL
    z_stop = PLATE_T + SR04_PCB[1] + 0.3
    hold = []
    for sy in (1, -1):
        def yb(a, b):
            return (min(sy * a, sy * b), max(sy * a, sy * b))
        hold.append(box(gx1, HEAD["x1"] - WALL + 0.1, *yb(SR04_PCB[0] / 2 - 0.9, yin + 0.1), PLATE_T, z_stop))
        hold.append(box(gx0 - 3.5, gx0, *yb(19.5, yin + 0.1), PLATE_T, z_stop))
        stop = box(gx0 - 3.5, HEAD["x1"] - WALL + 0.1, *yb(19.5, yin + 0.1), z_stop, z_stop + 2.0)
        hold.append(Manifold.batch_hull([stop, box(HEAD["x1"] - WALL - 1, HEAD["x1"] - WALL + 0.1,
                                                   *yb(19.5, yin + 0.1), z_stop, z_stop + 13.5)]) ^ outer)
    s = union([s] + hold)
    # screw posts, merged into the side walls
    posts = union([cyl_z(x, y, PLATE_T, top, 3.6) for x, y in SHELL_POSTS]) ^ outer
    s = union([s, posts - union([cyl_z(x, y, PLATE_T - 1, PLATE_T + 11, M3_TAP / 2) for x, y in SHELL_POSTS])])
    cut = []
    ez = PLATE_T + SR04_PCB[1] / 2
    for sy in (1, -1):                                       # eye notches, open at the bottom
        c = Manifold.cylinder(12, SR04_EYE_R + 0.3, SR04_EYE_R + 0.3, SEG).rotate((0, 90, 0))
        cut.append(Manifold.batch_hull([c.translate((HEAD["x1"] - 6, sy * SR04_EYE_DY, ez)),
                                        c.translate((HEAD["x1"] - 6, sy * SR04_EYE_DY, PLATE_T - 5))]))
    for leg in LEGS:                                         # notches over the hip servos (+ cable exits)
        R, t = T_hip_servo(leg)
        n = Manifold.batch_hull([box(-27, 10, -9, 9, -1, 0.1), box(-24, 7, -6, 6, -1, 13.5 - 0.1)])
        cut.append(apply(n, (R, np.array([t[0], t[1], PLATE_T]))))
    cut.append(Manifold.batch_hull([box(-60, -38, -13, 13, PLATE_T - 1, PLATE_T + 12),          # rear: USB / jack
                                    box(-60, -38, -7, 7, PLATE_T - 1, PLATE_T + 26)]))
    sx, sy, lx, ly = SWITCH
    cut.append(box(sx - lx / 2, sx + lx / 2, sy - ly / 2, sy + ly / 2, top - 10, top + 1))
    badge = roof_badge()
    if badge is not None:
        cut.append(extrude(badge, top - ENGRAVE, top + 1))
    return s - union(cut)


# ============================ HARDWARE (for tests and pictures) ============

@lru_cache(maxsize=None)
def hw_static():
    """Bought parts that do not move, in robot coordinates: list of (group, Manifold)."""
    H = []
    bx, by, bz = BATT
    H.append(("battery", box(-bx / 2, bx / 2, -by / 2, by / 2, -bz, 0)))
    H.append(("buck", box(-11, 11, -42, -25, -6, 0)))
    bl, bw = BOARD
    z0 = PLATE_T + PAD_H
    x0 = BOARD_CX - bl / 2
    brd = [box(x0, x0 + bl, -bw / 2, bw / 2, z0, z0 + 1.6),
           box(BOARD_CX - 22, BOARD_CX + 22, -9, 9, z0 + 1.6, z0 + 12.0)]          # Nano on its sockets
    for sy in (1, -1):                                                                # servo plugs (S V G rows)
        brd.append(box(x0 + 4, x0 + bl - 8, sy * (bw / 2 - 4) - 3.8, sy * (bw / 2 - 4) + 3.8, z0 + 1.6, z0 + 24.0))
    brd.append(box(x0 - 2, x0 + 12, -6, 6, z0 + 1.6, z0 + 12.6))                    # DC jack
    H.append(("board", union(brd)))
    pcb_l, pcb_h, pcb_t = SR04_PCB
    sr = [box(SR04_X - pcb_t, SR04_X, -pcb_l / 2, pcb_l / 2, PLATE_T, PLATE_T + pcb_h),
          box(SR04_X - pcb_t - 3.0, SR04_X - pcb_t, -16, 16, PLATE_T + 2, PLATE_T + pcb_h - 2),   # back chips
          box(SR04_X, SR04_X + 4.0, -5.5, 5.5, PLATE_T + pcb_h - 7, PLATE_T + pcb_h - 2),        # crystal
          box(SR04_X - 3.2, SR04_X + 0.0, -5.1, 5.1, PLATE_T + pcb_h + 2, PLATE_T + pcb_h + 17)]  # pins + plugs
    for sy in (1, -1):
        sr.append(Manifold.cylinder(SR04_EYE_L, SR04_EYE_R, SR04_EYE_R, SEG).rotate((0, 90, 0)).translate(
            (SR04_X, sy * SR04_EYE_DY, PLATE_T + pcb_h / 2)))
    H.append(("sr04", union(sr)))
    sx, sy, lx, ly = SWITCH
    top = PLATE_T + SHELL_H
    H.append(("switch", box(sx - lx / 2 + 0.3, sx + lx / 2 - 0.3, sy - ly / 2 + 0.3, sy + ly / 2 - 0.3, top - 17, top) +
              box(sx - lx / 2 - 1.5, sx + lx / 2 + 1.5, sy - ly / 2 - 1.5, sy + ly / 2 + 1.5, top, top + 2)))
    H.append(("shell_screws", union([cyl_z(x, y, -2.0, PLATE_T + 6.5, 1.5) + cyl_z(x, y, -4.0, -2.0, 2.75)
                                     for x, y in SHELL_POSTS])))
    for leg in LEGS:
        T = T_hip_servo(leg)
        H.append((f"hipservo_{leg}", union([apply(m, T) for n, m in sg90(horn=False)])))
    return H


def leg_assembly(leg, hip=0.0, knee=0.0):
    """Moving parts of one leg in robot coordinates: dict name -> Manifold."""
    Tc = T_coxa(leg, hip)
    Tks = compose(Tc, T_KNEE_SERVO)
    Tl = compose(Tc, T_leg(knee))
    hip_horn = [m for n, m in sg90(horn_ang=hip) if n == "horn"][0]
    # the knee horn arm lies along the femur: rotate it about the servo shaft with the leg
    kh = [m for n, m in sg90(horn_ang=-(FEMUR_ANG - knee)) if n == "horn"][0]
    ks = union([m for n, m in sg90(horn=False)])
    return {"hiphorn": apply(hip_horn, T_hip_servo(leg)),
            "coxa": apply(coxa(), Tc),
            "kneeservo": apply(ks, Tks),
            "kneehorn": apply(kh, Tks),
            "leg": apply(leg_part(), Tl)}


def foot_point(leg, hip=0.0, knee=0.0):
    Tl = compose(T_coxa(leg, hip), T_leg(knee))
    return pt(Tl, (FOOT[0], FOOT[1] - FOOT_R, 0.0))


# ============================ RENDERING ====================================

def mesh_arrays(m):
    mesh = m.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3].astype(np.float64), np.asarray(mesh.tri_verts)


LAST_VIEW = {}


def project(pts):
    """3D points -> pixel coordinates in the image written by the last render()."""
    v = LAST_VIEW
    p = np.atleast_2d(np.asarray(pts, float))
    x = (p @ v["r"]) * v["scale"] + v["off"][0]
    y = v["H"] - ((p @ v["u"]) * v["scale"] + v["off"][1])
    return np.stack([x, y], axis=-1)


def render(items, path, az=-35, el=28, W=1400, Hh=1000, bg=(244, 246, 250), fill=0.9, px_per_mm=None, margin=20):
    """items: list of (Manifold, rgb). Small z-buffer rasteriser -> PNG (no extra packages).
    With px_per_mm the view is drawn to an exact scale and the image is sized to fit
    (used for the 2D design sheet). Returns (width, height, px_per_mm)."""
    V, C = [], []
    for m, col in items:
        if m.is_empty():
            continue
        v, t = mesh_arrays(m)
        V.append(v[t])
        C.append(np.tile(np.array(col, float), (len(t), 1)))
    tri, col = np.concatenate(V), np.concatenate(C)
    a, e = math.radians(az), math.radians(el)
    d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    r = np.cross([0, 0, 1.0], d)
    r /= np.linalg.norm(r)
    u = np.cross(d, r)
    P = np.stack([tri @ r, tri @ u, tri @ d], axis=-1)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    light = np.array([0.35, -0.45, 0.82]) + d * 0.6
    light /= np.linalg.norm(light)
    shade = 0.35 + 0.55 * np.abs(n @ light) + 0.10 * np.abs(n @ d)
    mn, mx = P[..., :2].reshape(-1, 2).min(0), P[..., :2].reshape(-1, 2).max(0)
    if px_per_mm:
        scale = px_per_mm
        W = int(round((mx[0] - mn[0]) * scale)) + 2 * margin
        Hh = int(round((mx[1] - mn[1]) * scale)) + 2 * margin
    else:
        scale = fill * min(W / (mx[0] - mn[0]), Hh / (mx[1] - mn[1]))
    off = np.array([W, Hh]) / 2 - (mn + mx) / 2 * scale
    LAST_VIEW.update(r=r, u=u, d=d, scale=scale, off=off, W=W, H=Hh)
    S = P.copy()
    S[..., 0] = P[..., 0] * scale + off[0]
    S[..., 1] = Hh - (P[..., 1] * scale + off[1])
    zbuf = np.full((Hh, W), -1e9)
    img = np.zeros((Hh, W, 3))
    img[:] = bg
    for i in np.argsort(-S[..., 2].mean(1)):
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = S[i]
        xmin, xmax = int(max(0, math.floor(min(x0, x1, x2)))), int(min(W - 1, math.ceil(max(x0, x1, x2))))
        ymin, ymax = int(max(0, math.floor(min(y0, y1, y2)))), int(min(Hh - 1, math.ceil(max(y0, y1, y2))))
        if xmax < xmin or ymax < ymin:
            continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        X, Y = np.meshgrid(np.arange(xmin, xmax + 1) + 0.5, np.arange(ymin, ymax + 1) + 0.5)
        w0 = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den
        w1 = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        z = w0 * z0 + w1 * z1 + w2 * z2
        sub = zbuf[ymin:ymax + 1, xmin:xmax + 1]
        upd = inside & (z > sub)
        if upd.any():
            sub[upd] = z[upd]
            img[ymin:ymax + 1, xmin:xmax + 1][upd] = col[i] * shade[i]
    edge = np.zeros_like(zbuf, bool)
    for dy, dx in ((0, 1), (1, 0)):
        edge |= np.abs(zbuf - np.roll(np.roll(zbuf, dy, 0), dx, 1)) > 2.5
    img[edge] *= 0.35
    img = np.clip(img, 0, 255).astype(np.uint8)
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(Hh))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, Hh, 8, 2, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    print("  image", os.path.relpath(path, ROOT))
    return W, Hh, scale


ORANGE, DARK, GREY, BLUE, BLACK, GREEN = (255, 120, 20), (55, 60, 72), (200, 205, 214), (40, 110, 200), \
    (35, 35, 38), (30, 140, 80)


def assembly_items(pose=None, shell=True):
    pose = pose or {}
    items = [(body_plate(), DARK)]
    if shell:
        items.append((body_shell(), ORANGE))
    colours = {"battery": (60, 120, 200), "buck": GREEN, "board": (20, 90, 160), "sr04": (30, 100, 190),
               "switch": BLACK, "shell_screws": GREY}
    for g, m in hw_static():
        items.append((m, colours.get(g, BLUE if g.startswith("hipservo") else GREY)))
    for leg in LEGS:
        h, k = pose.get(leg, (0.0, 0.0))
        for n, m in leg_assembly(leg, h, k).items():
            items.append((m, {"coxa": DARK, "leg": ORANGE, "kneeservo": BLUE}.get(n, (240, 240, 240))))
    return items


def main():
    os.makedirs(STL_DIR, exist_ok=True)
    os.makedirs(IMG_DIR, exist_ok=True)
    print("Parts (print orientation):")
    save_stl(body_plate(), "01_body_plate.stl")
    save_stl(flip_z(body_shell()), "02_body_shell_roof_down.stl")
    save_stl(coxa().translate((0, 0, -ARM_BOT)), "03_hip_x4.stl")
    save_stl(flip_z(leg_part()), "04_leg_x4.stl")
    print(f"Knee axis {Z_KNEE_W:.1f} mm above the plate underside; foot {FOOT_U:.0f} mm out from the knee;"
          f" ground clearance under the battery {-Z_GROUND - BATT[2]:.0f} mm")
    print("Pictures:")
    render(assembly_items(), os.path.join(IMG_DIR, "spider_iso.png"), az=-35, el=26)
    render(assembly_items(), os.path.join(IMG_DIR, "spider_front.png"), az=0, el=12)
    render(assembly_items(shell=False), os.path.join(IMG_DIR, "spider_inside.png"), az=-140, el=40)
    walk = {"FL": (20, 0), "RR": (20, 0), "FR": (-20, -30), "RL": (-20, -30)}
    render(assembly_items(walk), os.path.join(IMG_DIR, "spider_walking.png"), az=-60, el=20)
    render(assembly_items(shell=False), os.path.join(IMG_DIR, "spider_top.png"), az=-90, el=89)


if __name__ == "__main__":
    main()
