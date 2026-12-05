#!/usr/bin/env python3
"""NAFSAN SPIDER V1 - fit and collision tests. Run after changing any parameter:

    python check_fit.py

1. Every printed part is one solid piece.
2. Each bought part fits its printed part: hip servos in the body plate, knee servos in the hips,
   horns in their pockets (not too tight, not too loose), screw holes line up, the horn screws can
   be reached with a screwdriver, the HC-SR04 slides into the head and is held there.
3. Nothing collides in the assembled robot (printed parts, servos, battery, boards, screws).
4. Every leg moves through its whole firmware range (hip -40..+40 deg, knee -40..+35 deg) without
   hitting the body, the shell or the neighbouring leg.
5. Standing pose: the feet are the lowest points and the battery clears the ground.
"""
import itertools
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spider_generator as g          # noqa: E402

TOL = 0.5          # mm3 of overlap that counts as "touching"
HIP_RANGE = (-40.0, 40.0)             # must match HIP_MIN / HIP_MAX in the Arduino sketch
KNEE_RANGE = (-40.0, 35.0)            # must match KNEE_MIN / KNEE_MAX
RESULTS = []


def report(label, good, detail=""):
    RESULTS.append(good)
    print(f"  {'OK  ' if good else 'FAIL'} {label}{('  ' + detail) if detail else ''}")


def vol(a, b):
    return (a ^ b).volume()


def hole_centres(cs, d_lo, d_hi):
    out = []
    for poly in cs.to_polygons():
        x, y = np.array([p[0] for p in poly]), np.array([p[1] for p in poly])
        xn, yn = np.roll(x, -1), np.roll(y, -1)
        cr = x * yn - xn * y
        a = 0.5 * cr.sum()
        d = 2 * math.sqrt(abs(a) / math.pi)
        if d_lo <= d <= d_hi:
            out.append(((x + xn) @ cr / (6 * a), (y + yn) @ cr / (6 * a)))
    return out


# ---------------------------------------------------------------- 1. parts
def parts_check():
    for name, m in (("body plate", g.body_plate()), ("body shell", g.body_shell()),
                    ("hip", g.coxa()), ("leg", g.leg_part())):
        n = len(m.decompose())
        report(f"{name:11s} is one solid piece", n == 1, f"{m.volume() / 1000:.1f} cm3, {n} piece(s)")


# ---------------------------------------------------------------- 2. fits
def servo_fit_checks():
    plate = g.body_plate()
    ph = hole_centres(plate.slice(g.PLATE_T / 2), 1.5, 1.9)
    for leg in g.LEGS:
        T = g.T_hip_servo(leg)
        sv = g.union([g.apply(m, T) for n, m in g.sg90(horn=False) if n != "screws"])
        v = vol(sv, plate)
        report(f"hip servo {leg} drops into the plate", v < TOL, f"overlap {v:.2f} mm3")
        worst = max(min(math.hypot(px - p[0], py - p[1]) for px, py in ph)
                    for p in (g.pt(T, (x, 0, 0)) for x in g.FL_HOLES))
        report(f"hip servo {leg} ear screws hit the pilot holes", worst < 0.05, f"{worst:.2f} mm off")
        cap = g.union([g.apply(m, T) for n, m in g.sg90(horn=False) if n == "case"])
        report(f"hip servo {leg} flange rests on the plate (case clearance)",
               cap.min_gap(plate, 2.0) >= 0.2, f"gap {cap.min_gap(plate, 2.0):.2f} mm")

    cx = g.coxa()
    ks = g.union([g.apply(m, g.T_KNEE_SERVO) for n, m in g.sg90(horn=False) if n != "screws"])
    report("knee servo sits in the hip part", vol(ks, cx) < TOL, f"overlap {vol(ks, cx):.2f} mm3")
    for x in g.FL_HOLES:
        c = g.pt(g.T_KNEE_SERVO, (x, 0, 0))
        core = Manifold_cyl_t(c, 0.5, -3, g.T_WALL)
        ring = Manifold_cyl_t(c, 1.6, -3, g.T_WALL) - Manifold_cyl_t(c, 1.2, -3, g.T_WALL)
        good = vol(core, cx) < 0.01 and vol(ring, cx) / ring.volume() > 0.95
        report(f"knee servo ear screw at r = {c[0]:.1f} has a pilot hole in solid plastic", good)
    # the knee servo can be lowered in from above (ears land on the uprights)
    hit = max(vol(ks.translate((0, 0, dz)), cx) for dz in np.arange(0.5, 25, 1.0))
    report("knee servo can be lowered into the hip part from above", hit < TOL, f"max overlap {hit:.2f} mm3")

    # horn pockets: no overlap, but at most 0.35 mm of play
    hh = [m for n, m in g.sg90() if n == "horn"][0].translate((0, 0, -g.HORN_TOP))
    report("hip horn fits its pocket", vol(hh, cx) < TOL, f"overlap {vol(hh, cx):.2f} mm3")
    for ang in (7, 14):
        rot = vol(hh.rotate((0, 0, ang)), cx)
        report(f"hip horn is locked in its pocket (turning {ang} deg hits)", rot > 1.0, f"{rot:.1f} mm3")
    lp = g.leg_part()
    kh = g.union([m for n, m in g.sg90(horn_ang=-g.FEMUR_ANG) if n == "horn"])
    kh_leg = g.apply(g.apply(kh, g.T_KNEE_SERVO), _inv(g.T_leg(0.0)))
    report("knee horn fits the leg pocket", vol(kh_leg, lp) < TOL, f"overlap {vol(kh_leg, lp):.2f} mm3")
    rot = vol(kh_leg.rotate((0, 0, 7)), lp)
    report("knee horn is locked in the leg (turning 7 deg hits)", rot > 1.0, f"{rot:.1f} mm3")
    # screwdriver access to both horn screws (3.2 mm shaft, 40 mm long)
    full = g.leg_assembly("FL")
    others = g.union([m for k, m in full.items() if k not in ("hiphorn",)])
    T = g.T_coxa("FL")
    drv = g.apply(g.cyl_z(0, 0, g.ARM_TOP + 0.5, g.ARM_TOP + 40, 1.6), T)
    report("hip horn screw reachable from above", vol(drv, others) < TOL)
    Tl = g.compose(T, g.T_leg(0.0))
    drv = g.apply(g.cyl_z(0, 0, -g.LEG_OUT - 40, -g.LEG_OUT - 0.5, 1.6), Tl)
    report("knee horn screw reachable from outside", vol(drv, g.union(list(full.values()))) < TOL)


