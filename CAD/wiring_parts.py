#!/usr/bin/env python3
"""Drawing toolkit for the wiring diagram (shared style with NAFSAN ROBOTICS R1).

Boards are drawn in mm in their own coordinates (class Part) with pins in their real places; wires
are drawn like jumper wires. Used by spider_wiring.py.
"""
import math
import os
import subprocess
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]

W, H = 2100, 1610
DY = 60                       # the drawing sits below the page title
BG = "#f7f9fc"
FONT = "Segoe UI, Arial, sans-serif"
svg = []

# wire colours
BAT, V5, GND = "#d32f2f", "#fb8c00", "#263238"
COL = dict(ENA="#fdd835", ENB="#c0ca33", IN1="#43a047", IN2="#1e88e5", IN3="#8e24aa", IN4="#00acc1",
           TX="#00897b", RX="#d81b60", HEAD="#fafafa", BUZ="#6d4c41", TRIG="#3949ab", ECHO="#26a69a",
           A2="#7cb342", A3="#29b6f6", A4="#ab47bc", TAIL="#ad1457")


def e(s):
    svg.append(s)


def text(x, y, s, size=15, anchor="start", weight="normal", fill="#263238", rot=0, italic=False):
    tr = f' transform="rotate({rot:.1f} {x:.1f} {y:.1f})"' if rot else ""
    st = ' font-style="italic"' if italic else ""
    e(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size:.1f}" font-weight="{weight}"{st} '
      f'fill="{fill}" text-anchor="{anchor}" dominant-baseline="central"{tr}>{escape(s)}</text>')


def darker(c, f=0.62):
    c = c.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


# ====================================================================== parts drawn in mm
class Part:
    """A part drawn in its own mm coordinates, placed at (x, y), k px per mm, rotated rot degrees."""

    def __init__(self, x, y, k, rot=0, flip=False):
        self.x, self.y, self.k, self.rot, self.flip = x, y + DY, k, rot, flip

    def pt(self, u, v):
        if self.flip:
            u = -u
        a = math.radians(self.rot)
        u, v = u * self.k, v * self.k
        return (self.x + u * math.cos(a) - v * math.sin(a), self.y - DY + u * math.sin(a) + v * math.cos(a))

    def open(self):
        sx = -self.k if self.flip else self.k
        e(f'<g transform="translate({self.x:.2f},{self.y:.2f}) rotate({self.rot}) scale({sx},{self.k})">')

    def close(self):
        e("</g>")

    def silk(self, u, v, s, size, fill="#ffffff", anchor="middle", weight="bold", rot=0):
        """Text printed on the board (turns with the board, but never upside down)."""
        x, y = self.pt(u, v)
        r = (self.rot + rot) % 360
        if 90 < r < 270:
            r -= 180
            anchor = {"start": "end", "end": "start"}.get(anchor, anchor)
        text(x, y + DY, s, size * self.k, anchor, weight, fill, r if r <= 180 else r - 360)


def R(u, v, w, h, fill, rx=0, stroke=None, sw=0.2, extra=""):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    e(f'<rect x="{u:.3f}" y="{v:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{rx}" fill="{fill}"{s}{extra}/>')


def C(u, v, r, fill, stroke=None, sw=0.2):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    e(f'<circle cx="{u:.3f}" cy="{v:.3f}" r="{r:.3f}" fill="{fill}"{s}/>')


def Ln(u0, v0, u1, v1, col, sw=0.2, extra=""):
    e(f'<line x1="{u0:.3f}" y1="{v0:.3f}" x2="{u1:.3f}" y2="{v1:.3f}" stroke="{col}" stroke-width="{sw}"{extra}/>')


def hole(u, v, r=1.6):
    C(u, v, r + 0.7, "#cfd8dc", "#90a4ae", 0.15)
    C(u, v, r, BG)


def female_header(u0, v, n, pitch=2.54):
    R(u0 - 1.27, v - 1.27, n * pitch, 2.54, "#1b1b1b", 0.2)
    for i in range(n):
        R(u0 + i * pitch - 0.45, v - 0.45, 0.9, 0.9, "#4a4a4a")


def male_pins(points, base=True):
    for u, v in points:
        if base:
            R(u - 1.27, v - 1.27, 2.54, 2.54, "#1b1b1b", 0.2)
        R(u - 0.33, v - 0.33, 0.66, 0.66, "#ffca28", 0.05, "#b8860b", 0.08)


