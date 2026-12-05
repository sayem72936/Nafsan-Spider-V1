#!/usr/bin/env python3
"""Tiny TrueType font reader -> text outlines for the engraved NAFSAN ROBOTICS branding.

No extra packages: it reads the standard Windows fonts (Arial Bold / Arial Black) directly.
Only simple ASCII glyphs are needed (A-Z, 0-9, space).
"""
import os
import struct
from functools import lru_cache

FONT_DIRS = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
             "/usr/share/fonts/truetype/msttcorefonts", "/Library/Fonts", os.path.dirname(os.path.abspath(__file__))]


def find_font(name):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


class Font:
    def __init__(self, path):
        d = self.d = open(path, "rb").read()
        n, = struct.unpack(">H", d[4:6])
        self.tab = {}
        for i in range(n):
            tag, _cs, off, ln = struct.unpack(">4sIII", d[12 + 16 * i:28 + 16 * i])
            self.tab[tag.decode("latin1")] = off
        head = self.tab["head"]
        self.loca_long = struct.unpack(">h", d[head + 50:head + 52])[0] == 1
        hhea = self.tab["hhea"]
        self.n_hmetrics, = struct.unpack(">H", d[hhea + 34:hhea + 36])
        self.cmap = self._read_cmap()

    def _read_cmap(self):
        d, base = self.d, self.tab["cmap"]
        n, = struct.unpack(">H", d[base + 2:base + 4])
        o = None
        for i in range(n):
            pid, eid, off = struct.unpack(">HHI", d[base + 4 + 8 * i:base + 12 + 8 * i])
            if (pid == 3 and eid == 1) or pid == 0:
                if struct.unpack(">H", d[base + off:base + off + 2])[0] == 4:
                    o = base + off
                    break
        if o is None:
            raise ValueError("font has no format-4 cmap")
        seg = struct.unpack(">H", d[o + 6:o + 8])[0] // 2
        ends = struct.unpack(f">{seg}H", d[o + 14:o + 14 + 2 * seg])
        starts = struct.unpack(f">{seg}H", d[o + 16 + 2 * seg:o + 16 + 4 * seg])
        deltas = struct.unpack(f">{seg}h", d[o + 16 + 4 * seg:o + 16 + 6 * seg])
        ro_pos = o + 16 + 6 * seg
        ro = struct.unpack(f">{seg}H", d[ro_pos:ro_pos + 2 * seg])
        m = {}
        for s in range(seg):
            for c in range(starts[s], min(ends[s], 0x7E) + 1):
                if ro[s] == 0:
                    gid = (c + deltas[s]) & 0xFFFF
                else:
                    a = ro_pos + 2 * s + ro[s] + 2 * (c - starts[s])
                    gid, = struct.unpack(">H", d[a:a + 2])
                    gid = (gid + deltas[s]) & 0xFFFF if gid else 0
                m[c] = gid
        return m

    def advance(self, gid):
        h = self.tab["hmtx"]
        i = min(gid, self.n_hmetrics - 1)
        return struct.unpack(">H", self.d[h + 4 * i:h + 4 * i + 2])[0]

    def _glyph_offset(self, gid):
        d, loca = self.d, self.tab["loca"]
        if self.loca_long:
            o0, o1 = struct.unpack(">II", d[loca + 4 * gid:loca + 4 * gid + 8])
        else:
            o0, o1 = (2 * v for v in struct.unpack(">HH", d[loca + 2 * gid:loca + 2 * gid + 4]))
        return (self.tab["glyf"] + o0) if o1 > o0 else None

    def y_max(self, gid):
        g = self._glyph_offset(gid)
        return struct.unpack(">h", self.d[g + 8:g + 10])[0] if g else 0

    def contours(self, gid, steps=6):
        """Glyph outline as closed polylines in font units (y up)."""
        d = self.d
        g = self._glyph_offset(gid)
        if g is None:
            return []
        nc, = struct.unpack(">h", d[g:g + 2])
        if nc < 0:
            raise ValueError("composite glyphs are not supported")
        ends = struct.unpack(f">{nc}H", d[g + 10:g + 10 + 2 * nc])
        p = g + 10 + 2 * nc
        p += 2 + struct.unpack(">H", d[p:p + 2])[0]          # skip instructions
        npts = ends[-1] + 1
        flags = []
        while len(flags) < npts:
            f = d[p]
            p += 1
            flags.append(f)
            if f & 8:
                flags += [f] * d[p]
                p += 1
        coords = []
        for short, same in ((2, 16), (4, 32)):
            v, vals = 0, []
            for f in flags:
                if f & short:
                    v += d[p] if f & same else -d[p]
                    p += 1
                elif not f & same:
                    v += struct.unpack(">h", d[p:p + 2])[0]
                    p += 2
                vals.append(v)
            coords.append(vals)
        pts = list(zip(*coords))
        out, s0 = [], 0
        for e in ends:
            out.append(_quad_to_poly(pts[s0:e + 1], [bool(f & 1) for f in flags[s0:e + 1]], steps))
            s0 = e + 1
        return [c for c in out if len(c) >= 3]


def _quad_to_poly(pts, on, steps):
    n = len(pts)
    seq = []
    for i in range(n):
        q, qo = pts[(i + 1) % n], on[(i + 1) % n]
        seq.append((pts[i], on[i]))
        if not on[i] and not qo:                     # implied on-curve point between two off-curve ones
            seq.append((((pts[i][0] + q[0]) / 2, (pts[i][1] + q[1]) / 2), True))
    if not any(o for _, o in seq):
        return []
    k = next(i for i, (_, o) in enumerate(seq) if o)
    seq = seq[k:] + seq[:k]
    m = len(seq)
    out, i = [seq[0][0]], 1
    while i <= m:
        p, o = seq[i % m]
        if o:
            out.append(p)
            i += 1
        else:
            q, p0 = seq[(i + 1) % m][0], out[-1]
            for s in range(1, steps + 1):
                t = s / steps
                out.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p[0] + t * t * q[0],
                            (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p[1] + t * t * q[1]))
            i += 2
    if len(out) > 1 and abs(out[-1][0] - out[0][0]) < 1e-9 and abs(out[-1][1] - out[0][1]) < 1e-9:
        out.pop()
    return out


@lru_cache(maxsize=None)
def load(name):
    p = find_font(name)
    if not p:
        raise FileNotFoundError(name)
    return Font(p)


def text_outline(s, cap_h, font="arialbd.ttf", tracking=0.0, anchor="middle"):
    """Polylines of a text line in mm: u to the right, v up, baseline at v = 0, capital letters cap_h tall.
    anchor 'middle' centres the ink on u = 0, 'start' puts the left ink edge at u = 0.
    Returns (contours, width)."""
    f = load(font)
    k = cap_h / f.y_max(f.cmap[ord("H")])
    out, x = [], 0.0
    for ch in s:
        gid = f.cmap.get(ord(ch), 0)
        for c in f.contours(gid):
            out.append([(x + px * k, py * k) for px, py in c])
        x += f.advance(gid) * k + tracking * cap_h
    xs = [p[0] for c in out for p in c]
    x0, x1 = min(xs), max(xs)
    dx = -(x0 + x1) / 2 if anchor == "middle" else -x0
    return [[(px + dx, py) for px, py in c] for c in out], x1 - x0
