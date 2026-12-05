#!/usr/bin/env python3
"""NAFSAN SPIDER V1 - 3D animation video (assembly, walking, actions, auto avoid).

The legs are driven by a line-by-line Python copy of the Arduino sketch (same gaits, same key
frames, same 50 Hz tick), so the video shows what the real robot does. The body moves on the
ground by keeping the feet that touch the floor where they are (no foot sliding).

Run:  python animate.py              -> ../Images/spider_animation.mp4 (+ a short GIF preview)
      python animate.py --test       -> a few still frames in ../Images/anim_test/
Needs manifold3d, numpy, pillow and ffmpeg on the PATH.
"""
import math
import multiprocessing as mp
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spider_generator as g          # noqa: E402

FPS = 30
W, H = 1280, 720
SS = 2                                 # supersampling
OUT_MP4 = os.path.join(g.IMG_DIR, "spider_animation.mp4")
OUT_GIF = os.path.join(g.IMG_DIR, "spider_animation_preview.gif")
FRAMES = os.path.join(g.HERE, "_frames")
BG_TOP, BG_BOT = np.array([226, 233, 242.0]), np.array([246, 248, 251.0])
TILE = 100.0
TILE_A, TILE_B = (262, 268, 276), (288, 290, 294)
ACCENT = (230, 81, 0)
INK = (38, 50, 56)
FONT_B = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_R = r"C:\Windows\Fonts\segoeui.ttf"

# ============================================================================ firmware copy
HIP_MIN, HIP_MAX, KNEE_MIN, KNEE_MAX = -40, 40, -40, 35
FWD, SIDE = (-1, 1, -1, 1), (1, 1, -1, -1)
STRIDE, TURN, LIFT, MAX_STEP, TICK = 18.0, 16.0, 28.0, 6.0, 20.0
HEIGHT_MIN, HEIGHT_MAX, AVOID_CM = -15, 25, 20
WAVE = [((0, 15, 0, 0, 0, 0, 0, -15), 40), ((25, -40, 0, 0, 0, 0, 0, -15), 40), ((-15, -40, 0, 0, 0, 0, 0, -15), 30),
        ((25, -40, 0, 0, 0, 0, 0, -15), 30), ((-15, -40, 0, 0, 0, 0, 0, -15), 30), ((25, -40, 0, 0, 0, 0, 0, -15), 30),
        ((0, 15, 0, 0, 0, 0, 0, -15), 40), ((0, 0, 0, 0, 0, 0, 0, 0), 40)]
DANCE = [((20, 15, 20, -15, 20, -15, 20, 15), 30), ((-20, -15, -20, 15, -20, 15, -20, -15), 30),
         ((20, 15, 20, -15, 20, -15, 20, 15), 30), ((-20, -15, -20, 15, -20, 15, -20, -15), 30),
         ((0, 25, 0, 25, 0, -20, 0, -20), 30), ((0, -20, 0, -20, 0, 25, 0, 25), 30),
         ((0, 25, 0, 25, 0, -20, 0, -20), 30), ((0, -20, 0, -20, 0, 25, 0, 25), 30),
         ((30, 0, -30, 0, -30, 0, 30, 0), 35), ((-30, 0, 30, 0, 30, 0, -30, 0), 35), ((0, 0, 0, 0, 0, 0, 0, 0), 40)]
PUSHUPS = [((0, 30, 0, 30, 0, 30, 0, 30), 40), ((0, -25, 0, -25, 0, -25, 0, -25), 50), ((0, 30, 0, 30, 0, 30, 0, 30), 50),
           ((0, -25, 0, -25, 0, -25, 0, -25), 50), ((0, 30, 0, 30, 0, 30, 0, 30), 50), ((0, 0, 0, 0, 0, 0, 0, 0), 40)]


