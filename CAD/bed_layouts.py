#!/usr/bin/env python3
"""NAFSAN SPIDER V1 - combined print beds for a 200 x 200 mm printer bed.

  BED 1  body plate + 2 legs                    (flat parts, quick)
  BED 2  body shell (roof down) + 2 legs + 4 hips

Every part is in its print orientation (no supports needed). Parts are at least GAP mm apart
(measured on the real shapes' bounding boxes) and the whole layout stays inside 190 x 190 mm
(5 mm margin). Also writes each single part to STL/single_parts/ for reprints.

Run: python bed_layouts.py   ->  ../STL/*.stl and ../Images/bed_*.png
"""
import os
import shutil

import spider_generator as g

BED, MARGIN, GAP = 200.0, 5.0, 8.0
OUT = os.path.join(g.ROOT, "STL")
SINGLE = os.path.join(OUT, "single_parts")


def place(m, x0, y0):
    bb = m.bounding_box()
    return m.translate((x0 - bb[0], y0 - bb[1], -bb[2]))


def size(m):
    bb = m.bounding_box()
    return bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]


def check(name, parts):
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            (na, a), (nb, b) = parts[i], parts[j]
            a, b = a.bounding_box(), b.bounding_box()
            gap = max(b[0] - a[3], a[0] - b[3], b[1] - a[4], a[1] - b[4])
            assert gap >= GAP - 0.01, f"{name}: {na} and {nb} only {gap:.1f} mm apart"
    allb = g.union([p for _, p in parts]).bounding_box()
    w, d, h = allb[3] - allb[0], allb[4] - allb[1], allb[5] - allb[2]
    assert w <= BED - 2 * MARGIN and d <= BED - 2 * MARGIN, f"{name}: {w:.0f} x {d:.0f} mm is too big"
    assert abs(allb[2]) < 1e-6, f"{name}: not on the bed"
    print(f"  {name}: layout {w:.0f} x {d:.0f} x {h:.0f} mm, parts >= {GAP:.0f} mm apart  OK")
    return w, d, h


def centre(parts):
    bb = g.union([p for _, p in parts]).bounding_box()
    dx, dy = -(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2
    return [(n, p.translate((dx, dy, 0))) for n, p in parts]


def render_bed(parts, colours, path):
    plate = g.box(-BED / 2, BED / 2, -BED / 2, BED / 2, -1.2, -0.2)
    g.render([(plate, (95, 130, 175))] + [(p, colours[n.split()[0]]) for n, p in parts], path,
             az=-35, el=50, W=1200, Hh=900)


def main():
    os.makedirs(SINGLE, exist_ok=True)
    plate = g.body_plate()
    shell = g.flip_z(g.body_shell())
    hip = g.coxa().translate((0, 0, -g.ARM_BOT))
    leg = g.flip_z(g.leg_part())
    hip_r = hip.rotate((0, 0, 90))

    print("Single parts:")
    for m, n in ((plate, "SPIDER_body_plate_x1.stl"), (shell, "SPIDER_body_shell_x1_roof_down.stl"),
                 (hip, "SPIDER_hip_x4.stl"), (leg, "SPIDER_leg_x4.stl")):
        g.save_stl(m, n, SINGLE)

    half = (BED - 2 * MARGIN) / 2
    # ---- BED 1: plate on the left, 2 legs stacked on the right
    pw, pd, _ = size(plate)
    lw, ld, _ = size(leg)
    bed1 = [("plate", place(plate, -half, -pd / 2)),
            ("leg 1", place(leg, -half + pw + GAP, -half)),
            ("leg 2", place(leg, -half + pw + GAP, -half + ld + GAP))]
    # ---- BED 2: shell top-left, 4 hips under it, 2 legs on the right
    sw, sd, _ = size(shell)
    hw, hd, _ = size(hip_r)
    top = -half + 2 * ld + GAP                      # top of the leg column
    bed2 = [("shell", place(shell, -half, top - sd))]
    for i in range(4):
        bed2.append((f"hip {i + 1}", place(hip_r, -half + i * (hw + GAP), top - sd - GAP - hd)))
    bed2 += [("leg 1", place(leg, -half + sw + GAP, -half)),
             ("leg 2", place(leg, -half + sw + GAP, -half + ld + GAP))]

    colours = {"plate": g.DARK, "shell": g.ORANGE, "hip": g.DARK, "leg": g.ORANGE}
    print("Print beds:")
    for name, parts, stl, png in (("BED 1", bed1, "NAFSAN_SPIDER_BED_1_plate_2legs.stl", "bed_1_layout.png"),
                                  ("BED 2", bed2, "NAFSAN_SPIDER_BED_2_shell_4hips_2legs.stl", "bed_2_layout.png")):
        parts = centre(parts)
        check(name, parts)
        g.save_stl(g.union([p for _, p in parts]), stl, OUT)
        render_bed(parts, colours, os.path.join(g.IMG_DIR, png))
    for f in ("spider_iso.png",):
        shutil.copy2(os.path.join(g.IMG_DIR, f), os.path.join(OUT, "preview_finished_robot.png"))
    for f in ("bed_1_layout.png", "bed_2_layout.png"):
        shutil.copy2(os.path.join(g.IMG_DIR, f), os.path.join(OUT, "preview_" + f))


if __name__ == "__main__":
    main()