def Manifold_cyl_t(c, r, t0, t1):
    """cylinder along the hip-arm t axis (y) through point c (arm frame)."""
    m = g.Manifold.cylinder(t1 - t0, r, r, 32).rotate((-90, 0, 0))
    return m.translate((c[0], t0, c[2]))


def _inv(T):
    R, t = T
    return R.T, -R.T @ t


def shell_checks():
    plate, shell = g.body_plate(), g.body_shell()
    report("shell sits on the plate", vol(plate, shell) < TOL)
    ph = hole_centres(plate.slice(g.PLATE_T / 2), 3.2, 3.6)
    sh = hole_centres(shell.slice(g.PLATE_T + 3.0), 2.4, 2.8)
    for x, y in g.SHELL_POSTS:
        dp = min(math.hypot(px - x, py - y) for px, py in ph)
        ds = min(math.hypot(px - x, py - y) for px, py in sh)
        report(f"shell screw ({x:+.0f}, {y:+.0f}) plate hole / post hole line up", dp < 0.05 and ds < 0.05,
               f"{dp:.2f} / {ds:.2f} mm off")
    sr = dict(g.hw_static())["sr04"]
    # assembly: shell upside down, sensor dropped in along the grooves = in robot coords it comes up from below
    worst = max(vol(sr.translate((0, 0, -d)), shell) for d in np.arange(0.0, 30.0, 0.5))
    report("HC-SR04 slides into the head grooves", worst < TOL, f"max overlap {worst:.2f} mm3")
    held = min(vol(sr.translate(d), shell) for d in ((0.6, 0, 0), (-0.6, 0, 0), (0, 0.8, 0), (0, -0.8, 0),
                                                       (0, 0, 0.6)))
    report("HC-SR04 is held (moving 0.6-0.8 mm any way hits the shell or the stop)", held > 0.3, f"min {held:.2f} mm3")
    eyes_out = sr.bounding_box()[3] - (g.HEAD["x1"])
    report("eyes stick out of the head", 1.0 < eyes_out < 8.0, f"{eyes_out:.1f} mm")


# ---------------------------------------------------------------- 3. static collisions
EXPECTED = {("shell", "shell_screws"): "the screws cut their thread in the posts",
            ("plate", "shell_screws"): "the screws pass the plate holes"}


def static_groups():
    G = {"plate": g.body_plate(), "shell": g.body_shell()}
    for k, m in g.hw_static():
        G[k] = m
    return G


