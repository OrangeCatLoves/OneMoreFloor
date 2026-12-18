"""Round 2 of the outfit style test (Claude Code, 19 Dec 2026).

The owner on round 1 (19 Dec 2026): the idea is right, the designs aren't good enough, "it looks rather surgical".
His approved plan: cartoon proportions set by the outfit (bigger headgear, chunkier hands and feet, bulkier bodies,
the skeleton and hitbox unchanged), a face that can change expression, wear and detail, bold team colours with a dark
neutral and one accent. This module builds the checkpoint's two outfits on the shared suit machinery (mq.suits):
- snowday: the puffer reworked: an oversized quilted jacket, a hood with a fur ruff, a patterned knit mask, big
  goggles with cartoon eyes on the lens, knit mittens, puffy snow trousers bunched over chunky snow boots;
- robot: a cardboard-box robot costume: a painted box body with a control panel, bottle caps and tape, a kraft box head
  with a marker-drawn face and a spring antenna, foil dryer-duct arms, legs and neck, oven mitts and rain boots.

Every part is a field (mq.sdf, meshed by the builder) or, for the ducts, a mesh made directly; each paints itself
(colour, smoothness, metallic, height for the normal map) from rest positions. Faces that change (the goggles' eyes,
the robot's drawn face) take an `expression`.

Coordinates: metres, z up, facing -y, the character's left at +x. Rest = the T-pose.
"""
import math

import numpy as np

from mq import geo, mh
from mq.sdf import norm, sd_box, sd_capsule, sd_ellipsoid, smax, smin, unit, v3
from mq.suits import (BLACK, CHARCOAL, CREAM, TAU, WHITE, Balaclava, Part, RadiusMap, blurred, mix, row_profile,
                      sd_capped_cone, sd_cylinder, segment_weights, superellipsoid, torus, value_noise)

sstep = geo.sstep

NAVY = np.array([0.085, 0.10, 0.19])
KRAFT = np.array([0.69, 0.52, 0.33])
KRAFT_DARK = np.array([0.40, 0.29, 0.17])
FOIL = np.array([0.80, 0.81, 0.83])
SUN = np.array([0.99, 0.68, 0.0])          # the robot's accent: rain boots, antenna ball
INK = np.array([0.045, 0.04, 0.045])
TAPE = np.array([0.58, 0.60, 0.62])
EXPRESSIONS = ("bright", "happy", "surprised", "determined")
# Round 2's team colours: the same hues as mq.suits.TEAM, deeper and bolder (the owner's approved plan, 19 Dec 2026).
TEAM2 = [("teal", (0.0, 0.47, 0.52)), ("orange", (0.93, 0.36, 0.04)), ("purple", (0.40, 0.21, 0.76)),
         ("lime", (0.45, 0.68, 0.05)), ("pink", (0.90, 0.24, 0.48))]


def fbm(P, scale, seed, octaves=3):
    out = 0.0
    a = 1.0
    for k in range(octaves):
        out = out + a * value_noise(P, scale / 2 ** k, seed + 17 * k)
        a *= 0.5
    return out / (2 - 2 ** (1 - octaves))


def soft(d, w):
    """1 inside a 2D shape whose distance is d (negative inside), fading over w."""
    return 1 - sstep(d, -w, w)


