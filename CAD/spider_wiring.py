#!/usr/bin/env python3
"""Draws Images/spider_wiring_diagram.svg and .png - the NAFSAN SPIDER V1 wiring diagram.

Same style as the NAFSAN ROBOTICS R1 diagram: boards drawn to scale with their pins in their real
places, jumper wires with black Dupont plugs, 3-wire servo cables (brown / red / orange).
Wires never cross unless the notes say so; grey dots are soldered joints.

Run:  python spider_wiring.py      (the PNG needs Chrome or Edge, the SVG does not)
"""
import math
import os
import subprocess

import wiring_parts as wp

wp.DY = 0
from wiring_parts import (BG, BK, BR, C, FONT, GD, Ln, Part, R, RD, battery, darker, e, hc05,  # noqa: E402
                          hole, male_pins, resistor, rocker, sr04, svg, text, wire)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_SVG = os.path.join(ROOT, "Images", "spider_wiring_diagram.svg")
OUT_PNG = os.path.join(ROOT, "Images", "spider_wiring_diagram.png")
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
W, H = 2000, 1600

BAT, V5, GND = "#d32f2f", "#fb8c00", "#263238"
SV_G, SV_V, SV_S = "#6d4c41", "#e53935", "#ff9800"           # servo cable: brown, red, orange
TX, RX, TRIG, ECHO, BUZ, SENSE = "#00897b", "#d81b60", "#3949ab", "#26a69a", "#8e24aa", "#fdd835"
R10K = [BR, BK, "#fb8c00", GD]
R1K, R2K = [BR, BK, RD, GD], [RD, BK, RD, GD]


def label(x, y, title, sub=None, anchor="middle", col="#263238", size=17):
    text(x, y, title, size, anchor, "bold", col)
    if sub:
        text(x, y + 19, sub, 13, anchor, "normal", "#546e7a")


def tag(x, y, s, col, fg="#fff"):
    wd = 8 + 7.2 * len(s)
    e(f'<rect x="{x - wd / 2:.1f}" y="{y - 9}" width="{wd:.1f}" height="18" rx="9" fill="{col}" '
      f'stroke="#fff" stroke-width="1.5"/>')
    text(x, y + 0.5, s, 11.5, "middle", "bold", fg)


