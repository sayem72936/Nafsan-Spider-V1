#!/usr/bin/env python3
"""NAFSAN SPIDER V1 - 2D design sheet: top / side / front / rear views to scale with dimensions,
plus an inside view (shell removed) and the underside, with every part numbered.

Run:  python design_sheet.py      (needs manifold3d, numpy, pillow and Google Chrome or Edge for PNG export)
Writes Images/spider_2D_design_sheet.svg and .png, plus each view as its own PNG (Images/2D/).
"""
import base64
import os
import subprocess

import numpy as np
from PIL import Image

import spider_generator as g

IMG = g.IMG_DIR
VIEWS = os.path.join(IMG, "2D")
S = 2.6            # pixels per mm in the 2D views
M = 20             # margin around each view (px)
SHEET_W, SHEET_H = 2800, 1470
BG = (255, 255, 255)
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
PIN = {"FL": ("D2", "D3"), "FR": ("D4", "D5"), "RL": ("D6", "D7"), "RR": ("D8", "D9")}


def main():
    os.makedirs(VIEWS, exist_ok=True)
    print("Building assembly ...")
    full = g.assembly_items()
    inside = g.assembly_items(shell=False)
    bb = g.union([m for m, _ in full]).bounding_box()      # xmin ymin zmin xmax ymax zmax
    x0, y0, z0, x1, y1, z1 = bb
    GZ = g.Z_GROUND                                        # ground height in robot coordinates
    TOP = g.PLATE_T + g.SHELL_H                            # roof
    L, Wd = x1 - x0, y1 - y0
    H_roof = TOP - GZ
    sb = g.body_shell().bounding_box()
    print(f"Overall {L:.0f} x {Wd:.0f} x {H_roof:.0f} mm (to the roof)")

    print("Rendering 2D views ...")
    views = {
        "top":    (full, dict(az=-90, el=89.95)),     # front to the right, left side up
        "side":   (full, dict(az=-90, el=0)),         # right-hand side, front to the right
        "front":  (full, dict(az=0, el=0)),
        "rear":   (full, dict(az=180, el=0)),
        "inside": (inside, dict(az=-90, el=89.95)),   # shell removed
        "under":  (full, dict(az=-90, el=-89.95)),    # from below, front to the right
    }
    size, cam = {}, {}
    for name, (items, v) in views.items():
        size[name] = g.render(items, os.path.join(VIEWS, f"spider_2D_{name}.png"), bg=BG,
                              px_per_mm=S, margin=M, **v)[:2]
        cam[name] = dict(g.LAST_VIEW)
    iso_w, iso_h = 1230, 520
    g.render(full, os.path.join(VIEWS, "spider_2D_iso.png"), az=-58, el=22, W=iso_w, Hh=iso_h, bg=BG, fill=0.95)

    # ---------------------------------------------------------------- SVG sheet
    pos = {"top": (70, 130), "inside": (800, 130), "side": (70, 800), "under": (800, 800),
           "front": (1530, 830), "rear": (2156, 830)}
    ISO = (1530, 110)
    out = []
    e = out.append

    def t(x, y, s, size=16, anchor="middle", weight="normal", fill="#263238"):
        e(f'<text x="{x:.1f}" y="{y:.1f}" font-family="Segoe UI, Arial" font-size="{size}" '
          f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" dominant-baseline="middle">{s}</text>')

    def dim_h(xa, xb, y, label, ext_from=None, w=92):
        if ext_from is not None:
            for x in (xa, xb):
                e(f'<line x1="{x:.1f}" y1="{ext_from:.1f}" x2="{x:.1f}" y2="{y + (6 if y > ext_from else -6):.1f}" '
                  f'stroke="#90a4ae" stroke-width="1" stroke-dasharray="4 3"/>')
        e(f'<line x1="{xa:.1f}" y1="{y:.1f}" x2="{xb:.1f}" y2="{y:.1f}" stroke="#e65100" stroke-width="1.8" '
          f'marker-start="url(#a)" marker-end="url(#a)"/>')
        e(f'<rect x="{(xa + xb) / 2 - w / 2:.1f}" y="{y - 12:.1f}" width="{w}" height="24" fill="#fff"/>')
        t((xa + xb) / 2, y, label, 17, weight="bold", fill="#e65100")

    def dim_v(ya, yb, x, label, ext_from=None, h=88):
        if ext_from is not None:
            for y in (ya, yb):
                e(f'<line x1="{ext_from:.1f}" y1="{y:.1f}" x2="{x + (6 if x > ext_from else -6):.1f}" y2="{y:.1f}" '
                  f'stroke="#90a4ae" stroke-width="1" stroke-dasharray="4 3"/>')
        e(f'<line x1="{x:.1f}" y1="{ya:.1f}" x2="{x:.1f}" y2="{yb:.1f}" stroke="#e65100" stroke-width="1.8" '
          f'marker-start="url(#a)" marker-end="url(#a)"/>')
        hh = min(h, abs(yb - ya) - 14)
        e(f'<rect x="{x - 14:.1f}" y="{(ya + yb) / 2 - hh / 2:.1f}" width="28" height="{hh:.1f}" fill="#fff"/>')
        e(f'<text x="{x:.1f}" y="{(ya + yb) / 2:.1f}" font-family="Segoe UI, Arial" font-size="17" font-weight="bold" '
          f'fill="#e65100" text-anchor="middle" dominant-baseline="middle" '
          f'transform="rotate(-90 {x:.1f} {(ya + yb) / 2:.1f})">{label}</text>')

    def P(view, x, y, z):
        """Robot point (mm) -> sheet pixel, exact for every view."""
        c = cam[view]
        p = np.array([x, y, z], float)
        px, py = pos[view]
        return (px + float(p @ c["r"]) * c["scale"] + c["off"][0],
                py + c["H"] - (float(p @ c["u"]) * c["scale"] + c["off"][1]))

    def centre_line(xa, ya, xb, yb):
        e(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="#1e88e5" stroke-width="1" '
          f'stroke-dasharray="10 4 2 4"/>')

    e(f'<svg xmlns="http://www.w3.org/2000/svg" width="{SHEET_W}" height="{SHEET_H}" viewBox="0 0 {SHEET_W} {SHEET_H}">')
    e('<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="9" markerHeight="9" '
      'orient="auto-start-reverse"><path d="M0,1 L10,5 L0,9 z" fill="#e65100"/></marker></defs>')
    e(f'<rect width="{SHEET_W}" height="{SHEET_H}" fill="#fff"/>')
    e(f'<rect x="12" y="12" width="{SHEET_W - 24}" height="{SHEET_H - 24}" fill="none" stroke="#37474f" stroke-width="2"/>')
    t(40, 54, "NAFSAN SPIDER V1 — 2D Design Sheet", 36, "start", "bold", "#e65100")
    t(40, 92, "4-legged Bluetooth walking robot · Arduino Nano + expansion board · HC-05 · 8× SG90 · HC-SR04 eyes   —   "
              f"views drawn to scale (1 mm = {S} px), standing at the neutral pose (all servos 90°), "
              "all dimensions in mm, numbers = parts list", 18, "start", "normal", "#546e7a")

    def b64(name):
        with open(os.path.join(VIEWS, f"spider_2D_{name}.png"), "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()

    for name, (px, py) in pos.items():
        w, h = size[name]
        e(f'<image href="{b64(name)}" x="{px}" y="{py}" width="{w}" height="{h}"/>')
    e(f'<image href="{b64("iso")}" x="{ISO[0]}" y="{ISO[1]}" width="{iso_w}" height="{iso_h}"/>')

    cap = {"top": "TOP VIEW   (front ▶)", "inside": "INSIDE — BODY SHELL REMOVED   (front ▶)",
           "side": "RIGHT SIDE VIEW   (front ▶)", "under": "UNDERSIDE   (front ▶)",
           "front": "FRONT VIEW", "rear": "REAR VIEW"}
    for name, (px, py) in pos.items():
        w, h = size[name]
        gap = 22 if name in ("top", "inside", "under") else 46
        t(px + w / 2, py + h + gap, cap[name], 19, weight="bold")
    t(ISO[0] + iso_w / 2, ISO[1] + iso_h + 10, "3D VIEW", 19, weight="bold")

    # ---- TOP view dimensions
    ax, ay = P("top", x0, y1, z1)
    bx, by = P("top", x1, y0, z1)
    dim_h(ax, bx, ay - 2, f"{L:.0f}")
    dim_v(ay, by, ax - 30, f"{Wd:.0f}", ext_from=ax)
    for hx in (-g.HIP_X, g.HIP_X):                                     # hip axes
        xa, ya = P("top", hx, y1, z1)
        _, yb = P("top", hx, y0, z1)
        centre_line(xa, ya + 30, xa, yb - 30)
    for hy in (-g.HIP_Y, g.HIP_Y):
        xa, ya = P("top", x0, hy, z1)
        xb, _ = P("top", x1, hy, z1)
        centre_line(xa + 30, ya, xb - 30, ya)
    hx0, _ = P("top", -g.HIP_X, 0, z1)
    hx1, _ = P("top", g.HIP_X, 0, z1)
    dim_h(hx0, hx1, by - 16, f"hips {2 * g.HIP_X:.0f}", w=96)
    _, hy0 = P("top", 0, g.HIP_Y, z1)
    _, hy1 = P("top", 0, -g.HIP_Y, z1)
    dim_v(hy0, hy1, bx + 30, f"hips {2 * g.HIP_Y:.0f}", ext_from=bx - 70, h=84)

    # ---- SIDE view dimensions
    sx0, sz1 = P("side", x0, 0, TOP)
    sx1, sz0 = P("side", x1, 0, GZ)
    dim_v(sz1, sz0, sx0 - 30, f"{H_roof:.0f}", ext_from=sx0 + 60)
    e(f'<line x1="{sx0 - 10:.1f}" y1="{sz0:.1f}" x2="{sx1 + 10:.1f}" y2="{sz0:.1f}" stroke="#78909c" stroke-width="1.5"/>')
    t(sx1 + 6, sz0 + 14, "ground", 13, "end", fill="#78909c")
    dim_h(sx0, sx1, sz0 + 30, f"{L:.0f}")
    _, pz = P("side", 0, 0, 0)                                        # plate underside
    dim_v(pz, sz0, sx1 + 30, f"{-GZ:.0f}", ext_from=sx1 - 150, h=40)
    t(sx1 + 50, (pz + sz0) / 2 - 8, "plate", 13, "start", fill="#78909c")
    t(sx1 + 50, (pz + sz0) / 2 + 9, "height", 13, "start", fill="#78909c")
    bxx, bz = P("side", -g.BATT[0] / 2, 0, -g.BATT[2])
    clear = -g.BATT[2] - GZ
    dim_v(bz, sz0, bxx, f"{clear:.0f}", h=26)
    t(bxx + 22, (bz + sz0) / 2, "clearance", 13, "start", fill="#78909c")

    # ---- FRONT view dimensions
    fx0, fz1 = P("front", 0, y1, TOP)
    fx1, fz0 = P("front", 0, y0, GZ)
    dim_h(fx0, fx1, fz0 + 30, f"{Wd:.0f}", ext_from=fz0 - 10)
    sw = sb[4] - sb[1]
    sa, _ = P("front", 0, sb[4], 0)
    sbb, _ = P("front", 0, sb[1], 0)
    dim_h(sa, sbb, fz1 - 26, f"body {sw:.0f}", ext_from=fz1 + 30, w=96)

    # ---- numbered balloons (parts list below)
    def balloon(n, view, pt, dx, dy):
        tx, ty = P(view, *pt)
        bxx, byy = tx + dx, ty + dy
        e(f'<line x1="{tx:.1f}" y1="{ty:.1f}" x2="{bxx:.1f}" y2="{byy:.1f}" stroke="#fff" stroke-width="5"/>')
        e(f'<line x1="{tx:.1f}" y1="{ty:.1f}" x2="{bxx:.1f}" y2="{byy:.1f}" stroke="#37474f" stroke-width="1.8"/>')
        e(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="4.5" fill="#37474f" stroke="#fff" stroke-width="1.5"/>')
        e(f'<circle cx="{bxx:.1f}" cy="{byy:.1f}" r="16" fill="#fff" stroke="#e65100" stroke-width="2.6"/>')
        t(bxx, byy + 1, str(n), 17, weight="bold", fill="#e65100")

    def cx(leg, p):                       # point in a hip part's frame -> robot
        return tuple(g.pt(g.T_coxa(leg), p))

    def lg(leg, u, v, w=-g.LEG_OUT):     # point in a leg's frame -> robot
        return tuple(g.pt(g.compose(g.T_coxa(leg), g.T_leg(0)), (u, v, w)))

    zb = g.PLATE_T + g.PAD_H + 1.6
    PARTS = [
        (1, "Body shell (printed, orange)", [("top", (-30, 22, TOP), -40, -50)]),
        (2, "Rocker switch (roof)", [("top", (g.SWITCH[0], 0, TOP + 2), -60, 50)]),
        (3, "HC-SR04 ultrasonic eyes (head)", [("inside", (g.SR04_X + 4, -g.SR04_EYE_DY, 13), 55, 30),
                                               ("front", (60, g.SR04_EYE_DY, g.PLATE_T + 10), -40, -70)]),
        (4, "Body plate (printed)", [("inside", (-54, -40, g.PLATE_T), -30, 60),
                                     ("under", (-54, 40, 0), -40, -50)]),
        (5, "Hip servo SG90 ×4 (in the plate)", [("inside", (34, 30, g.PLATE_T + 6), 10, -64),
                                                 ("under", (-36, -30, -12.4), -70, -40)]),
        (6, "Hip part (printed) ×4", [("inside", cx("RL", (14, -3, g.ARM_TOP)), -40, -55)]),
        (7, "Knee servo SG90 ×4", [("inside", cx("FR", (g.R_KNEE - 6, 0, g.Z_KN + 6)), 60, 40),
                                   ("top", cx("FL", (g.R_KNEE - 6, 0, g.Z_KN + 6)), 60, -40)]),
        (8, "Leg (printed) ×4", [("top", lg("RR", g.ELBOW[0] - 4, g.ELBOW[1]), 0, 60),
                                 ("side", lg("FR", (g.ELBOW[0] + g.FOOT[0]) / 2, (g.ELBOW[1] + g.FOOT[1]) / 2, g.HORN_T), 50, 10)]),
        (9, "Nano + expansion board", [("inside", (-12, 18, zb + 10), -60, -40)]),
        (10, "2 × 18650 battery holder", [("under", (-24, 10, -g.BATT[2]), -10, -70)]),
        (11, "5 V 3 A buck converter", [("under", (4, -34, -6), 60, 40)]),
        (12, "Velcro strap slots ×4", [("under", (g.STRAP_X, 22.75, 0), 50, -40)]),
        (13, "M3 × 10 shell screws ×4", [("under", (g.SHELL_POSTS[0][0], g.SHELL_POSTS[0][1], -4), 60, -30)]),
        (14, "Engraved NAFSAN / SPIDER V1 (roof)", [("top", (18, -10, TOP), 60, -60)]),
    ]
    for n, _name, spots in PARTS:
        for view, pt, dx, dy in spots:
            balloon(n, view, pt, dx, dy)

    # ---- parts list (under the side view)
    lx, ly = 70, 1222
    e(f'<rect x="{lx}" y="{ly - 30}" width="667" height="205" rx="8" fill="#f5f7f9" stroke="#cfd8dc" stroke-width="1.5"/>')
    t(lx + 18, ly - 10, "PARTS LIST", 16, "start", "bold", "#37474f")
    for i, (n, name, _s) in enumerate(PARTS):
        col, row = divmod(i, 7)
        ccx, cyy = lx + 30 + col * 325, ly + 20 + row * 23
        e(f'<circle cx="{ccx:.1f}" cy="{cyy:.1f}" r="9.5" fill="#fff" stroke="#e65100" stroke-width="1.8"/>')
        t(ccx, cyy + 1, str(n), 11.5, weight="bold", fill="#e65100")
        t(ccx + 18, cyy, name, 14.5, "start", "normal", "#37474f")

    # ---- notes / title block (under the 3D view)
    nx, ny = ISO[0], ISO[1] + iso_h + 40
    rows = [("Overall size", f"{L:.0f} × {Wd:.0f} × {H_roof:.0f} mm standing (L × W × H)"),
            ("Hip axes", f"{2 * g.HIP_X:.0f} × {2 * g.HIP_Y:.0f} mm, legs on the diagonals"),
            ("Leg geometry", f"hip → knee {g.R_KNEE:.0f} mm, knee → foot {g.FOOT_U:.0f} mm out"),
            ("Body plate", f"{2 * g.PLATE_X:.0f} × {2 * g.PLATE_Y:.0f} × {g.PLATE_T} mm"),
            ("Body shell", f"{sb[3] - sb[0]:.0f} × {sw:.0f} × {g.SHELL_H:.0f} mm, prints roof-down"),
            ("Clearance", f"{clear:.0f} mm under the battery, plate {-GZ:.0f} mm up")]
    e(f'<rect x="{nx}" y="{ny - 14}" width="{iso_w}" height="116" rx="8" fill="#fff8f2" '
      f'stroke="#ffcc80" stroke-width="1.5"/>')
    for i, (k, v) in enumerate(rows):
        col = 0 if i < 3 else 1
        rx = nx + 20 + col * 600
        ry = ny + 10 + (i % 3) * 31
        t(rx, ry, k, 15, "start", "bold", "#5d4037")
        t(rx + 135, ry, v, 15, "start", "normal", "#37474f")

    # ---- servo map + branding (under the front / rear views)
    bx0, by0 = 1530, 1222
    e(f'<rect x="{bx0}" y="{by0 - 30}" width="{iso_w}" height="235" rx="8" fill="#fff8f2" stroke="#ffcc80" stroke-width="1.5"/>')
    t(bx0 + 18, by0 - 10, "SERVO MAP  ·  BRANDING (14)", 16, "start", "bold", "#e65100")
    pins = "   ·   ".join(f"{k} hip {a} / knee {b}" for k, (a, b) in PIN.items())
    notes = [f"Servo plugs on the S-V-G headers:  {pins}",
             "FL / FR = front-left / front-right, RL / RR = rear-left / rear-right (seen from above, head forward).",
             "All 4 hip parts and all 4 legs are identical: print 4 of each, no left / right versions.",
             "NAFSAN / SPIDER V1 engraved 0.8 mm into the roof - fill with white paint or a paint marker, wipe clean.",
             f"Joint limits in the firmware: hips ±40°, knees −40° … +35° (checked for collisions by check_fit.py)."]
    for i, s in enumerate(notes):
        t(bx0 + 22, by0 + 22 + i * 34, "•  " + s, 15.5, "start", "normal", "#37474f")
    e("</svg>")

    svg_path = os.path.join(IMG, "spider_2D_design_sheet.svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("  wrote", os.path.basename(svg_path))

    # ---------------------------------------------------------------- PNG via headless browser
    exe = next((c for c in CHROME if os.path.exists(c)), None)
    if not exe:
        print("  (no Chrome/Edge found - open the SVG in a browser instead)")
        return
    html = os.path.join(IMG, "_sheet.html")
    with open(html, "w", encoding="utf-8") as f:
        f.write(f"<html><body style='margin:0'><img src='spider_2D_design_sheet.svg' "
                f"width='{SHEET_W}' height='{SHEET_H}'></body></html>")
    tmp = os.path.join(IMG, "_sheet_full.png")
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--allow-file-access-from-files", f"--window-size={SHEET_W + 40},{SHEET_H + 200}",
                    f"--screenshot={tmp}", "file:///" + html.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    Image.open(tmp).convert("RGB").crop((0, 0, SHEET_W, SHEET_H)).save(
        os.path.join(IMG, "spider_2D_design_sheet.png"), optimize=True)
    os.remove(tmp)
    os.remove(html)
    print("  wrote spider_2D_design_sheet.png")


if __name__ == "__main__":
    main()