def sd_seg2(p, a, b):
    """2D distance from points p (n x 2) to the segment a-b."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    ba = b - a
    pa = p - a
    h = np.clip((pa @ ba) / float(ba @ ba), 0, 1)
    return np.linalg.norm(pa - h[:, None] * ba, axis=1)


def sd_ellipse2(p, c, a, b):
    """Approximate 2D signed distance to an ellipse (semi-axes a, b) centred at c."""
    q = (p - np.asarray(c)) / np.array([a, b])
    k = np.linalg.norm(q, axis=1)
    return (k - 1) * min(a, b)


def sd_arc2(p, c, r, a0, a1):
    """2D distance to a circular arc from angle a0 to a1 (radians, counter-clockwise)."""
    rel = p - np.asarray(c)
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    mid = 0.5 * (a0 + a1)
    half = 0.5 * (a1 - a0)
    d_ang = np.abs((ang - mid + math.pi) % TAU - math.pi)
    on = d_ang <= half
    d_arc = np.abs(np.linalg.norm(rel, axis=1) - r)
    e0 = np.asarray(c) + r * np.array([math.cos(a0), math.sin(a0)])
    e1 = np.asarray(c) + r * np.array([math.cos(a1), math.sin(a1)])
    d_end = np.minimum(np.linalg.norm(p - e0, axis=1), np.linalg.norm(p - e1, axis=1))
    return np.where(on, d_arc, d_end)


# ------------------------------------------------------------------ faces that change

def cartoon_eye(p, expr, sx):
    """One cartoon eye at eye-local points p (n x 2, metres: x toward the character's own outside, y up): returns
    (white 0..1, pupil 0..1, shine 0..1, line 0..1). sx: +1 for the character's left eye."""
    x, y = p[:, 0], p[:, 1]
    a, b = 0.027, 0.034
    pup = (0.0135, 0.016)
    look = np.array([-0.0035, -0.004])             # a little in and down: looking at you
    white = soft(sd_ellipse2(p, (0, 0), a, b), 0.0008)
    line = np.zeros(len(p))
    if expr == "bright":
        lower = y - (-0.62 * b + 7.0 * x * x)
        white = white * soft(-lower, 0.0008)
    if expr == "surprised":
        a, b = 0.031, 0.037
        white = soft(sd_ellipse2(p, (0, 0), a, b), 0.0008)
        pup = (0.009, 0.010)
        look = np.array([0.0, 0.002])
    elif expr == "determined":
        # The lid comes down toward the nose.
        cut = y - (0.016 + 0.55 * x)
        white = white * soft(cut, 0.0008)
        look = np.array([-0.003, -0.006])
    elif expr == "sleepy":
        cut = y - (-0.002 + 0.12 * x)
        white = white * soft(cut, 0.0008)
        look = np.array([0.0, -0.010])
    if expr == "happy":
        # Closed, smiling: a thick arch.
        d = sd_arc2(p, (0, -0.012), 0.025, math.radians(20), math.radians(160))
        line = soft(d - 0.0052, 0.0007)
        return np.zeros(len(p)), np.zeros(len(p)), np.zeros(len(p)), line
    pc = look
    pupil = soft(sd_ellipse2(p, pc, *pup), 0.0006) * white
    shine = soft(np.linalg.norm(p - (pc + np.array([0.004, 0.005])), axis=1) - 0.0038, 0.0005) * pupil
    shine = np.maximum(shine, soft(np.linalg.norm(p - (pc + np.array([-0.0045, -0.0055])), axis=1) - 0.0016,
                                   0.0004) * pupil)
    return white, pupil, shine, line


# ------------------------------------------------------------------ the snow day outfit: head

class Hood(Part):
    """A big puffy hood: a quilted shell well clear of the head (rows round the face), the face opening framed by
    the fur ruff (a separate part), a drape over the back of the neck down to the shoulders."""
    step = 0.0026
    faces = 14000

    def __init__(self, H, st):
        self.H = H
        g = st.get("hood_scale", 1.0)
        self.c = np.array([0.0, H.c[1] + 0.014, H.c[2]])
        self.r = np.array([0.150, 0.170, 0.170]) * g
        self.e = 2.3
        self.t = 0.024
        self.zo = H.eye[2] - 0.012
        self.ax, self.az = 0.100 * g, 0.120 * g
        self.drape_c = np.array([0.0, H.back - 0.020, H.neck[2] - 0.018])
        self.drape_r = np.array([0.150, 0.100, 0.072]) * g
        self.puff = 0.0045
        self.row = 0.052

    def front_y(self, x, z):
        """Where the (unquilted) outer shell is, in front: its y at (x, z)."""
        q = 1 - np.abs(x / self.r[0]) ** self.e - np.abs((z - self.c[2]) / self.r[2]) ** self.e
        return self.c[1] - self.r[1] * np.maximum(q, 0.0) ** (1 / self.e)

    def opening(self, P):
        e = np.hypot(P[:, 0] / self.ax, (P[:, 2] - self.zo) / self.az)
        return (e - 1) * min(self.ax, self.az)

    def rows(self, P):
        return (P[:, 2] - self.zo) / self.row + 0.5

    def field(self, P):
        outer = superellipsoid(P, self.c, self.r, self.e)
        outer = outer - self.puff * row_profile(self.rows(P), 0.18)
        inner = superellipsoid(P, self.c, self.r - self.t, self.e)
        d = smax(outer, -inner, 0.006)
        drape = sd_ellipsoid(P, self.drape_c, self.drape_r)
        drape = smax(drape, -(P[:, 1] - (self.H.front + 0.11)), 0.02)
        d = smin(d, drape, 0.045)
        cut = smax(self.opening(P), P[:, 1] - (self.c[1] - 0.02), 0.01)
        d = smax(d, -cut, 0.008)
        return d

    def bounds(self):
        lo = np.minimum(self.c - self.r, self.drape_c - self.drape_r) - 0.03
        hi = np.maximum(self.c + self.r, self.drape_c + self.drape_r) + 0.03
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        inside = (superellipsoid(X, self.c, self.r - self.t * 0.5, self.e) < 0) & (
            sd_ellipsoid(X, self.drape_c, self.drape_r) > 0.004)
        p = row_profile(self.rows(X), 0.12)
        col = np.tile(team, (n, 1)) * (0.70 + 0.30 * sstep(p, 0.0, 0.4))[:, None]
        col = np.where(inside[:, None], NAVY * 0.8, col)
        return np.clip(col, 0, 1), np.where(inside, 0.2, 0.56), np.zeros(n), self.height(X)

    def height(self, X):
        t = self.rows(X)
        d = np.abs(t - np.round(t)) * self.row
        return -0.0014 * np.exp(-(d / 0.0022) ** 2) + 0.00012 * value_noise(X, 0.004, 21)

    def weights(self, V):
        z = V[:, 2]
        nz = self.H.neck[2]
        w_head = sstep(z, nz + 0.01, nz + 0.08)
        w_chest = (1 - sstep(z, nz - 0.07, nz - 0.005)) * (1 - w_head)
        return {"Head": w_head, "UpperChest": w_chest, "Neck": 1 - w_head - w_chest}


class Ruff(Part):
    """The hood's faux-fur ruff: a fluffy tube round the face opening, thickest over the forehead."""
    step = 0.0022
    faces = 12000
    smooth = 2

    def __init__(self, hood):
        self.h = hood

    def centre(self, P):
        h = self.h
        ang = np.arctan2((P[:, 2] - h.zo) / h.az, P[:, 0] / h.ax)
        rx, rz = h.ax * np.cos(ang), h.az * np.sin(ang)
        y = h.front_y(rx, h.zo + rz)
        out = 0.011
        Q = np.stack([rx * (1 + out / h.ax), y - 0.004, h.zo + rz * (1 + out / h.az)], 1)
        return ang, Q

    def tube_r(self, ang):
        return 0.026 + 0.005 * np.sin(ang)

    def field(self, P):
        ang, Q = self.centre(P)
        d = norm(P - Q) - self.tube_r(ang)
        return d - 0.008 * fbm(P, 0.016, 31) - 0.003 * value_noise(P, 0.005, 33)

    def bounds(self):
        h = self.h
        lo = np.array([-h.ax - 0.07, h.c[1] - h.r[1] - 0.06, h.zo - h.az - 0.07])
        hi = np.array([h.ax + 0.07, h.c[1] - 0.02, h.zo + h.az + 0.07])
        return lo, hi

    def strands(self, X):
        """Fine noise stretched along the fur's lie (out from the face opening)."""
        h = self.h
        rad = np.stack([X[:, 0], np.zeros(len(X)), X[:, 2] - h.zo], 1)
        rad = rad / np.maximum(norm(rad), 1e-9)[:, None]
        along = (X * rad).sum(1)
        Xs = X - 0.85 * along[:, None] * rad
        return value_noise(Xs, 0.0014, 41) + 0.5 * value_noise(Xs, 0.0007, 42)

    def paint(self, X, N, team):
        n = len(X)
        s = self.strands(X)
        clump = fbm(X, 0.016, 31)
        col = np.tile(CREAM, (n, 1)) * (0.86 + 0.08 * s + 0.08 * clump)[:, None]
        # Darker roots, deep in the fur.
        ang, Q = self.centre(X)
        depth = norm(X - Q) / self.tube_r(ang)
        col = col * (0.72 + 0.28 * sstep(depth, 0.5, 1.0))[:, None]
        col = col * np.array([1.0, 0.97, 0.92])
        return np.clip(col, 0, 1), np.full(n, 0.05), np.zeros(n), self.height(X)

    def height(self, X):
        return 0.0007 * self.strands(X)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class KnitMask(Balaclava):
    """The knit face mask under the hood: navy, with a Fair Isle band (zigzags, dots) across the mouth and nose."""

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        rel = X - self.H.c
        arc = np.arctan2(rel[:, 0], -rel[:, 1]) * 0.12
        z = X[:, 2] - self.H.eye[2]
        col = np.tile(NAVY * 1.15, (n, 1))
        # The band below the goggles: cream rows, team-colour zigzags between, dots under.
        cell = 0.0105
        zz = np.abs(((arc / cell) % 2.0) - 1.0) * cell * 0.9
        band1 = (z < -0.050) & (z > -0.062)
        zig = (z <= -0.062) & (z > -0.084) & (np.abs((z + 0.084) - zz * 1.6 - 0.002) < 0.0045)
        band2 = (z <= -0.090) & (z > -0.101)
        dots = (z <= -0.106) & (z > -0.118) & (np.hypot((arc % cell) - cell / 2, (z + 0.112)) < 0.0032)
        col = np.where((band1 | band2)[:, None], CREAM, col)
        col = np.where((zig | dots)[:, None], team, col)
        col = col * (1 + 0.05 * value_noise(X, 0.005, 4))[:, None]
        return np.clip(col, 0, 1), np.full(n, 0.06), np.zeros(n), self.height(X)


class SnowGoggles(Part):
    """Big ski goggles on the mask: a puffy foam frame round the lens (a separate part), a nose notch, a strap round
    the head (under the hood)."""
    step = 0.0018
    faces = 8000

    def __init__(self, H, mask, st):
        self.H, self.mask = H, mask
        self.smooth_rm = blurred(mask.rm, 8)
        rel = H.eye - H.c
        self.el = math.asin(rel[2] / np.linalg.norm(rel)) + 0.02
        self.az0 = math.radians(50)
        self.he = 0.50
        self.lift = 0.032
        self.lens_m = 0.80

    def angles(self, P):
        rel = P - self.H.c
        az = np.arctan2(rel[:, 0], -rel[:, 1])
        el = np.arcsin(np.clip(rel[:, 2] / np.maximum(norm(rel), 1e-9), -1, 1))
        return rel, az, el

    def band(self, P):
        rel, az, el = self.angles(P)
        dv = (el - self.el) / self.he
        notch = 0.40 * np.exp(-(az / 0.24) ** 2)
        dv = np.where(dv < 0, dv / (1 - notch), dv)
        return ((np.abs(az) / self.az0) ** 4 + np.abs(dv) ** 4) ** 0.25

    def surfaces(self, rel):
        m = self.mask
        inner = m.rm(rel) * m.s + m.knit - 0.004
        front = np.maximum(self.smooth_rm(rel) * m.s + m.knit, inner + 0.004) + self.lift
        return inner, front

    def field(self, P):
        rel, az, el = self.angles(P)
        r = norm(rel)
        inner, front = self.surfaces(rel)
        m = self.band(P)
        # The frame: a soft rim, bulging past the lens.
        bulge = 0.006 * np.exp(-((m - 0.92) / 0.07) ** 2)
        shell = smax(r - (front + bulge), inner - r, 0.004)
        d = smax(shell, (m - 1.0) * 0.05, 0.006)
        d = smax(d, -smax((m - self.lens_m) * 0.05, (front - 0.006) - r, 0.002), 0.003)
        out = self.mask.outer(rel)
        strap = smax(smax(r - (out + 0.005), (out - 0.003) - r, 0.002), np.abs(P[:, 2] - self.H.eye[2]) - 0.018,
                     0.003)
        return smin(d, strap, 0.006)

    def bounds(self):
        return self.H.c - 0.25, self.H.c + v3(0.25, 0.25, 0.12)

    def paint(self, X, N, team):
        n = len(X)
        m = self.band(X)
        col = np.tile(CHARCOAL * 1.25, (n, 1))
        sm = np.full(n, 0.35)
        strap = m > 1.03
        rel, az, el = self.angles(X)
        col = np.where(strap[:, None], np.where((np.sin(az * 10) > 0.3)[:, None], np.asarray(team), CHARCOAL), col)
        return np.clip(col, 0, 1), sm, np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class GoggleLens(Part):
    """The goggles' lens, set into the frame: smoky glass with the character's cartoon eyes behind it (painted on,
    with the glass's tint and a reflection across them). Its own part, so its texture can change expression."""
    step = 0.0012
    faces = 5000
    smooth = 2

    def __init__(self, gog, expression="happy"):
        self.g = gog
        self.expression = expression

    def field(self, P):
        g = self.g
        rel, az, el = g.angles(P)
        r = norm(rel)
        inner, front = g.surfaces(rel)
        lens = np.abs(r - (front - 0.0055)) - 0.0022
        return smax(lens, (g.band(P) - (g.lens_m + 0.05)) * 0.05, 0.002)

    def bounds(self):
        H = self.g.H
        return H.c + v3(-0.20, -0.26, -0.12), H.c + v3(0.20, -0.02, 0.12)

    def eye_coords(self, X, sx):
        """Points on the lens in one eye's frame (metres along the lens: x outward, y up)."""
        g = self.g
        rel, az, el = g.angles(X)
        r = norm(rel)
        az_e = sx * 0.30
        px = (az - az_e) * r * np.cos(el) * sx
        py = (el - (g.el - 0.006)) * r
        return np.stack([px, py], 1)

    def paint(self, X, N, team):
        n = len(X)
        g = self.g
        rel, az, el = g.angles(X)
        t = sstep((el - g.el) / g.he, -0.9, 0.9)
        # Smoky amber glass, darker at the top.
        col = mix(np.array([0.66, 0.34, 0.10]), np.array([0.15, 0.08, 0.24]), sstep(t, 0.1, 0.9))
        white = np.zeros(n)
        pupil = np.zeros(n)
        shine = np.zeros(n)
        line = np.zeros(n)
        for sx in (1, -1):
            w, p, s, ln = cartoon_eye(self.eye_coords(X, sx), self.expression, sx)
            white, pupil, shine, line = (np.maximum(white, w), np.maximum(pupil, p), np.maximum(shine, s),
                                         np.maximum(line, ln))
        tint = np.array([1.0, 0.96, 0.88])
        col = mix(col, tint, white)
        col = mix(col, np.array([0.06, 0.04, 0.05]), pupil)
        col = mix(col, tint, line)
        col = mix(col, np.array([1.0, 0.98, 0.94]), shine)
        # A reflection across the glass, upper left to lower right.
        u = az * 0.14 + (el - g.el) * 0.10
        streak = np.exp(-((u + 0.035) / 0.010) ** 2) + 0.5 * np.exp(-((u + 0.012) / 0.004) ** 2)
        col = mix(col, np.array([1.0, 1.0, 1.0]), 0.22 * np.clip(streak, 0, 1))
        return np.clip(col, 0, 1), np.full(n, 0.95), np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Cords(Part):
    """The hood's drawstrings: a cord from each side of the face opening, hanging over the chest to a barrel toggle."""
    step = 0.0012
    faces = 3000
    smooth = 2

    def __init__(self, hood, b):
        self.h = hood
        self.top = []
        for sx in (1, -1):
            ang = math.radians(-90 + sx * 62)
            x = hood.ax * math.cos(ang) * 1.05
            z = hood.zo + hood.az * math.sin(ang) * 1.05
            y = float(hood.front_y(np.array([x]), np.array([z]))[0]) + 0.012
            a = v3(x, y, z)
            bot = a + v3(sx * 0.010, -0.020, -0.125)
            self.top.append((a, bot))

    def field(self, P):
        d = np.full(len(P), 1.0)
        for a, b in self.top:
            mid = 0.5 * (a + b) + v3(0, -0.012, 0)
            cord = np.minimum(sd_capsule(P, a, mid, 0.0032), sd_capsule(P, mid, b, 0.0032))
            tog = sd_capsule(P, b + v3(0, 0, 0.004), b - v3(0, 0, 0.022), 0.0085)
            tip = sd_ellipsoid(P, b - v3(0, 0, 0.030), (0.0065, 0.0065, 0.0075))
            d = np.minimum(d, smin(smin(cord, tog, 0.003), tip, 0.002))
        return d

    def bounds(self):
        pts = np.array([p for ab in self.top for p in ab])
        return pts.min(0) - 0.05, pts.max(0) + 0.05

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(CREAM, (n, 1))
        tog = np.zeros(n, dtype=bool)
        for a, b in self.top:
            tog |= (X[:, 2] < b[2] + 0.006) & (norm(X - b) < 0.05)
        col = np.where(tog[:, None], CHARCOAL * 1.3, col)
        return col, np.where(tog, 0.55, 0.1), np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"UpperChest": np.ones(len(V))}


