#!/usr/bin/env python3
"""NAFSAN SPIDER V1 - step-by-step assembly pictures with labels (callouts) for the build guide.

Run: python assembly_guide.py   ->  ../Images/guide/*.png   (takes a few minutes)
     ONLY=guide_03 python assembly_guide.py   renders just the pictures whose name contains guide_03
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spider_generator as g         # noqa: E402

OUT = os.path.join(g.IMG_DIR, "guide")
BG = (244, 246, 250)
INK = (38, 50, 56)
ACCENT = (230, 81, 0)
FONT_B = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_R = r"C:\Windows\Fonts\segoeui.ttf"
SS = 2                      # supersampling


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


F_TITLE, F_LAB, F_SUB = font(FONT_B, 30), font(FONT_B, 19), font(FONT_R, 16)


def shot(items, name, title, labels, az=-35, el=28, W=1100, H=820, margin=300):
    """Render items, then add a title and labels in the side margins with leader lines.
    labels: list of (text, xyz) or (text, xyz, 'L'/'R'). Text: 'Bold line|smaller line|...'."""
    only = os.environ.get("ONLY")
    if only and not any(k in name for k in only.split(",")):
        return
    tmp = os.path.join(OUT, "_tmp.png")
    g.render(items, tmp, az=az, el=el, W=W * SS, Hh=H * SS, bg=BG)
    img = Image.open(tmp).convert("RGB").resize((W, H), Image.LANCZOS)
    os.remove(tmp)
    top = 70
    canvas = Image.new("RGB", (W + 2 * margin, H + top + 20), BG)
    canvas.paste(img, (margin, top))
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, canvas.width, 8], fill=ACCENT)
    d.text((28, 22), title, font=F_TITLE, fill=INK)

    anchors = []
    for lab in labels:
        text, p = lab[0], lab[1]
        ax, ay = g.project([p])[0] / SS
        ax, ay = ax + margin, ay + top
        side = lab[2] if len(lab) > 2 else ("L" if ax < margin + W / 2 else "R")
        lines = text.split("|")
        hgt = 24 + 20 * (len(lines) - 1)
        anchors.append(dict(ax=ax, ay=ay, side=side, lines=lines, h=hgt))
    for side in "LR":
        grp = sorted([a for a in anchors if a["side"] == side], key=lambda a: a["ay"])
        y = top + 10
        for a in grp:                                   # push down so labels don't overlap
            a["ly"] = max(a["ay"] - a["h"] / 2, y)
            y = a["ly"] + a["h"] + 12
        ymax = canvas.height - 10
        for a in reversed(grp):                         # pull back up if we ran off the bottom
            if a["ly"] + a["h"] > ymax:
                a["ly"] = ymax - a["h"]
            ymax = a["ly"] - 12
    for a in anchors:
        left = a["side"] == "L"
        tx = margin - 22 if left else margin + W + 22
        ly_mid = a["ly"] + 12
        ex = margin - 12 if left else margin + W + 12
        d.line([(a["ax"], a["ay"]), (ex, ly_mid)], fill=ACCENT, width=2)
        d.line([(ex, ly_mid), (tx + (6 if left else -6), ly_mid)], fill=ACCENT, width=2)
        d.ellipse([a["ax"] - 5, a["ay"] - 5, a["ax"] + 5, a["ay"] + 5], fill=ACCENT, outline=(255, 255, 255), width=2)
        y = a["ly"]
        for i, ln in enumerate(a["lines"]):
            f = F_LAB if i == 0 else F_SUB
            w = d.textlength(ln, font=f)
            d.text((tx - w if left else tx, y), ln, font=f, fill=INK if i == 0 else (84, 110, 122))
            y += 24 if i == 0 else 20
    path = os.path.join(OUT, name)
    canvas.save(path, optimize=True)
    print("  picture", name)


# ------------------------------------------------------------------ building blocks
HW = dict(g.hw_static())
COL = {"battery": (60, 120, 200), "buck": g.GREEN, "board": (20, 90, 160), "sr04": (30, 100, 190),
       "switch": g.BLACK, "shell_screws": g.GREY}
TOP = g.PLATE_T + g.SHELL_H                 # roof height
Z_BRD = g.PLATE_T + g.PAD_H                 # underside of the expansion board
HORN_W = (240, 240, 240)
PIN = {"FL": ("D2", "D3"), "FR": ("D4", "D5"), "RL": ("D6", "D7"), "RR": ("D8", "D9")}
NAME = {"FL": "front-left", "FR": "front-right", "RL": "rear-left", "RR": "rear-right"}


def mv(m, d):
    return m.translate(tuple(float(v) for v in d))


def shift(items, d):
    return [(mv(m, d), c) for m, c in items]


def add(p, d):
    return tuple(np.asarray(p, float) + np.asarray(d, float))


def radial(leg):
    a = math.radians(g.BASE_ANG[leg])
    return np.array([math.cos(a), math.sin(a), 0.0])


def tangential(leg, hip=0.0):
    a = math.radians(g.BASE_ANG[leg] + hip)
    return np.array([-math.sin(a), math.cos(a), 0.0])


def hw(*names):
    return [(HW[n], COL[n]) for n in names]


def hip_servo(leg):
    return [(HW[f"hipservo_{leg}"], g.BLUE)]


def leg_items(leg, parts=("hiphorn", "coxa", "kneeservo", "kneehorn", "leg"), offset=None, hip=0.0, knee=0.0):
    """Items of one leg. offset: dict part -> xyz shift (exploded views)."""
    offset = offset or {}
    la = g.leg_assembly(leg, hip, knee)
    col = {"coxa": g.DARK, "leg": g.ORANGE, "kneeservo": g.BLUE}
    return [(mv(la[n], offset.get(n, (0, 0, 0))), col.get(n, HORN_W)) for n in parts]


def hip_pt(leg, z):
    x, y = g.PIVOT[leg]
    return (x, y, z)


def knee_pt(leg, hip=0.0, dr=0.0, dz=0.0):
    """Point on the knee servo of a fitted leg (dr: further out along the arm)."""
    return tuple(g.pt(g.T_coxa(leg, hip), (g.R_KNEE + dr, 0.0, g.Z_KN + dz)))


def plate():
    return [(g.body_plate(), g.DARK)]


def shell():
    return [(g.body_shell(), g.ORANGE)] + hw("switch")


def main():
    os.makedirs(OUT, exist_ok=True)
    print("Building parts ...")
    g.body_plate(), g.body_shell(), g.coxa(), g.leg_part()
    ALL4 = g.LEGS
    servo_top = g.Z_HIP_CASE + g.SV_H          # top of a hip servo case

    # ------------------------------------------------------------------ 0. parts map (exploded)
    S, L = 70.0, 46.0                          # shell lift, leg push-out
    it = plate()
    for leg in ALL4:
        it += shift(hip_servo(leg), (0, 0, 0))
        e = radial(leg)
        it += leg_items(leg, ("hiphorn", "coxa", "kneeservo", "kneehorn"), offset={
            "hiphorn": (0, 0, 14), "coxa": e * 26 + (0, 0, 22), "kneeservo": e * 26 + (0, 0, 40),
            "kneehorn": e * 26 + e * L + (0, 0, 40)})
        it += leg_items(leg, ("leg",), offset={"leg": e * (26 + L + 18) + (0, 0, 40)})
    it += shift(hw("battery", "buck"), (0, 0, -40))
    it += shift(hw("board"), (0, 0, 26))
    it += shift(hw("sr04"), (50, 0, 40))
    it += shift(shell(), (0, 0, S + 26))
    it += shift(hw("shell_screws"), (0, 0, -16))
    e_fr, e_rr = radial("FR"), radial("RR")
    shot(it, "guide_00_parts_map.png", "Which part goes where", [
        ("Body shell|printed, orange - head at the front", (-30, 30, TOP + S + 26 - 6)),
        ("Rocker switch|clips into the roof", (g.SWITCH[0], 0, TOP + S + 26 + 2)),
        ("HC-SR04 'eyes'|slides into the head", (g.SR04_X + 50 + 6, -g.SR04_EYE_DY, g.PLATE_T + 50)),
        ("Nano + expansion board|on the 4 raised pads", (g.BOARD_CX - 20, -20, Z_BRD + 26 + 2)),
        ("Body plate|printed, dark", (-35, -45, g.PLATE_T)),
        ("Hip servo x4 (SG90)|in the plate windows, shaft up", hip_pt("RR", servo_top)),
        ("Hip part x4|printed - holds the knee servo", add(knee_pt("RL", dr=-14, dz=-g.Z_KN), radial("RL") * 26 + (0, 0, 22))),
        ("Knee servo x4 (SG90)|sits in the hip part", add(knee_pt("FR"), e_fr * 26 + (0, 0, 40))),
        ("Single-arm horns x8|come with the servos", add(hip_pt("RR", g.Z_HIP_HORN), (0, 0, 14))),
        ("Leg x4|printed, orange", add(g.foot_point("FR"), e_fr * (26 + L + 18) + (0, 0, 40))),
        ("2 x 18650 holder|strapped under the plate", (-30, 20, -40 - 10)),
        ("5 V 3 A buck converter|under the plate, right side", (0, -40, -40 - 4)),
        ("4 x M3 x 10|hold the shell, from below", (g.SHELL_POSTS[1][0], g.SHELL_POSTS[1][1], -20)),
    ], az=-75, el=24, W=1150, H=980)

    # ------------------------------------------------------------------ 1. hip servos
    lift = 70.0
    it = plate() + sum([hip_servo(lg) for lg in ("FL", "RL", "RR")], []) + shift(hip_servo("FR"), (0, 0, lift))
    xf, yf = g.PIVOT["FR"]
    ear = g.pt(g.T_hip_servo("FR"), (g.FL_HOLES[0], 0, g.FL_Z + g.FL_T))
    cab = g.pt(g.T_hip_servo("FR"), (-27, 0, g.PLATE_T - g.Z_HIP_CASE))
    shot(it, "guide_01_hip_servos.png", "Step 1 - Hip servos into the plate", [
        ("Shaft UP and at the OUTER end|towards the corner of the plate", (xf, yf, servo_top + lift + 4)),
        ("Ears rest on the plate|2 ear screws each (come with the servo)", add(ear, (0, 0, lift))),
        ("Cable down the oval hole|just inside the window", tuple(cab)),
        ("Window|servo case drops in from the top", (xf - 2, yf + 3, g.PLATE_T)),
        ("4 raised pads|for the board (step 3)", (26, 12, g.PLATE_T + g.PAD_H)),
        ("Same for all 4 corners", hip_pt("RL", servo_top)),
    ], az=-35, el=30)

    # ------------------------------------------------------------------ 2. battery + buck (from below)
    it = plate() + sum([hip_servo(lg) for lg in ALL4], []) + hw("battery", "buck")
    shot(it, "guide_02_battery_buck.png", "Step 2 - Battery and buck converter (underneath)", [
        ("2 x 18650 holder|in the middle, cells facing down", (20, 10, -g.BATT[2])),
        ("2 velcro straps|through the 4 slots", (-g.STRAP_X, -22.75, 0.0)),
        ("Buck converter|foam tape, right-hand side|set it to 5.0 V first!", (0, -33, -6)),
        ("Power wires|up through the rear oval hole", (-44, 0, 0.0)),
    ], az=-140, el=-40)

    # ------------------------------------------------------------------ 3. board
    it = plate() + sum([hip_servo(lg) for lg in ALL4], []) + hw("battery", "buck") + shift(hw("board"), (0, 0, 28))
    x0 = g.BOARD_CX - g.BOARD[0] / 2
    shot(it, "guide_03_board.png", "Step 3 - Nano expansion board", [
        ("Expansion board + Nano|foam tape on the 4 pads", (g.BOARD_CX + 10, -15, Z_BRD + 28 + 2)),
        ("Nano USB to the REAR|reaches the hole in the back of the shell", (x0, 0, Z_BRD + 28 + 6)),
        ("S-V-G servo headers|D2..D9 for the 8 servos", (x0 + 20, g.BOARD[1] / 2 - 4, Z_BRD + 28 + 24)),
        ("4 raised pads|lift the board over the servo tops", (26, -12, g.PLATE_T + g.PAD_H)),
    ], az=-35, el=30)

    # ------------------------------------------------------------------ 4. knee servos into the hip parts
    cx = g.coxa()
    ks = g.union([m for n, m in g.sg90(horn=False)])
    up = 30.0
    it = [(cx, g.DARK), (mv(g.apply(ks, g.T_KNEE_SERVO), (0, 0, up)), g.BLUE)]
    R, Tk = g.T_KNEE_SERVO
    shaft = R @ np.array([0, 0, g.SV_H + 2]) + Tk
    ear_k = R @ np.array([g.FL_HOLES[1], 0, g.FL_Z + g.FL_T]) + Tk
    shot(it, "guide_04_knee_servos.png", "Step 4 - Knee servos into the hip parts (x4)", [
        ("Knee servo|lower it in from above", add(R @ np.array([g.CASE_CX, 0, g.SV_H / 2]) + Tk, (0, 0, up + 4))),
        ("Shaft at the OUTER end|and on the flat (ear) side", add(shaft, (0, 0, up))),
        ("Ears on the two uprights|2 ear screws through the pilot holes", (g.R_KNEE + g.FL_HOLES[1], g.T_WALL, g.Z_KN)),
        ("Hip part (printed)|horn pocket underneath", (6, -4, g.ARM_TOP)),
        ("Hip axis|the hip servo turns the part here", (0, 0, g.ARM_TOP)),
    ], az=55, el=30, W=1000, H=760)

    # ------------------------------------------------------------------ 5. wiring + upload + centre
    it = plate() + sum([hip_servo(lg) for lg in ALL4], []) + hw("battery", "buck", "board")
    labels = []
    for leg in ALL4:
        e = radial(leg) * 30
        it += leg_items(leg, ("coxa", "kneeservo"), offset={"coxa": e + (0, 0, -8), "kneeservo": e + (0, 0, -8)})
        labels.append((f"{NAME[leg].capitalize()}|hip {PIN[leg][0]}, knee {PIN[leg][1]}", add(knee_pt(leg), e + (0, 0, -8))))
    shot(it, "guide_05_wiring.png", "Step 5 - Wire, upload, centre the servos", labels + [
        ("Plug order S-V-G|signal (orange) on S, brown on G", (x0 + 30, g.BOARD[1] / 2 - 4, Z_BRD + 24)),
        ("Upload the sketch, switch on|all 8 servos go to 90 deg + 2 chirps", (g.BOARD_CX, 0, Z_BRD + 12)),
        ("Hips + legs NOT fitted yet|leave it switched on for steps 6-7", (-40, 0, g.PLATE_T)),
    ], az=-90, el=70)

    # ------------------------------------------------------------------ 6. fit the hips
    up = 26.0
    it = plate() + sum([hip_servo(lg) for lg in ALL4], []) + hw("battery", "buck", "board")
    for leg in ALL4:
        off = (0, 0, up) if leg == "FR" else (0, 0, 0)
        it += leg_items(leg, ("hiphorn", "coxa", "kneeservo"), offset={"hiphorn": off, "coxa": off, "kneeservo": off})
    shot(it, "guide_06_hips.png", "Step 6 - Fit the hips (power ON, servos at 90 deg)", [
        ("Horn into the hip's pocket|then push onto the hip servo shaft", add(hip_pt("FR", g.Z_HIP_HORN), (0, 0, up))),
        ("Hip points straight out|along the diagonal", add(knee_pt("FR"), (0, 0, up))),
        ("Horn screw|through the hole on top", add(hip_pt("FR", g.ARM_TOP + g.Z_HIP_HORN), (0, 0, up))),
        ("Off by a bit?|turn the horn 1 spline tooth at a time", knee_pt("RL")),
        ("All 4 the same", knee_pt("FL")),
    ], az=-75, el=30)

    # ------------------------------------------------------------------ 7. fit the legs
    out = 26.0
    t_rr = tangential("RR")
    it = plate() + sum([hip_servo(lg) for lg in ALL4], []) + hw("battery", "buck", "board")
    for leg in ALL4:
        off = t_rr * out if leg == "RR" else (0, 0, 0)
        it += leg_items(leg, offset={"leg": off, "kneehorn": off})
    foot_rr = g.foot_point("RR")
    shot(it, "guide_07_legs.png", "Step 7 - Fit the legs (power still ON)", [
        ("Horn into the leg's pocket|then push onto the knee shaft", add(knee_pt("RR"), t_rr * (out + 2))),
        ("Leg's first section|points outward + a little up,|foot straight down", add(foot_rr, t_rr * out + (0, 0, 8))),
        ("Horn screw|from the outside", add(knee_pt("RR"), t_rr * (out - 6))),
        ("Feet all at the same height", g.foot_point("FR")),
        ("Fitted leg", g.foot_point("FL")),
    ], az=-75, el=16)

    # ------------------------------------------------------------------ 8. HC-SR04 into the head (shell upside down)
    def upside(m):
        return m.rotate((180, 0, 0)).translate((0, 0, TOP))

    def up_pt(p):
        return (p[0], -p[1], TOP - p[2])
    up = 34.0
    it = [(upside(g.body_shell()), g.ORANGE), (upside(HW["switch"]), g.BLACK),
          (mv(upside(HW["sr04"]), (0, 0, up)), COL["sr04"])]
    ez = g.PLATE_T + g.SR04_PCB[1] / 2
    shot(it, "guide_08_head.png", "Step 8 - HC-SR04 into the head (shell upside down)", [
        ("HC-SR04|pins towards the roof, eyes forward", add(up_pt((g.SR04_X - 1, 10, g.PLATE_T)), (0, 0, up))),
        ("Board edges in the 2 grooves|slide in until it stops", up_pt((g.SR04_X, g.HEAD["y"] - g.WALL - 1, g.PLATE_T + 2))),
        ("Eye notches|the plate holds it in once fitted", up_pt((g.HEAD["x1"], g.SR04_EYE_DY, ez))),
        ("Switch|press into the roof first", up_pt((g.SWITCH[0], 0, TOP + 2))),
        ("Shell (roof down)", up_pt((-30, -30, g.PLATE_T))),
    ], az=-145, el=40)

    # ------------------------------------------------------------------ 9. shell on
    S = 50.0
    it = plate() + sum([hip_servo(lg) for lg in ALL4], []) + hw("battery", "buck", "board")
    for leg in ALL4:
        it += leg_items(leg)
    it += shift(shell() + hw("sr04"), (0, 0, S)) + shift(hw("shell_screws"), (0, 0, -22))
    sx, sy = g.SHELL_POSTS[1]
    shot(it, "guide_09_shell.png", "Step 9 - Shell on", [
        ("Head at the FRONT|HC-SR04 already inside", (g.HEAD["x1"], -12, g.PLATE_T + 30 + S)),
        ("Servo cables|through the 4 corner notches", add(hip_pt("FR", g.PLATE_T + 8), (-6, 6, S))),
        ("Switch wired first|(section 5)", (g.SWITCH[0], 0, TOP + S + 2)),
        ("4 x M3 x 10|from below into the shell posts", (sx, sy, -22 - 3)),
        ("USB hole at the rear", (-50, -8, g.PLATE_T + 12 + S)),
    ], az=-75, el=22)

    # ------------------------------------------------------------------ 10. finished
    it = g.assembly_items()
    shot(it, "guide_10_finished.png", "Finished - now trim the servos (section 8)", [
        ("HC-SR04 eyes|auto-avoid mode", (g.HEAD["x1"] + 2, -g.SR04_EYE_DY, g.PLATE_T + 10)),
        ("Power switch", (g.SWITCH[0], 0, TOP + 2)),
        ("Hip servo|swings the leg forward / back", hip_pt("FR", g.Z_HIP_HORN + 3)),
        ("Knee servo|lifts the leg", knee_pt("FR")),
        ("Foot", g.foot_point("FR")),
        ("Leg", g.foot_point("RR")),
    ], az=-15, el=18)


if __name__ == "__main__":
    main()