def screw(u, v, r=1.55):
    C(u, v, r, "url(#gSilverR)", "#616161", 0.15)
    Ln(u - r * 0.75, v - r * 0.35, u + r * 0.75, v + r * 0.35, "#424242", 0.35)


# ---------------------------------------------------------------------- Arduino Uno (top view)
UNO_TOP = dict(zip(["SCL", "SDA", "AREF", "GNDt", "D13", "D12", "D11", "D10", "D9", "D8"],
                   [18.796 + 2.54 * i for i in range(10)][::1]))
# 10-pin header: x from SCL (18.796) to D8 (41.656)
UNO_TOP = {n: 18.796 + 2.54 * i for i, n in enumerate(["SCL", "SDA", "AREF", "GNDt", "D13", "D12",
                                                         "D11", "D10", "D9", "D8"])}
UNO_TOP.update({f"D{7 - i}": 45.72 + 2.54 * i for i in range(8)})
UNO_BOT = {n: 27.94 + 2.54 * i for i, n in enumerate(["NC", "IOREF", "RESET", "3V3", "5V", "GND", "GND2", "VIN"])}
UNO_BOT.update({f"A{i}": 50.8 + 2.54 * i for i in range(6)})
UNO_USED = {"GNDt", "D12", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2",
            "5V", "GND", "GND2", "VIN", "A0", "A1", "A2", "A3", "A4", "A5"}


def uno(P):
    """Arduino Uno R3, USB on the left, digital header on top. Pins: P.pin[name]."""
    P.open()
    e('<path d="M0,0 H64.52 L66.04,1.52 V12.7 L68.58,15.24 V49.53 L66.04,52.07 V53.34 H0 Z" '
      'fill="url(#gUno)" stroke="#0a5c62" stroke-width="0.3"/>')
    for u, v in ((14.0, 50.8), (15.3, 2.6), (66.1, 45.7), (66.1, 17.8)):
        hole(u, v, 1.6)
    # USB-B and DC jack
    R(-6.35, 9.4, 16.25, 12.2, "url(#gSilverV)", 0.5, "#757575", 0.25)
    R(-6.35, 11.4, 2.2, 8.2, "#5f6368", 0.3)
    for i in range(4):
        Ln(0 + i * 2.2, 10.2, 0 + i * 2.2, 20.8, "#bdbdbd", 0.25)
    R(-1.9, 41.1, 14.0, 8.9, "#1f1f1f", 0.8, "#000", 0.2)
    R(-1.9, 42.6, 3.0, 5.9, "#0d0d0d", 0.3)
    C(5.0, 45.5, 1.6, "#2b2b2b")
    # reset button, regulator, caps, crystal
    R(2.4, 1.0, 6.0, 6.0, "#d6d6d6", 0.5, "#9e9e9e", 0.2)
    C(5.4, 4.0, 1.8, "#9e9e9e", "#757575", 0.2)
    R(9.0, 33.0, 5.2, 4.2, "#212121", 0.3)
    R(9.6, 31.8, 4.0, 1.4, "#9e9e9e", 0.1)
    for cu in (17.2, 23.6):
        C(cu, 45.4, 3.0, "url(#gSilverR)", "#8d8d8d", 0.2)
        Ln(cu - 1.8, 45.4, cu + 1.8, 45.4, "#8d8d8d", 0.25)
        Ln(cu, 43.6, cu, 47.2, "#8d8d8d", 0.25)
    R(26.5, 41.0, 6.0, 2.4, "url(#gSilverV)", 1.2, "#8d8d8d", 0.15)
    # USB chip, ATmega328P (DIP-28) and ICSP header
    e('<rect x="12" y="22" width="5.5" height="5.5" fill="#1d1d1d" transform="rotate(45 14.75 24.75)"/>')
    R(27.0, 30.3, 35.6, 7.2, "url(#gBlack)", 0.4)
    e('<path d="M27,32.6 A1.2,1.2 0 0 1 27,35.0" fill="#555"/>')
    for i in range(14):
        R(28.55 + i * 2.54, 29.3, 0.8, 1.0, "#cfd8dc")
        R(28.55 + i * 2.54, 37.5, 0.8, 1.0, "#cfd8dc")
    text_local(44.8, 33.9, "ATMEGA328P", 1.5, "#8a8a8a")
    R(62.3, 21.6, 5.2, 7.7, "#1b1b1b", 0.3)
    male_pins([(63.6 + c * 2.54, 22.9 + r * 2.54) for r in range(3) for c in range(2)], base=False)
    # status LEDs
    for v, c in ((12.0, "#ffb300"), (14.6, "#ffb300"), (17.2, "#ffb300")):
        R(20.0, v, 1.8, 1.0, c, 0.2)
    R(63.2, 39.0, 1.8, 1.0, "#66bb6a", 0.2)
    # headers
    female_header(18.796, 2.54, 10)
    female_header(45.72, 2.54, 8)
    female_header(27.94, 50.8, 8)
    female_header(50.8, 50.8, 6)
    P.close()
    # silk text
    P.silk(43.0, 21.0, "UNO", 6.0, "#ffffff", "middle", "bold")
    P.silk(43.0, 25.4, "ARDUINO", 2.0, "#d9f2f3", "middle", "bold")
    P.silk(22.4, 12.5, "L", 1.2, "#ffffff", "start")
    P.silk(22.4, 15.1, "TX", 1.2, "#ffffff", "start")
    P.silk(22.4, 17.7, "RX", 1.2, "#ffffff", "start")
    P.silk(65.4, 39.5, "ON", 1.2, "#ffffff", "start")
    P.silk(56.0, 11.6, "DIGITAL (PWM ~)", 1.4, "#d9f2f3")
    P.silk(37.0, 41.6, "POWER", 1.4, "#d9f2f3")
    P.silk(57.2, 41.6, "ANALOG IN", 1.4, "#d9f2f3")
    names = {"GNDt": "GND", "D11": "~11", "D10": "~10", "D9": "~9", "D6": "~6", "D5": "~5", "D3": "~3",
             "D1": "TX 1", "D0": "RX 0"}
    for n, u in UNO_TOP.items():
        lab = names.get(n, n[1:] if n.startswith("D") else n)
        P.silk(u, 4.4, lab, 1.55, "#ffeb3b" if n in UNO_USED else "#ffffff", "end",
               "bold" if n in UNO_USED else "normal", -90)
    for n, u in UNO_BOT.items():
        lab = {"NC": "", "GND2": "GND", "3V3": "3.3V"}.get(n, n)
        P.silk(u, 49.0, lab, 1.55, "#ffeb3b" if n in UNO_USED else "#ffffff", "start",
               "bold" if n in UNO_USED else "normal", -90)
    P.pin = {n: P.pt(u, 2.54) for n, u in UNO_TOP.items()}
    P.pin.update({n: P.pt(u, 50.8) for n, u in UNO_BOT.items()})