# ------------------------------------------------------------------ hands

class HandFrame:
    """A hand's frame at rest: wrist, forearm direction, R = (along the hand, across it, up from the back of the
    hand), and which way across the thumb lies."""

    def __init__(self, bones, side):
        by = {b.name: b for b in bones}
        hand, lower = by[f"{side}Hand"], by[f"{side}LowerArm"]
        self.side = side
        self.wrist = hand.head
        self.fore = unit(hand.head - lower.head)
        knu = {f: by[f"{side}{f}Proximal"].head for f in ("Index", "Middle", "Little")}
        xa = unit(knu["Middle"] - self.wrist)
        ya = unit(knu["Index"] - knu["Little"])
        ya = unit(ya - (ya @ xa) * xa)
        za = np.cross(xa, ya)
        if za[2] < 0:
            za = -za
        ya = np.cross(za, xa)
        self.R = np.stack([xa, ya, za], 1)
        self.thumb = float(np.sign((knu["Index"] - knu["Little"]) @ ya))
        self.vc = float(((knu["Index"] + knu["Little"]) / 2 - self.wrist) @ ya)

    def local(self, P):
        return (P - self.wrist) @ self.R


class Mitten(Part):
    """A big cartoon mitten ("knit") or oven mitt ("oven"): one paddle for the four fingers, curled a little toward
    the palm, a thumb, and a cuff over the sleeve (a flared knit cuff, or the oven mitt's quilted gauntlet with a
    hanging loop). Rigid on the hand; the cuff follows the forearm."""
    step = 0.0022
    faces = 7000

    def __init__(self, bones, side, kind, cuff_r):
        self.f = HandFrame(bones, side)
        self.side, self.kind = side, kind
        self.cuff_r = cuff_r
        oven = kind == "oven"
        self.L = 0.255 if oven else 0.240
        self.hw = 0.066 if oven else 0.064
        self.ht = 0.036 if oven else 0.041
        self.k = 1.0 if oven else 1.7
        self.cuff_len = 0.115 if oven else 0.085
        f = self.f
        self.thumb_a = v3(0.050, f.thumb * 0.040, -0.010)
        self.thumb_b = v3(0.125 if oven else 0.118, f.thumb * (0.083 if oven else 0.078), -0.026)
        self.thumb_r = (0.027, 0.024) if oven else (0.025, 0.022)
        self.loop_c = f.wrist - f.fore * (self.cuff_len - 0.004) - f.R[:, 2] * 0.0 + f.R[:, 1] * (
            -f.thumb * (cuff_r + 0.03))

    def paddle(self, q):
        u, v, w = q[:, 0], q[:, 1], q[:, 2]
        w2 = w + self.k * np.maximum(u - 0.08, 0.0) ** 2
        taper = 1 - 0.14 * (1 - sstep(u, 0.0, 0.10))
        Q = np.stack([u - (self.L / 2 + 0.008), (v - self.f.vc * 0.6) / taper, w2 - 0.002], 1)
        return superellipsoid(Q, np.zeros(3), (self.L / 2, self.hw, self.ht), 2.25)

    def field(self, P):
        f = self.f
        q = f.local(P)
        d = self.paddle(q)
        th = sd_capsule(q, self.thumb_a, self.thumb_b, *self.thumb_r)
        d = smin(d, th, 0.016)
        a = f.wrist + f.fore * 0.012
        b = f.wrist - f.fore * self.cuff_len
        if self.kind == "oven":
            cuff = sd_capped_cone(P, a, b, self.cuff_r + 0.012, self.cuff_r + 0.024)
            rim = torus(P, b + f.fore * 0.004, f.fore, self.cuff_r + 0.022, 0.006)
            cuff = smin(cuff, rim, 0.004)
            loop = torus(P, self.loop_c, f.R[:, 2], 0.017, 0.0045)
            d = smin(smin(d, cuff, 0.02), loop, 0.003)
        else:
            # Inside the sleeve: a plain knit tube.
            cuff = sd_capped_cone(P, a, b, self.cuff_r * 1.02, self.cuff_r * 0.92)
            d = smin(d, cuff, 0.02)
        return d

    def bounds(self):
        f = self.f
        pts = [f.wrist + f.R @ v3(self.L + 0.03, 0, 0), f.wrist - f.fore * (self.cuff_len + 0.02), f.wrist,
               f.wrist + f.R @ self.thumb_b, self.loop_c]
        pts = np.array(pts)
        r = self.cuff_r + 0.08
        return pts.min(0) - r, pts.max(0) + r

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        f = self.f
        q = f.local(X)
        along = (X - f.wrist) @ f.fore
        cuff = along < -0.004
        if self.kind == "oven":
            # Gingham: charcoal stripes both ways on cream, darkest where they cross.
            s = 0.0125
            a = (np.floor(q[:, 0] / s) % 2) == 0
            c = (np.floor((q[:, 1] + q[:, 2] * 0.6) / s) % 2) == 0
            k = 0.45 * a + 0.45 * c
            col = mix(CREAM * 0.97, CHARCOAL * 1.2, k)
            bind = along < -(self.cuff_len - 0.016)
            col = np.where(bind[:, None], CHARCOAL * 1.3, col)
            loop = torus(X, self.loop_c, f.R[:, 2], 0.017, 0.0045) < 0.003
            col = np.where(loop[:, None], CHARCOAL * 1.3, col)
            col = col * (1 + 0.04 * value_noise(X, 0.003, 52))[:, None]
            return np.clip(col, 0, 1), np.full(n, 0.12), np.zeros(n), self.height(X)
        col = np.tile(NAVY * 1.25, (n, 1))
        # A cream snowflake on the back of the hand.
        c2 = np.stack([q[:, 0] - 0.105, q[:, 1] - f.vc * 0.6], 1)
        back = q[:, 2] > 0.012
        ang = np.arctan2(c2[:, 1], c2[:, 0])
        rr = np.linalg.norm(c2, axis=1)
        arm = np.abs(((ang + math.pi / 6) % (math.pi / 3)) - math.pi / 6) * rr
        flake = back & (((arm < 0.0022) & (rr < 0.030)) | (np.abs(rr - 0.018) < 0.0016) & (arm < 0.007))
        col = np.where(flake[:, None], CREAM, col)
        col = np.where(cuff[:, None], NAVY * 0.9, col)
        col = col * (1 + 0.05 * value_noise(X, 0.004, 53))[:, None]
        return np.clip(col, 0, 1), np.full(n, 0.05), np.zeros(n), self.height(X)

    def height(self, X):
        f = self.f
        q = f.local(X)
        along = (X - f.wrist) @ f.fore
        if self.kind == "oven":
            # Diamond quilting.
            s = 0.034
            a = (q[:, 0] + q[:, 1]) / s
            b = (q[:, 0] - q[:, 1]) / s
            dl = np.minimum(np.abs(a - np.round(a)), np.abs(b - np.round(b))) * s
            return -0.0011 * np.exp(-(dl / 0.0018) ** 2) * (along > -(self.cuff_len - 0.016))
        # Knit: V stitches on the mitten, ribs round the cuff.
        sw, sr = 0.0052, 0.0060
        hv = (q[:, 1] / sw) % 1.0
        ph = q[:, 0] / sr + np.where(hv < 0.5, hv, 1 - hv) * 0.9
        knit = 0.00045 * np.cos(TAU * ph) * np.sin(math.pi * hv * 2) ** 2
        rel = X - f.wrist
        ring = rel - along[:, None] * f.fore
        arc = np.arctan2(ring @ f.R[:, 2], ring @ f.R[:, 1]) * (self.cuff_r + 0.015)
        rib = 0.0005 * np.cos(TAU * arc / 0.0055)
        return np.where(along < -0.004, rib, knit)

    def weights(self, V):
        f = self.f
        along = (V - f.wrist) @ f.fore
        w = sstep(along, -0.07, -0.005)
        return {f"{self.side}Hand": w, f"{self.side}LowerArm": 1 - w}


# ------------------------------------------------------------------ feet

class FootFrame:
    def __init__(self, hr, bones, W, side):
        by = {b.name: b for b in bones}
        names = [b.name for b in bones]
        sx = 1 if side == "Left" else -1
        P = hr.P[:mh.NB]
        wf = W[:mh.NB, names.index(f"{side}Foot")] + W[:mh.NB, names.index(f"{side}Toes")]
        F = P[(wf > 0.5) & (P[:, 0] * sx > 0)]
        self.side, self.sx = side, sx
        self.ankle = by[f"{side}Foot"].head
        self.ball = by[f"{side}Toes"].head
        self.lower = by[f"{side}LowerLeg"]
        self.x0, self.x1 = F[:, 0].min(), F[:, 0].max()
        self.toe_y, self.heel_y = F[:, 1].min(), F[:, 1].max()
        self.zb = F[:, 2].min()
        self.xc = 0.5 * (self.x0 + self.x1)
        self.hw = 0.5 * (self.x1 - self.x0)

    def shaft_point(self, z):
        lh, lt = self.lower.head, self.lower.tail
        return lh + (lt - lh) * ((lh[2] - z) / (lh[2] - lt[2]))

    def weights(self, V, stiff=1.0):
        w_leg = sstep(V[:, 2], self.ankle[2] + 0.005, self.ankle[2] + 0.06)
        w_toe = sstep(self.ball[1] - V[:, 1], 0.0, 0.03) * (1 - w_leg) * 0.6 * (1 - stiff * 0.7)
        return {f"{self.side}LowerLeg": w_leg, f"{self.side}Foot": (1 - w_leg) - w_toe, f"{self.side}Toes": w_toe}