def smooth(s):
    return 0.5 - 0.5 * math.cos(math.pi * s)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Firmware:
    """The sketch's loop(), handle(), gaitPose() and autoAvoid(), tick by tick."""

    def __init__(self):
        self.cur, self.tgt = [0.0] * 8, [0.0] * 8
        self.height, self.speed, self.trot = 0.0, 6, True
        self.vx = self.vy = self.wz = 0.0
        self.phase, self.walking = 0.0, False
        self.action, self.idx, self.fstart, self.ffrom = None, 0, 0.0, [0.0] * 8
        self.mode, self.astep, self.auntil = "MANUAL", 0, 0.0
        self.now = 0.0
        self.beeps = []                      # times the buzzer sounds (shown on screen)

    def stand(self, p):
        for l in range(4):
            p[2 * l], p[2 * l + 1] = 0.0, self.height

    def stop_all(self):
        self.action, self.walking = None, False
        self.vx = self.vy = self.wz = 0.0
        self.stand(self.tgt)

    def drive(self, x, y, w):
        self.action = None
        self.vx, self.vy, self.wz = x, y, w
        if not self.walking:
            self.walking, self.phase = True, 0.0

    def start_action(self, a):
        self.walking = False
        self.vx = self.vy = self.wz = 0.0
        self.action, self.idx, self.fstart, self.ffrom = a, 0, self.now, list(self.cur)

    def handle(self, c):
        if c.isdigit():
            self.speed = int(c) + 1
            return
        d = {"F": (1, 0, 0), "B": (-1, 0, 0), "L": (0, 0, 1), "R": (0, 0, -1), "G": (1, 0, .6), "I": (1, 0, -.6),
             "H": (-1, 0, -.6), "J": (-1, 0, .6), "Y": (0, 1, 0), "T": (0, -1, 0)}
        if c in d:
            self.drive(*d[c])
        elif c == "S":
            self.walking = False
            self.vx = self.vy = self.wz = 0.0
            self.stand(self.tgt)
        elif c == "U":
            self.height = min(self.height + 5, HEIGHT_MAX)
            if not self.walking and not self.action:
                self.stand(self.tgt)
        elif c == "u":
            self.height = max(self.height - 5, HEIGHT_MIN)
            if not self.walking and not self.action:
                self.stand(self.tgt)
        elif c == "K":
            self.trot = True
        elif c == "k":
            self.trot = False
        elif c == "P":
            self.stop_all()
        elif c == "O":
            self.stop_all()
            for l in range(4):
                self.tgt[2 * l + 1] = KNEE_MIN + 10
        elif c == "W":
            self.start_action(WAVE)
        elif c == "E":
            self.start_action(DANCE)
        elif c == "Z":
            self.start_action(PUSHUPS)
        elif c == "A":
            self.mode, self.astep = "AVOID", 0
            self.beeps.append(self.now)
        elif c in "MD":
            self.mode = "MANUAL"
            self.stop_all()

    def gait(self, dt):
        period = 1500 - 100 * self.speed
        if not self.trot:
            period *= 1.6
        self.phase += dt / period
        if self.phase >= 1:
            self.phase -= 1
        offT, offC = (0.0, 0.5, 0.5, 0.0), (0.0, 0.5, 0.75, 0.25)
        duty = 0.5 if self.trot else 0.75
        for l in range(4):
            a = STRIDE * (self.vx * FWD[l] + self.vy * SIDE[l]) + TURN * self.wz
            a = clamp(a, HIP_MIN * 0.95, HIP_MAX * 0.95)
            p = self.phase - (offT[l] if self.trot else offC[l])
            if p < 0:
                p += 1
            knee = self.height
            if p < 1 - duty:
                s = p / (1 - duty)
                hip = -a + 2 * a * smooth(s)
                knee = self.height - LIFT * math.sin(math.pi * s)
            else:
                s = (p - (1 - duty)) / duty
                hip = a - 2 * a * s
            self.cur[2 * l], self.cur[2 * l + 1] = hip, knee

    def avoid(self, dist_cm):
        if self.astep == 0:
            if 0 < dist_cm < AVOID_CM:
                self.beeps.append(self.now)
                self.drive(-1, 0, 0)
                self.astep, self.auntil = 1, self.now + 1500
            else:
                self.drive(1, 0, 0)
        elif self.astep == 1:
            if self.now > self.auntil:
                self.drive(0, 0, 1)          # the sketch picks left or right at random: left here
                self.astep, self.auntil = 2, self.now + 2200
        elif self.astep == 2:
            if self.now > self.auntil:
                self.astep = 0

    def tick(self, dist_cm=400):
        self.now += TICK
        if self.mode == "AVOID" and not self.action:
            self.avoid(dist_cm)
        if self.action:
            j, t = self.action[self.idx]
            s = min((self.now - self.fstart) / (t * 10.0), 1.0)
            for i in range(8):
                goal = j[i] + (self.height if i % 2 else 0)
                self.cur[i] = self.ffrom[i] + (goal - self.ffrom[i]) * smooth(s)
            if s >= 1:
                self.ffrom, self.fstart = list(self.cur), self.now
                self.idx += 1
                if self.idx >= len(self.action):
                    self.action = None
                    self.stand(self.tgt)
        elif self.walking:
            self.gait(TICK)
        else:
            for i in range(8):
                self.cur[i] += clamp(self.tgt[i] - self.cur[i], -MAX_STEP, MAX_STEP)
        return [clamp(a, HIP_MIN, HIP_MAX) if i % 2 == 0 else clamp(a, KNEE_MIN, KNEE_MAX)
                for i, a in enumerate(self.cur)]