def text_local(u, v, s, size, fill, anchor="middle", weight="bold"):
    e(f'<text x="{u}" y="{v}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
      f'text-anchor="{anchor}" dominant-baseline="central">{escape(s)}</text>')


# ---------------------------------------------------------------------- L298N motor driver module
def l298n(P):
    P.open()
    R(0, 0, 43, 43, "url(#gRed)", 1.5, "#7f0000", 0.3)
    for u, v in ((3, 3), (40, 3), (3, 40), (40, 40)):
        hole(u, v, 1.5)
    # heatsink + L298N chip
    R(10, -3, 23, 15.5, "url(#gBlack)", 0.4, "#000", 0.2)
    for i in range(13):
        Ln(10.9 + i * 1.77, -3, 10.9 + i * 1.77, 9.3, "#000", 0.5, ' stroke-opacity="0.7"')
    R(10, 9.3, 23, 3.2, "#2e2e2e", 0.3)
    C(21.5, 10.9, 1.0, "url(#gSilverR)")
    R(11, 12.5, 21, 3.6, "#151515", 0.3)
    for i in range(15):
        Ln(12.1 + i * 1.34, 16.1, 12.1 + i * 1.34, 18.2 + (i % 2) * 1.2, "#cfd8dc", 0.45)
    # diodes, regulator, capacitors, LED
    for i in range(4):
        R(12.5 + i * 4.6, 21.6, 3.2, 1.5, "#1a1a1a", 0.2)
        R(14.9 + i * 4.6, 21.6, 0.4, 1.5, "#bdbdbd")
        R(12.5 + i * 4.6, 24.0, 3.2, 1.5, "#1a1a1a", 0.2)
        R(14.9 + i * 4.6, 24.0, 0.4, 1.5, "#bdbdbd")
    R(12.8, 27.0, 5.4, 4.0, "#1d1d1d", 0.3)
    R(13.4, 26.0, 4.2, 1.2, "#9e9e9e", 0.2)
    for cu in (25.2, 32.4):
        C(cu, 29.6, 3.1, "#1f3a5f", "#0d1b2a", 0.2)
        C(cu, 29.6, 2.3, "#2f4f7f")
        Ln(cu - 1.5, 29.6, cu + 1.5, 29.6, "#9fb3c8", 0.25)
        Ln(cu, 28.1, cu, 31.1, "#9fb3c8", 0.25)
    C(38.8, 23.0, 0.8, "#ff5252", "#b71c1c", 0.15)
    # motor screw terminals (OUT1/OUT2 left, OUT3/OUT4 right)
    for u0 in (-1, 36):
        R(u0, 12.6, 8, 10.6, "url(#gTerm)", 0.6, "#0d47a1", 0.25)
        uc = u0 + 4.2
        screw(uc, 15.4)
        screw(uc, 20.4)
        we = u0 if u0 < 0 else u0 + 8 - 1.2
        R(we, 14.3, 1.2, 2.2, "#0b2f6b")
        R(we, 19.3, 1.2, 2.2, "#0b2f6b")
    # power terminal 12V / GND / 5V
    R(2.2, 34.4, 15.8, 10.1, "url(#gTerm)", 0.6, "#0d47a1", 0.25)
    for i in range(3):
        screw(5.5 + i * 5, 38.4)
        R(5.5 + i * 5 - 1.1, 43.3, 2.2, 1.2, "#0b2f6b")
    # 5V-EN jumper (ON)
    male_pins([(5.2, 29.2), (7.74, 29.2)])
    R(3.7, 28.0, 5.6, 2.4, "#111", 0.4)
    # logic header: ENA IN1 IN2 IN3 IN4 ENB, with the ENA/ENB jumper pins above (jumpers removed)
    R(20.23, 38.23, 15.24, 2.54, "#1b1b1b", 0.2)
    male_pins([(21.5 + 2.54 * i, 39.5) for i in range(6)], base=False)
    male_pins([(21.5, 36.96), (34.2, 36.96)])
    P.close()
    P.silk(8.2, 15.4, "OUT1", 1.25, anchor="start")
    P.silk(8.2, 20.4, "OUT2", 1.25, anchor="start")
    P.silk(34.8, 15.4, "OUT3", 1.25, anchor="end")
    P.silk(34.8, 20.4, "OUT4", 1.25, anchor="end")
    P.silk(5.5, 33.3, "12V", 1.15)
    P.silk(10.5, 33.3, "GND", 1.15)
    P.silk(15.5, 33.3, "5V", 1.15)
    P.silk(6.5, 26.5, "5V-EN", 1.0)
    for i, n in enumerate(["ENA", "IN1", "IN2", "IN3", "IN4", "ENB"]):
        P.silk(21.5 + 2.54 * i, 34.9, n, 1.05)
    P.silk(21.5, 14.3, "L298N", 1.5, "#bdbdbd")
    P.pin = {"OUT1": P.pt(-1, 15.4), "OUT2": P.pt(-1, 20.4), "OUT3": P.pt(44, 15.4), "OUT4": P.pt(44, 20.4),
             "12V": P.pt(5.5, 44.5), "GND": P.pt(10.5, 44.5), "5V": P.pt(15.5, 44.5)}
    P.pin.update({n: P.pt(21.5 + 2.54 * i, 39.5) for i, n in enumerate(["ENA", "IN1", "IN2", "IN3", "IN4", "ENB"])})