class SnowBoot(Part):
    """A chunky snow boot: a big round toe and heel in quilted nylon, a navy rubber rand, a thick tread sole with a
    cream midsole stripe, laces over the instep, a plain shaft up inside the trouser leg."""
    step = 0.0026
    faces = 9000

    def __init__(self, ff, shaft_r, top_z, end_r):
        self.ff = ff
        self.shaft_r, self.top_z, self.end_r = shaft_r, top_z, end_r
        f = ff
        self.sole_t = 0.040
        zs = f.zb
        self.toe = (v3(f.xc + 0.006 * f.sx, f.toe_y + 0.055, zs + 0.062), (f.hw + 0.030, 0.088, 0.060))
        self.heel = (v3(f.xc, f.heel_y - 0.048, zs + 0.070), (f.hw + 0.024, 0.070, 0.068))
        self.a = f.ankle + v3(0, 0.004, -0.015)
        self.top = f.shaft_point(top_z)

    def upper(self, P):
        (tc, tr), (hc, hr) = self.toe, self.heel
        d = smin(sd_ellipsoid(P, tc, tr), sd_ellipsoid(P, hc, hr), 0.06)
        d = smin(d, sd_capsule(P, hc + v3(0, -0.01, 0.01), tc + v3(0, 0.03, 0.012), 0.056), 0.03)
        shaft = sd_capsule(P, self.a, self.top, max(self.end_r, 0.05), self.shaft_r)
        return smin(d, shaft, 0.04)

    def outline(self, P):
        Q = P.copy()
        Q[:, 2] = self.ff.zb + 0.045
        return self.upper(Q)

    def field(self, P):
        d = self.upper(P)
        zs = self.ff.zb
        sole = smax(self.outline(P) - 0.010, np.abs(P[:, 2] - (self.sole_t / 2)) - self.sole_t / 2, 0.008)
        d = smin(d, sole, 0.01)
        return smax(d, -P[:, 2], 0.002)

    def bounds(self):
        f = self.ff
        lo = np.array([f.x0 - 0.09, f.toe_y - 0.09, -0.01])
        hi = np.array([f.x1 + 0.09, f.heel_y + 0.09, self.top_z + 0.06])
        r = max(self.shaft_r, self.end_r) + 0.07
        for c in (f.ankle, self.top):
            lo = np.minimum(lo, c - r)
            hi = np.maximum(hi, c + r)
        lo[2] = -0.01
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        f = self.ff
        col = np.tile(team, (n, 1))
        sm = np.full(n, 0.55)
        z = X[:, 2]
        sole = z < self.sole_t - 0.004
        mid = (z >= self.sole_t - 0.016) & (z < self.sole_t - 0.004)
        rand = (z >= self.sole_t - 0.004) & (z < self.sole_t + 0.030)
        col = np.where(rand[:, None], NAVY, col)
        sm = np.where(rand, 0.35, sm)
        col = np.where(sole[:, None], CHARCOAL, col)
        col = np.where(mid[:, None], CREAM, col)
        sm = np.where(sole, 0.25, sm)
        # Quilting rows on the nylon, darker in the creases.
        q = (z - self.sole_t) / 0.032
        p = row_profile(q, 0.15)
        nylon = ~(sole | rand)
        col = np.where(nylon[:, None], col * (0.72 + 0.28 * sstep(p, 0, 0.4))[:, None], col)
        # Laces over the instep: cream criss-cross.
        rel = X - v3(f.xc, 0, 0)
        front = (X[:, 1] < f.ankle[1] - 0.02) & (X[:, 1] > f.toe_y + 0.06) & (z > self.sole_t + 0.04)
        zig = np.abs(np.abs(((X[:, 1] / 0.022) % 2.0) - 1.0) * 0.032 - 0.016 - rel[:, 0] * f.sx) < 0.0035
        lace = front & zig & (np.abs(rel[:, 0]) < 0.022)
        col = np.where(lace[:, None], CREAM, col)
        # Snow caught on the toe and the sole's edge.
        snow = (value_noise(X, 0.004, 61) > 0.62) & (z < 0.085) & (z > self.sole_t) & (X[:, 1] < f.toe_y + 0.06)
        col = np.where(snow[:, None], np.array([0.96, 0.97, 1.0]), col)
        sm = np.where(snow, 0.6, sm)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        z = X[:, 2]
        sole = z < self.sole_t - 0.016
        tread = -0.0018 * (np.abs(np.sin(X[:, 1] / 0.0045)) < 0.35)
        q = (z - self.sole_t) / 0.032
        d = np.abs(q - np.round(q)) * 0.032
        seam = -0.0010 * np.exp(-(d / 0.0018) ** 2) * (z > self.sole_t + 0.030)
        return np.where(sole, tread, seam)

    def weights(self, V):
        return self.ff.weights(V)


class RainBoot(Part):
    """A glossy rubber rain boot, a size too big: a round toe, a heel block, a thick tread sole, a shaft to below the
    knee with a rolled lip and a pull tab at the back."""
    step = 0.0026
    faces = 9000

    def __init__(self, ff, shaft_r, top_z):
        self.ff = ff
        f = ff
        self.shaft_r, self.top_z = shaft_r, top_z
        zs = f.zb
        self.toe = (v3(f.xc + 0.004 * f.sx, f.toe_y + 0.052, zs + 0.050), (f.hw + 0.024, 0.084, 0.052))
        self.heel = (v3(f.xc, f.heel_y - 0.046, zs + 0.060), (f.hw + 0.018, 0.064, 0.064))
        self.a = f.ankle + v3(0, 0.006, -0.02)
        self.top = f.shaft_point(top_z)
        self.sole_t = 0.030
        ax = unit(self.top - self.a)
        self.tab = (self.top + v3(0, shaft_r + 0.004, -0.010), ax)

    def upper(self, P):
        (tc, tr), (hc, hr) = self.toe, self.heel
        d = smin(sd_ellipsoid(P, tc, tr), sd_ellipsoid(P, hc, hr), 0.05)
        d = smin(d, sd_capsule(P, hc + v3(0, -0.01, 0.0), tc + v3(0, 0.03, 0.006), 0.050), 0.03)
        shaft = sd_capped_cone(P, self.a, self.top, self.shaft_r - 0.006, self.shaft_r + 0.006)
        return smin(d, shaft, 0.035)

    def field(self, P):
        d = self.upper(P)
        lip = torus(P, self.top - unit(self.top - self.a) * 0.004, unit(self.top - self.a), self.shaft_r + 0.004, 0.007)
        d = smin(d, lip, 0.004)
        Q = P.copy()
        Q[:, 2] = self.ff.zb + 0.04
        sole = smax(self.upper(Q) - 0.008, np.abs(P[:, 2] - self.sole_t / 2) - self.sole_t / 2, 0.006)
        d = smin(d, sole, 0.008)
        c, ax = self.tab
        tab = sd_box(P, c + v3(0, 0.004, 0.012), np.array([0.014, 0.004, 0.022]), rounding=0.003)
        d = smin(d, tab, 0.004)
        return smax(d, -P[:, 2], 0.002)

    def bounds(self):
        f = self.ff
        lo = np.array([f.x0 - 0.09, f.toe_y - 0.09, -0.01])
        hi = np.array([f.x1 + 0.09, f.heel_y + 0.09, self.top_z + 0.06])
        r = self.shaft_r + 0.06
        for c in (f.ankle, self.top):
            lo = np.minimum(lo, c - r)
            hi = np.maximum(hi, c + r)
        lo[2] = -0.01
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(SUN, (n, 1)) * (1 + 0.03 * value_noise(X, 0.02, 71))[:, None]
        sm = np.full(n, 0.80)
        z = X[:, 2]
        sole = z < self.sole_t
        col = np.where(sole[:, None], CHARCOAL * 1.1, col)
        sm = np.where(sole, 0.3, sm)
        c, ax = self.tab
        tab = norm(X - (c + v3(0, 0.004, 0.012))) < 0.030
        col = np.where((tab & (X[:, 1] > c[1] - 0.002))[:, None], CHARCOAL * 1.2, col)
        # Scuffs and mud low on the boot.
        mud = (z < 0.07) & (value_noise(X, 0.01, 72) + (0.07 - z) * 8 > 0.55) & ~sole
        col = np.where(mud[:, None], col * 0.55 + np.array([0.20, 0.15, 0.09]) * 0.45, col)
        sm = np.where(mud, 0.4, sm)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        z = X[:, 2]
        tread = -0.0020 * (np.abs(np.sin((X[:, 1] + 0.3 * np.abs(X[:, 0])) / 0.005)) < 0.40)
        return np.where(z < self.sole_t - 0.006, tread, 0.00006 * value_noise(X, 0.01, 73))

    def weights(self, V):
        return self.ff.weights(V)


# ------------------------------------------------------------------ the robot: boxes

def box_local(P, c):
    return P - np.asarray(c)


class CardboardBox(Part):
    """A cardboard box costume piece: walls of corrugated board (wall thick), dented a little, with round holes
    cut through it. Painted or bare kraft, with worn edges, tape and markings (subclasses)."""
    step = 0.0024
    smooth = 1
    wall = 0.007

    def holes(self, P):
        return np.full(len(P), 1.0)

    def extra(self, P):
        return None

    def shell(self, P):
        h = self.half
        outer = sd_box(P, self.c, h, rounding=0.006)
        outer = outer + 0.0016 * fbm(P, 0.12, self.seed) + sum(
            0.004 * np.exp(-(norm(P - dc) / dr) ** 2) for dc, dr in self.dents)
        ih = h - self.wall
        ic = self.c.copy()
        if self.open_bottom:
            ic[2] -= 0.05
            ih = ih + v3(0, 0, 0.05)
        inner = sd_box(P, ic, ih, rounding=0.002)
        return smax(outer, -inner, 0.0015)

    def field(self, P):
        d = smax(self.shell(P), -self.holes(P), 0.0015)
        e = self.extra(P)
        return d if e is None else smin(d, e, 0.003)

    def bounds(self):
        return self.c - self.half - 0.03, self.c + self.half + 0.03

    def faces_of(self, X, N):
        """Per point: which face of the box it's on (0 +x, 1 -x, 2 +y, 3 -y, 4 +z, 5 -z), whether it's on the outside
        (its normal points out of that face: dents don't count as inside), and its distance to the nearest outer
        edge."""
        q = (X - self.c) / self.half
        k = np.argmax(np.abs(q), 1)
        sgn = np.take_along_axis(q, k[:, None], 1)[:, 0] > 0
        face = k * 2 + (~sgn)
        rel = np.abs(X - self.c)
        out = sd_box(X, self.c, self.half - self.wall * 0.8) > 0
        if N is not None:
            n_out = np.take_along_axis(N, k[:, None], 1)[:, 0] * np.where(sgn, 1.0, -1.0)
            out &= n_out > 0.2
        # Distance to the nearest edge: the second-largest gap to a face.
        gaps = np.sort(self.half - rel, 1)
        return face, out, gaps[:, 1]

    def cut_edge(self, X, N):
        """Points on the cut edges (the hole rims, the open bottom): (mask, depth through the wall 0..1)."""
        h = self.half
        rel = np.abs(X - self.c)
        gap = h - rel
        face, out, edge = self.faces_of(X, N)
        k = face // 2
        n_face = np.zeros((len(X), 3))
        n_face[np.arange(len(X)), k] = 1.0
        across = np.abs((N * n_face).sum(1)) < 0.6
        rim = (np.abs(self.holes(X)) < 0.003) & across
        bottom = (X[:, 2] < self.c[2] - h[2] + 0.004) & self.open_bottom & (N[:, 2] < -0.6)
        wall_gap = np.where(bottom, np.minimum(gap[:, 0], gap[:, 1]), np.take_along_axis(gap, k[:, None], 1)[:, 0])
        return rim | bottom, np.clip(wall_gap / self.wall, 0, 1)

    def corrugation(self, X, depth, along):
        """The board's cut edge: two liners and the wavy flute between them."""
        flute = 0.5 + 0.36 * np.sin(TAU * along / 0.0072)
        line = (np.abs(depth - flute) < 0.09) | (depth < 0.12) | (depth > 0.88)
        return np.where(line[:, None], KRAFT_DARK, KRAFT * 1.08)

    def weights(self, V):
        return {self.bone: np.ones(len(V))}