def static_check():
    # boards vary: test a mid-size, the largest and a small Nano expansion board
    for size in ((60.0, 56.0), (69.0, 54.0), (53.0, 36.0)):
        g.BOARD = size
        g.hw_static.cache_clear()
        G = static_groups()
        bad = 0
        for a, b in itertools.combinations(G, 2):
            v = vol(G[a], G[b])
            if v > TOL and (a, b) not in EXPECTED and (b, a) not in EXPECTED:
                bad += 1
                print(f"       clash {a} x {b}: {v:.1f} mm3")
        tag = f"{size[0]:.0f} x {size[1]:.0f} mm board"
        report(f"assembled robot ({tag}): no clashes between body, shell, servos, battery, boards, screws",
               bad == 0)
        gap = G["switch"].min_gap(G["board"], 20)
        report(f"power switch clears the servo plugs ({tag})", gap >= 2.0, f"{gap:.1f} mm")
    g.BOARD = (60.0, 56.0)
    g.hw_static.cache_clear()


# ---------------------------------------------------------------- 4. motion
def motion_check():
    G = static_groups()
    hips = {k[9:]: m for k, m in G.items() if k.startswith("hipservo_")}
    hips_n = {k: g.union([g.apply(m, g.T_hip_servo(k)) for n, m in g.sg90(horn=False)]) for k in g.LEGS}
    hs = np.arange(HIP_RANGE[0], HIP_RANGE[1] + 0.1, 10.0)
    ks = [KNEE_RANGE[0], -20.0, 0.0, 20.0, KNEE_RANGE[1]]
    for leg in g.LEGS:
        body = g.union([m for k, m in G.items() if not k.startswith("hipservo_") or k[9:] != leg])
        own = hips_n[leg]
        worst, where = 0.0, ""
        for h in hs:
            for k in ks:
                A = g.leg_assembly(leg, h, k)
                moving = g.union(list(A.values()))
                v = vol(moving, body)
                own_hit = vol(g.union([A["coxa"], A["kneeservo"], A["kneehorn"], A["leg"]]), own)
                if v + own_hit > worst:
                    worst, where = v + own_hit, f"hip {h:+.0f} knee {k:+.0f}"
        report(f"leg {leg} full range clear of body / shell / electronics", worst < TOL,
               f"worst {worst:.2f} mm3 {where}")
    pairs = [("FL", "FR"), ("FL", "RL"), ("FR", "RR"), ("RL", "RR")]
    ext = [HIP_RANGE[0], 0.0, HIP_RANGE[1]]
    for a, b in pairs:
        worst = 0.0
        for ha in ext:
            for hb in ext:
                for ka in (KNEE_RANGE[0], 0.0, KNEE_RANGE[1]):
                    for kb in (KNEE_RANGE[0], 0.0, KNEE_RANGE[1]):
                        A = g.union(list(g.leg_assembly(a, ha, ka).values()))
                        B = g.union(list(g.leg_assembly(b, hb, kb).values()))
                        worst = max(worst, vol(A, B))
        report(f"legs {a} and {b} never touch", worst < TOL, f"worst {worst:.2f} mm3")


# ---------------------------------------------------------------- 5. standing
def stand_check():
    feet = [g.foot_point(l)[2] for l in g.LEGS]
    report("all 4 feet on the ground at the neutral pose", max(abs(z - g.Z_GROUND) for z in feet) < 0.05,
           f"foot z = {feet[0]:.2f}")
    G = static_groups()
    low = min(m.bounding_box()[2] for m in G.values())
    for leg in g.LEGS:
        A = g.leg_assembly(leg)
        low = min(low, min(m.bounding_box()[2] for k, m in A.items() if k != "leg"))
    report("battery and body clear the ground when standing", low - g.Z_GROUND >= 15, f"{low - g.Z_GROUND:.1f} mm")
    lift = g.foot_point("FL", 0, KNEE_RANGE[0])[2] - g.Z_GROUND
    report("foot lifts high enough to step (knee at its lift limit)", lift >= 20, f"{lift:.1f} mm")
    sit = min(g.foot_point(l, 0, KNEE_RANGE[1])[2] for l in g.LEGS) - g.Z_GROUND
    report("knee at its push limit raises the body", sit < -10, f"feet go {sit:.1f} mm lower -> body up")


if __name__ == "__main__":
    print("1. Printed parts")
    parts_check()
    print("2. Fits")
    servo_fit_checks()
    shell_checks()
    print("3. Assembled robot")
    static_check()
    print("4. Leg motion (whole firmware range)")
    motion_check()
    print("5. Standing")
    stand_check()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    print("ALL CHECKS PASSED" if all(RESULTS) else "SOME CHECKS FAILED")
    sys.exit(0 if all(RESULTS) else 1)