# ---------------------------------------------------------------------- TT gear motor (side view)
def tt_motor(P):
    P.open()
    R(0, 0, 37, 22.5, "url(#gYellow)", 2.2, "#b8860b", 0.3)
    R(0, 10.6, 37, 1.3, "#e0a800", 0, None)
    C(11.3, 11.25, 4.2, "#ffd54f", "#c49000", 0.25)
    C(11.3, 11.25, 2.8, "#fafafa", "#9e9e9e", 0.2)
    R(9.9, 9.0, 2.8, 4.5, "#e0e0e0")
    for u, v in ((29.5, 3.6), (29.5, 18.9), (3.0, 3.0)):
        C(u, v, 1.6, "#5d4a00")
    R(37, 2.25, 22, 18, "url(#gSilverV)", 1.0, "#757575", 0.25)
    for i in range(3):
        Ln(40 + i * 6, 2.4, 40 + i * 6, 20.1, "#9e9e9e", 0.2)
    R(59, 3.3, 3.2, 15.9, "#2b2b2b", 0.8)
    R(62, 4.0, 2.6, 2.4, "#c77d3a", 0.3)
    R(62, 16.1, 2.6, 2.4, "#c77d3a", 0.3)
    P.close()
    P.pin = {"+": P.pt(64.6, 5.2), "-": P.pt(64.6, 17.3)}