class BodyBox(CardboardBox):
    """The robot's body: a box from the hips to the shoulders, the arms out through round holes in the sides (centred
    on the shoulder joints, big enough for the arms to swing about 40 degrees either way), the neck through the top,
    the legs out of the open bottom. Painted in the team colour over the kraft (worn through at the edges), a dark
    control panel on the front, duct tape, "this way up" arrows on the sides and the player's number on the back."""
    faces = 16000

    def __init__(self, hr, bones, W, st, number=1):
        by = {b.name: b for b in bones}
        P = hr.P[:mh.NB]
        sh = by["LeftUpperArm"].head
        self.pivot = sh
        hips = by["Hips"].head
        torso = P[(P[:, 2] > hips[2] - 0.05) & (P[:, 2] < sh[2]) & (np.abs(P[:, 0]) < abs(sh[0]))]
        y0, y1 = torso[:, 1].min() - 0.048, torso[:, 1].max() + 0.045
        hw = abs(sh[0]) + 0.010
        z0, z1 = hips[2] - 0.078, sh[2] + 0.074
        self.c = v3(0.0, 0.5 * (y0 + y1), 0.5 * (z0 + z1))
        self.half = v3(hw, 0.5 * (y1 - y0), 0.5 * (z1 - z0))
        self.open_bottom = True
        self.hole_c = [v3(sx * hw, sh[1], sh[2] - 0.012) for sx in (1, -1)]
        self.hole_r = 0.080
        neck = by["Neck"].head
        self.neck_c = v3(0.0, neck[1] - 0.004, z1)
        self.neck_r = 0.070
        self.panel_c = v3(0.0, y0 - 0.016, self.c[2] + 0.055)
        self.panel_h = v3(0.118, 0.018, 0.078)
        self.seed = 81
        self.dents = [(v3(hw * 0.55, y0, self.c[2] - 0.16), 0.05), (v3(-hw, y1 * 0.3, self.c[2] - 0.05), 0.06),
                      (v3(-hw * 0.4, y1, z1 - 0.12), 0.05)]
        self.bone = "UpperChest"
        self.number = number

    def holes(self, P):
        d = np.full(len(P), 1.0)
        for hc in self.hole_c:
            d = np.minimum(d, sd_cylinder(P, hc - v3(0.05, 0, 0), hc + v3(0.05, 0, 0), self.hole_r))
        d = np.minimum(d, sd_cylinder(P, self.neck_c - v3(0, 0, 0.05), self.neck_c + v3(0, 0, 0.05), self.neck_r))
        return d

    def extra(self, P):
        return sd_box(P, self.panel_c, self.panel_h, rounding=0.004)

    def bounds(self):
        lo, hi = super().bounds()
        lo[1] = min(lo[1], self.panel_c[1] - self.panel_h[1] - 0.02)
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        h = self.half
        rel = X - self.c
        face, out, edge = self.faces_of(X, N)
        # Paint, brushed on: streaks along the board.
        streak = value_noise(X * np.array([1.0, 1.0, 0.08]), 0.004, 82)
        col = np.tile(team, (n, 1)) * (1 + 0.05 * streak + 0.03 * fbm(X, 0.05, 83))[:, None]
        sm = 0.30 + 0.06 * streak
        # Worn through to the kraft at the edges and corners.
        wear_ = edge + 0.004 * fbm(X, 0.01, 84) < 0.0045
        col = np.where(wear_[:, None], KRAFT * (0.95 + 0.1 * value_noise(X, 0.003, 85))[:, None], col)
        sm = np.where(wear_, 0.12, sm)
        # Inside: bare, in shadow.
        col = np.where((~out)[:, None], KRAFT_DARK * 0.8, col)
        sm = np.where(~out, 0.1, sm)
        # Cut edges: corrugation.
        cut, depth = self.cut_edge(X, N)
        along = np.where(np.abs(rel[:, 0]) > h[0] - self.wall * 1.5, X[:, 1] + X[:, 2], X[:, 0] + X[:, 1])
        col = np.where(cut[:, None], self.corrugation(X, depth, along), col)
        sm = np.where(cut, 0.08, sm)
        # The control panel: dark grey, with drawn dials and lights.
        pr = X - self.panel_c
        panel = (np.abs(pr[:, 0]) < self.panel_h[0] + 0.001) & (np.abs(pr[:, 2]) < self.panel_h[2] + 0.001) & (
            X[:, 1] < self.c[1] - h[1] + 0.002)
        col = np.where(panel[:, None], CHARCOAL * 1.6, col)
        sm = np.where(panel, 0.35, sm)
        p2 = np.stack([pr[:, 0], pr[:, 2]], 1)
        front_panel = panel & (pr[:, 1] < -self.panel_h[1] + 0.003)
        dial_c = np.array([0.072, -0.020])
        ring = np.abs(np.linalg.norm(p2 - dial_c, axis=1) - 0.026) < 0.0018
        ticks = (np.abs(np.linalg.norm(p2 - dial_c, axis=1) - 0.020) < 0.004) & (
            np.abs(((np.arctan2(p2[:, 1] - dial_c[1], p2[:, 0] - dial_c[0]) / (math.pi / 6)) % 1) - 0.5) > 0.38)
        needle = sd_seg2(p2, dial_c, dial_c + 0.019 * np.array([math.cos(1.2), math.sin(1.2)])) < 0.0018
        meter = np.zeros(n, dtype=bool)
        for k in range(5):
            bx = -0.090 + k * 0.016
            meter |= (np.abs(p2[:, 0] - bx) < 0.0055) & (p2[:, 1] > -0.060) & (p2[:, 1] < -0.060 + 0.010 + k * 0.006)
        lights = np.zeros(n, dtype=bool)
        lc = []
        for k, cc in enumerate(((0.92, 0.18, 0.14), (0.99, 0.80, 0.12), (0.20, 0.82, 0.35))):
            c2 = np.array([0.040 + k * 0.016, 0.052])
            on = np.linalg.norm(p2 - c2, axis=1) < 0.0052
            lc.append((on, cc))
        art = front_panel & (ring | ticks | needle)
        col = np.where(art[:, None], np.array([0.92, 0.92, 0.88]), col)
        col = np.where((front_panel & meter)[:, None], np.array([0.30, 0.85, 0.40]), col)
        for on, cc in lc:
            col = np.where((front_panel & on)[:, None], np.array(cc), col)
        # Duct tape: up the front-left corner, over the top seam, a patch on the back.
        tape = np.zeros(n, dtype=bool)
        cx = self.c[0] + h[0]
        cy = self.c[1] - h[1]
        corner = (np.hypot(np.maximum(X[:, 0] - (cx - 0.025), 0), np.maximum(cy + 0.025 - X[:, 1], 0)) > 0) & (
            X[:, 0] > cx - 0.026) & (X[:, 1] < cy + 0.026) & (X[:, 2] < self.c[2] - h[2] + 0.20 + 0.006 * np.sin(
                X[:, 0] * 900))
        tape |= corner & out
        top = (face == 4) & (np.abs(X[:, 0]) < 0.024) & (np.linalg.norm(X[:, :2] - self.neck_c[:2], axis=1) >
                                                           self.neck_r + 0.012)
        tape |= top & out
        wrap = (np.abs(X[:, 0]) < 0.024) & (X[:, 2] > self.c[2] + h[2] - 0.05) & (face != 4) & out & (
            (face == 2) | (face == 3)) & ~panel
        tape |= wrap
        back = (face == 2) & out & (np.abs(X[:, 0] + 0.12) < 0.06) & (np.abs(X[:, 2] - (self.c[2] - 0.20)) < 0.022)
        tape |= back
        col = np.where(tape[:, None], TAPE * (1 + 0.04 * value_noise(X, 0.002, 86))[:, None], col)
        sm = np.where(tape, 0.55, sm)
        me = np.where(tape, 0.35, 0.0)
        # "This way up" arrows on both sides, stamped in black.
        side = ((face == 0) | (face == 1)) & out
        s2 = np.stack([rel[:, 1] / 1.0, rel[:, 2] - 0.06], 1)
        arrows = np.zeros(n, dtype=bool)
        for ax_ in (-0.032, 0.032):
            stem = (np.abs(s2[:, 0] - ax_) < 0.0055) & (s2[:, 1] > -0.04) & (s2[:, 1] < 0.03)
            head = (s2[:, 1] >= 0.02) & (s2[:, 1] < 0.055) & (np.abs(s2[:, 0] - ax_) < (0.055 - s2[:, 1]) * 0.75)
            arrows |= stem | head
        arrows |= (np.abs(s2[:, 1] + 0.052) < 0.0055) & (np.abs(s2[:, 0]) < 0.058)
        ink = side & arrows & (value_noise(X, 0.004, 87) > -0.55)
        col = np.where(ink[:, None], INK * 1.5, col)
        # The player's number, painted big on the back.
        backf = (face == 2) & out
        b2 = np.stack([-rel[:, 0], rel[:, 2] + 0.02], 1)
        num = stencil_digit(b2, self.number, 0.26) & backf
        num &= value_noise(X, 0.004, 88) > -0.8
        col = np.where(num[:, None], CREAM, col)
        return np.clip(col, 0, 1), np.clip(sm, 0, 1), me, self.height(X)

    def height(self, X):
        face, out, edge = self.faces_of(X, None)
        h = 0.00025 * value_noise(X * np.array([1.0, 1.0, 0.08]), 0.004, 82)
        # The board's flutes show faintly through the liner (vertical ribs).
        rel = X - self.c
        along = np.where((face == 0) | (face == 1), X[:, 1], X[:, 0])
        h += 0.00012 * np.cos(TAU * along / 0.0072) * ((face < 4) & out)
        # The top flaps' seam.
        h -= 0.0008 * np.exp(-(X[:, 0] / 0.0012) ** 2) * (face == 4)
        return h