def joint(x, y):
    e(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#cfd8dc" stroke="#546e7a" stroke-width="1.6"/>')


def offset_path(pts, d):
    """Parallel copy of a polyline, d px to the left of the direction of travel (mitred corners)."""
    out = []
    n = len(pts)
    for i in range(n):
        segs = []
        if i > 0:
            segs.append((pts[i - 1], pts[i]))
        if i < n - 1:
            segs.append((pts[i], pts[i + 1]))
        nrm = []
        for (x0, y0), (x1, y1) in segs:
            L = math.hypot(x1 - x0, y1 - y0) or 1
            nrm.append(((y1 - y0) / L, -(x1 - x0) / L))
        if len(nrm) == 1:
            nx, ny = nrm[0]
            out.append((pts[i][0] + nx * d, pts[i][1] + ny * d))
        else:
            (ax, ay), (bx, by) = nrm
            mx, my = ax + bx, ay + by
            k = d / max(1e-9, (mx * ax + my * ay))
            out.append((pts[i][0] + mx * k, pts[i][1] + my * k))
    return out


# ====================================================================== new parts
SV_ROWS = {"S": 2.6, "V": 5.14, "G": 7.68}           # digital rows, from the board's top edge (mm)
AN_ROWS = {"S": 53.4, "V": 50.86, "G": 48.32}        # analog rows, from the top edge (bottom of the board)
D_COL = {f"D{i}": 9.0 + 2.54 * i for i in range(14)}
A_COL = {f"A{i}": 14.0 + 2.54 * i for i in range(8)}
USED = {"D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12", "D13", "A6"}


def nano_shield(P):
    """Nano expansion board (60 x 56 mm) with the Arduino Nano plugged in, USB on the left."""
    P.open()
    R(0, 0, 60, 56, "url(#gShield)", 1.5, "#0b1d2e", 0.3)
    for u, v in ((3, 3), (57, 3), (3, 53), (57, 53)):
        hole(u, v, 1.5)
    for rows, cols in ((SV_ROWS, D_COL), (AN_ROWS, A_COL)):
        for v in rows.values():
            R(min(cols.values()) - 1.27, v - 1.27, 2.54 * len(cols), 2.54, "#3d4650", 0.2)
            male_pins([(u, v) for u in cols.values()], base=False)
    # Nano sockets and the Nano
    for v in (20.0, 35.2):
        R(10.2, v - 1.27, 38.1, 2.54, "#1b1b1b", 0.2)
    R(8.0, 18.2, 43.2, 18.8, "url(#gNano)", 0.8, "#0d2f5e", 0.25)
    for i in range(15):
        C(10.4 + i * 2.54, 20.0, 0.55, "#d4a017")
        C(10.4 + i * 2.54, 35.2, 0.55, "#d4a017")
    R(4.8, 23.6, 8.4, 7.6, "url(#gSilverV)", 0.6, "#757575", 0.2)           # mini-USB
    R(4.8, 24.8, 2.0, 5.2, "#5f6368", 0.3)
    e('<rect x="26" y="24.2" width="7.2" height="7.2" fill="#1d1d1d" transform="rotate(45 29.6 27.8)"/>')
    R(40.5, 24.6, 4.0, 3.2, "#cfd8dc", 0.4)
    C(42.5, 26.2, 1.0, "#757575")
    R(17.0, 29.5, 1.8, 1.0, "#66bb6a", 0.2)
    # DC jack and power LED
    R(-3.0, 40.0, 13.0, 8.6, "#1f1f1f", 0.8, "#000", 0.2)
    C(3.5, 44.3, 1.5, "#2b2b2b")
    R(54.0, 16.0, 1.8, 1.0, "#ef5350", 0.2)
    P.close()
    P.silk(29.6, 33.4, "ARDUINO NANO", 1.5, "#cfe3ff")
    P.silk(36.0, 42.0, "NANO EXPANSION BOARD", 1.7, "#b0bec5")
    P.silk(-2.5, 38.6, "DC jack: not used", 1.2, "#90a4ae", "start", "normal")
    for n, (rows, cols, lab_v) in {"d": (SV_ROWS, D_COL, 9.7), "a": (AN_ROWS, A_COL, 46.3)}.items():
        for r, v in rows.items():
            P.silk(min(cols.values()) - 2.6, v, r, 1.4, "#ffeb3b", "middle")
        for c, u in cols.items():
            P.silk(u, lab_v, c[1:] if c.startswith("D") else c, 1.35,
                   "#ffeb3b" if c in USED else "#ffffff", "end" if n == "d" else "start",
                   "bold" if c in USED else "normal", -90)
    P.silk(46.0, 9.7, "← DIGITAL (S V G)", 1.3, "#b0bec5", "start", "normal")
    P.silk(36.0, 46.3, "← ANALOG (S V G)", 1.3, "#b0bec5", "start", "normal")
    P.pin = {(c, r): P.pt(u, v) for c, u in D_COL.items() for r, v in SV_ROWS.items()}
    P.pin.update({(c, r): P.pt(u, v) for c, u in A_COL.items() for r, v in AN_ROWS.items()})
    P.col = {c: P.pt(u, 0)[0] for c, u in {**D_COL, **A_COL}.items()}
    P.dtop = P.pt(0, 1.0)[1]                 # wires leave the digital plugs here (top edge)
    P.abot = P.pt(0, 55.0)[1]                # ... and the analog plugs here (bottom edge)


def plug(P, col, rows, digital=True):
    """Black Dupont / servo housing on the pins of one column. rows: {"S": wire colour, ...}.
    Each contact shows its wire's colour; pins that are not side by side get their own housing."""
    table = SV_ROWS if digital else AN_ROWS
    u = (D_COL if digital else A_COL)[col]
    order = ["S", "V", "G"]
    groups, cur = [], []
    for r in order:
        if r in rows:
            cur.append(r)
        elif cur:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    for grp in groups:
        vs = [table[r] for r in grp]
        x0, y0 = P.pt(u - 1.27, min(vs) - 1.4)
        x1, y1 = P.pt(u + 1.27, max(vs) + 1.4)
        e(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="2.5" '
          f'fill="#111111" stroke="#b0bec5" stroke-width="1.4"/>')
        for r in grp:
            cx, cy = P.pt(u, table[r])
            e(f'<rect x="{cx - 5:.1f}" y="{cy - 4:.1f}" width="10" height="8" rx="1.5" fill="{"#78909c" if rows[r] == GND else rows[r]}" '
              f'stroke="#000" stroke-width="0.8"/>')


def sg90(P, name):
    """SG90 seen from the horn side: shaft at (0, 0), case towards +v, cable out of the +v end."""
    P.open()
    R(-6.1, -10.7, 12.2, 32.4, "#1565c0", 1.0, "#0d3c78", 0.3)             # ears
    for v in (-8.4, 19.4):
        C(0, v, 1.0, BG, "#0d3c78", 0.2)
    R(-6.1, -5.9, 12.2, 22.8, "url(#gServo)", 0.8, "#0d3c78", 0.3)
    C(0, 0, 5.9, "#1e88e5", "#0d47a1", 0.3)
    C(-0.2, 7.0, 2.6, "#1e88e5", "#0d47a1", 0.25)
    e('<path d="M-2.9,0 L-2.0,-15 A2,2 0 0 1 2.0,-15 L2.9,0 Z" fill="#fafafa" stroke="#9e9e9e" stroke-width="0.25"/>')
    C(0, 0, 3.6, "#fafafa", "#9e9e9e", 0.25)
    C(0, 0, 1.0, "#9e9e9e")
    for v in (-6.5, -9.0, -11.5, -14.0):
        C(0, v, 0.45, "#bdbdbd")
    P.close()
    P.silk(0, 12.5, "SG90", 2.0, "#e3f2fd")
    P.cable = P.pt(0, 22.0)
    P.top = P.pt(0, -17.5)


def buck(P):
    """5 V 3 A buck converter, 43 x 21 mm. Pins: IN+, IN- (left), OUT-, OUT+ (right)."""
    P.open()
    R(0, 0, 43, 21, "url(#gBuck)", 1.0, "#1b5e20", 0.3)
    R(14, 4.5, 12, 12, "#1f1f1f", 0.8)
    for i in range(8):
        Ln(15.5 + i * 1.3, 6, 15.5 + i * 1.3, 15, "#616161", 0.35)
    R(29, 5.5, 5, 6, "#1d1d1d", 0.3)
    R(6, 11.5, 4.5, 6, "#1565c0", 0.4)                  # trim pot
    C(8.25, 14.5, 1.4, "#d4a017", "#8d6e00", 0.2)
    Ln(7.3, 14.5, 9.2, 14.5, "#6d5400", 0.35)
    for u, v in ((2.2, 4), (2.2, 17), (40.8, 4), (40.8, 17)):
        C(u, v, 1.6, "#cfd8dc", "#78909c", 0.25)
        C(u, v, 0.7, "#90a4ae")
    P.close()
    P.silk(4.6, 4.0, "IN+", 1.5, "#ffffff", "start")
    P.silk(4.6, 17.0, "IN−", 1.5, "#ffffff", "start")
    P.silk(38.4, 4.0, "OUT−", 1.5, "#ffffff", "end")
    P.silk(38.4, 17.0, "OUT+", 1.5, "#ffffff", "end")
    P.silk(21.5, 19.3, "set to 5.0–5.2 V", 1.25, "#c8e6c9", "middle", "normal")
    P.pin = {"IN+": P.pt(2.2, 4), "IN-": P.pt(2.2, 17), "OUT-": P.pt(40.8, 4), "OUT+": P.pt(40.8, 17)}


def capacitor(x, y, lead_top, lead_bot):
    """Electrolytic capacitor lying on the buck board; legs soldered to its OUT pads."""
    e(f'<path d="M{x - 14},{y} L{lead_top[0]:.1f},{lead_top[1]:.1f}" stroke="#9e9e9e" stroke-width="2.4" fill="none"/>')
    e(f'<path d="M{x - 14},{y + 16} L{lead_bot[0]:.1f},{lead_bot[1]:.1f}" stroke="#9e9e9e" stroke-width="2.4" fill="none"/>')
    e(f'<rect x="{x - 14}" y="{y - 14}" width="52" height="44" rx="8" fill="url(#gCap)" stroke="#0d2f5e" stroke-width="1.2"/>')
    e(f'<rect x="{x - 14}" y="{y + 18}" width="52" height="8" fill="#cfd8dc" fill-opacity=".85"/>')
    text(x + 12, y + 22, "– – –", 10, "middle", "bold", "#37474f")
    text(x + 12, y + 2, "1000µF", 11, "middle", "bold", "#e3f2fd")


def buzzer_up(x, y):
    """Passive buzzer seen from above, legs up. Returns (- leg end, + leg end)."""
    e(f'<path d="M{x - 8},{y - 20} V{y - 40}" stroke="#9e9e9e" stroke-width="2.6"/>')
    e(f'<path d="M{x + 8},{y - 20} V{y - 40}" stroke="#9e9e9e" stroke-width="2.6"/>')
    e(f'<circle cx="{x}" cy="{y}" r="25" fill="url(#gBlack)" stroke="#000"/>')
    e(f'<circle cx="{x}" cy="{y}" r="17" fill="none" stroke="#3a3a3a" stroke-width="2"/>')
    e(f'<circle cx="{x}" cy="{y}" r="4" fill="#0a0a0a"/>')
    text(x + 13, y - 9, "+", 13, "middle", "bold", "#ddd")
    return (x - 8, y - 40), (x + 8, y - 40)


EXTRA_DEFS = """<defs>
<linearGradient id="gShield" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2b3e50"/><stop offset="1" stop-color="#13202d"/></linearGradient>
<linearGradient id="gNano" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e6fd9"/><stop offset="1" stop-color="#0d47a1"/></linearGradient>
<linearGradient id="gServo" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1976d2"/><stop offset=".5" stop-color="#42a5f5"/><stop offset="1" stop-color="#1565c0"/></linearGradient>
<linearGradient id="gBuck" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#43a047"/><stop offset="1" stop-color="#1b5e20"/></linearGradient>
<linearGradient id="gCap" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#42a5f5"/><stop offset="1" stop-color="#0d47a1"/></linearGradient>
</defs>"""


# ====================================================================== leg map inset
def leg_map(x0, y0, w, h):
    e(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="10" fill="#ffffff" stroke="#cfd8dc" stroke-width="2"/>')
    text(x0 + 20, y0 + 26, "WHICH SERVO IS WHICH", 17, "start", "bold", "#e65100")
    text(x0 + 20, y0 + 48, "robot seen from above, head at the top", 13, "start", "normal", "#546e7a")
    cx, cy = x0 + w / 2, y0 + h / 2 + 10
    e(f'<path d="M{cx},{y0 + 72} l-9,14 h18 z" fill="#e65100"/>')
    text(cx, y0 + 98, "FRONT", 12, "middle", "bold", "#e65100")
    legs = {"FL": (-1, -1, "D2", "D3"), "FR": (1, -1, "D4", "D5"), "RL": (-1, 1, "D6", "D7"),
            "RR": (1, 1, "D8", "D9")}
    for k, (sx, sy, hp, kn) in legs.items():
        hx, hy = cx + sx * 48, cy + sy * 44
        kx, ky = cx + sx * 92, cy + sy * 84
        fx, fy = cx + sx * 125, cy + sy * 105
        e(f'<path d="M{hx},{hy} L{kx},{ky} L{fx},{fy}" fill="none" stroke="#ff6d00" stroke-width="9" '
          f'stroke-linecap="round" stroke-linejoin="round"/>')
        e(f'<circle cx="{hx}" cy="{hy}" r="11" fill="#1e88e5" stroke="#0d47a1" stroke-width="2"/>')
        e(f'<circle cx="{kx}" cy="{ky}" r="11" fill="#1e88e5" stroke="#0d47a1" stroke-width="2"/>')
        text(cx + sx * 100, cy + sy * 40, k, 16, "middle", "bold", "#263238")
        ly = fy - 34 if sy < 0 else fy + 18
        text(fx, ly, f"hip {hp}", 13, "middle", "bold", "#37474f")
        text(fx, ly + 17, f"knee {kn}", 13, "middle", "bold", "#37474f")
    e(f'<rect x="{cx - 42}" y="{cy - 50}" width="84" height="100" rx="14" fill="#ff8a3d" stroke="#bf360c" stroke-width="2"/>')
    for sy in (-1, 1):
        e(f'<circle cx="{cx + sy * 13}" cy="{cy - 38}" r="8" fill="#cfd8dc" stroke="#546e7a" stroke-width="1.5"/>')
    text(cx, cy + 10, "NAFSAN", 12, "middle", "bold", "#fff")
    text(x0 + 20, y0 + h - 36, "Hip servo (in the body) swings the leg forward / back.", 13, "start", "normal", "#37474f")
    text(x0 + 20, y0 + h - 16, "Knee servo (on the hip part) lifts the leg.", 13, "start", "normal", "#37474f")


def legend(x0, y0, w, h):
    e(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="10" fill="#ffffff" stroke="#cfd8dc" stroke-width="2"/>')
    text(x0 + 20, y0 + 28, "WIRE COLOURS", 17, "start", "bold", "#e65100")
    rows = [(BAT, "7.4 V battery + (after the switch)"), (GND, "GND / battery –"),
            (V5, "5 V (buck OUT+ → V rail)"), (SV_G, "servo cable brown → G"),
            (SV_V, "servo cable red → V"), (SV_S, "servo cable orange → S (signal)"),
            (TX, "HC-05 TXD → D0 (RX)"), (RX, "HC-05 RXD ← D1 (TX), via divider"),
            (TRIG, "HC-SR04 TRIG ← D10"), (ECHO, "HC-SR04 ECHO → D11"),
            (BUZ, "buzzer + ← D12"), (SENSE, "battery sense → A6 (10k / 10k)")]
    half = (len(rows) + 1) // 2
    for i, (c, s) in enumerate(rows):
        x = x0 + 22 + (i // half) * (w / 2 - 6)
        y = y0 + 62 + (i % half) * 30
        e(f'<line x1="{x}" y1="{y}" x2="{x + 38}" y2="{y}" stroke="{darker(c)}" stroke-width="7" stroke-linecap="round"/>')
        e(f'<line x1="{x}" y1="{y}" x2="{x + 38}" y2="{y}" stroke="{c}" stroke-width="4" stroke-linecap="round"/>')
        text(x + 50, y, s, 13.5, "start", "normal", "#37474f")


def notes(x0, y0, w, h):
    e(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="10" fill="#ffffff" stroke="#cfd8dc" stroke-width="2"/>')
    text(x0 + 20, y0 + 28, "IMPORTANT", 17, "start", "bold", "#e65100")
    lines = ["1. Set the buck converter to 5.0–5.2 V with a multimeter BEFORE connecting it.",
             "    Its output goes to V and G of the free D13 header: that powers all servos and",
             "    the Nano. Do not use the board's DC jack at the same time.",
             "2. Servo plugs: brown on G, red on V, orange on S. The S-V-G row order differs",
             "    between boards: check the letters printed on yours.",
             "3. The HC-05 shares D0 / D1 with USB: unplug it while uploading. Its RXD takes",
             "    3.3 V only: always use the 1 kΩ / 2 kΩ divider (from D1, 2 kΩ to G).",
             "4. All G pins on the board are joined: battery –, buck, sensors share one ground.",
             "5. Grey dots = wires soldered together, covered with heat-shrink.",
             "6. Buzzer and battery sense (A6) are optional. Pins in yellow are the ones used."]
    for i, s in enumerate(lines):
        text(x0 + 20, y0 + 60 + i * 24, s, 13.5, "start", "normal", "#37474f")


# ====================================================================== page
def build():
    e(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    e(wp.DEFS)
    e(EXTRA_DEFS)
    e(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    text(40, 38, "NAFSAN SPIDER V1 — Wiring Diagram", 30, "start", "bold", "#e65100")
    text(40, 70, "Parts drawn from above, pins in their real places. Black plugs = Dupont / servo plug on header "
         "pins (each contact shows its wire colour) · grey dots = wires soldered together · wires that only cross are not connected",
         15, "start", "normal", "#546e7a")

    B = Part(560, 540, 12)
    nano_shield(B)

    # ------------------------------------------------------------------ 8 servos -> D2..D9
    names = [("FRONT-LEFT", "hip"), ("FRONT-LEFT", "knee"), ("FRONT-RIGHT", "hip"), ("FRONT-RIGHT", "knee"),
             ("REAR-LEFT", "hip"), ("REAR-LEFT", "knee"), ("REAR-RIGHT", "hip"), ("REAR-RIGHT", "knee")]
    levels = [415, 390, 365, 340, 340, 365, 390, 415]
    for i, (leg, joint_name) in enumerate(names):
        xs = 250 + i * 170
        S = Part(xs, 215, 4.2)
        sg90(S, leg)
        col = f"D{i + 2}"
        xc = B.col[col]
        sx, sy = S.cable
        path = [(sx, sy), (sx, levels[i]), (xc, levels[i]), (xc, B.dtop)]
        for d, c in ((-6.0, SV_G), (0.0, SV_V), (6.0, SV_S)):
            wire(offset_path(path, d), c, None, None, 3.8, 12)
        label(xs, 112, f"{leg} {joint_name}", None, "middle", "#263238", 14)
        tag(xs, 136, f"{col}", "#37474f")
    for i in range(8):
        plug(B, f"D{i + 2}", {"S": SV_S, "V": SV_V, "G": SV_G})

    # ------------------------------------------------------------------ HC-05 -> D0 / D1
    HB = Part(420, 600, 7, flip=True)
    hc05(HB)
    label(290, 572, "HC-05 Bluetooth", "pair with PIN 1234")
    p = HB.pin
    xD0, xD1 = B.col["D0"], B.col["D1"]
    top = B.dtop
    wire([p["RXD"], (480, p["RXD"][1]), (480, 434), (xD1 + 6, 434), (xD1 + 6, top)], RX, "dup", None)
    wire([p["TXD"], (495, p["TXD"][1]), (495, 478), (xD0 + 8, 478), (xD0 + 8, top)], TX, "dup", None)
    wire([p["GND"], (510, p["GND"][1]), (510, 494), (xD0, 494), (xD0, top)], GND, "dup", None)
    wire([p["VCC"], (525, p["VCC"][1]), (525, 510), (xD0 - 8, 510), (xD0 - 8, top)], V5, "dup", None)
    wire([(600, 434), (600, 462), (xD1 - 6, 462), (xD1 - 6, top)], GND)
    joint(600, 434)
    resistor(645, 434, True, R1K)
    text(645, 448, "1 kΩ", 11.5, "middle", "bold", "#5d4037")
    resistor(xD1 - 6, 512, False, R2K)
    tag(380, 525, "RXD divider: 1 kΩ + 2 kΩ", "#5d4037")
    plug(B, "D0", {"S": TX, "V": V5, "G": GND})
    plug(B, "D1", {"S": RX, "G": GND})

    # ------------------------------------------------------------------ HC-SR04 -> D10 / D11, buzzer -> D12
    SR = Part(1500, 225, 6)
    sr04(SR)
    label(1635, 205, "HC-SR04 (eyes)", None)
    q = SR.pin
    xD10, xD11, xD12, xD13 = (B.col[f"D{i}"] for i in (10, 11, 12, 13))
    lv = {"VCC": 432, "TRIG": 447, "ECHO": 462, "GND": 477}
    wire([(xD10 - 6, top), (xD10 - 6, lv["VCC"]), (q["VCC"][0], lv["VCC"]), q["VCC"]], V5, None, "dup")
    wire([(xD10 + 6, top), (xD10 + 6, lv["TRIG"]), (q["TRIG"][0], lv["TRIG"]), q["TRIG"]], TRIG, None, "dup")
    wire([(xD11 - 6, top), (xD11 - 6, lv["ECHO"]), (q["ECHO"][0], lv["ECHO"]), q["ECHO"]], ECHO, None, "dup")
    wire([(xD11 + 6, top), (xD11 + 6, lv["GND"]), (q["GND"][0], lv["GND"]), q["GND"]], GND, None, "dup")
    plug(B, "D10", {"S": TRIG, "V": V5})
    plug(B, "D11", {"S": ECHO, "G": GND})
    bm, bp = buzzer_up(1850, 690)
    label(1850, 735, "buzzer (optional)", None, "middle", "#263238", 14)
    wire([(xD12 + 6, top), (xD12 + 6, 492), (1880, 492), (1880, 610), (bp[0], 610), bp], BUZ)
    wire([(xD12 - 6, top), (xD12 - 6, 507), (1820, 507), (1820, 625), (bm[0], 625), bm], GND)
    plug(B, "D12", {"S": BUZ, "G": GND})

    # ------------------------------------------------------------------ power: battery -> switch -> buck -> D13
    BT = Part(60, 1300, 4.5)
    battery(BT)
    label(233, 1505, "Battery holder 2 × 18650 (7.4 V)", "under the body plate")
    sw_top, sw_bot = rocker(480, 1340)
    label(400, 1250, "roof switch", None, "end", "#263238", 14)
    BK_ = Part(1068, 1352, 5)
    buck(BK_)
    label(1175, 1335, "5 V buck converter (3 A or more)", "MP1584 / UBEC / XL4015", "middle", "#263238", 15)
    bk = BK_.pin
    wire([(406, 1318), (440, 1318), (440, 1270), (sw_top[0], 1270), sw_top], BAT)
    wire([sw_bot, (sw_bot[0], 1440), (1000, 1440), (1000, bk["IN+"][1]), bk["IN+"]], BAT, None, "solder")
    wire([(406, 1420), (430, 1420), (430, 1480), (1020, 1480), (1020, bk["IN-"][1]), bk["IN-"]], GND, None, "solder")
    tag(720, 1440, "7.4 V switched", BAT)
    wire([bk["OUT-"], (1320, bk["OUT-"][1]), (1320, 522), (xD13 - 6, 522), (xD13 - 6, top)], GND, "solder", None)
    wire([bk["OUT+"], (1335, bk["OUT+"][1]), (1335, 537), (xD13 + 6, 537), (xD13 + 6, top)], V5, "solder", None)
    plug(B, "D13", {"V": V5, "G": GND})
    tag(1328, 900, "5 V in", V5)
    capacitor(1240, 1362, (bk["OUT-"][0] - 2, bk["OUT-"][1]), (bk["OUT+"][0] - 2, bk["OUT+"][1]))

    # ------------------------------------------------------------------ battery sense -> A6 (optional)
    xA6 = B.col["A6"]
    bot = B.abot
    wire([(xA6 - 6, bot), (xA6 - 6, 1300)], SENSE)
    wire([(xA6 + 6, bot), (xA6 + 6, 1300), (xA6 - 6, 1300)], GND)
    wire([(xA6 - 6, 1300), (xA6 - 6, 1440)], SENSE)
    joint(xA6 - 6, 1300)
    joint(xA6 - 6, 1440)
    resistor(xA6 + 6, 1255, False, R10K)
    resistor(xA6 - 6, 1372, False, R10K)
    text(xA6 + 20, 1255, "10 kΩ", 12, "start", "bold", "#5d4037")
    text(xA6 + 10, 1372, "10 kΩ", 12, "start", "bold", "#5d4037")
    text(xA6 + 22, 1300, "battery sense (optional)", 12, "start", "normal", "#546e7a")
    plug(B, "A6", {"S": SENSE, "G": GND}, digital=False)

    # ------------------------------------------------------------------ panels
    leg_map(40, 790, 470, 420)
    legend(1380, 790, 590, 250)
    notes(1380, 1060, 590, 300)
    e("</svg>")


def main():
    build()
    with open(OUT_SVG, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))
    print("wrote", OUT_SVG)
    exe = next((c for c in CHROME if os.path.exists(c)), None)
    if not exe:
        print("(no Chrome/Edge found - PNG not updated)")
        return
    html = os.path.join(ROOT, "Images", "_wiring.html")
    with open(html, "w", encoding="utf-8") as f:
        f.write(f"<html><body style='margin:0'><img src='{os.path.basename(OUT_SVG)}' width='{W}' height='{H}'>"
                "</body></html>")
    tmp = os.path.join(ROOT, "Images", "_wiring_full.png")
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--allow-file-access-from-files", f"--window-size={W + 40},{H + 200}",
                    f"--screenshot={tmp}", "file:///" + html.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    from PIL import Image
    Image.open(tmp).crop((0, 0, W, H)).convert("RGB").save(OUT_PNG, optimize=True)
    os.remove(tmp)
    os.remove(html)
    print("wrote", OUT_PNG)


if __name__ == "__main__":
    main()