# ---------------------------------------------------------------------- HC-05 on its breakout board
HC05_PINS = ["STATE", "RXD", "TXD", "GND", "VCC", "EN"]


def hc05(P):
    P.open()
    R(0, 0, 37, 16, "url(#gPcbBlue)", 0.6, "#0d3c78", 0.25)
    R(-2.6, 0.4, 2.6, 15.2, "#1b1b1b", 0.3)
    for i in range(6):
        v = 1.65 + 2.54 * i
        R(-6.2, v - 0.33, 3.6, 0.66, "#ffca28", 0.1, "#b8860b", 0.08)
    R(9.2, 1.4, 27.4, 13.2, "#0f4c81", 0.3, "#0a3358", 0.2)
    for i in range(16):
        R(10.0 + i * 1.6, 1.4, 0.8, 0.9, "#d4a017")
        R(10.0 + i * 1.6, 13.7, 0.8, 0.9, "#d4a017")
    e('<path d="M30.5,4 h5 v1.3 h-5 v1.3 h5 v1.3 h-5 v1.3 h5 v1.3 h-5 v1.3 h5" fill="none" '
      'stroke="#d4a017" stroke-width="0.45"/>')
    R(13.5, 4.8, 6.4, 6.4, "#1d1d1d", 0.3)
    R(22.0, 5.8, 4.4, 4.4, "#1d1d1d", 0.3)
    R(4.5, 6.4, 2.6, 3.2, "#1d1d1d", 0.2)
    C(5.6, 2.8, 0.75, "#ff5252", "#b71c1c", 0.12)
    R(4.0, 11.8, 3.2, 3.2, "#cfd8dc", 0.3)
    C(5.6, 13.4, 0.9, "#757575")
    P.close()
    for i, n in enumerate(HC05_PINS):
        P.silk(0.8, 1.65 + 2.54 * i, n, 1.25, anchor="start")
    P.silk(23.5, 12.4, "HC-05", 1.6)
    P.pin = {n: P.pt(-6.2, 1.65 + 2.54 * i) for i, n in enumerate(HC05_PINS)}


# ---------------------------------------------------------------------- HC-SR04 ultrasonic sensor
def sr04(P):
    P.open()
    R(0, 0, 45, 20, "url(#gPcbBlue)", 0.6, "#0d3c78", 0.25)
    for u in (10.5, 34.5):
        C(u, 10, 8.0, "url(#gSilverR)", "#6d6d6d", 0.3)
        C(u, 10, 6.4, "#2f2f2f")
        C(u, 10, 6.4, "url(#mesh)")
    R(19.0, 1.0, 7.0, 2.8, "url(#gSilverV)", 1.4, "#8d8d8d", 0.15)
    R(17.42, 18.73, 10.16, 2.54, "#1b1b1b", 0.2)
    for i in range(4):
        R(18.69 + 2.54 * i - 0.33, 20.5, 0.66, 4.0, "#ffca28", 0.1, "#b8860b", 0.08)
    P.close()
    for i, n in enumerate(["VCC", "TRIG", "ECHO", "GND"]):
        P.silk(18.69 + 2.54 * i, 18.0, n, 1.45, anchor="start", rot=-90)
    P.silk(22.5, 7.4, "HC-SR04", 1.6)
    P.silk(2.4, 18.2, "T", 1.3)
    P.silk(42.6, 18.2, "R", 1.3)
    P.pin = {n: P.pt(18.69 + 2.54 * i, 24.5) for i, n in enumerate(["VCC", "TRIG", "ECHO", "GND"])}