# ============================================================================ script
# (time s, command)   - what the phone app sends
COMMANDS = [(5.0, "O"), (6.3, "P"), (7.2, "F"), (12.6, "L"), (15.6, "T"), (18.6, "k"), (18.6, "F"),
            (23.2, "S"), (23.4, "K"), (23.6, "W"), (26.6, "E"), (30.3, "Z"), (33.6, "A"), (42.0, "M")]
T_END = 46.0
# (start s, key chip, title, sub line)
CAPTIONS = [(5.0, "O / P", "Sit down, stand up", "the knee servos lift the body"),
            (7.2, "F", "Trot forward", "diagonal legs step together"),
            (12.6, "L", "Spin on the spot", "all four hips swing the same way"),
            (15.6, "T", "Crab walk sideways", "Y = left, T = right"),
            (18.6, "k", "Creep gait", "one leg at a time - slow and steady"),
            (23.4, "W", "Wave", "leans back, then waves the front-left leg"),
            (26.6, "E", "Dance", ""),
            (30.3, "Z", "Push-ups", ""),
            (33.6, "A", "Auto avoid", "the HC-SR04 eyes see the wall, it backs off and turns"),
            (42.0, None, None, None)]
# camera key frames: (time s, azimuth deg, elevation deg, px per mm)
CAM = [(0.0, -70, 26, 1.5), (3.0, -50, 24, 1.85), (4.5, -35, 22, 2.75), (6.8, -55, 18, 2.75), (7.5, -80, 18, 2.4), (12.5, -100, 22, 2.4),
       (15.5, -45, 25, 2.5), (18.5, -100, 16, 2.3), (23.0, -30, 16, 2.9), (26.5, -20, 22, 2.9), (30.2, -80, 10, 2.9),
       (33.4, -125, 24, 1.85), (41.5, -150, 26, 1.95), (43.0, -150, 24, 2.6), (46.0, -235, 22, 2.6)]
# intro: parts fly in.  group -> (offset in the body frame, start time)
FLY_DUR = 0.75


def radial(leg, k):
    a = math.radians(g.BASE_ANG[leg])
    return np.array([math.cos(a) * k, math.sin(a) * k, 0.0])


def fly_offsets():
    off = {"plate": (np.zeros(3), 0.0), "hipservos": (np.array([0, 0, 70.0]), 0.9), "battery": (np.array([-170, 0, 0.0]), 1.3),
           "buck": (np.array([-170, 0, 0.0]), 1.4), "board": (np.array([0, 0, 95.0]), 1.7),
           "sr04": (np.array([150, 0, 0.0]), 3.0), "shell": (np.array([0, 0, 100.0]), 3.3),
           "switch": (np.array([0, 0, 140.0]), 3.5), "shell_screws": (np.array([0, 0, -22.0]), 3.6)}
    for leg in g.LEGS:
        off[f"hip_{leg}"] = (radial(leg, 60) + (0, 0, 40), 2.1)
        off[f"leg_{leg}"] = (radial(leg, 115) + (0, 0, 40), 2.55)
    return off


def ease_io(s):
    s = clamp(s, 0, 1)
    return s * s * (3 - 2 * s)


def offset_at(t, off):
    vec, t0 = off
    return vec * (1 - ease_io((t - t0) / FLY_DUR))


# ============================================================================ geometry
def tri(m):
    v, t = g.mesh_arrays(m)
    return v[t]


def xf(tris, T):
    R, t = T
    return tris @ np.asarray(R).T + t


def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