def stencil_digit(p, digit, size):
    """A painted digit (1-9) at points p (n x 2, centred, metres; x right, y up), size = its height."""
    s = size
    w = 0.60 * s
    t = 0.20 * s
    segs = {"a": ((-w / 2, s / 2), (w / 2, s / 2)), "b": ((w / 2, s / 2), (w / 2, 0)), "c": ((w / 2, 0), (w / 2, -s / 2)),
            "d": ((-w / 2, -s / 2), (w / 2, -s / 2)), "e": ((-w / 2, 0), (-w / 2, -s / 2)),
            "f": ((-w / 2, s / 2), (-w / 2, 0)), "g": ((-w / 2, 0), (w / 2, 0))}
    use = {1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg"}
    d = np.full(len(p), 1.0)
    strokes = [segs[k] for k in use.get(digit, "bc")]
    if digit == 1:
        strokes = [((0, s / 2), (0, -s / 2)), ((0, s / 2), (-0.42 * w, s / 2 - 0.30 * s)),
                   ((-0.40 * w, -s / 2), (0.40 * w, -s / 2))]
    for a, b in strokes:
        d = np.minimum(d, sd_seg2(p, a, b))
    # No stencil bridges: at game distances they broke the strokes into stubs and the digits stopped reading.
    return d < t / 2


class HeadBox(CardboardBox):
    """The robot's head: a bare kraft box well clear of the head, its top flaps folded up and out like ears, a neck
    hole in the bottom, masking tape over the top seam, bolts drawn on the sides and a face drawn in marker on the
    front (eyes in white paint marker, cheeks in pink)."""
    faces = 12000

    def __init__(self, H, st, expression="happy"):
        self.H = H
        hw = 0.172
        y0, y1 = H.front - 0.036, H.back + 0.066
        z0 = H.men[2] - 0.016
        z1 = z0 + 0.335
        self.c = v3(0.0, 0.5 * (y0 + y1), 0.5 * (z0 + z1))
        self.half = v3(hw, 0.5 * (y1 - y0), 0.5 * (z1 - z0))
        self.open_bottom = False
        self.neck_c = v3(0.0, H.neck[1] - 0.02, z0)
        self.neck_r = 0.060
        self.seed = 91
        self.dents = [(v3(hw, self.c[1] + 0.05, z1 - 0.06), 0.04), (v3(-hw * 0.5, y0, z1 - 0.03), 0.035)]
        self.bone = "Head"
        self.expression = expression
        # Top flaps, hinged on the left and right top edges, folded up and out.
        self.flaps = []
        for sx in (1, -1):
            hinge = v3(sx * hw, self.c[1], z1)
            ang = math.radians(28)
            up = v3(sx * math.sin(ang), 0, math.cos(ang))
            self.flaps.append((hinge, up, sx))

    def holes(self, P):
        return sd_cylinder(P, self.neck_c - v3(0, 0, 0.04), self.neck_c + v3(0, 0, 0.04), self.neck_r)

    def extra(self, P):
        d = np.full(len(P), 1.0)
        for hinge, up, sx in self.flaps:
            side = np.cross(up, v3(0, 1.0, 0))
            Rf = np.stack([side, v3(0, 1.0, 0), up], 1)
            c = hinge + up * 0.058 - side * 0.0
            d = np.minimum(d, sd_box(P, c, np.array([0.0035, self.half[1] - 0.004, 0.058]), R=Rf, rounding=0.0025))
        return d

    def bounds(self):
        lo, hi = super().bounds()
        lo[0] -= 0.05
        hi[0] += 0.05
        hi[2] += 0.12
        return lo, hi

    def face2(self, X):
        """Points on the front as drawing coordinates (metres; x toward the character's left as seen from the front,
        y up), from the box's centre."""
        return np.stack([X[:, 0] - self.c[0], X[:, 2] - (self.c[2] + 0.005)], 1)

    def paint(self, X, N, team):
        n = len(X)
        rel = X - self.c
        face, out, edge = self.faces_of(X, N)
        fib = value_noise(X * np.array([1.0, 0.15, 1.0]), 0.003, 92)
        col = np.tile(KRAFT, (n, 1)) * (1 + 0.04 * fib + 0.05 * fbm(X, 0.06, 93))[:, None]
        sm = np.full(n, 0.10)
        # Handled edges a little darker.
        col = np.where((edge < 0.006)[:, None], col * 0.9, col)
        col = np.where((~out)[:, None], KRAFT_DARK * 0.8, col)
        cut, depth = self.cut_edge(X, N)
        col = np.where(cut[:, None], self.corrugation(X, depth, X[:, 0] + X[:, 1]), col)
        # Flaps: the inner side lighter (unprinted board).
        on_flap = X[:, 2] > self.c[2] + self.half[2] + 0.004
        col = np.where(on_flap[:, None], KRAFT * (1.05 + 0.04 * fib)[:, None], col)
        # Masking tape along the top seam.
        tape = (np.abs(X[:, 0]) < 0.024) & (face == 4) & out
        tape |= (np.abs(X[:, 0]) < 0.024) & ((face == 2) | (face == 3)) & out & (rel[:, 2] > self.half[2] - 0.045)
        col = np.where(tape[:, None], np.array([0.88, 0.80, 0.60]) * (1 + 0.03 * fib)[:, None], col)
        sm = np.where(tape, 0.3, sm)
        # Bolts drawn on the sides.
        side = ((face == 0) | (face == 1)) & out
        s2 = np.stack([rel[:, 1], rel[:, 2] + 0.01], 1)
        rr = np.linalg.norm(s2, axis=1)
        bolt = side & ((np.abs(rr - 0.026) < 0.0022) | ((rr < 0.018) & ((np.abs(s2[:, 0]) < 0.0022) |
                                                                          (np.abs(s2[:, 1]) < 0.0022))))
        col = np.where(bolt[:, None], INK, col)
        # The face.
        front = (face == 3) & out
        fcol, fa = marker_face(self.face2(X), self.expression)
        col = np.where(front[:, None], mix(col, fcol, fa), col)
        sm = np.where(front & (fa > 0.5), 0.28, sm)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        face, out, edge = self.faces_of(X, None)
        along = np.where((face == 0) | (face == 1), X[:, 1], X[:, 0])
        return 0.00012 * np.cos(TAU * along / 0.0072) * ((face < 4) & out) + 0.0002 * value_noise(
            X * np.array([1.0, 0.15, 1.0]), 0.003, 92)


def marker_face(p, expr):
    """A face drawn in marker on cardboard, at drawing points p (n x 2, metres from the box front's centre, x to the
    viewer's right, y up): (colour n x 3, coverage 0..1)."""
    n = len(p)
    jit = 0.0012 * np.stack([np.sin(p[:, 1] * 180 + 1.3), np.sin(p[:, 0] * 170 + 0.4)], 1)
    q = p + jit
    w = 0.0042                                     # marker stroke half-width
    cov = np.zeros(n)
    col = np.tile(INK, (n, 1))
    eyes = [np.array([-0.070, 0.035]), np.array([0.070, 0.035])]
    er = {"surprised": 0.046, "sleepy": 0.040}.get(expr, 0.042)
    white = np.zeros(n)
    stroke = np.zeros(n)
    pupil = np.zeros(n)
    shine = np.zeros(n)
    for k, ec in enumerate(eyes):
        sx = -1 if k == 0 else 1
        d = np.linalg.norm(q - ec, axis=1) - er
        inside = soft(d, 0.0008)
        lid = np.ones(n)
        if expr == "determined":
            lid = soft((q[:, 1] - ec[1]) - (0.016 + 0.45 * sx * (q[:, 0] - ec[0])), 0.0008)
        elif expr == "sleepy":
            lid = soft((q[:, 1] - ec[1]) - 0.004, 0.0008)
        if expr == "happy":
            d_arc = sd_arc2(q, ec + np.array([0, -0.012]), 0.034, math.radians(25), math.radians(155))
            stroke = np.maximum(stroke, soft(d_arc - w * 1.3, 0.0008))
            continue
        white = np.maximum(white, inside * lid)
        rim = soft(np.abs(d) - w, 0.0008) * lid
        if expr in ("determined", "sleepy"):
            lid_line = (q[:, 1] - ec[1]) - ((0.016 + 0.45 * sx * (q[:, 0] - ec[0])) if expr == "determined" else 0.004)
            rim = np.maximum(rim, soft(np.abs(lid_line) - w, 0.0008) * inside)
        stroke = np.maximum(stroke, rim)
        pr = {"surprised": 0.011}.get(expr, 0.017)
        look = np.array([sx * -0.004, -0.004 if expr != "sleepy" else -0.016])
        pd = np.linalg.norm(q - (ec + look), axis=1) - pr
        pupil = np.maximum(pupil, soft(pd, 0.0008) * inside * lid)
        sd = np.linalg.norm(q - (ec + look + np.array([0.006, 0.007])), axis=1) - 0.0045
        shine = np.maximum(shine, soft(sd, 0.0006) * inside * lid)
    # Brows.
    for k, ec in enumerate(eyes):
        sx = -1 if k == 0 else 1
        tilt = {"determined": -0.022, "surprised": 0.010, "sleepy": 0.0}.get(expr, 0.006)
        a = ec + np.array([-0.030 * sx * -1, 0.066 + (0.010 if expr == "surprised" else 0)])
        b = ec + np.array([0.030 * sx * -1, 0.066 + (0.010 if expr == "surprised" else 0)])
        inner_end = a if abs(a[0]) < abs(b[0]) else b
        outer_end = b if inner_end is a else a
        inner_end = inner_end + np.array([0, tilt])
        stroke = np.maximum(stroke, soft(sd_seg2(q, inner_end, outer_end) - w * 1.25, 0.0008))
    # Mouth.
    m0 = np.array([0.0, -0.070])
    mouth = np.zeros(n)
    tongue = np.zeros(n)
    teeth = np.zeros(n)
    if expr == "surprised":
        d = sd_ellipse2(q, m0 + np.array([0, -0.004]), 0.024, 0.030)
        mouth = soft(d, 0.0008)
        stroke = np.maximum(stroke, soft(np.abs(d) - w, 0.0008))
    elif expr == "sleepy":
        stroke = np.maximum(stroke, soft(sd_arc2(q, m0 + np.array([0, 0.03]), 0.034, math.radians(240),
                                                 math.radians(300)) - w, 0.0008))
    elif expr == "determined":
        d = np.maximum(np.abs(q[:, 0] - m0[0]) - 0.050, np.abs(q[:, 1] - m0[1]) - 0.014)
        mouth = soft(d, 0.0008)
        stroke = np.maximum(stroke, soft(np.abs(d) - w, 0.0008))
        teeth = mouth * soft(np.abs(((q[:, 0] - m0[0]) / 0.020 + 0.5) % 1.0 - 0.5) * 0.020 - 0.0018, 0.0006)
        teeth = np.maximum(teeth, mouth * soft(np.abs(q[:, 1] - m0[1]) - 0.0018, 0.0006))
    else:
        # A wide grin: a straight top, a round bottom, a tongue.
        d = np.maximum(sd_ellipse2(q, m0 + np.array([0, 0.012]), 0.070, 0.052), q[:, 1] - (m0[1] + 0.012))
        mouth = soft(d, 0.0008)
        stroke = np.maximum(stroke, soft(np.abs(d) - w, 0.0008))
        tongue = mouth * soft(sd_ellipse2(q, m0 + np.array([0.010, -0.040]), 0.034, 0.022), 0.0008)
        teeth = mouth * soft((m0[1] + 0.012 - 0.012) - q[:, 1], 0.0008) * 0
    # Cheeks: pink scribbled circles.
    cheek = np.zeros(n)
    if expr != "determined":
        for ec in eyes:
            cc = ec + np.array([np.sign(ec[0]) * 0.030, -0.068])
            r = np.linalg.norm(q - cc, axis=1)
            scrib = (np.sin(q[:, 0] * 700 + q[:, 1] * 500) > -0.2)
            cheek = np.maximum(cheek, soft(r - 0.022, 0.003) * scrib * 0.8)
    colw = np.array([0.97, 0.96, 0.93])
    out = np.tile(INK, (n, 1))
    cov = np.zeros(n)
    out = mix(out, np.array([0.95, 0.45, 0.55]), cheek)
    cov = np.maximum(cov, cheek * 0.85)
    out = np.where((white > 0.5)[:, None], colw, out)
    cov = np.maximum(cov, white)
    out = np.where((mouth > 0.5)[:, None], np.array([0.30, 0.05, 0.08]), out)
    cov = np.maximum(cov, mouth)
    out = np.where((tongue > 0.5)[:, None], np.array([0.95, 0.42, 0.50]), out)
    out = np.where((teeth > 0.5)[:, None], colw, out)
    out = np.where((pupil > 0.5)[:, None], INK, out)
    out = np.where((shine > 0.5)[:, None], colw, out)
    out = np.where((stroke > 0.5)[:, None], INK, out)
    cov = np.maximum(cov, np.maximum(stroke, pupil))
    return out, np.clip(cov, 0, 1)


class Antenna(Part):
    """A spring antenna on the head box: a bottle cap for a base, a coiled wire, a ball on top."""
    step = 0.0008
    faces = 6000
    smooth = 2

    def __init__(self, head):
        self.base = v3(0.03, head.c[1] - 0.03, head.c[2] + head.half[2])
        self.coil_r, self.pitch, self.wire = 0.0085, 0.0095, 0.0016
        self.h = 0.10
        self.ball_c = self.base + v3(0, 0, self.h + 0.024)
        self.ball_r = 0.022

    def field(self, P):
        rel = P - self.base
        z = rel[:, 2]
        rho = np.hypot(rel[:, 0], rel[:, 1])
        phi = np.arctan2(rel[:, 1], rel[:, 0])
        z0 = self.pitch * phi / TAU
        k = np.round((z - z0) / self.pitch)
        dz = z - (z0 + k * self.pitch)
        coil = np.hypot(rho - self.coil_r, dz * 0.96) - self.wire
        coil = smax(coil, np.maximum(-z + 0.004, z - self.h - 0.004), 0.001)
        cap = sd_cylinder(P, self.base - v3(0, 0, 0.004), self.base + v3(0, 0, 0.006), 0.0145)
        ball = norm(P - self.ball_c) - self.ball_r
        stem = sd_capsule(P, self.base + v3(0, 0, self.h - 0.004), self.ball_c, 0.0022)
        return np.minimum(np.minimum(np.minimum(coil, cap), ball), stem)

    def bounds(self):
        return self.base - v3(0.03, 0.03, 0.01), self.ball_c + v3(0.03, 0.03, self.ball_r + 0.01)

    def paint(self, X, N, team):
        n = len(X)
        rel = X - self.base
        ball = norm(X - self.ball_c) < self.ball_r + 0.002
        cap = rel[:, 2] < 0.0075
        col = np.tile(FOIL * 0.9, (n, 1))
        me = np.ones(n)
        sm = np.full(n, 0.75)
        col = np.where(ball[:, None], SUN, col)
        col = np.where(cap[:, None], np.array([0.85, 0.16, 0.14]), col)
        me = np.where(ball | cap, 0.0, me)
        sm = np.where(ball, 0.6, sm)
        sm = np.where(cap, 0.55, sm)
        return col, sm, me, np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Caps(Part):
    """Bottle caps glued on the control panel as buttons, and a jar lid as a big knob."""
    step = 0.0009
    faces = 5000
    smooth = 1
    COLOURS = [(0.88, 0.14, 0.12), (0.99, 0.80, 0.12), (0.14, 0.42, 0.86), (0.93, 0.93, 0.90)]

    def __init__(self, box):
        pc, ph = box.panel_c, box.panel_h
        y = pc[1] - ph[1]
        self.caps = [(v3(pc[0] - 0.075 + k * 0.034, y, pc[2] + 0.034), 0.0145, 0.0075, k) for k in range(3)]
        self.caps.append((v3(pc[0] - 0.045, y, pc[2] - 0.024), 0.024, 0.010, 3))

    def field(self, P):
        d = np.full(len(P), 1.0)
        for c, r, h, _ in self.caps:
            body = sd_cylinder(P, c + v3(0, 0.002, 0), c - v3(0, h, 0), r)
            top = sd_cylinder(P, c - v3(0, h - 0.0008, 0), c - v3(0, h + 0.002, 0), r - 0.0025)
            d = np.minimum(d, smax(body, -top, 0.0006))
        return d

    def bounds(self):
        pts = np.array([c for c, *_ in self.caps])
        return pts.min(0) - 0.04, pts.max(0) + 0.04

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(np.array([0.5, 0.5, 0.5]), (n, 1))
        best = np.full(n, np.inf)
        for c, r, h, k in self.caps:
            d = norm(X - (c - v3(0, h / 2, 0)))
            pick = d < best
            best = np.where(pick, d, best)
            col = np.where(pick[:, None], np.array(self.COLOURS[k]), col)
        return col, np.full(n, 0.7), np.full(n, 0.6), self.height(X)

    def height(self, X):
        h = np.zeros(len(X))
        for c, r, hh, k in self.caps:
            rel = X - c
            ang = np.arctan2(rel[:, 2], rel[:, 0])
            rr = np.hypot(rel[:, 0], rel[:, 2])
            h += -0.0005 * (np.sin(ang * 24) > 0) * (np.abs(rr - r) < 0.0015)
        return h

    def weights(self, V):
        return {"UpperChest": np.ones(len(V))}


# ------------------------------------------------------------------ the robot: foil ducts (meshes, not fields)

class Duct:
    """A foil dryer duct along a chain of points: rings of vertices round a smoothed path, bulging between the turns
    of its helical wire. Not a field: mesh() gives the vertices and quads directly."""
    is_mesh = True

    def __init__(self, pts, radii, bones, pitch=0.021, around=28, per_pitch=7, amp=0.0042, blend=0.035, seed=0):
        self.pts = [np.asarray(p, dtype=np.float64) for p in pts]
        self.radii = radii
        self.bones = bones                # [(bone name, arc length where it starts)]
        self.pitch, self.around, self.per_pitch, self.amp, self.blend = pitch, around, per_pitch, amp, blend
        self.seed = seed

    def path(self):
        """Points along the joints' polyline, every pitch / per_pitch, its corners rounded."""
        seg = [np.linalg.norm(b - a) for a, b in zip(self.pts[:-1], self.pts[1:])]
        L = float(sum(seg))
        n = max(2, int(L / (self.pitch / self.per_pitch)) + 1)
        s = np.linspace(0, L, n)
        cum = np.concatenate([[0], np.cumsum(seg)])
        C = np.zeros((n, 3))
        for i, si in enumerate(s):
            k = min(np.searchsorted(cum, si, side="right") - 1, len(seg) - 1)
            t = (si - cum[k]) / seg[k]
            C[i] = self.pts[k] + (self.pts[k + 1] - self.pts[k]) * t
        for _ in range(int(0.04 / (L / n))):
            C[1:-1] = 0.25 * C[:-2] + 0.5 * C[1:-1] + 0.25 * C[2:]
        return s, C, L

    def radius(self, s, L):
        r0, r1 = self.radii
        return r0 + (r1 - r0) * s / L

    def mesh(self):
        s, C, L = self.path()
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        ref = np.array([0.0, 0.0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        Nf = np.zeros_like(C)
        Bf = np.zeros_like(C)
        nn = unit(np.cross(ref, T[0]))
        for i in range(len(C)):
            nn = unit(nn - (nn @ T[i]) * T[i])
            Nf[i] = nn
            Bf[i] = np.cross(T[i], nn)
        ang = np.arange(self.around) * TAU / self.around
        V = []
        self.ring_s = []
        for i in range(len(C)):
            # The wire is a helix: each ring's bulge is offset by where round the duct it is.
            ph = s[i] / self.pitch + ang / TAU
            bulge = row_profile(ph, 0.16)
            r = self.radius(s[i], L) + self.amp * (bulge - 0.5)
            dirs = np.cos(ang)[:, None] * Nf[i] + np.sin(ang)[:, None] * Bf[i]
            V.append(C[i] + dirs * r[:, None])
            self.ring_s.append(np.full(self.around, s[i]))
        V = np.concatenate(V)
        self.s_of = np.concatenate(self.ring_s)
        self.L = L
        F = []
        a = self.around
        for i in range(len(C) - 1):
            for j in range(a):
                F.append((i * a + j, i * a + (j + 1) % a, (i + 1) * a + (j + 1) % a, (i + 1) * a + j))
        self.C, self.Cs = C, s
        return V, F

    def axis_coords(self, X):
        """Per point: arc length along the duct and angle round it (nearest path point)."""
        i = np.empty(len(X), dtype=np.int64)
        for a in range(0, len(X), 8000):
            Q = X[a:a + 8000]
            d = ((Q[:, None, :] - self.C[None, :, :]) ** 2).sum(2)
            i[a:a + 8000] = np.argmin(d, 1)
        return self.Cs[i], i

    def paint(self, X, N, team):
        n = len(X)
        s, i = self.axis_coords(X)
        rel = X - self.C[i]
        rr = norm(rel)
        r_mid = self.radius(s, self.L)
        crease = sstep(rr - r_mid, -self.amp * 0.5, self.amp * 0.35)
        col = np.tile(FOIL, (n, 1)) * (0.62 + 0.38 * crease)[:, None]
        col = col * (1 + 0.06 * value_noise(X, 0.004, 101 + self.seed))[:, None]
        return np.clip(col, 0, 1), 0.62 + 0.12 * crease, np.ones(n), self.height(X)

    def height(self, X):
        c = value_noise(X, 0.0035, 111 + self.seed)
        return 0.00045 * (1 - np.abs(c)) ** 3 + 0.0002 * value_noise(X, 0.0013, 113 + self.seed)

    def weights(self, V):
        s = self.s_of
        out = {}
        names = [b for b, _ in self.bones]
        starts = [st for _, st in self.bones] + [np.inf]
        w_prev = np.zeros(len(V))
        for k, name in enumerate(names):
            lo = sstep(s, starts[k] - self.blend, starts[k] + self.blend) if k > 0 else np.ones(len(V))
            hi = 1 - sstep(s, starts[k + 1] - self.blend, starts[k + 1] + self.blend) if k + 1 < len(names) else \
                np.ones(len(V))
            out[name] = out.get(name, 0.0) + lo * hi
        return out


def duct_set(bones, box, head, boots_top):
    """The robot's ducts: arms from the shoulder joint (inside the box) to inside the oven mitt, legs from inside the
    box to inside the boot, a short neck between the boxes."""
    by = {b.name: b for b in bones}
    out = {}
    for side, sx in (("Left", 1), ("Right", -1)):
        ua, la, ha = by[f"{side}UpperArm"], by[f"{side}LowerArm"], by[f"{side}Hand"]
        start = ua.head - (ua.tail - ua.head) / np.linalg.norm(ua.tail - ua.head) * 0.005
        end = ha.head + unit(ha.head - la.head) * 0.025
        e_s = float(np.linalg.norm(la.head - start))
        w_s = float(np.linalg.norm(ha.head - start))
        out[f"Arm{side[0]}"] = Duct([start, la.head, end], (0.067, 0.060),
                                    [(f"{side}UpperArm", 0.0), (f"{side}LowerArm", e_s), (f"{side}Hand", w_s + 0.012)],
                                    seed=sx + 1)
        ul, ll, ft = by[f"{side}UpperLeg"], by[f"{side}LowerLeg"], by[f"{side}Foot"]
        start = ul.head + v3(0, 0, -0.01)
        end = ft.head + v3(0, 0.004, -0.01)
        k_s = float(np.linalg.norm(ll.head - start))
        out[f"Leg{side[0]}"] = Duct([start, ll.head, end], (0.084, 0.074),
                                    [(f"{side}UpperLeg", 0.0), (f"{side}LowerLeg", k_s)], seed=sx + 5, around=32)
    nb = by["Neck"]
    a = v3(0.0, nb.head[1] - 0.006, box.c[2] + box.half[2] - 0.05)
    b = v3(0.0, head.neck_c[1], head.c[2] - head.half[2] + 0.05)
    out["Neck"] = Duct([a, b], (0.050, 0.050), [("UpperChest", 0.0), ("Neck", 0.04), ("Head", 0.085)], seed=9,
                       blend=0.015)
    return out


# ------------------------------------------------------------------ the two outfits

def snowday_parts(ctx):
    """The snow day outfit's parts, sized from its suit (ctx: the builder's context)."""
    from mq import suits
    H, b, V, sst = ctx.H, ctx.b, ctx.V, ctx.sst
    mask = KnitMask(H, sst)
    gog = SnowGoggles(H, mask, sst)
    hood = Hood(H, ctx.st)
    parts = dict(Mask=mask, Goggles=gog, Lens=GoggleLens(gog), Hood=hood, Ruff=Ruff(hood), Cords=Cords(hood, b))
    for side in ("Left", "Right"):
        # The mitten's cuff goes inside the sleeve.
        cuff = suits.limb_radius(V, b, "arm", side, sst["wrist_u"] - 0.10, sst["wrist_u"] + 0.03, pct=40) - 0.006
        parts[f"Mitten{side[0]}"] = Mitten(ctx.bones, side, "knit", cuff)
        ff = FootFrame(ctx.hr, ctx.bones, ctx.W, side)
        u_top = sst["boot_top_u"]
        kn, an = b.B[f"{side}LowerLeg"].head, b.B[f"{side}LowerLeg"].tail
        top_z = kn[2] + (an[2] - kn[2]) * (u_top - 1.0)
        sr = suits.limb_radius(b.P, b, "leg", side, u_top - 0.05, 1.95) + 0.010
        er = suits.limb_radius(b.P, b, "leg", side, 1.80, 1.98) + 0.010
        room = suits.limb_radius(V, b, "leg", side, u_top - 0.05, sst["ankle_u"] - 0.02, pct=5) - 0.006
        if sr > room:
            ctx.log(f"{ctx.tag} {side} boot: shaft {sr:.3f} m is wider than the trouser leg allows ({room:.3f} m)")
        parts[f"Boot{side[0]}"] = SnowBoot(ff, min(sr, room), top_z, min(er, room))
    return parts


def robot_parts(ctx):
    st = ctx.st
    box = BodyBox(ctx.hr, ctx.bones, ctx.W, st)
    head = HeadBox(ctx.H, st)
    parts = dict(Body=box, Head=head, Antenna=Antenna(head), Caps=Caps(box))
    parts.update(duct_set(ctx.bones, box, head, st["boot_top_z"]))
    for side in ("Left", "Right"):
        parts[f"Mitt{side[0]}"] = Mitten(ctx.bones, side, "oven", 0.057)
        parts[f"Boot{side[0]}"] = RainBoot(FootFrame(ctx.hr, ctx.bones, ctx.W, side), 0.089, st["boot_top_z"])
    return parts


# head_keys, hand_keys, feet_keys: the parts the close-ups frame (by name prefix).
STYLES = {
    "snowday": dict(
        label="Snow day",
        suit="snowday", parts=snowday_parts, arm_down=63.0,
        head_keys=("Hood_", "Ruff_", "Mask_"), hand_keys=("MittenR_",), feet_keys=("BootL_", "BootR_"),
    ),
    "robot": dict(
        label="Cardboard robot",
        suit=None, parts=robot_parts, arm_down=42.0, boot_top_z=0.42,
        head_keys=("Head_", "Antenna_"), hand_keys=("MittR_",), feet_keys=("BootL_", "BootR_"),
    ),
}


def style(name):
    if name not in STYLES:
        from mq import outfits
        STYLES.update(outfits.STYLES)
    st = dict(STYLES[name])
    st["name"] = name
    return st


# ------------------------------------------------------------------ poses

def poses(bones, st):
    """The outfit's poses, name -> pose.Poser: idle (a relaxed, even stance), attitude (weight on one leg, head
    tilted, a hand on the hip), wave and cheer. The robot's arms stay within what its box's arm holes allow (about
    40 degrees either side of level)."""
    from mq.pose import Poser
    robot = st["name"] == "robot"
    down = st["arm_down"]
    by = {b.name: b for b in bones}
    out = {}

    p = Poser(bones)
    p.arm("Left", down, 8, 14 if not robot else 10).arm("Right", down, 8, 14 if not robot else 10)
    p.plant("Left", toe_out=7).plant("Right", toe_out=7)
    p.curl(16)
    out["idle"] = p

    # Attitude: weight over the left leg (its hip up), shoulders tilted back the other way, head cocked.
    p = Poser(bones)
    p.offset = np.array([0.030, 0.0, -0.016])
    p.turn("Hips", [0, -1.0, 0], 5.0).turn("Hips", [0, 0, 1.0], -7.0)
    p.turn("Spine", [0, -1.0, 0], -3.0).turn("Chest", [0, -1.0, 0], -3.5).turn("UpperChest", [0, -1.0, 0], -1.5)
    p.turn("Spine", [0, 0, 1.0], 2.5).turn("Chest", [0, 0, 1.0], 2.5)
    p.turn("Neck", [0, -1.0, 0], 2.0).turn("Head", [0, -1.0, 0], 8.0 if not robot else 6.0)
    p.turn("Head", [0, 0, 1.0], -9.0).turn("Head", [1.0, 0, 0], -2.0)
    p.plant("Left", toe_out=9)
    p.plant("Right", step=(-0.06, -0.075, 0.0), toe_out=20)
    if robot:
        p.arm("Left", 30, forward=28, elbow=22).arm("Right", 44, forward=4, elbow=12)
    else:
        H, R = p.heads()
        wrist = np.array(st.get("hip_hand", (0.262, -0.035, 1.115))) + p.offset * np.array([1, 0, 1])
        p.reach("Left", "arm", wrist, pole=np.array([1.0, 0.65, 0.15]))
        p.hand_frame("Left", along=np.array([-0.30, 0.55, -0.78]), back=np.array([1.0, 0.1, 0.25]))
        p.arm("Right", down + 8, forward=10, elbow=18)
    p.curl(20)
    out["attitude"] = p

    # Wave: the right arm up, palm out; leaning a little away from it.
    p = Poser(bones)
    p.offset = np.array([0.012, 0.0, -0.006])
    p.turn("Hips", [0, -1.0, 0], -2.0)
    p.turn("Spine", [0, -1.0, 0], -2.0).turn("Chest", [0, -1.0, 0], -2.0)
    p.turn("Head", [0, -1.0, 0], 7.0).turn("Head", [0, 0, 1.0], -8.0)
    p.plant("Left", toe_out=8).plant("Right", step=(-0.02, -0.03, 0), toe_out=12)
    if robot:
        p.arm("Right", -24, forward=14, elbow=82, ext=90).arm("Left", 40, forward=10, elbow=12)
    else:
        p.arm("Right", -28, forward=16, elbow=95, ext=90).arm("Left", down + 6, forward=10, elbow=16)
    p.curl(6)
    out["wave"] = p

    # Cheer: both arms up in a V, head back, feet apart.
    p = Poser(bones)
    p.offset = np.array([0.0, 0.0, -0.012])
    p.turn("Spine", [1.0, 0, 0], -3.0).turn("Chest", [1.0, 0, 0], -3.0)
    p.turn("Head", [1.0, 0, 0], -9.0).turn("Head", [0, -1.0, 0], -4.0)
    p.plant("Left", step=(0.035, 0.0, 0.0), toe_out=12).plant("Right", step=(-0.035, 0.0, 0.0), toe_out=12)
    up = -34 if robot else -52
    p.arm("Left", up, forward=12, elbow=14, ext=90).arm("Right", up, forward=12, elbow=14, ext=90)
    p.curl(28)
    out["cheer"] = p
    return out