# ---------------------------------------------------------------------- TCRT5000 line sensor module
def tcrt(P):
    P.open()
    R(0, 0, 32, 14, "url(#gPcbBlue)", 0.6, "#0d3c78", 0.25)
    R(0.6, 2.0, 6.4, 10.0, "#151515", 0.6)
    C(3.8, 4.6, 1.9, "#4fc3f7", "#0277bd", 0.2)
    C(3.8, 9.4, 1.9, "#1a1a1a", "#555", 0.2)
    R(9.0, 3.6, 5.2, 5.2, "#1e88e5", 0.4, "#0d47a1", 0.2)
    C(11.6, 6.2, 1.6, "#d4a017", "#8d6e00", 0.15)
    Ln(10.6, 6.2, 12.6, 6.2, "#6d5400", 0.3)
    Ln(11.6, 5.2, 11.6, 7.2, "#6d5400", 0.3)
    R(16.2, 3.4, 5.0, 6.0, "#1d1d1d", 0.2)
    for i in range(4):
        R(16.6 + i * 1.2, 2.6, 0.5, 0.8, "#bdbdbd")
        R(16.6 + i * 1.2, 9.4, 0.5, 0.8, "#bdbdbd")
    R(23.4, 2.4, 1.6, 1.0, "#ff5252", 0.2)
    R(23.4, 10.6, 1.6, 1.0, "#69f0ae", 0.2)
    R(29.8, 3.2, 2.5, 7.6, "#1b1b1b", 0.2)
    for v in (4.46, 7.0, 9.54):
        R(32.3, v - 0.33, 3.7, 0.66, "#ffca28", 0.1, "#b8860b", 0.08)
    P.close()
    for v, n in ((4.46, "VCC"), (7.0, "GND"), (9.54, "OUT")):
        P.silk(29.2, v, n, 1.5, anchor="end")
    P.pin = {"VCC": P.pt(36, 4.46), "GND": P.pt(36, 7.0), "OUT": P.pt(36, 9.54)}


# ---------------------------------------------------------------------- 2x 18650 holder
def battery(P):
    P.open()
    R(0, 0, 77, 41, "url(#gHolder)", 2.0, "#000", 0.3)
    for v0, grad, plus_left in ((2.2, "url(#gCellA)", False), (21.2, "url(#gCellB)", True)):
        R(3, v0, 71, 17.6, "#101010", 1.5)
        R(5.5, v0 + 0.9, 65, 15.8, grad, 2.0)
        pu = 5.5 if plus_left else 70.5
        R(pu - (1.6 if not plus_left else 0) - (0 if not plus_left else 1.6), v0 + 5.3, 1.6, 7.0, "#d6d6d6", 0.5)
        sp = 72 if plus_left else 4.4
        for k in range(5):
            Ln(sp - 1, v0 + 3 + k * 2.6, sp + 1, v0 + 4.3 + k * 2.6, "#bdbdbd", 0.5)
    P.close()
    P.silk(38, 10.6, "18650  3.7 V   +", 2.4, "#e3f2fd")
    P.silk(38, 29.6, "+   18650  3.7 V", 2.4, "#e8f5e9")


def rocker(xc, yc):
    """Rocker switch seen from above, tabs at top and bottom. Returns (top tab, bottom tab)."""
    yc += DY
    e(f'<rect x="{xc - 26}" y="{yc - 37}" width="52" height="74" rx="6" fill="url(#gBlack)" stroke="#000"/>')
    e(f'<rect x="{xc - 19}" y="{yc - 30}" width="38" height="60" rx="4" fill="#2a2a2a"/>')
    e(f'<rect x="{xc - 16}" y="{yc - 27}" width="32" height="28" rx="3" fill="#3d3d3d"/>')
    e(f'<rect x="{xc - 16}" y="{yc + 1}" width="32" height="26" rx="3" fill="#1c1c1c"/>')
    e(f'<line x1="{xc}" y1="{yc - 20}" x2="{xc}" y2="{yc - 8}" stroke="#eee" stroke-width="3"/>')
    e(f'<circle cx="{xc}" cy="{yc + 14}" r="6" fill="none" stroke="#bbb" stroke-width="2.5"/>')
    for s in (-1, 1):
        e(f'<rect x="{xc - 4}" y="{yc + s * 37 - (12 if s < 0 else 0)}" width="8" height="12" fill="url(#gSilverV)" '
          f'stroke="#777" stroke-width="0.8"/>')
    return (xc, yc - 49 - DY), (xc, yc + 49 - DY)