class Model:
    def __init__(self):
        sh = {n: m for n, m in g.hw_static()}
        col = {"battery": (60, 120, 200), "buck": g.GREEN, "board": (20, 90, 160), "sr04": (30, 100, 190),
               "switch": g.BLACK, "shell_screws": g.GREY}
        self.static = {"plate": (tri(g.body_plate()), g.DARK), "shell": (tri(g.body_shell()), g.ORANGE)}
        for n in ("battery", "buck", "board", "sr04", "switch", "shell_screws"):
            self.static[n] = (tri(sh[n]), col[n])
        self.static["hipservos"] = (np.concatenate([tri(sh[f"hipservo_{l}"]) for l in g.LEGS]), g.BLUE)
        self.horn = tri([m for n, m in g.sg90(horn_ang=0.0) if n == "horn"][0])
        self.ks = tri(g.union([m for n, m in g.sg90(horn=False)]))
        self.coxa = tri(g.coxa())
        self.leg = tri(g.leg_part())

    def leg_parts(self, leg, hip, knee):
        Tc = g.T_coxa(leg, hip)
        Tks = g.compose(Tc, g.T_KNEE_SERVO)
        return {"hip": [(xf(self.horn, g.compose(g.T_hip_servo(leg), (g.rot_z(hip), np.zeros(3)))), (240, 240, 240)),
                        (xf(self.coxa, Tc), g.DARK), (xf(self.ks, Tks), g.BLUE)],
                "leg": [(xf(self.horn, g.compose(Tks, (g.rot_z(-(g.FEMUR_ANG - knee)), np.zeros(3)))), (240, 240, 240)),
                        (xf(self.leg, g.compose(Tc, g.T_leg(knee))), g.ORANGE)]}

    def robot(self, joints, pose, t=None, show_shell=True):
        """World triangles of the whole robot. pose = (R, t) body -> world."""
        offs = fly_offsets() if t is not None and t < 4.6 else None
        items = []
        for n, (tr, c) in self.static.items():
            if n in ("shell", "switch") and not show_shell:
                continue
            d = offset_at(t, offs[n]) if offs else 0.0
            items.append((tr + d, c))
        for l, leg in enumerate(g.LEGS):
            parts = self.leg_parts(leg, joints[2 * l], joints[2 * l + 1])
            for grp in ("hip", "leg"):
                d = offset_at(t, offs[f"{grp}_{leg}"]) if offs else 0.0
                items += [(tr + d, c) for tr, c in parts[grp]]
        return [(xf(tr, pose), c) for tr, c in items]


def feet(joints):
    return np.array([g.foot_point(leg, joints[2 * l], joints[2 * l + 1]) for l, leg in enumerate(g.LEGS)])


BATT_CORNERS = np.array([[sx * g.BATT[0] / 2, sy * g.BATT[1] / 2, -g.BATT[2]] for sx in (1, -1) for sy in (1, -1)])


def tilt_for(fp):
    """Small body tilt so the 3 lowest feet sit on the floor (actions / poses only)."""
    order = np.argsort(fp[:, 2])
    a, b, c = fp[order[:3]]
    n = np.cross(b - a, c - a)
    if n[2] < 0:
        n = -n
    n /= np.linalg.norm(n)
    rest = fp[order[3]]
    if np.dot(rest - a, n) < -0.5:          # the 4th foot would go through the floor: stay level
        return 0.0, 0.0
    # rotate so n becomes +z: roll about x, then pitch about y
    roll = math.degrees(math.atan2(n[1], n[2]))
    pitch = -math.degrees(math.atan2(n[0], math.hypot(n[1], n[2])))
    return clamp(roll, -12, 12), clamp(pitch, -12, 12)


# ============================================================================ simulation
class Wall:
    def __init__(self, p, heading):
        self.p, self.n = np.asarray(p, float), np.array([-math.cos(heading), -math.sin(heading), 0.0])
        self.u = np.array([-self.n[1], self.n[0], 0.0])

    def distance_cm(self, sensor, dirv):
        cosang = -float(np.dot(dirv, self.n))
        if cosang < math.cos(math.radians(15)):
            return 400
        d = float(np.dot(sensor - self.p, self.n)) / cosang
        return d / 10.0 if d > 0 else 400

    def tris(self, wlen=560.0, thick=30.0, hgt=110.0):
        c = self.p - self.n * thick / 2
        b = g.box(-thick / 2, thick / 2, -wlen / 2, wlen / 2, 0, hgt)
        ang = math.degrees(math.atan2(self.n[1], self.n[0]))
        return xf(tri(b), (g.rot_z(ang), np.array([c[0], c[1], 0.0])))