def led(x, y, color, mirror=False):
    """5 mm LED, dome up, legs down. Anode leg bends outwards. Returns (anode end, cathode end)."""
    y += DY
    glow = "url(#gLedW)" if color == "white" else "url(#gLedR)"
    s = -1 if mirror else 1
    a_x, c_x = x - 6 * s, x + 6 * s
    e(f'<path d="M{a_x},{y + 40} V{y + 62} L{a_x - 14 * s},{y + 74} V{y + 84}" fill="none" stroke="#9e9e9e" '
      f'stroke-width="2.6" stroke-linejoin="round"/>')
    e(f'<path d="M{c_x},{y + 40} V{y + 78}" fill="none" stroke="#9e9e9e" stroke-width="2.6"/>')
    e(f'<path d="M{x - 15},{y + 40} V{y + 15} A15,15 0 0 1 {x + 15},{y + 15} V{y + 40} Z" fill="{glow}" '
      f'stroke="{"#b0bec5" if color == "white" else "#8e0000"}" stroke-width="1.2"/>')
    e(f'<rect x="{x - 18}" y="{y + 36}" width="36" height="6" rx="2" fill="{glow}" '
      f'stroke="{"#b0bec5" if color == "white" else "#8e0000"}" stroke-width="1.2"/>')
    e(f'<path d="M{x - 7},{y + 8} A9,9 0 0 1 {x + 3},{y + 4}" fill="none" stroke="#fff" stroke-opacity=".8" '
      f'stroke-width="2.4" stroke-linecap="round"/>')
    return (a_x - 14 * s, y + 84 - DY), (c_x, y + 78 - DY)


def resistor(x, y, horizontal, bands):
    """Resistor body drawn on top of a wire. bands: list of colours."""
    y += DY
    L, T = 34, 12
    if horizontal:
        e(f'<rect x="{x - L / 2}" y="{y - T / 2}" width="{L}" height="{T}" rx="5" fill="url(#gRes)" stroke="#a1887f"/>')
        for i, c in enumerate(bands):
            bx = x - 10 + i * 6 + (4 if i == len(bands) - 1 else 0)
            e(f'<rect x="{bx}" y="{y - T / 2}" width="3" height="{T}" fill="{c}"/>')
    else:
        e(f'<rect x="{x - T / 2}" y="{y - L / 2}" width="{T}" height="{L}" rx="5" fill="url(#gRes)" stroke="#a1887f"/>')
        for i, c in enumerate(bands):
            by = y - 10 + i * 6 + (4 if i == len(bands) - 1 else 0)
            e(f'<rect x="{x - T / 2}" y="{by}" width="{T}" height="3" fill="{c}"/>')


BR, BK, RD, GD = "#6d4c41", "#212121", "#e53935", "#c9a227"
R1K, R2K, R220 = [BR, BK, RD, GD], [RD, BK, RD, GD], [RD, RD, BR, GD]


def buzzer(x, y):
    """Passive buzzer from above, legs out to the right. Returns (+ end, - end)."""
    y += DY
    e(f'<path d="M{x + 18},{y - 8} H{x + 36}" stroke="#9e9e9e" stroke-width="2.6"/>')
    e(f'<path d="M{x + 18},{y + 8} H{x + 36}" stroke="#9e9e9e" stroke-width="2.6"/>')
    e(f'<circle cx="{x}" cy="{y}" r="25" fill="url(#gBlack)" stroke="#000"/>')
    e(f'<circle cx="{x}" cy="{y}" r="17" fill="none" stroke="#3a3a3a" stroke-width="2"/>')
    e(f'<circle cx="{x}" cy="{y}" r="4" fill="#0a0a0a"/>')
    text(x + 10, y - 13, "+", 13, "middle", "bold", "#ddd")
    return (x + 36, y - 8 - DY), (x + 36, y + 8 - DY)


# ====================================================================== wires
def rounded(pts, r=10):
    d = f"M{pts[0][0]:.1f},{pts[0][1] + DY:.1f}"
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        l1 = math.hypot(x1 - x0, y1 - y0)
        l2 = math.hypot(x2 - x1, y2 - y1)
        rr = min(r, l1 / 2, l2 / 2)
        if rr < 0.5:
            d += f" L{x1:.1f},{y1 + DY:.1f}"
            continue
        ax, ay = x1 - (x1 - x0) / l1 * rr, y1 - (y1 - y0) / l1 * rr
        bx, by = x1 + (x2 - x1) / l2 * rr, y1 + (y2 - y1) / l2 * rr
        d += f" L{ax:.1f},{ay + DY:.1f} Q{x1:.1f},{y1 + DY:.1f} {bx:.1f},{by + DY:.1f}"
    d += f" L{pts[-1][0]:.1f},{pts[-1][1] + DY:.1f}"
    return d


def end_cap(p, q, kind):
    """Plug on the wire end p (q = next point along the wire)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = math.hypot(dx, dy) or 1
    ang = math.degrees(math.atan2(dy, dx))
    x, y = p[0], p[1] + DY
    if kind == "dup":            # black Dupont housing sitting on the pin
        e(f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f})">'
          f'<rect x="-3" y="-5.5" width="22" height="11" rx="1.5" fill="#1c1c1c" stroke="#000" stroke-width="0.8"/>'
          f'<rect x="1" y="-3.5" width="14" height="2" fill="#3c3c3c"/></g>')
    elif kind == "bare":         # stripped end into a screw terminal
        e(f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f})">'
          f'<rect x="-4" y="-2" width="11" height="4" rx="1" fill="#d7a86e" stroke="#8d6e63" stroke-width="0.5"/></g>')
    elif kind == "solder":
        e(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="#cfd8dc" stroke="#78909c" stroke-width="1"/>')


def wire(pts, col, a=None, b=None, w=4.6, r=10):
    d = rounded(pts, r)
    edge = "#9e9e9e" if col.lower() in ("#fafafa", "#ffffff") else darker(col)
    e(f'<path d="{d}" fill="none" stroke="{BG}" stroke-width="{w + 6}" stroke-linecap="round" stroke-linejoin="round"/>')
    e(f'<path d="{d}" fill="none" stroke="{edge}" stroke-width="{w + 1.4}" stroke-linecap="round" stroke-linejoin="round"/>')
    e(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w - 0.6}" stroke-linecap="round" stroke-linejoin="round"/>')
    e(f'<path d="{d}" fill="none" stroke="#fff" stroke-opacity="0.35" stroke-width="1.1" '
      f'transform="translate(-0.7,-0.9)" stroke-linecap="round" stroke-linejoin="round"/>')
    if a:
        end_cap(pts[0], pts[1], a)
    if b:
        end_cap(pts[-1], pts[-2], b)


def joint(x, y):
    """Wires soldered together here (cover with heat-shrink)."""
    e(f'<circle cx="{x:.1f}" cy="{y + DY:.1f}" r="6" fill="#cfd8dc" stroke="#546e7a" stroke-width="1.6"/>')


def tag(x, y, s, col, fg="#fff"):
    """Small rounded label sitting on a wire."""
    y += DY
    wd = 8 + 7.2 * len(s)
    e(f'<rect x="{x - wd / 2:.1f}" y="{y - 9}" width="{wd:.1f}" height="18" rx="9" fill="{col}" stroke="#fff" stroke-width="1.5"/>')
    text(x, y + 0.5, s, 11.5, "middle", "bold", fg)


def label(x, y, title, sub=None, anchor="middle", col="#263238"):
    text(x, y + DY, title, 17, anchor, "bold", col)
    if sub:
        text(x, y + DY + 20, sub, 13, anchor, "normal", "#546e7a")


# ====================================================================== page
DEFS = f"""<defs>
<linearGradient id="gUno" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#12a0a8"/><stop offset="1" stop-color="#007780"/></linearGradient>
<linearGradient id="gRed" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e53935"/><stop offset="1" stop-color="#b71c1c"/></linearGradient>
<linearGradient id="gPcbBlue" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1e88e5"/><stop offset="1" stop-color="#0d47a1"/></linearGradient>
<linearGradient id="gTerm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4fa3f0"/><stop offset="1" stop-color="#1565c0"/></linearGradient>
<linearGradient id="gSilverV" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fafafa"/><stop offset=".5" stop-color="#a7a7a7"/><stop offset="1" stop-color="#e2e2e2"/></linearGradient>
<radialGradient id="gSilverR" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#8f8f8f"/></radialGradient>
<linearGradient id="gBlack" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4a4a4a"/><stop offset="1" stop-color="#121212"/></linearGradient>
<linearGradient id="gHolder" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#141414"/></linearGradient>
<linearGradient id="gYellow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe082"/><stop offset="1" stop-color="#f9a825"/></linearGradient>
<linearGradient id="gCellA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#64b5f6"/><stop offset=".5" stop-color="#1976d2"/><stop offset="1" stop-color="#0d47a1"/></linearGradient>
<linearGradient id="gCellB" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#81c784"/><stop offset=".5" stop-color="#388e3c"/><stop offset="1" stop-color="#1b5e20"/></linearGradient>
<linearGradient id="gRes" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f3e2c0"/><stop offset="1" stop-color="#d4b483"/></linearGradient>
<radialGradient id="gLedW" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#cfe3f5"/></radialGradient>
<radialGradient id="gLedR" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#ff8a80"/><stop offset="1" stop-color="#c62828"/></radialGradient>
<pattern id="mesh" width="1.1" height="1.1" patternUnits="userSpaceOnUse"><circle cx=".55" cy=".55" r=".32" fill="#5a5a5a"/></pattern>
</defs>"""