def simulate():
    """Run the firmware at 50 Hz; returns per-tick joints, body pose (R, t) and the wall."""
    fw = Firmware()
    cmds = sorted(COMMANDS)
    ci = 0
    yaw, xy = 0.0, np.zeros(2)
    roll = pitch = 0.0
    prev = None
    ticks, wall = [], None
    n = int(T_END * 1000 / TICK) + 2
    for k in range(n):
        tnow = k * TICK / 1000.0
        while ci < len(cmds) and cmds[ci][0] <= tnow + 1e-9:
            c = cmds[ci][1]
            fw.handle(c)
            if c == "A":                    # place a wall straight ahead
                hd = np.array([math.cos(yaw), math.sin(yaw)])
                wall = Wall((*(xy + hd * 420.0), 0.0), yaw)
            ci += 1
        dist = 400
        if wall is not None:
            hd = np.array([math.cos(yaw), math.sin(yaw), 0.0])
            sensor = np.array([*xy, 0.0]) + np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0],
                                                      [0, 0, 1]]) @ np.array([g.HEAD["x1"], 0, 0])
            dist = wall.distance_cm(sensor, hd)
        j = fw.tick(dist)
        fp = feet(j)
        # tilt (not while walking: a trot stands on 2 feet)
        r_t, p_t = (0.0, 0.0) if fw.walking else tilt_for(fp)
        roll += (r_t - roll) * 0.25
        pitch += (p_t - pitch) * 0.25
        Rt = g.rot_z(0) @ np.array([[math.cos(math.radians(pitch)), 0, math.sin(math.radians(pitch))], [0, 1, 0],
                                    [-math.sin(math.radians(pitch)), 0, math.cos(math.radians(pitch))]]) @ rot_x(roll)
        ft = fp @ Rt.T
        low = min(ft[:, 2].min(), (BATT_CORNERS @ Rt.T)[:, 2].min())
        contact = ft[:, 2] < low + 1.5
        # keep the contact feet still on the floor -> body yaw / position (2D rigid fit)
        if prev is not None:
            pft, pc = prev
            both = contact & pc
            if both.any():
                Ry = np.array([[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]])
                Bw = pft[both][:, :2] @ Ry.T + xy           # where those feet are on the floor
                A = ft[both][:, :2]
                if both.sum() >= 2:
                    ca, cb = A.mean(0), Bw.mean(0)
                    a0, b0 = A - ca, Bw - cb
                    yaw = math.atan2(float(np.sum(a0[:, 0] * b0[:, 1] - a0[:, 1] * b0[:, 0])),
                                     float(np.sum(a0[:, 0] * b0[:, 0] + a0[:, 1] * b0[:, 1])))
                    Ry = np.array([[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]])
                    xy = cb - Ry @ ca
                else:
                    xy = Bw[0] - Ry @ A[0]
        prev = (ft, contact)
        R = g.rot_z(math.degrees(yaw)) @ Rt
        ticks.append(dict(j=j, R=R, t=np.array([xy[0], xy[1], -low]), beep=any(abs(b - fw.now) < 150 for b in fw.beeps),
                          dist=dist, mode=fw.mode))
    return ticks, wall


# ============================================================================ camera + raster
def cam_at(t):
    for (t0, a0, e0, s0), (t1, a1, e1, s1) in zip(CAM, CAM[1:]):
        if t <= t1:
            s = ease_io((t - t0) / (t1 - t0))
            return a0 + (a1 - a0) * s, e0 + (e1 - e0) * s, s0 + (s1 - s0) * s
    return CAM[-1][1:]


def camera_centres(ticks, wall):
    """Smoothly follow the robot (and frame the wall in the avoid scene)."""
    out, c = [], None
    for k, tk in enumerate(ticks):
        t = k * TICK / 1000.0
        target = tk["t"] + np.array([0, 0, -tk["t"][2] + 35.0])
        if t < 4.2:                         # intro: keep the flying shell clear of the title card
            target = target + np.array([0, 0, 15.0 * (1 - ease_io((t - 3.0) / 1.2))])
        if wall is not None and 33.4 <= t <= 42.0:
            target = target * 0.65 + np.array([wall.p[0], wall.p[1], 35.0]) * 0.35
        c = target if c is None else c + (target - c) * 0.05
        out.append(c)
    return out


def raster(items, az, el, scale, centre, Wp, Hp):
    tris = np.concatenate([t for t, _ in items])
    cols = np.concatenate([np.tile(np.array(c, float), (len(t), 1)) for t, c in items])
    a, e = math.radians(az), math.radians(el)
    d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    r = np.cross([0, 0, 1.0], d)
    r /= np.linalg.norm(r)
    u = np.cross(d, r)
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)
    nrm /= ln[:, None]
    keep = nrm @ d > 1e-6                       # back-face culling (closed meshes)
    tris, cols, nrm = tris[keep], cols[keep], nrm[keep]
    light = np.array([0.35, -0.45, 0.82]) + d * 0.6
    light /= np.linalg.norm(light)
    shade = 0.35 + 0.55 * np.abs(nrm @ light) + 0.10 * np.abs(nrm @ d)
    col = cols * shade[:, None]
    P = np.stack([tris @ r, tris @ u, tris @ d], axis=-1)
    off = np.array([Wp / 2 - float(centre @ r) * scale, Hp / 2 - float(centre @ u) * scale])
    S = np.empty_like(P)
    S[..., 0] = P[..., 0] * scale + off[0]
    S[..., 1] = Hp - (P[..., 1] * scale + off[1])
    S[..., 2] = P[..., 2]
    x0, y0 = np.floor(S[..., 0].min(1)), np.floor(S[..., 1].min(1))
    x1, y1 = np.ceil(S[..., 0].max(1)), np.ceil(S[..., 1].max(1))
    vis = (x1 >= 0) & (y1 >= 0) & (x0 < Wp) & (y0 < Hp)
    S, col, x0, y0, x1, y1 = S[vis], col[vis], x0[vis], y0[vis], x1[vis], y1[vis]
    zbuf = np.full(Hp * Wp, -1e9)
    img = np.zeros((Hp * Wp, 3))
    bw = np.maximum(x1 - x0, y1 - y0)
    for lo, hi in ((0, 4), (4, 8), (8, 16), (16, 32)):          # small triangles, all at once
        sel = np.nonzero((bw > lo) & (bw <= hi) | ((lo == 0) & (bw <= 0)))[0]
        for ch in np.array_split(sel, max(1, len(sel) * (hi + 1) ** 2 // 1_500_000 + 1)):
            if len(ch) == 0:
                continue
            gx, gy = np.meshgrid(np.arange(hi + 1), np.arange(hi + 1))
            px = x0[ch, None] + gx.ravel()[None] + 0.5
            py = y0[ch, None] + gy.ravel()[None] + 0.5
            Sx, Sy, Sz = S[ch, :, 0], S[ch, :, 1], S[ch, :, 2]
            den = (Sy[:, 1] - Sy[:, 2]) * (Sx[:, 0] - Sx[:, 2]) + (Sx[:, 2] - Sx[:, 1]) * (Sy[:, 0] - Sy[:, 2])
            ok = np.abs(den) > 1e-9
            den = np.where(ok, den, 1.0)[:, None]
            w0 = ((Sy[:, 1, None] - Sy[:, 2, None]) * (px - Sx[:, 2, None]) + (Sx[:, 2, None] - Sx[:, 1, None]) * (py - Sy[:, 2, None])) / den
            w1 = ((Sy[:, 2, None] - Sy[:, 0, None]) * (px - Sx[:, 2, None]) + (Sx[:, 0, None] - Sx[:, 2, None]) * (py - Sy[:, 2, None])) / den
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & ok[:, None] & \
                     (px >= 0) & (px < Wp) & (py >= 0) & (py < Hp)
            z = w0 * Sz[:, 0, None] + w1 * Sz[:, 1, None] + w2 * Sz[:, 2, None]
            ti = np.broadcast_to(ch[:, None], px.shape)[inside]
            pix = (py[inside].astype(np.int64)) * Wp + px[inside].astype(np.int64)
            zz = z[inside]
            o = np.lexsort((zz, pix))                 # per pixel, nearest last
            pix, zz, ti = pix[o], zz[o], ti[o]
            last = np.ones(len(pix), bool)
            last[:-1] = pix[1:] != pix[:-1]
            pix, zz, ti = pix[last], zz[last], ti[last]
            upd = zz > zbuf[pix]
            zbuf[pix[upd]] = zz[upd]
            img[pix[upd]] = col[ti[upd]]
    zb2, im2 = zbuf.reshape(Hp, Wp), img.reshape(Hp, Wp, 3)
    for i in np.nonzero(bw > 32)[0]:                              # big triangles one by one
        (ax, ay, az_), (bx, by, bz), (cx, cy, cz) = S[i]
        xa, xb = int(max(0, x0[i])), int(min(Wp - 1, x1[i]))
        ya, yb = int(max(0, y0[i])), int(min(Hp - 1, y1[i]))
        if xb < xa or yb < ya:
            continue
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9:
            continue
        X, Y = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
        w0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
        w1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        z = w0 * az_ + w1 * bz + w2 * cz
        sub = zb2[ya:yb + 1, xa:xb + 1]
        upd = inside & (z > sub)
        sub[upd] = z[upd]
        im2[ya:yb + 1, xa:xb + 1][upd] = col[i]
    empty = zb2 < -1e8
    grad = (BG_TOP[None, :] + (BG_BOT - BG_TOP)[None, :] * np.linspace(0, 1, Hp)[:, None])
    im2[empty] = np.broadcast_to(grad[:, None, :], (Hp, Wp, 3))[empty]
    edge = np.zeros_like(empty)
    for dy, dx in ((0, 1), (1, 0)):
        edge |= np.abs(zb2 - np.roll(np.roll(zb2, dy, 0), dx, 1)) > 2.5
    im2[edge] *= 0.35
    return np.clip(im2, 0, 255).astype(np.uint8), (r, u, scale, off)


def floor_tris(centre, reach=760.0):
    """Checkered floor tiles (top faces only) around the camera centre, plus a soft shadow."""
    out_a, out_b = [], []
    i0, i1 = int(math.floor((centre[0] - reach) / TILE)), int(math.ceil((centre[0] + reach) / TILE))
    j0, j1 = int(math.floor((centre[1] - reach) / TILE)), int(math.ceil((centre[1] + reach) / TILE))
    for i in range(i0, i1):
        for j in range(j0, j1):
            xa, xb, ya, yb = i * TILE, (i + 1) * TILE, j * TILE, (j + 1) * TILE
            q = np.array([[[xa, ya, 0], [xb, ya, 0], [xb, yb, 0]], [[xa, ya, 0], [xb, yb, 0], [xa, yb, 0]]], float)
            (out_a if (i + j) % 2 else out_b).append(q)
    return [(np.concatenate(out_a), TILE_A), (np.concatenate(out_b), TILE_B)]


def shadow_tris(pose):
    R, t = pose
    yaw = math.atan2(R[1, 0], R[0, 0])
    n = 28
    ang = np.linspace(0, 2 * math.pi, n + 1)
    ring = np.stack([75 * np.cos(ang), 62 * np.sin(ang)], 1)
    c, s = math.cos(yaw), math.sin(yaw)
    ring = ring @ np.array([[c, s], [-s, c]]) + t[:2]
    tr = [[[t[0], t[1], 0.4], [*ring[k], 0.4], [*ring[k + 1], 0.4]] for k in range(n)]
    tr = np.array(tr)
    return tr


# ============================================================================ overlays
def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


F_BIG, F_MID, F_SUB, F_CHIP, F_SMALL = (font(FONT_B, 62), font(FONT_B, 34), font(FONT_R, 22), font(FONT_B, 26),
                                        font(FONT_R, 18))


def caption_at(t):
    cur = None
    for c in CAPTIONS:
        if t >= c[0]:
            cur = c
    return cur


def overlay(img, t, tk):
    im = img.convert("RGBA")
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rectangle([0, 0, W, 6], fill=ACCENT + (255,))
    d.text((W - 24, H - 22), "NAFSAN SPIDER V1", font=F_SMALL, fill=(84, 110, 122, 230), anchor="rs")
    if t < 5.0 or t > 42.6:                                     # title cards
        a = int(255 * clamp(min((t - 0.2) / 0.6, (4.8 - t) / 0.4) if t < 5.0 else (t - 42.6) / 0.6, 0, 1))
        if a > 0:
            y0 = H - 250 if t < 5.0 else 36                    # intro card at the bottom, outro card at the top
            d.rounded_rectangle([40, y0, 700, y0 + 152 + (44 if t < 5.0 else 0)], 16, fill=(255, 255, 255, int(a * 0.85)))
            d.text((70, y0 + 16), "NAFSAN", font=F_SUB, fill=ACCENT + (a,))
            d.text((66, y0 + 38), "SPIDER V1", font=F_BIG, fill=INK + (a,))
            sub = ("3D-printed 4-legged walking robot" if t < 5.0 else
                   "Arduino Nano  ·  8 × SG90  ·  HC-05  ·  HC-SR04  ·  Android app")
            d.text((70, y0 + 114), sub, font=F_SUB if t < 5.0 else F_SMALL, fill=(84, 110, 122, a))
            if t < 5.0:
                b = int(a * clamp((t - 0.9) / 0.4, 0, 1))
                d.text((70, y0 + 152), "10 printed parts  ·  2 beds of 200 × 200 mm  ·  no supports",
                       font=F_SMALL, fill=INK + (b,))
    else:
        c = caption_at(t)
        if c and c[2]:
            a = int(255 * clamp((t - c[0]) / 0.35, 0, 1))
            x = 40
            wid = (d.textlength(c[1], font=F_CHIP) + 46 if c[1] else 0) + d.textlength(c[2], font=F_MID)
            if c[3]:
                wid = max(wid, d.textlength(c[3], font=F_SUB))
            d.rounded_rectangle([26, 28, 54 + wid, 146 if c[3] else 104], 14, fill=(255, 255, 255, int(a * 0.8)))
            if c[1]:
                tw = d.textlength(c[1], font=F_CHIP)
                d.rounded_rectangle([x, 40, x + tw + 30, 92], 10, fill=ACCENT + (a,))
                d.text((x + 15, 66), c[1], font=F_CHIP, fill=(255, 255, 255, a), anchor="lm")
                x += tw + 46
            d.text((x, 66), c[2], font=F_MID, fill=INK + (a,), anchor="lm")
            if c[3]:
                d.text((40, 112), c[3], font=F_SUB, fill=(84, 110, 122, a))
        if tk["mode"] == "AVOID":
            dist = tk["dist"]
            txt = f"Eyes  {dist:.0f} cm" if dist < 400 else "Eyes  -- cm"
            d.rounded_rectangle([W - 250, 40, W - 40, 88], 10, fill=(38, 50, 56, 220))
            d.text((W - 145, 64), txt, font=F_CHIP, fill=(255, 255, 255, 255), anchor="mm")
        if tk["beep"]:
            d.text((W - 145, 112), "BEEP!", font=F_SUB, fill=ACCENT + (255,), anchor="mm")
    return Image.alpha_composite(im, lay).convert("RGB")


# ============================================================================ frames
_M = _TICKS = _WALL = _CENTRES = None


def _init(ticks, wall, centres):
    global _M, _TICKS, _WALL, _CENTRES
    _M, _TICKS, _WALL, _CENTRES = Model(), ticks, wall, centres


def render_frame(args):
    fi, path = args
    t = fi / FPS
    k = min(int(round(t * 1000 / TICK)), len(_TICKS) - 1)
    tk = _TICKS[k]
    az, el, sc = cam_at(t)
    centre = _CENTRES[k]
    items = _M.robot(tk["j"], (tk["R"], tk["t"]), t=t)
    items += floor_tris(centre)
    items.append((shadow_tris((tk["R"], tk["t"])), (238, 244, 254)))
    if _WALL is not None and t >= 33.6:
        items.append((_WALL.tris(), (255, 183, 77)))
    img, _ = raster(items, az, el, sc * SS, centre, W * SS, H * SS)
    im = Image.fromarray(img).resize((W, H), Image.LANCZOS)
    overlay(im, t, tk).save(path)
    return fi


def main():
    test = "--test" in sys.argv
    print("Simulating the firmware ...")
    ticks, wall = simulate()
    centres = camera_centres(ticks, wall)
    hits = [k for k, tk in enumerate(ticks) if tk["mode"] == "AVOID" and tk["dist"] < AVOID_CM]
    if hits:
        print(f"  auto avoid: wall seen at {hits[0] * TICK / 1000:.1f} s")
    p = ticks[int(12.6 * 50)]["t"] - ticks[int(7.2 * 50)]["t"]
    print(f"  trot forward: {np.linalg.norm(p[:2]) / 5.4:.0f} mm/s")
    nf = int(T_END * FPS)
    if test:
        out = os.path.join(g.IMG_DIR, "anim_test")
        os.makedirs(out, exist_ok=True)
        sel = [int(s * FPS) for s in (0.5, 2.4, 4.4, 5.8, 9.0, 14.0, 17.0, 21.0, 24.8, 28.0, 32.0, 36.0, 38.2, 44.5)]
        jobs = [(f, os.path.join(out, f"t_{f / FPS:05.1f}s.png")) for f in sel]
    else:
        shutil.rmtree(FRAMES, ignore_errors=True)
        os.makedirs(FRAMES)
        jobs = [(f, os.path.join(FRAMES, f"f_{f:05d}.png")) for f in range(nf)]
    print(f"Rendering {len(jobs)} frames ...")
    with mp.Pool(max(1, os.cpu_count() - 1), initializer=_init, initargs=(ticks, wall, centres)) as pool:
        for n, _ in enumerate(pool.imap_unordered(render_frame, jobs, chunksize=4)):
            if n % 60 == 0:
                print(f"  {n}/{len(jobs)}", flush=True)
    if test:
        return
    print("Encoding ...")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(FRAMES, "f_%05d.png"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    OUT_MP4], check=True)
    # short GIF preview (the trot) for the README
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "7.4", "-t", "4.5", "-i", OUT_MP4, "-vf",
                    "fps=15,scale=560:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse",
                    OUT_GIF], check=True)
    shutil.rmtree(FRAMES, ignore_errors=True)
    print("wrote", OUT_MP4, f"({os.path.getsize(OUT_MP4) / 1e6:.1f} MB)")
    print("wrote", OUT_GIF, f"({os.path.getsize(OUT_GIF) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
