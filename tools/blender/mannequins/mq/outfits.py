"""Round 2 of the outfit style test, the rest of the set (Claude Code, 19 Dec 2026).

After the checkpoint (mq.costumes: the snow day outfit and the cardboard robot) the owner approved ("Yes proceed with
all of them", 19 Dec 2026) reworking round 1's stunt suit and mascot and building four new outfits, each with the
round-2 fixes: cartoon proportions set by the outfit (bigger headgear, chunkier hands and feet, bulkier bodies; the
skeleton and hitbox unchanged), a face that changes expression, wear and detail, bold team colours with a dark neutral
and one accent, the player's number on the back.
- stunt: a stunt rider: a big rounded helmet with stickers whose visor shows a glowing dot-matrix face, armoured
  leathers (shoulder, elbow and knee plates, a back protector with the number), chunky gloves and boots;
- mascot: a sports mascot: a foam head 1.5x round 1's with felt eyes and mouths that change, a round furry body in a
  team jersey, big floppy feet, dark four-finger gloves;
- diver: an old-style deep-sea diver after the US Navy Mark V: a big round copper-and-brass helmet with ports (the
  eyes peek through the front one), a canvas suit, a weight belt, weighted boots, an air hose;
- bomb: a bomb-disposal suit: comically bulky padded armour, a giant helmet with a visor, a high collar;
- knight: a tin knight: an oversized bucket helm with a plume and an eye slit, dented plate over mail, a tabard;
- beekeeper: a wide-brim hat with a mesh veil (the eyes behind it), a baggy suit, long gloves, a smoker on the belt.

Each outfit's suit is a style for mq.suits (SUITS: laid out by its jumpsuit machinery, with its own paint, relief and
folds); its parts are fields (mq.sdf, meshed by the builder) or meshes, like mq.costumes'. Shared here: plates that
follow the suit (ShellPlate, LimbPlate), faces (eyes, mouths, a dot-matrix display), numbers, gloves and boots.

Coordinates: metres, z up, facing -y, the character's left at +x. Rest = the T-pose.
"""
import math

import numpy as np

from mq import geo, wear
from mq.costumes import (EXPRESSIONS, INK, NAVY, SUN, FootFrame, HandFrame, cartoon_eye, fbm, sd_arc2, sd_ellipse2,
                         sd_seg2, soft)
from mq.sdf import norm, sd_box, sd_capsule, sd_ellipsoid, smax, smin, unit, v3
from mq.suits import (BLACK, CHARCOAL, CREAM, TAU, WHITE, Glove, Part, arm_coords, limb_radius, mix, row_profile,
                      sd_capped_cone, sd_cylinder, segment_weights, superellipsoid, torus, value_noise)

sstep = geo.sstep

SILVER = np.array([0.74, 0.75, 0.77])
GUNMETAL = np.array([0.13, 0.135, 0.15])
LED = np.array([1.0, 0.58, 0.10])          # the stunt rider's visor display


# ------------------------------------------------------------------ small shapes

def wrap(a):
    return (a + math.pi) % TAU - math.pi


def rrect(u, v, hu, hv, r):
    """2D signed distance to a rounded rectangle (half sizes hu, hv, corner radius r) centred at 0."""
    qx = np.abs(u) - hu + r
    qy = np.abs(v) - hv + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def sd_star2(p, r_out, r_in, n=5):
    """Approximate 2D signed distance to a star with n points (one pointing up), p from its centre."""
    seg = TAU / n
    ang = np.arctan2(p[:, 0], p[:, 1])
    r = np.linalg.norm(p, axis=1)
    a = np.abs(((ang + seg / 2) % seg) - seg / 2)
    q = np.stack([r * np.sin(a), r * np.cos(a)], 1)
    p1 = np.array([0.0, r_out])
    p2 = np.array([r_in * math.sin(seg / 2), r_in * math.cos(seg / 2)])
    e = p2 - p1
    nrm = np.array([e[1], -e[0]]) / np.linalg.norm(e)
    if nrm @ p1 < 0:
        nrm = -nrm
    return (q - p1) @ nrm


def basis(n, up):
    """A frame facing n: columns (across: the viewer's right, seen from outside; up; n)."""
    n = unit(np.asarray(n, dtype=np.float64))
    e1 = unit(np.cross(np.asarray(up, dtype=np.float64), n))
    return np.stack([e1, np.cross(n, e1), n], 1)


def digit_d(p, digit, size, wr=0.60, tr=0.24):
    """Signed distance (metres, < 0 inside) to a bold digit (1-9) at points p (n x 2, from its centre; x right, y
    up), size = its height: thick round-ended strokes on a seven-segment frame, a flagged 1."""
    s = size
    w = wr * s
    t = tr * s
    hs = s / 2 - t / 2
    hw = w / 2 - t / 2
    segs = {"a": ((-hw, hs), (hw, hs)), "b": ((hw, hs), (hw, 0)), "c": ((hw, 0), (hw, -hs)),
            "d": ((-hw, -hs), (hw, -hs)), "e": ((-hw, 0), (-hw, -hs)), "f": ((-hw, hs), (-hw, 0)),
            "g": ((-hw, 0), (hw, 0))}
    use = {2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg"}
    if digit == 1:
        strokes = [((0.05 * w, hs), (0.05 * w, -hs)), ((0.05 * w, hs), (-0.40 * w, hs - 0.26 * s)),
                   ((-0.38 * w, -hs), (0.45 * w, -hs))]
    else:
        strokes = [segs[k] for k in use.get(digit, "abcdefg")]
    d = np.full(len(p), 1.0)
    for a, b in strokes:
        d = np.minimum(d, sd_seg2(p, a, b))
    return d - t / 2


def paint_number(col, p, number, size, fill, outline, ow, mask=None):
    """A number painted at 2D points p (n x 2), filled and outlined (ow wide); mask limits where."""
    d = digit_d(p, number, size)
    on = np.ones(len(p), dtype=bool) if mask is None else mask
    col = np.where(((d < ow) & on)[:, None], outline, col)
    col = np.where(((d < 0) & on)[:, None], fill, col)
    return col, (d < ow) & on


def scratches(X, seed, density=0.5, scale=0.02):
    """Thin random scratch lines (0..1): where a stretched noise crosses zero."""
    a = value_noise(X * np.array([1.0, 0.35, 2.2]), scale, seed)
    b = value_noise(X * np.array([2.0, 1.0, 0.4]), scale * 1.3, seed + 1)
    s = np.exp(-(a / 0.025) ** 2) * sstep(value_noise(X, scale * 2.5, seed + 2), 0.5 - density, 0.9 - density)
    s += np.exp(-(b / 0.02) ** 2) * sstep(value_noise(X, scale * 3.0, seed + 3), 0.6 - density, 1.0 - density)
    return np.clip(s, 0, 1)


# ------------------------------------------------------------------ faces

def cartoon_mouth(p, expr):
    """A cartoon mouth at points p (n x 2, metres from its centre; x across, y up), about 7 cm wide: (dark, tongue,
    teeth, line), each 0..1."""
    n = len(p)
    x, y = p[:, 0], p[:, 1]
    z = np.zeros(n)
    dark, tongue, teeth, line = z.copy(), z.copy(), z.copy(), z.copy()
    if expr == "bright":
        # An open grin: a gently curved top, a round bottom, a tongue.
        top = 0.008 + 3.0 * x * x
        d = np.maximum(sd_ellipse2(p, (0, 0.004), 0.036, 0.032), y - top)
        dark = soft(d, 0.0007)
        tongue = dark * soft(sd_ellipse2(p, (0.004, -0.020), 0.019, 0.013), 0.0007)
        teeth = dark * soft(np.maximum(y - top, (top - 0.0065) - y), 0.0006) * soft(np.abs(x) - 0.020, 0.0006)
    elif expr == "happy":
        # A wide closed smile with dimples at the corners.
        line = soft(sd_arc2(p, (0, 0.030), 0.042, math.radians(228), math.radians(312)) - 0.0034, 0.0006)
        for sx in (1, -1):
            c = np.array([sx * 0.0295, -0.0005])
            line = np.maximum(line, soft(sd_arc2(p, c, 0.007, math.radians(60 if sx > 0 else 30),
                                                 math.radians(150 if sx > 0 else 120)) - 0.0024, 0.0006))
    elif expr == "surprised":
        d = sd_ellipse2(p, (0, -0.006), 0.012, 0.016)
        dark = soft(d, 0.0007)
        tongue = dark * soft(sd_ellipse2(p, (0, -0.017), 0.008, 0.005), 0.0006)
    else:
        # Determined: a lopsided grin through gritted teeth.
        top = 0.007 + 0.10 * x
        bot = -0.010 + 0.06 * x - 2.0 * x * x
        d = np.maximum(np.maximum(y - top, bot - y), np.abs(x) - 0.030)
        dark = soft(d, 0.0007)
        gap = soft(np.abs(y - 0.5 * (top + bot)) - 0.0010, 0.0005)
        fr = ((x + 0.030) / 0.010) % 1.0
        vert = soft((0.5 - np.abs(fr - 0.5)) * 0.010 - 0.0008, 0.0005)
        teeth = dark * (1 - np.maximum(gap, vert)) * soft(d + 0.0018, 0.0005)
    return np.clip(dark, 0, 1), np.clip(tongue, 0, 1), np.clip(teeth, 0, 1), np.clip(line, 0, 1)


def face_layers(p, expr, sep, eye_y, mouth_y, k_eye=1.0, k_mouth=1.0, brows=False):
    """Two cartoon eyes (cartoon_eye, k_eye times its size, sep apart) and a mouth (cartoon_mouth, k_mouth times its
    size) at face points p (n x 2, metres; x toward the character's left as seen from the front, y up). Returns a
    dict of 0..1 layers: white, pupil, shine, line (eyes' and mouth's lines), dark, tongue, teeth."""
    n = len(p)
    L = {k: np.zeros(n) for k in ("white", "pupil", "shine", "line", "dark", "tongue", "teeth")}
    for sx in (1, -1):
        q = np.stack([(p[:, 0] - sx * sep / 2) * sx, p[:, 1] - eye_y], 1) / k_eye
        w, pu, sh, ln = cartoon_eye(q, expr, sx)
        L["white"] = np.maximum(L["white"], w)
        L["pupil"] = np.maximum(L["pupil"], pu)
        L["shine"] = np.maximum(L["shine"], sh)
        L["line"] = np.maximum(L["line"], ln)
        if brows:
            tilt = {"determined": -0.016, "surprised": 0.010}.get(expr, 0.004)
            lift = 0.012 if expr == "surprised" else 0.0
            a = np.array([0.012, 0.050 + lift + tilt]) * k_eye
            b = np.array([0.040, 0.054 + lift]) * k_eye
            qq = np.stack([(p[:, 0] - sx * sep / 2) * sx, p[:, 1] - eye_y], 1)
            L["line"] = np.maximum(L["line"], soft(sd_seg2(qq, a - np.array([0.024 * k_eye, 0]), b) - 0.0055 * k_eye,
                                                   0.0007))
    q = np.stack([p[:, 0], p[:, 1] - mouth_y], 1) / k_mouth
    d, t, te, ln = cartoon_mouth(q, expr)
    L["dark"], L["tongue"], L["teeth"] = d, t, te
    L["line"] = np.maximum(L["line"], ln)
    return L


def led_face(p, expr, pitch, sep, eye_y, mouth_y, k_eye, k_mouth):
    """A dot-matrix face at display points p (n x 2, metres): (lit 0..1, dot 0..1: inside any LED's disc). Each LED
    shows whether its centre falls on the face (eyes as lit rings round dark pupils, the mouth lit)."""
    cell = np.round(p / pitch) * pitch
    L = face_layers(cell, expr, sep, eye_y, mouth_y, k_eye, k_mouth)
    on = np.clip(L["white"] - L["pupil"] + L["shine"] + L["line"] + L["dark"] - 0.65 * L["tongue"], 0, 1)
    on = (on > 0.5).astype(float)
    r = np.linalg.norm(p - cell, axis=1)
    dot = soft(r - 0.36 * pitch, 0.0005)
    return on * dot, dot


# ------------------------------------------------------------------ parts that follow the suit

def follow_suit(ctx, Vp, k=6):
    """Skin weights for a part's vertices: those of the nearest suit vertices (inverse-distance), so the part moves
    with the suit under it and never parts from it."""
    V, W = ctx.V, ctx.Wp
    lo, hi = Vp.min(0) - 0.08, Vp.max(0) + 0.08
    cand = np.nonzero(np.all((V > lo) & (V < hi), 1))[0]
    C = V[cand]
    cc = (C * C).sum(1)
    out = np.zeros((len(Vp), W.shape[1]))
    for i in range(0, len(Vp), 128):
        Q = Vp[i:i + 128]
        d2 = (Q * Q).sum(1)[:, None] + cc[None] - 2 * Q @ C.T
        idx = np.argpartition(d2, k, 1)[:, :k]
        dd = np.sqrt(np.maximum(np.take_along_axis(d2, idx, 1), 0))
        w = 1 / (dd + 0.004)
        w /= w.sum(1, keepdims=True)
        out[i:i + 128] = (W[cand[idx]] * w[..., None]).sum(1)
    return {ctx.names[j]: out[:, j] for j in range(W.shape[1]) if out[:, j].any()}


def suit_bvh(ctx):
    if getattr(ctx, "bvh", None) is None:
        from mathutils.bvhtree import BVHTree
        ctx.bvh = BVHTree.FromPolygons([tuple(p) for p in ctx.V.tolist()], [tuple(int(i) for i in f) for f in ctx.F])
    return ctx.bvh


def suit_distance(ctx, P, limit=0.05):
    """Signed distance (metres, + outside) from the suit's surface, capped at limit (farther points: +limit)."""
    bvh = suit_bvh(ctx)
    out = np.full(len(P), float(limit))
    fn = bvh.find_nearest
    for i, p in enumerate(P.tolist()):
        loc, nrm, _, dist = fn(p, limit)
        if loc is not None:
            out[i] = dist if ((p[0] - loc[0]) * nrm[0] + (p[1] - loc[1]) * nrm[1] + (p[2] - loc[2]) * nrm[2]) >= 0 \
                else -dist
    return out


def surface_along(ctx, c, d, r_max):
    """How far from c (inside the suit) along direction d the suit's surface is."""
    lo, hi = 0.0, r_max
    for _ in range(26):
        mid = 0.5 * (lo + hi)
        if suit_distance(ctx, (c + d * mid)[None], 0.2)[0] < 0:
            lo = mid
        else:
            hi = mid
    return hi


def rigid_blend(ctx, V, bone, w_rigid):
    """Weights that follow the suit where w_rigid is 0 and move rigidly with one bone where it is 1."""
    wd = follow_suit(ctx, V)
    out = {k: v * (1 - w_rigid) for k, v in wd.items()}
    out[bone] = out.get(bone, 0.0) + w_rigid
    return out


class ShellPlate(Part):
    """A hard plate standing off the suit (off .. off + th from its surface, measured to the suit's mesh), its outline
    a rounded rectangle in angle about the direction n as seen from c (a point inside the suit: a joint, the chest),
    u across and v toward `up`, scaled to metres at the suit's surface; rounded edges. Optional: a dome (bulge), a
    ridge down the middle, lames (bands stepping out along v), dents. Subclasses paint (uv() gives plate
    coordinates)."""
    step = 0.0021
    faces = 5000
    smooth = 2

    def __init__(self, ctx, c, n, up, half, off, th, corner=0.012, r_max=0.20, bulge=0.0, ridge=0.0, lames=0,
                 lame_h=0.0025, dents=()):
        self.ctx = ctx
        self.c = np.asarray(c, dtype=np.float64)
        self.R = basis(n, up)
        self.r_max = r_max
        self.r0 = surface_along(ctx, self.c, self.R[:, 2], r_max)
        self.hu, self.hv = half[0], half[1]
        self.off, self.th, self.corner = off, th, corner
        self.bulge, self.ridge, self.lames, self.lame_h = bulge, ridge, lames, lame_h
        self.dents = dents

    def uv(self, P):
        """Plate coordinates (metres across, along v), the outline's distance (< 0 inside), distance from c."""
        rel = P - self.c
        q = rel @ self.R
        a = np.arctan2(q[:, 0], q[:, 2])
        e = np.arctan2(q[:, 1], np.hypot(q[:, 0], q[:, 2]))
        u, v = a * self.r0, e * self.r0
        return u, v, rrect(u, v, self.hu, self.hv, self.corner), norm(rel)

    def outer(self, u, v, d2):
        s = sstep(-d2, 0.0, 0.035)
        out = self.th + self.bulge * s
        if self.ridge:
            out = out + self.ridge * np.exp(-(u / 0.010) ** 2) * sstep(-d2, 0.0, 0.012)
        if self.lames:
            t = (v + self.hv) / (2 * self.hv) * self.lames
            out = out + self.lame_h * (1 - (t - np.floor(t))) * (t > 0) * (t < self.lames)
        return out

    def dent(self, P):
        h = np.zeros(len(P))
        for p, r, depth in self.dents:
            h += depth * np.exp(-(norm(P - p) / r) ** 2)
        return h

    def field(self, P):
        u, v, d2, rho = self.uv(P)
        s = np.full(len(P), 0.05)
        near = (d2 < 0.010) & (rho < self.r_max) & ((P - self.c) @ self.R[:, 2] > 0)
        s[near] = suit_distance(self.ctx, P[near], 0.05)
        outer = self.off + self.outer(u, v, d2) - self.dent(P)
        shell = np.maximum(self.off - s, s - outer)
        return smax(shell, d2, 0.003)

    def bounds(self):
        pts = []
        for a in np.linspace(-self.hu, self.hu, 5) / self.r0:
            for e in np.linspace(-self.hv, self.hv, 5) / self.r0:
                d = self.R @ np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
                r = surface_along(self.ctx, self.c, d, self.r_max)
                pts.append(self.c + d * (r + self.off + self.th + self.bulge + self.ridge + self.lame_h + 0.01))
                pts.append(self.c + d * max(r - 0.02, 0.0))
        pts = np.array(pts)
        return pts.min(0) - 0.015, pts.max(0) + 0.015

    def inner_face(self, X, N):
        return (N * unit(X - self.c)).sum(1) < -0.3

    def weights(self, V):
        return follow_suit(self.ctx, V)


class LimbPlate(Part):
    """A plate wrapped round a limb segment a-b (a greave, a vambrace, a thigh plate), off .. off + th from the
    suit: its outline a rounded rectangle in (round, along) centred at angle ac (0 = toward `front`) and fraction tc
    along the segment; rounded edges; optional ridge down the middle, flare at the ends, a rolled rim, lames, dents."""
    step = 0.0021
    faces = 5000
    smooth = 2

    def __init__(self, ctx, a, b, front, tc, t_half, ac, a_half, off, th, corner=0.012, ridge=0.0, flare=0.0, rim=0.0,
                 lames=0, lame_h=0.0025, dents=(), toward=None):
        self.ctx = ctx
        self.a = np.asarray(a, dtype=np.float64)
        ab = np.asarray(b, dtype=np.float64) - self.a
        self.L = float(np.linalg.norm(ab))
        self.ax = ab / self.L
        f = np.asarray(front, dtype=np.float64)
        self.e1 = unit(f - (f @ self.ax) * self.ax)
        self.e2 = np.cross(self.ax, self.e1)
        if toward is not None:
            ac = math.atan2(float(np.asarray(toward) @ self.e2), float(np.asarray(toward) @ self.e1))
        self.tc, self.t_half, self.ac, self.a_half = tc, t_half, ac, a_half
        mid = self.a + self.ax * self.L * tc
        self.r0 = surface_along(ctx, mid, math.cos(ac) * self.e1 + math.sin(ac) * self.e2, 0.25)
        self.off, self.th, self.corner = off, th, corner
        self.ridge, self.flare, self.rim, self.lames, self.lame_h = ridge, flare, rim, lames, lame_h
        self.dents = dents

    def coords(self, P):
        rel = P - self.a
        h = rel @ self.ax
        rad = rel - h[:, None] * self.ax
        return h / self.L, np.arctan2(rad @ self.e2, rad @ self.e1), norm(rad)

    def uv(self, P):
        t, ang, rho = self.coords(P)
        u = wrap(ang - self.ac) * self.r0
        v = (t - self.tc) * self.L
        return u, v, rrect(u, v, self.a_half * self.r0, self.t_half * self.L, self.corner), rho

    def field(self, P):
        u, v, d2, rho = self.uv(P)
        s = np.full(len(P), 0.05)
        near = (d2 < 0.010) & (rho < self.r0 + 0.12)
        s[near] = suit_distance(self.ctx, P[near], 0.05)
        hv = self.t_half * self.L
        fl = self.flare * sstep(np.abs(v), hv - 0.035, hv)
        out = self.th + self.ridge * np.exp(-(u / 0.012) ** 2) * sstep(-d2, 0, 0.015)
        if self.lames:
            tt = (v + hv) / (2 * hv) * self.lames
            out = out + self.lame_h * (1 - (tt - np.floor(tt))) * (tt > 0) * (tt < self.lames)
        if self.rim:
            out = out + self.rim * np.exp(-((d2 + 0.004) / 0.003) ** 2)
        for p, r, depth in self.dents:
            out = out - depth * np.exp(-(norm(P - p) / r) ** 2)
        lo = self.off + fl
        shell = np.maximum(lo - s, s - (lo + out))
        return smax(shell, d2, 0.003)

    def bounds(self):
        pts = []
        for t in np.linspace(self.tc - self.t_half, self.tc + self.t_half, 5):
            for ang in np.linspace(self.ac - self.a_half, self.ac + self.a_half, 7):
                d = math.cos(ang) * self.e1 + math.sin(ang) * self.e2
                c = self.a + self.ax * self.L * t
                r = surface_along(self.ctx, c, d, 0.25)
                pts.append(c + d * (r + self.off + self.th + self.ridge + self.flare + self.rim + 0.01))
                pts.append(c + d * max(r - 0.02, 0.0))
        pts = np.array(pts)
        return pts.min(0) - 0.015, pts.max(0) + 0.015

    def inner_face(self, X, N):
        t, ang, rho = self.coords(X)
        rad = (X - self.a) - ((X - self.a) @ self.ax)[:, None] * self.ax
        return (N * unit(rad)).sum(1) < -0.3

    def weights(self, V):
        return follow_suit(self.ctx, V)


# ------------------------------------------------------------------ suit helpers

def limb_frame(X, b, side, chain):
    """Per point on one side: u along the chain (0 top, 1 the middle joint, 2 the end), the axis point and the angle
    round the limb (0 = front, -y; for arms +90 = up, for legs +90 = the outside)."""
    J = b.joints(side, chain)
    u = wear.chain_u(X, J)
    s, A, _ = wear.chain_point(X, J)
    rel = X - A
    sx = 1 if side == "Left" else -1
    if chain == "arm":
        az = np.arctan2(rel[:, 2], -rel[:, 1])
    else:
        az = np.arctan2(rel[:, 0] * sx, -rel[:, 1])
    return u, s, A, az


def suit_folds(X, b, st):
    """Folds for an outfit's suit (metres out along the normal) at rest points X: rings bunched above the cuffs and
    hems, creases inside the elbows and behind the knees, bunching at the waist. st["folds"]: amplitudes (metres)
    and reach (u along the limb) per kind; missing kinds are off."""
    f = st.get("folds", {})
    out = np.zeros(len(X))
    for side, sx in (("Left", 1), ("Right", -1)):
        m = X[:, 0] * sx > 0
        if not m.any():
            continue
        Q = X[m]
        o = np.zeros(len(Q))
        if "cuff" in f or "elbow" in f:
            amp, reach = f.get("cuff", (0.0, 0.3))
            u, s, A, az = limb_frame(Q, b, side, "arm")
            arm = (u > 0.2) & (np.abs(Q[:, 0]) > 0.17)
            wu = st["wrist_u"]
            zone = sstep(u, wu - reach, wu - reach * 0.6) * (1 - sstep(u, wu - 0.04, wu)) * arm
            ph = s / 0.034 + 0.22 * np.sin(2 * az + sx) + 0.10 * np.sin(3 * az)
            o += amp * (row_profile(ph, 0.16) - 0.4) * zone
            ea = f.get("elbow", 0.0)
            if ea:
                inner = sstep(np.cos(az), -0.1, 0.7)
                kz = (u - 1.0) / 0.045 + 0.35 * np.sin(az * 2)
                o -= ea * (1 - row_profile(kz * 1.0 + 0.5, 0.22)) * np.exp(-((u - 1.0) / 0.16) ** 2) * inner * arm
        if "hem" in f or "knee" in f:
            amp, reach = f.get("hem", (0.0, 0.3))
            u, s, A, az = limb_frame(Q, b, side, "leg")
            leg = Q[:, 2] < b.hips[2] - 0.06
            au = st["ankle_u"]
            zone = sstep(u, au - reach, au - reach * 0.6) * (1 - sstep(u, au - 0.03, au + 0.02)) * leg
            ph = (Q[:, 2] - 0.10) / 0.050 + 0.22 * np.sin(2 * az + sx) + 0.10 * np.sin(3 * az)
            o += amp * (row_profile(ph, 0.16) - 0.4) * zone
            ka = f.get("knee", 0.0)
            if ka:
                knee = b.B[f"{side}LowerLeg"].head
                back = sstep(-np.cos(az), -0.2, 0.6)
                kz = (Q[:, 2] - knee[2]) / 0.046 + 0.3 * np.sin(2 * az)
                o -= ka * (1 - row_profile(kz + 0.5, 0.2)) * np.exp(-((Q[:, 2] - knee[2]) / 0.08) ** 2) * back * leg
        out[m] += o
    wa = f.get("waist", 0.0)
    if wa:
        z0 = st.get("belt_z") or b.hips[2] + 0.07
        ang = np.arctan2(X[:, 0], -(X[:, 1] - b.hips[1]))
        body = np.abs(X[:, 0]) < 0.24
        ph = (X[:, 2] - z0) / 0.030 + 0.3 * np.sin(3 * ang)
        out += wa * (row_profile(ph, 0.2) - 0.4) * np.exp(-((X[:, 2] - z0 - 0.04) / 0.06) ** 2) * body
    return out


def crease_height(X, b, st, depth=0.0007):
    """Fine creases for the normal map: rings at the elbows' insides and behind the knees, and above the cuffs."""
    h = np.zeros(len(X))
    for side, sx in (("Left", 1), ("Right", -1)):
        m = X[:, 0] * sx > 0
        if not m.any():
            continue
        Q = X[m]
        o = np.zeros(len(Q))
        u, s, A, az = limb_frame(Q, b, side, "arm")
        arm = (u > 0.2) & (np.abs(Q[:, 0]) > 0.17)
        cz = (u - 1.0) / 0.05 + 0.6 * np.sin(2.3 * az)
        inner = sstep(np.cos(az), -0.2, 0.6)
        o -= depth * np.exp(-(np.abs(cz - np.round(cz)) / 0.18) ** 2) * np.exp(-((u - 1.0) / 0.12) ** 2) * inner * arm
        u, s, A, az = limb_frame(Q, b, side, "leg")
        leg = Q[:, 2] < b.hips[2] - 0.06
        knee = b.B[f"{side}LowerLeg"].head
        cz = (Q[:, 2] - knee[2]) / 0.018 + 0.6 * np.sin(2.3 * az)
        back = sstep(-np.cos(az), -0.3, 0.5)
        o -= depth * np.exp(-(np.abs(cz - np.round(cz)) / 0.18) ** 2) * np.exp(-((Q[:, 2] - knee[2]) / 0.08) ** 2) \
            * back * leg
        h[m] += o
    return h


def grain(X, seed, fine=0.0002, coarse=0.0003):
    return fine * value_noise(X, 0.0012, seed) + coarse * value_noise(X, 0.004, seed + 1)


def front_xy(X, b):
    """Torso points' front-view coordinates (x, z) and whether they face front or back (by position)."""
    return X[:, 0], X[:, 2], X[:, 1] < b.hips[1] - 0.02, X[:, 1] > b.hips[1] + 0.02


# ------------------------------------------------------------------ hands and feet shared by the outfits

class Glove2(Glove):
    """mq.suits' glove (fingers from the hand's own bones, so they curl with it) with a chosen kind and size, an
    optional flared gauntlet cuff and a knuckle plate; subclasses paint."""
    tex = 1024

    def __init__(self, ctx, side, kind, fat, flen, cuff_r, cuff_len=0.09, flare=0.0, knuckle=False):
        super().__init__(ctx.hr, ctx.bones, ctx.W, side, dict(glove=kind, glove_fat=fat, finger_len=flen), cuff_r)
        self.cuff_len = cuff_len
        self.flare = flare
        self.knuckle = knuckle
        pts, _ = self.fingers["Middle"]
        knu = np.mean([self.fingers[f][0][0] for f in ("Index", "Middle", "Ring", "Little")], 0)
        self.knu_c = knu + self.R[:, 2] * (self.palm_h[2] + 0.0035 * fat + 0.006) - self.R[:, 0] * 0.004
        self.knu_h = np.array([0.017, self.palm_h[1] + 0.008, 0.007])

    def field(self, P):
        d = super().field(P)
        if self.flare:
            a = self.wrist - self.fore * 0.010
            b = self.wrist - self.fore * self.cuff_len
            cuff = sd_capped_cone(P, a, b, self.cuff_r * 0.98, self.cuff_r * (1 + self.flare))
            d = smin(d, cuff - 0.002, 0.012)
        if self.knuckle:
            d = smin(d, sd_box(P, self.knu_c, self.knu_h, R=self.R, rounding=0.006), 0.004)
        return d

    def bounds(self):
        lo, hi = super().bounds()
        r = self.cuff_r * (1 + self.flare) + 0.03
        e = self.wrist - self.fore * self.cuff_len
        return np.minimum(lo, e - r), np.maximum(hi, e + r)

    def hand_coords(self, X):
        """Per point: along the forearm from the wrist (negative up the cuff), and its hand-frame coordinates."""
        return (X - self.wrist) @ self.fore, (X - self.wrist) @ self.R

    def on_knuckle(self, X, pad=0.0015):
        return sd_box(X, self.knu_c, self.knu_h, R=self.R, rounding=0.006) < pad


class Boot2(Part):
    """A chunky boot over one foot (FootFrame): a round toe, a heel, a shaft to top_z, a thick sole with a heel step;
    options: a toe cap, straps round the shaft (bands, with buckles on the outside), a shin plate. Subclasses
    paint."""
    step = 0.0026
    faces = 9000
    tex = 1024

    def __init__(self, ff, shaft_r, top_z, toe=(0.030, 0.090, 0.056), heel=(0.020, 0.064, 0.064), sole_t=0.032,
                 straps=(), shin=None, top_flare=0.008):
        self.ff = f = ff
        self.shaft_r, self.top_z, self.sole_t = shaft_r, top_z, sole_t
        zs = f.zb
        self.toe = (v3(f.xc + 0.004 * f.sx, f.toe_y + toe[1] * 0.55, zs + toe[2] * 0.92), (f.hw + toe[0], toe[1], toe[2]))
        self.heel = (v3(f.xc, f.heel_y - heel[1] * 0.70, zs + heel[2] * 0.95), (f.hw + heel[0], heel[1], heel[2]))
        self.a = f.ankle + v3(0, 0.006, -0.02)
        self.top = f.shaft_point(top_z)
        self.ax = unit(self.top - self.a)
        self.top_flare = top_flare
        self.straps = [(self.a + (self.top - self.a) * z, w) for z, w in straps]
        self.shin = shin

    def shaft_r_at(self, t):
        return self.shaft_r - 0.008 + (0.008 + self.top_flare) * t

    def upper(self, P):
        (tc, tr), (hc, hr) = self.toe, self.heel
        d = smin(sd_ellipsoid(P, tc, tr), sd_ellipsoid(P, hc, hr), 0.05)
        d = smin(d, sd_capsule(P, hc + v3(0, -0.01, 0.0), tc + v3(0, 0.03, 0.006), 0.052), 0.03)
        shaft = sd_capped_cone(P, self.a, self.top, self.shaft_r - 0.008, self.shaft_r + self.top_flare)
        return smin(d, shaft, 0.035)

    def sole(self, P):
        Q = P.copy()
        Q[:, 2] = self.ff.zb + 0.04
        return smax(self.upper(Q) - 0.009, np.abs(P[:, 2] - self.sole_t / 2) - self.sole_t / 2, 0.006)

    def field(self, P):
        d = smin(self.upper(P), self.sole(P), 0.008)
        for c, w in self.straps:
            rel = P - c
            h = rel @ self.ax
            rho = norm(rel - h[:, None] * self.ax)
            t = float((c - self.a) @ self.ax) / float(np.linalg.norm(self.top - self.a))
            band = smax(rho - (self.shaft_r_at(t) + 0.0035), np.abs(h) - w, 0.0015)
            d = smin(d, band, 0.002)
        if self.shin is not None:
            c, half = self.shin
            d = smin(d, sd_ellipsoid(P, c, half), 0.012)
        return smax(d, -P[:, 2], 0.002)

    def bounds(self):
        f = self.ff
        lo = np.array([f.x0 - 0.10, f.toe_y - 0.10, -0.01])
        hi = np.array([f.x1 + 0.10, f.heel_y + 0.10, self.top_z + 0.06])
        r = self.shaft_r + 0.07
        for c in (f.ankle, self.top):
            lo = np.minimum(lo, c - r)
            hi = np.maximum(hi, c + r)
        lo[2] = -0.01
        return lo, hi

    def opening(self, X, N):
        return ((X - self.top) @ self.ax > -0.006) & (N @ self.ax > 0.6)

    def on_strap(self, X):
        on = np.zeros(len(X), dtype=bool)
        for c, w in self.straps:
            on |= np.abs((X - c) @ self.ax) < w + 0.0008
        return on & (X[:, 2] > self.ff.ankle[2] - 0.03)

    def weights(self, V):
        return self.ff.weights(V)


# ------------------------------------------------------------------ the stunt rider

def stunt_offset(X, b, st):
    return suit_folds(X, b, st) + stunt_relief(X, b, st, geometry=True)


def stunt_panels(X, N, b):
    """The leathers' panels: (side panels on the body, under the arms, inside the legs) as 0/1 masks, and how far
    each point is from a panel's edge in normal terms (for the piping)."""
    hips = b.hips
    armpit = b.B["LeftUpperArm"].head[2] - 0.06
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.12) & (np.abs(X[:, 0]) > 0.19)
    legs = (X[:, 2] < hips[2] - 0.05) & ~on_arm
    body = ~on_arm & ~legs
    side_m = np.abs(N[:, 0])
    side = body & (X[:, 2] < armpit) & (side_m > 0.80)
    under = on_arm & (N[:, 2] < -0.55)
    sx = np.sign(X[:, 0])
    inner = legs & (N[:, 0] * sx < -0.55)
    edge = np.full(len(X), 9.0)
    edge = np.where(body & (X[:, 2] < armpit), np.abs(side_m - 0.80), edge)
    edge = np.where(on_arm, np.abs(N[:, 2] + 0.55), edge)
    edge = np.where(legs, np.abs(N[:, 0] * sx + 0.55), edge)
    return side, under, inner, edge, on_arm, legs, body


def stunt_relief(X, b, st, geometry=False):
    """Accordion stretch panels (the small of the back, behind the knees): ribs, as geometry (metres out) or for the
    normal map."""
    h = np.zeros(len(X))
    hips = b.hips
    back = X[:, 1] > hips[1] + 0.04
    zb = (X[:, 2] > hips[2] + 0.05) & (X[:, 2] < hips[2] + 0.20) & back & (np.abs(X[:, 0]) < 0.13)
    rib = np.cos(TAU * (X[:, 2] - hips[2]) / 0.016)
    amp = 0.0011 if geometry else 0.0004
    h += amp * rib * zb * sstep(0.13 - np.abs(X[:, 0]), 0.0, 0.02)
    for side, sx in (("Left", 1), ("Right", -1)):
        knee = b.B[f"{side}LowerLeg"].head
        m = (X[:, 0] * sx > 0) & (np.abs(X[:, 2] - knee[2]) < 0.07) & (X[:, 1] > knee[1] + 0.005)
        h += amp * np.cos(TAU * (X[:, 2] - knee[2]) / 0.014) * m * sstep(0.07 - np.abs(X[:, 2] - knee[2]), 0, 0.015)
    return h


def paint_stunt(X, N, b, st, team, number):
    n = len(X)
    team = np.asarray(team)
    col = np.tile(team, (n, 1)) * (1 + 0.025 * fbm(X, 0.05, 201))[:, None]
    sm = np.full(n, 0.50)
    me = np.zeros(n)
    hips, neck = b.hips, b.B["Neck"].head
    side, under, inner, edge, on_arm, legs, body = stunt_panels(X, N, b)
    dark = side | under | inner
    col = np.where(dark[:, None], GUNMETAL * 1.15, col)
    sm = np.where(dark, 0.36, sm)
    # Accent piping along the panels' edges.
    pipe = (edge < 0.035) & (X[:, 2] > 0.36)
    col = np.where(pipe[:, None], SUN, col)
    # The collar and the cuffs: dark.
    collar = X[:, 2] > neck[2] + 0.018
    col = np.where(collar[:, None], GUNMETAL, col)
    # The zip.
    front = X[:, 1] < hips[1] - 0.03
    zip_ = (np.abs(X[:, 0]) < 0.0055) & front & body & (X[:, 2] > hips[2] + 0.02)
    teeth = zip_ & (np.abs(X[:, 0]) < 0.0026) & (np.sin(X[:, 2] / 0.0017) > 0)
    col = np.where(zip_[:, None], GUNMETAL, col)
    col = np.where(teeth[:, None], SILVER, col)
    me = np.where(teeth, 1.0, me)
    # A star on the left chest, an accent band round each upper arm.
    st2 = np.stack([X[:, 0] - 0.088, X[:, 2] - 1.372], 1)
    ds = sd_star2(st2, 0.034, 0.015)
    chest = front & body & (X[:, 0] > 0.02)
    col = np.where(((ds < 0.004) & chest)[:, None], GUNMETAL, col)
    col = np.where(((ds < 0.0) & chest)[:, None], SUN, col)
    # Stretch panels: dark.
    rel = stunt_relief(X, b, st) != 0
    col = np.where(rel[:, None], GUNMETAL * 1.05, col)
    # Wear: scuffed (lighter, rougher) where riders slide, dirt low on the legs and the seat.
    scuff = np.zeros(n)
    for side_, sx in (("Left", 1), ("Right", -1)):
        knee = b.B[f"{side_}LowerLeg"].head + v3(0, -0.05, 0)
        elbow = b.B[f"{side_}LowerArm"].head + v3(0, 0.04, 0)
        hip = v3(sx * 0.19, hips[1], hips[2] - 0.02)
        for p, r in ((knee, 0.075), (elbow, 0.06), (hip, 0.08)):
            scuff = np.maximum(scuff, np.exp(-(norm(X - p) / r) ** 2))
    scuff = scuff * sstep(fbm(X, 0.02, 205), 0.35, 0.7)
    col = mix(col, col * 0.55 + np.array([0.62, 0.58, 0.52]) * 0.45, 0.65 * scuff)
    sm = sm - 0.25 * scuff
    sc = scratches(X, 207, 0.1, 0.03)
    col = mix(col, col * 0.6 + 0.4 * np.array([0.75, 0.72, 0.66]), 0.35 * sc)
    dirt = (1 - sstep(X[:, 2], 0.30, 0.62 + 0.06 * value_noise(X, 0.05, 209))) * legs
    dirt = np.maximum(dirt, 0.6 * np.exp(-(norm((X - v3(0, hips[1] + 0.12, hips[2] - 0.06)) * np.array([1.0, 2.0, 1.5]))
                                            / 0.11) ** 2))
    dirt = dirt * (0.6 + 0.4 * fbm(X, 0.03, 211))
    col = mix(col, np.array([0.30, 0.24, 0.17]), 0.45 * np.clip(dirt, 0, 1))
    sm = sm - 0.2 * np.clip(dirt, 0, 1)
    return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me


def stunt_height(X, b, st):
    h = grain(X, 213, 0.00004, 0.00010)
    h += stunt_relief(X, b, st)
    h += crease_height(X, b, st, 0.0008)
    # Seams: a groove each side of the zip, round the collar, round the upper arm bands.
    hips, neck = b.hips, b.B["Neck"].head
    front = X[:, 1] < hips[1] - 0.03
    h -= 0.0005 * np.exp(-((np.abs(X[:, 0]) - 0.008) / 0.0012) ** 2) * front * (X[:, 2] > hips[2] + 0.02)
    h -= 0.0006 * np.exp(-((X[:, 2] - (neck[2] + 0.018)) / 0.0015) ** 2)
    return h


class StuntHelmet(Part):
    """A big rounded full-face helmet (about 1.4x a real one) in the team colour: a wide visor window (the Visor part
    sits in it), hinge hubs, a chin bar with vents, a small spoiler; stickers (an accent stripe over the top, stars
    on the sides, the player's number on the back), scuffs."""
    step = 0.0028
    faces = 16000
    tex = 2048

    def __init__(self, H, number=1):
        self.H = H
        self.number = number
        self.c = v3(0.0, H.c[1] + 0.010, H.top - 0.058)
        self.radii = np.array([0.188, 0.210, 0.196])
        self.e = 2.3
        self.az0 = math.radians(56)
        self.el_c = math.radians(-4)
        self.el_h = math.radians(17)
        self.zcut = (self.c[2] - 0.196 * 0.93, self.c[2] - 0.196 * 0.86)        # front, back
        self.chin = (self.c + v3(0, -0.122, -0.122), np.array([0.100, 0.062, 0.058]))
        self.spoiler = (self.c + v3(0, 0.168, 0.100), np.array([0.060, 0.026, 0.009]))
        self.hubs = []
        for sx in (1, -1):
            d = np.array([sx * math.sin(self.az0 + 0.06), -math.cos(self.az0 + 0.06), math.sin(self.el_c)])
            r = self.surface(d)
            p = self.c + d * r
            self.hubs.append((p - d * 0.006, p + d * 0.010))

    def shell(self, P):
        return superellipsoid(P, self.c, self.radii, self.e)

    def surface(self, d):
        lo, hi = 0.05, 0.4
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if self.outer((self.c + d * mid)[None])[0] < 0:
                lo = mid
            else:
                hi = mid
        return hi

    def outer(self, P):
        d = self.shell(P)
        c, r = self.chin
        d = smin(d, sd_ellipsoid(P, c, r), 0.06)
        c, r = self.spoiler
        Rs = np.stack([v3(1, 0, 0), unit(v3(0, 1.0, -0.45)), unit(v3(0, 0.45, 1.0))], 1)
        d = smin(d, sd_box(P, c, r, R=Rs, rounding=0.010), 0.02)
        return d

    def angles(self, P):
        rel = P - self.c
        r = norm(rel)
        az = np.arctan2(rel[:, 0], -rel[:, 1])
        el = np.arcsin(np.clip(rel[:, 2] / np.maximum(r, 1e-9), -1, 1))
        return az, el, r

    def window(self, P):
        az, el, r = self.angles(P)
        de = (el - self.el_c) / self.el_h + 0.20 * (az / self.az0) ** 2
        return ((np.abs(az) / self.az0) ** 6 + np.abs(de) ** 6) ** (1 / 6)

    def bottom_z(self, P):
        t = sstep(P[:, 1], self.c[1] - 0.12, self.c[1] + 0.10)
        return self.zcut[0] * (1 - t) + self.zcut[1] * t

    def field(self, P):
        d = self.outer(P)
        cav = superellipsoid(P, self.c + v3(0, 0, -0.02), self.radii - 0.028, self.e)
        d = smax(d, -cav, 0.006)
        d = smax(d, self.bottom_z(P) - P[:, 2], 0.010)
        # The visor's recess.
        rec = np.maximum((self.window(P) - 1.0) * 0.16, -(self.shell(P) + 0.007))
        d = smax(d, -rec, 0.002)
        for a, b in self.hubs:
            d = smin(d, sd_cylinder(P, a, b, 0.022) - 0.002, 0.003)
        return d

    def bounds(self):
        lo = self.c - self.radii - 0.04
        hi = self.c + self.radii + 0.04
        lo[2] = self.zcut[0] - 0.03
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        col = np.tile(team, (n, 1)) * (1 + 0.02 * value_noise(X, 0.02, 221))[:, None]
        sm = np.full(n, 0.86)
        me = np.zeros(n)
        az, el, r = self.angles(X)
        rel = X - self.c
        inside = self.shell(X) < -0.012
        m = self.window(X)
        # The stripe over the top, front to back, in the accent with dark pinstripes.
        over = (rel[:, 2] > 0.06) | ((rel[:, 1] > 0.05) & (rel[:, 2] > 0.02))
        ax = np.abs(X[:, 0])
        col = np.where(((ax < 0.024) & over)[:, None], SUN, col)
        col = np.where(((ax >= 0.024) & (ax < 0.031) & over)[:, None], GUNMETAL, col)
        col = np.where(((ax >= 0.031) & (ax < 0.036) & over)[:, None], SUN, col)
        # Stars on the sides.
        for sx in (1, -1):
            c2 = np.stack([(X[:, 1] - (self.c[1] + 0.015)) * -sx, X[:, 2] - (self.c[2] + 0.020)], 1)
            ds = sd_star2(c2, 0.050, 0.022)
            sideways = X[:, 0] * sx > 0.10
            col = np.where(((ds < 0.006) & sideways)[:, None], GUNMETAL, col)
            col = np.where(((ds < 0.0) & sideways)[:, None], SUN, col)
            col = np.where(((ds < -0.016) & sideways & (c2[:, 1] > 0.010) & (c2[:, 0] < 0))[:, None],
                           mix(SUN, WHITE, 0.6), col)
        # The number on the back in a white roundel.
        c2 = np.stack([-X[:, 0], X[:, 2] - (self.c[2] - 0.040)], 1)
        back = X[:, 1] > self.c[1] + 0.12
        rr = np.linalg.norm(c2, axis=1)
        col = np.where(((rr < 0.050) & back)[:, None], GUNMETAL, col)
        col = np.where(((rr < 0.044) & back)[:, None], np.array([0.95, 0.94, 0.90]), col)
        col, _ = paint_number(col, c2, self.number, 0.056, GUNMETAL, GUNMETAL, 0.0, mask=back & (rr < 0.044))
        # Rubber: round the bottom, the visor's gasket, the hubs, the spoiler and the chin vents.
        rim = X[:, 2] < self.bottom_z(X) + 0.014
        gasket = (m >= 1.0) & (m < 1.07)
        hub = np.zeros(n, dtype=bool)
        for a, b in self.hubs:
            hub |= sd_cylinder(X, a, b, 0.022) < 0.004
        c, rs = self.spoiler
        spo = norm((X - c) / (rs + 0.012)) < 1.0
        cz = self.chin[0][2] + 0.006
        vent = (np.abs(X[:, 0]) < 0.034) & (rel[:, 1] < -0.10) & (np.abs(X[:, 2] - cz) < 0.016) & (m > 1.12)
        slot = vent & (np.abs(np.sin((X[:, 2] - cz) / 0.0042)) < 0.55)
        dark = rim | gasket | hub
        col = np.where(dark[:, None], GUNMETAL, col)
        sm = np.where(dark, 0.42, sm)
        spo_edge = spo & (norm((X - c) / (rs + 0.004)) > 1.0)
        col = np.where(spo_edge[:, None], SUN, col)
        col = np.where(vent[:, None], GUNMETAL * 1.3, col)
        col = np.where(slot[:, None], INK, col)
        col = np.where(inside[:, None], INK * 1.4, col)
        sm = np.where(inside, 0.1, sm)
        # Wear: scratches through the clear coat, a scuffed patch on the chin bar, dust low down.
        sc = scratches(X, 223, 0.35, 0.018)
        col = mix(col, mix(col, np.array([0.90, 0.88, 0.84]), 0.55), 0.7 * sc * ~inside)
        sm = sm - 0.4 * sc
        scuff = np.exp(-(norm(X - (self.c + v3(0.07, -0.17, -0.12))) / 0.045) ** 2) * sstep(fbm(X, 0.012, 225), 0.4, 0.7)
        col = mix(col, np.array([0.55, 0.53, 0.50]), 0.6 * scuff)
        dust = (1 - sstep(rel[:, 2], -0.16, -0.06)) * (0.5 + 0.5 * fbm(X, 0.02, 227)) * ~inside
        col = mix(col, np.array([0.46, 0.40, 0.32]), 0.18 * dust)
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me, self.height(X)

    def height(self, X):
        rel = X - self.c
        cz = self.chin[0][2] + 0.006
        m = self.window(X)
        vent = (np.abs(X[:, 0]) < 0.034) & (rel[:, 1] < -0.10) & (np.abs(X[:, 2] - cz) < 0.016) & (m > 1.12)
        h = -0.0012 * vent * (np.abs(np.sin((X[:, 2] - cz) / 0.0042)) < 0.55)
        # Sticker edges: a hair proud of the paint.
        for sx in (1, -1):
            c2 = np.stack([(X[:, 1] - (self.c[1] + 0.015)) * -sx, X[:, 2] - (self.c[2] + 0.020)], 1)
            ds = sd_star2(c2, 0.050, 0.022)
            h += 0.00012 * (ds < 0.006) * (X[:, 0] * sx > 0.10)
        return h

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Visor(Part):
    """The stunt helmet's visor: smoked glass in the window with a dot-matrix display behind it showing the
    character's face (amber LEDs that glow: an emission map), a reflection across it."""
    step = 0.0016
    faces = 7000
    smooth = 2
    tex = 1024

    def __init__(self, helmet, expression="happy"):
        self.h = helmet
        self.expression = expression

    def field(self, P):
        h = self.h
        s = h.shell(P)
        layer = np.abs(s + 0.0040) - 0.0026
        return smax(layer, (h.window(P) - 1.012) * 0.16, 0.002)

    def bounds(self):
        c = self.h.c
        return c + v3(-0.22, -0.26, -0.13), c + v3(0.22, -0.02, 0.10)

    def display(self, X):
        h = self.h
        az, el, r = h.angles(X)
        return np.stack([az * 0.200, (el - h.el_c) * 0.200], 1)

    def paint(self, X, N, team):
        n = len(X)
        h = self.h
        az, el, r = h.angles(X)
        t = sstep((el - h.el_c) / h.el_h, -0.9, 0.9)
        col = mix(np.array([0.05, 0.05, 0.07]), np.array([0.09, 0.07, 0.13]), t)
        p = self.display(X)
        lit, dot = led_face(p, self.expression, 0.0064, 0.112, 0.006, -0.040, 1.30, 0.95)
        col = mix(col, np.array([0.10, 0.08, 0.07]), 0.6 * dot)
        col = mix(col, LED, lit)
        glow = LED[None] * lit[:, None]
        u = az * 0.14 + (el - h.el_c) * 0.10
        streak = np.exp(-((u + 0.040) / 0.010) ** 2) + 0.5 * np.exp(-((u + 0.016) / 0.004) ** 2)
        col = mix(col, np.array([1.0, 1.0, 1.0]), 0.20 * np.clip(streak, 0, 1) * (1 - lit))
        return np.clip(col, 0, 1), np.full(n, 0.96), np.zeros(n), np.zeros(n), glow

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class RiderPlate(ShellPlate):
    """The stunt rider's armour: dark hard plastic, an accent stripe down the middle (v) or across, a vent slot,
    scuffs; the back protector carries the player's number."""
    tex = 1024

    def __init__(self, *a, stripe="along", numbered=False, **k):
        super().__init__(*a, **k)
        self.stripe = stripe
        if numbered:
            self.number = 1

    def paint(self, X, N, team):
        n = len(X)
        u, v, d2, rho = self.uv(X)
        col = np.tile(GUNMETAL * 1.2, (n, 1)) * (1 + 0.03 * value_noise(X, 0.01, 231))[:, None]
        sm = np.full(n, 0.62)
        inner = self.inner_face(X, N)
        if self.stripe == "along":
            s = np.abs(u) < 0.011
        elif self.stripe == "across":
            s = np.abs(v) < 0.009
        else:
            s = np.zeros(n, dtype=bool)
        col = np.where((s & ~inner)[:, None], SUN, col)
        rim = (d2 > -0.0045) & ~inner
        col = np.where(rim[:, None], GUNMETAL * 0.8, col)
        if hasattr(self, "number"):
            p = np.stack([u, v + 0.010], 1)
            col, on = paint_number(col, p, self.number, 0.150, SUN, np.asarray(team), 0.008, mask=~inner)
            sm = np.where(on, 0.5, sm)
        col = np.where(inner[:, None], INK * 1.5, col)
        sc = scratches(X, 233, 0.4, 0.015)
        col = mix(col, np.array([0.55, 0.55, 0.56]), 0.55 * sc * ~inner)
        sm = sm - 0.3 * sc
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), np.zeros(n), self.height(X)

    def height(self, X):
        u, v, d2, rho = self.uv(X)
        return -0.0006 * np.exp(-((d2 + 0.0055) / 0.0012) ** 2)


class KneeCap(RiderPlate):
    """The knee plate, with a knee slider (a puck) on the outside."""

    def __init__(self, *a, puck=None, **k):
        super().__init__(*a, **k)
        self.puck = puck

    def field(self, P):
        d = super().field(P)
        if self.puck is not None:
            a, b = self.puck
            d = smin(d, sd_cylinder(P, a, b, 0.034) - 0.004, 0.006)
        return d

    def bounds(self):
        lo, hi = super().bounds()
        if self.puck is not None:
            for p in self.puck:
                lo, hi = np.minimum(lo, p - 0.05), np.maximum(hi, p + 0.05)
        return lo, hi

    def paint(self, X, N, team):
        col, sm, me, h = super().paint(X, N, team)
        if self.puck is not None:
            a, b = self.puck
            on = sd_cylinder(X, a, b, 0.034) < 0.0045
            col = np.where(on[:, None], SUN * 0.95, col)
            sm = np.where(on, 0.3, sm)
            sc = scratches(X, 235, 0.6, 0.006) * on
            col = mix(col, np.array([0.85, 0.80, 0.70]), 0.6 * sc)
        return col, sm, me, h


class MotoGlove(Glove2):
    """A chunky riding glove: dark leather, a team-colour panel on the back of the hand, a hard knuckle plate with an
    accent stripe, padded finger backs, a flared gauntlet cuff with a strap."""

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        along, q = self.hand_coords(X)
        col = np.tile(GUNMETAL * 1.1, (n, 1))
        sm = np.full(n, 0.40)
        back = (q[:, 2] > self.palm_h[2] * 0.4) & (along > -0.002) & (q[:, 0] < 0.085)
        col = np.where(back[:, None], team, col)
        knu = self.on_knuckle(X)
        col = np.where(knu[:, None], GUNMETAL * 0.9, col)
        sm = np.where(knu, 0.7, sm)
        ks = knu & (np.abs(q[:, 0] - (self.knu_c - self.wrist) @ self.R[:, 0]) < 0.0055)
        col = np.where(ks[:, None], SUN, col)
        cuff = along < -0.012
        col = np.where(cuff[:, None], team * 0.92, col)
        strap = (along < -0.030) & (along > -0.056)
        col = np.where(strap[:, None], GUNMETAL, col)
        tab = strap & (q[:, 1] * self.index_sign > 0.02) & (q[:, 2] > 0.0)
        col = np.where(tab[:, None], SUN, col)
        palm = (q[:, 2] < -self.palm_h[2] * 0.2) & (along > -0.002)
        col = np.where(palm[:, None], np.array([0.30, 0.29, 0.28]), col)
        sm = np.where(palm, 0.2, sm)
        sc = scratches(X, 241, 0.4, 0.010)
        col = mix(col, np.array([0.6, 0.58, 0.55]), 0.4 * sc)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        along, q = self.hand_coords(X)
        h = grain(X, 243, 0.00012, 0.00015)
        h -= 0.0005 * (np.abs(along + 0.030) < 0.0012) + 0.0005 * (np.abs(along + 0.056) < 0.0012)
        return h


class MotoBoot(Boot2):
    """A chunky riding boot: dark leather with a team-colour side panel, an accent toe slider, a moulded shin plate,
    three buckled straps, a thick lugged sole."""

    def __init__(self, ff, shaft_r, top_z):
        a = ff.ankle + v3(0, 0.006, -0.02)
        top = ff.shaft_point(top_z)
        shin_c = a + (top - a) * 0.55 + v3(0, -(shaft_r + 0.004), 0)
        super().__init__(ff, shaft_r, top_z, toe=(0.034, 0.096, 0.062), heel=(0.022, 0.066, 0.066), sole_t=0.036,
                         straps=((0.30, 0.012), (0.72, 0.012)), shin=(shin_c, np.array([0.042, 0.018, 0.115])),
                         top_flare=0.004)
        f = ff
        self.slider = (v3(f.xc + f.sx * (f.hw + 0.024), f.toe_y + 0.040, f.zb + 0.050), np.array([0.010, 0.050, 0.026]))
        self.buckles = [c + v3(f.sx * (self.shaft_r_at((0.30, 0.72)[k]) + 0.010), -0.010, 0)
                        for k, (c, w) in enumerate(self.straps)]

    def field(self, P):
        d = super().field(P)
        c, r = self.slider
        d = smin(d, sd_box(P, c, r, rounding=0.008), 0.006)
        for bk in self.buckles:
            d = smin(d, sd_box(P, bk, np.array([0.007, 0.015, 0.012]), rounding=0.003), 0.002)
        return d

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        f = self.ff
        col = np.tile(GUNMETAL * 1.15, (n, 1))
        sm = np.full(n, 0.5)
        me = np.zeros(n)
        outside = (X[:, 0] - f.xc) * f.sx > 0.030
        t_lo = self.straps[0][0][2] - 0.016
        panel = outside & (X[:, 2] > f.zb + 0.06) & (X[:, 2] < t_lo)
        col = np.where(panel[:, None], team, col)
        c, r = self.slider
        sl = sd_box(X, c, r, rounding=0.008) < 0.003
        col = np.where(sl[:, None], SUN, col)
        sc, h_ = self.shin
        shin = norm((X - sc) / (h_ + 0.004)) < 1.0
        col = np.where(shin[:, None], GUNMETAL * 0.85, col)
        sm = np.where(shin, 0.7, sm)
        strap = self.on_strap(X)
        col = np.where(strap[:, None], GUNMETAL * 0.7, col)
        bk = np.zeros(n, dtype=bool)
        for b in self.buckles:
            bk |= sd_box(X, b, np.array([0.007, 0.015, 0.012]), rounding=0.003) < 0.0015
        col = np.where(bk[:, None], SILVER, col)
        me = np.where(bk, 1.0, me)
        sm = np.where(bk, 0.7, sm)
        sole = X[:, 2] < self.sole_t
        col = np.where(sole[:, None], np.array([0.20, 0.20, 0.21]), col)
        col = np.where((sole & (X[:, 2] > self.sole_t - 0.008))[:, None], SUN * 0.85, col)
        sm = np.where(sole, 0.25, sm)
        col = np.where(self.opening(X, N)[:, None], INK, col)
        sc = scratches(X, 251, 0.45, 0.012)
        col = mix(col, np.array([0.62, 0.60, 0.56]), 0.45 * sc)
        mud = (X[:, 2] < 0.10) & (value_noise(X, 0.012, 253) + (0.10 - X[:, 2]) * 7 > 0.55) & ~sole
        col = np.where(mud[:, None], col * 0.5 + np.array([0.26, 0.20, 0.13]) * 0.5, col)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        z = X[:, 2]
        lug = -0.0022 * ((np.abs(np.sin(X[:, 1] / 0.007)) < 0.45) | (np.abs(np.sin(X[:, 0] / 0.009)) < 0.2))
        return np.where(z < self.sole_t - 0.010, lug, grain(X, 255, 0.0001, 0.00015))


def boot_fit(ctx, side, top_u, extra=0.010):
    """A boot's shaft radius (wide enough over the suit's leg and the calf) and the top's height."""
    b, V, sst = ctx.b, ctx.V, ctx.sst
    kn, an = b.B[f"{side}LowerLeg"].head, b.B[f"{side}LowerLeg"].tail
    top_z = kn[2] + (an[2] - kn[2]) * (top_u - 1.0)
    sr = max(limb_radius(V, b, "leg", side, top_u - 0.05, sst["ankle_u"] + 0.02),
             limb_radius(b.P, b, "leg", side, top_u - 0.05, 1.95)) + extra
    return sr, top_z


def glove_cuff(ctx, side, lo=0.30, hi=0.03, extra=0.006):
    b, V, sst = ctx.b, ctx.V, ctx.sst
    return limb_radius(V, b, "arm", side, sst["wrist_u"] - lo, sst["wrist_u"] + hi) + extra


def stunt_parts(ctx):
    H, b, bones = ctx.H, ctx.b, ctx.bones
    by = {bn.name: bn for bn in bones}
    helmet = StuntHelmet(H)
    parts = dict(Helmet=helmet, Visor=Visor(helmet))
    chest = by["UpperChest"].head
    parts["Back"] = RiderPlate(ctx, v3(0.0, b.hips[1] - 0.10, chest[2] - 0.11), v3(0, 1.0, 0.0), v3(0, 0, 1.0),
                               (0.105, 0.175), 0.006, 0.009, corner=0.050, r_max=0.40, bulge=0.006, ridge=0.004,
                               stripe="none", numbered=True)
    for side, sx in (("Left", 1), ("Right", -1)):
        sh = by[f"{side}UpperArm"].head
        parts[f"Shoulder{side[0]}"] = RiderPlate(ctx, sh + v3(-sx * 0.035, 0, -0.06), v3(sx * 0.34, 0, 0.94),
                                                 v3(sx * 1.0, 0, -0.2), (0.088, 0.086), 0.005, 0.010, corner=0.04,
                                                 r_max=0.20, bulge=0.012, lames=3, lame_h=0.004, stripe="along")
        el = by[f"{side}LowerArm"].head
        parts[f"Elbow{side[0]}"] = RiderPlate(ctx, el, v3(0, 1.0, 0.25), v3(sx * 1.0, 0, 0), (0.042, 0.056),
                                              0.004, 0.007, corner=0.025, r_max=0.14, bulge=0.010, stripe="across")
        kn = by[f"{side}LowerLeg"].head
        knee = KneeCap(ctx, kn + v3(0, 0, -0.01), v3(0, -1.0, 0.0), v3(0, 0, 1.0), (0.050, 0.070), 0.005, 0.008,
                       corner=0.03, r_max=0.16, bulge=0.012, stripe="along")
        # The knee slider: a puck on the outside of the knee, standing off the suit.
        out = v3(sx, 0, 0)
        rk = surface_along(ctx, kn, out, 0.2)
        pc = kn + out * (rk + 0.004) + v3(0, -0.012, -0.01)
        knee.puck = (pc - out * 0.006, pc + out * 0.010)
        parts[f"Knee{side[0]}"] = knee
        cuff = glove_cuff(ctx, side, 0.30, 0.03, 0.006)
        parts[f"Glove{side[0]}"] = MotoGlove(ctx, side, "glove", 2.15, 0.92, cuff, cuff_len=0.092, flare=0.10,
                                             knuckle=True)
        sr, top_z = boot_fit(ctx, side, ctx.sst["boot_top_u"], 0.006)
        parts[f"Boot{side[0]}"] = MotoBoot(FootFrame(ctx.hr, bones, ctx.W, side), sr, top_z)
    return parts


# ------------------------------------------------------------------ the mascot

JERSEY = np.array([0.075, 0.078, 0.092])
PINK = np.array([0.95, 0.45, 0.55])
MOUTH = np.array([0.22, 0.035, 0.07])


def fur_height(X, seed, amp=0.0008):
    """Fur for the normal map: fine strands running down (stretched noise) in clumps."""
    strands = value_noise(X * np.array([1.0, 1.0, 0.22]), 0.0014, seed)
    clumps = value_noise(X * np.array([1.0, 1.0, 0.5]), 0.006, seed + 1)
    return amp * (0.65 * strands + 0.35 * clumps)


def fur_colour(X, base, seed):
    strands = value_noise(X * np.array([1.0, 1.0, 0.22]), 0.0014, seed)
    clumps = value_noise(X * np.array([1.0, 1.0, 0.5]), 0.006, seed + 1)
    return np.asarray(base)[None] * (0.90 + 0.10 * strands + 0.08 * clumps)[:, None]


def jersey_d(X, b, st):
    """Signed distance (metres, > 0 inside) to the jersey's edges: its hem, the short sleeves' ends, the V-neck."""
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.14) & (np.abs(X[:, 0]) > 0.19)
    hem = X[:, 2] - st["jersey_hem"]
    sleeve = np.where(on_arm, (st["sleeve_u"] - u) * 0.28, 1.0)
    neck = b.B["Neck"].head
    front = X[:, 1] < b.hips[1]
    vz = np.where(front, np.minimum(neck[2] - 0.115 + 1.15 * np.abs(X[:, 0]), neck[2] - 0.012), neck[2] - 0.018)
    collar = vz - X[:, 2]
    return np.minimum(np.minimum(hem, sleeve), collar)


def mascot_offset(X, b, st):
    jd = jersey_d(X, b, st)
    inside = sstep(jd, -0.0015, 0.0025)
    shag = 0.0035 * fbm(X, 0.018, 301) + 0.0015 * value_noise(X, 0.006, 303)
    return st["jersey_lift"] * inside + shag * (1 - inside) + suit_folds(X, b, st) * inside


def paint_mascot(X, N, b, st, team, number):
    n = len(X)
    team = np.asarray(team)
    jd = jersey_d(X, b, st)
    jer = jd > 0
    col = fur_colour(X, team, 311)
    sm = np.full(n, 0.06)
    me = np.zeros(n)
    # The jersey: dark mesh fabric, team-colour and accent bands on the sleeves and hem, a team-colour V-neck trim.
    jc = np.tile(JERSEY, (n, 1)) * (1 + 0.04 * value_noise(X, 0.01, 313))[:, None]
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.14) & (np.abs(X[:, 0]) > 0.19)
    su = st["sleeve_u"]
    band = on_arm & (u > su - 0.17) & (u < su - 0.06)
    pin = on_arm & (((u > su - 0.06) & (u < su - 0.04)) | ((u > su - 0.19) & (u < su - 0.17)))
    hz = X[:, 2] - st["jersey_hem"]
    hband = ~on_arm & (hz > 0.030) & (hz < 0.070)
    hpin = ~on_arm & (((hz > 0.070) & (hz < 0.080)) | ((hz > 0.020) & (hz < 0.030)))
    jc = np.where((band | hband)[:, None], team, jc)
    jc = np.where((pin | hpin)[:, None], SUN, jc)
    neck = b.B["Neck"].head
    front = X[:, 1] < b.hips[1]
    vz = np.where(front, np.minimum(neck[2] - 0.115 + 1.15 * np.abs(X[:, 0]), neck[2] - 0.012), neck[2] - 0.018)
    trim = (vz - X[:, 2]) < 0.018
    jc = np.where(trim[:, None], team, jc)
    # Numbers: big on the back, small on the front's left.
    back = X[:, 1] > b.hips[1] + 0.03
    pb = np.stack([-X[:, 0], X[:, 2] - (neck[2] - 0.255)], 1)
    jc, _ = paint_number(jc, pb, number, 0.20, team, SUN, 0.010, mask=back & ~on_arm)
    pf = np.stack([X[:, 0] - 0.085, X[:, 2] - (neck[2] - 0.175)], 1)
    jc, _ = paint_number(jc, pf, number, 0.070, team, SUN, 0.005, mask=front & ~on_arm)
    # A grass stain on the front, worn hem.
    stain = np.exp(-(norm((X - v3(-0.08, -0.2, b.hips[2] + 0.12)) * np.array([1.0, 0.3, 1.6])) / 0.05) ** 2)
    stain *= sstep(fbm(X, 0.015, 317), 0.4, 0.7) * front
    jc = mix(jc, np.array([0.20, 0.26, 0.10]), 0.5 * stain)
    col = np.where(jer[:, None], jc, col)
    sm = np.where(jer, 0.28, sm)
    # Fur: dusty low on the legs.
    dust = (1 - sstep(X[:, 2], 0.10, 0.36)) * (0.6 + 0.4 * fbm(X, 0.03, 319)) * ~jer
    col = mix(col, np.array([0.45, 0.40, 0.33]), 0.25 * dust)
    return np.clip(col, 0, 1), sm, me


def mascot_height(X, b, st):
    jd = jersey_d(X, b, st)
    jer = sstep(jd, -0.001, 0.001)
    # Jersey mesh: a fine grid of holes; a hem stitch.
    g = 0.0024
    mesh = np.cos(TAU * X[:, 0] / g) * np.cos(TAU * X[:, 2] / g)
    h = jer * (-0.00005 * (mesh > 0.6) - 0.0005 * np.exp(-((jd - 0.008) / 0.0012) ** 2))
    h += (1 - jer) * fur_height(X, 311)
    h += jer * crease_height(X, b, st, 0.0005)
    return h


class MascotHead2(Part):
    """The mascot's foam head, about 1.5x round 1's: a big round dome on a fur-trimmed neck opening, a lighter muzzle,
    a round nose, felt tufts on top; felt eyes, brows and a mouth painted on (they change with the expression)."""
    step = 0.0034
    faces = 18000
    tex = 2048

    def __init__(self, H, expression="bright"):
        self.H = H
        self.expression = expression
        self.base_z = H.neck[2] + 0.014
        self.radii = np.array([0.300, 0.282, 0.290])
        self.c = v3(0.0, H.c[1] + 0.014, self.base_z + 0.262)
        self.nose = self.on_dome(0.0, -0.13, 0.018)
        self.muzzle = self.on_dome(0.0, -0.36, -0.055)
        self.tufts = [self.on_dome(a, 1.30, -0.01) for a in (-0.55, 0.0, 0.55)]
        self.eye_z = self.c[2] + 0.050
        self.mouth_z = self.c[2] - 0.135
        self.neck_c = v3(0.0, self.c[1] + 0.004, self.base_z + 0.006)

    def dome(self, P):
        return sd_ellipsoid(P, self.c, self.radii)

    def on_dome(self, az, el, out):
        d = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
        lo, hi = 0.05, 0.5
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if self.dome((self.c + d * mid)[None])[0] < 0:
                lo = mid
            else:
                hi = mid
        return self.c + d * (hi + out), d

    def features(self, P):
        f = {}
        c, n = self.nose
        f["nose"] = sd_ellipsoid(P, c, (0.052, 0.038, 0.040))
        c, n = self.muzzle
        f["muzzle"] = sd_ellipsoid(P, c, (0.165, 0.090, 0.112))
        tufts = []
        for k, (p, n) in enumerate(self.tufts):
            tip = p + n * 0.075 + v3(0, 0.03, 0.02) + v3((k - 1) * 0.02, 0, 0)
            tufts.append(sd_capsule(P, p - n * 0.02, tip, 0.032, 0.006))
        f["tuft"] = np.minimum.reduce(tufts)
        return f

    def field(self, P):
        d = self.dome(P)
        f = self.features(P)
        d = smin(d, f["muzzle"], 0.05)
        d = smin(d, f["nose"], 0.012)
        d = smin(d, f["tuft"], 0.02)
        # The neck opening: a fur ring round a hole in the bottom.
        d = smax(d, self.base_z - P[:, 2], 0.02)
        ring = torus(P, self.neck_c, v3(0, 0, 1.0), 0.118, 0.026)
        d = smin(d, ring, 0.02)
        hole = sd_cylinder(P, self.neck_c - v3(0, 0, 0.2), self.neck_c + v3(0, 0, 0.10), 0.095)
        return smax(d, -hole, 0.01)

    def bounds(self):
        lo = self.c - self.radii - 0.05
        hi = self.c + self.radii + 0.05
        hi[2] += 0.08
        lo[1] -= 0.06
        lo[2] = self.base_z - 0.06
        return lo, hi

    def face2(self, X):
        return np.stack([X[:, 0], X[:, 2]], 1)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        f = self.features(X)
        col = fur_colour(X, team, 331) * 0 + team * (1 + 0.05 * value_noise(X, 0.004, 333))[:, None]
        sm = np.full(n, 0.06)
        front = X[:, 1] < self.c[1] - 0.12
        # The muzzle: a lighter tint of the team colour.
        muz = (f["muzzle"] < 0.004) & front
        col = np.where(muz[:, None], mix(team, CREAM, 0.62), col)
        ring = (X[:, 2] < self.base_z + 0.030) & (norm((X - self.neck_c) * np.array([1, 1, 0])) > 0.08)
        col = np.where(ring[:, None], fur_colour(X, team * 0.8, 335), col)
        inside = norm((X - self.neck_c) * np.array([1, 1, 0])) < 0.10
        col = np.where((inside & (X[:, 2] > self.base_z - 0.01))[:, None], INK * 1.5, col)
        tuft = f["tuft"] < 0.003
        col = np.where(tuft[:, None], fur_colour(X, team * 0.78, 337), col)
        # Cheeks.
        for sx in (1, -1):
            cc = v3(sx * 0.165, self.c[1] - 0.22, self.c[2] - 0.075)
            w = np.exp(-(norm(X - cc) / 0.045) ** 2) * 0.55 * front
            col = mix(col, PINK, w)
        # The face.
        p = self.face2(X)
        L = face_layers(np.stack([p[:, 0], p[:, 1] - self.eye_z], 1), self.expression, 0.205, 0.0, 0.0, 2.45, 1.0,
                        brows=True)
        M = face_layers(np.stack([p[:, 0], p[:, 1] - self.mouth_z], 1), self.expression, 9.0, 0.0, 0.0, 1.0, 2.1)
        on = front & (X[:, 1] < self.c[1] - 0.16)
        col = mix(col, np.array([0.97, 0.96, 0.92]), L["white"] * on)
        col = mix(col, INK, L["pupil"] * on)
        col = mix(col, np.array([1.0, 1.0, 1.0]), L["shine"] * on)
        col = mix(col, INK, L["line"] * on)
        col = mix(col, MOUTH, M["dark"] * on)
        col = mix(col, PINK, M["tongue"] * on)
        col = mix(col, np.array([0.97, 0.96, 0.92]), M["teeth"] * on)
        col = mix(col, INK, M["line"] * on)
        nose = f["nose"] < 0.003
        col = np.where(nose[:, None], INK * 1.3, col)
        sm = np.where(nose, 0.72, sm)
        for sx in (1, -1):
            hl = self.nose[0] + v3(sx * 0.0 - 0.016, -0.026, 0.020)
            col = np.where((nose & (norm(X - hl) < 0.011))[:, None], np.array([0.85, 0.85, 0.88]), col)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        f = self.features(X)
        h = 0.0005 * value_noise(X, 0.0022, 341) + 0.0003 * value_noise(X, 0.0009, 342)
        # Seams: down the middle of the back of the head, round the muzzle.
        back = X[:, 1] > self.c[1]
        h -= 0.0010 * np.exp(-(X[:, 0] / 0.0018) ** 2) * back
        h -= 0.0008 * np.exp(-((f["muzzle"] - 0.006) / 0.0018) ** 2) * (X[:, 1] < self.c[1] - 0.12)
        tuft = f["tuft"] < 0.004
        h += tuft * fur_height(X, 343, 0.0012)
        ring = X[:, 2] < self.base_z + 0.030
        h += ring * fur_height(X, 344, 0.0012)
        return h

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class FloppyFoot(Part):
    """A big foam mascot foot: a long rounded paddle with three toes, drooping a little at the front, furry on top
    with dark pads under it, a fluffy cuff over the suit's ankle. The front bends with the toes (floppy)."""
    step = 0.0030
    faces = 9000
    tex = 1024

    def __init__(self, ff, ankle_r):
        self.ff = f = ff
        self.ankle_r = ankle_r
        sx = f.sx
        L = 0.54
        y_heel = f.heel_y + 0.050
        self.y_tip = y_heel - L
        self.body = (v3(f.xc + sx * 0.008, y_heel - 0.190, 0.078), np.array([0.128, 0.205, 0.086]))
        self.toes = []
        for k, (dx, dy) in enumerate(((-0.076, 0.018), (0.0, 0.0), (0.076, 0.018))):
            c = v3(f.xc + sx * 0.012 + dx * sx, self.y_tip + 0.080 + dy, 0.056)
            self.toes.append((c, np.array([0.066, 0.084, 0.060])))
        self.cuff = (f.ankle + v3(0, 0.004, 0.040), ankle_r + 0.022)

    def field(self, P):
        c, r = self.body
        d = sd_ellipsoid(P, c, r)
        for c, r in self.toes:
            # Toes droop: lower toward the tip.
            d = smin(d, sd_ellipsoid(P, c, r), 0.022)
        c, rr = self.cuff
        cuff = sd_capsule(P, c - v3(0, 0, 0.040), c + v3(0, 0, 0.035), rr, rr - 0.012)
        d = smin(d, cuff, 0.04)
        return smax(d, -P[:, 2], 0.004)

    def bounds(self):
        f = self.ff
        r = self.cuff[1] + 0.04
        lo = np.array([min(f.xc - 0.18, self.cuff[0][0] - r), self.y_tip - 0.04, -0.01])
        hi = np.array([max(f.xc + 0.18, self.cuff[0][0] + r), max(f.heel_y + 0.10, self.cuff[0][1] + r),
                       self.cuff[0][2] + 0.075 + r])
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        col = fur_colour(X, team, 351)
        sm = np.full(n, 0.06)
        sole = X[:, 2] < 0.010
        col = np.where(sole[:, None], INK * 1.8, col)
        # Dark felt pads on the toes' tips, a stitched seam between them.
        pads = np.zeros(n, dtype=bool)
        for c, r in self.toes:
            pads |= (norm((X - (c + v3(0, -r[1] * 0.55, -0.01))) / (r * np.array([0.7, 0.45, 0.6]))) < 1.0) & \
                (X[:, 2] < c[2] + 0.010)
        col = np.where(pads[:, None], INK * 1.6, col)
        cuff = X[:, 2] > self.ff.ankle[2] - 0.02
        col = np.where(cuff[:, None], fur_colour(X, team * 0.82, 353), col)
        dust = (1 - sstep(X[:, 2], 0.0, 0.05)) * (0.6 + 0.4 * fbm(X, 0.02, 355))
        col = mix(col, np.array([0.42, 0.37, 0.30]), 0.35 * dust * ~sole)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        return fur_height(X, 357, 0.0011) * (X[:, 2] > 0.012)

    def weights(self, V):
        f = self.ff
        w_leg = sstep(V[:, 2], f.ankle[2] + 0.01, f.ankle[2] + 0.07)
        w_toe = sstep(f.ball[1] - V[:, 1], 0.0, 0.10) * (1 - w_leg) * 0.85
        return {f"{f.side}LowerLeg": w_leg, f"{f.side}Foot": (1 - w_leg) - w_toe, f"{f.side}Toes": w_toe}


class MascotGlove(Glove2):
    """Dark four-finger cartoon gloves (three fingers and a thumb), three stitched lines on the back, a fluffy
    team-colour cuff roll."""

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        along, q = self.hand_coords(X)
        col = np.tile(INK * 2.0, (n, 1)) * (1 + 0.05 * value_noise(X, 0.003, 361))[:, None]
        sm = np.full(n, 0.10)
        cuff = along < -0.010
        col = np.where(cuff[:, None], fur_colour(X, team, 363), col)
        stitch = self.stitches(X)
        col = mix(col, np.array([0.30, 0.30, 0.33]), stitch)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def stitches(self, X):
        along, q = self.hand_coords(X)
        back = (q[:, 2] > self.palm_h[2] * 0.3) & (along > 0.012) & (along < 0.075)
        y = q[:, 1] * self.index_sign
        lines = np.zeros(len(X))
        for y0 in (-0.016, 0.0, 0.016):
            lines = np.maximum(lines, np.exp(-((y - y0) / 0.0018) ** 2))
        dash = (np.sin(along / 0.0016) > -0.2)
        return lines * back * dash

    def height(self, X):
        along, q = self.hand_coords(X)
        h = 0.0002 * value_noise(X, 0.002, 365) - 0.0006 * self.stitches(X)
        return h + (along < -0.010) * fur_height(X, 367, 0.001)


def mascot_parts(ctx):
    head = MascotHead2(ctx.H)
    parts = dict(Head=head)
    for side in ("Left", "Right"):
        cuff = glove_cuff(ctx, side, 0.20, 0.03, 0.004)
        parts[f"Glove{side[0]}"] = MascotGlove(ctx, side, "cartoon", 2.25, 0.84, cuff, cuff_len=0.07)
        ar = limb_radius(ctx.V, ctx.b, "leg", side, 1.70, 1.84)
        parts[f"Foot{side[0]}"] = FloppyFoot(FootFrame(ctx.hr, ctx.bones, ctx.W, side), ar)
    return parts


# ------------------------------------------------------------------ shells that follow the suit, by region

class RegionShell(Part):
    """A hard or padded layer off .. off + th from the suit (measured to its mesh) wherever region(P) < 0 (a field
    the subclass defines, in metres), its edges rounded; extras(P) adds fixtures (bolts, buckles). Subclasses
    paint."""
    step = 0.0024
    faces = 9000
    smooth = 2

    def __init__(self, ctx, off, th, lo, hi, k=0.004):
        self.ctx = ctx
        self.off, self.th, self.k = off, th, k
        self.lo, self.hi = np.asarray(lo, dtype=np.float64), np.asarray(hi, dtype=np.float64)

    def region(self, P):
        raise NotImplementedError

    def thickness(self, P):
        return np.full(len(P), self.th)

    def extras(self, P):
        return None

    def field(self, P):
        r = self.region(P)
        s = np.full(len(P), 0.06)
        near = r < 0.012
        s[near] = suit_distance(self.ctx, P[near], 0.06)
        shell = np.maximum(self.off - s, s - (self.off + self.thickness(P)))
        d = smax(shell, r, self.k)
        e = self.extras(P)
        return d if e is None else smin(d, e, 0.003)

    def bounds(self):
        return self.lo, self.hi

    def weights(self, V):
        return follow_suit(self.ctx, V)


# ------------------------------------------------------------------ the deep-sea diver (after the US Navy Mark V)

COPPER = np.array([0.76, 0.42, 0.22])
BRASS = np.array([0.82, 0.62, 0.27])
LEATHER = np.array([0.30, 0.18, 0.10])
LEAD = np.array([0.40, 0.41, 0.43])
RUBBER = np.array([0.075, 0.07, 0.07])
VERDIGRIS = np.array([0.32, 0.58, 0.50])


def port_frame(d):
    d = unit(np.asarray(d, dtype=np.float64))
    up = v3(0, 0, 1.0) if abs(d[2]) < 0.8 else v3(0, -1.0, 0)
    return basis(d, up)


class DiverBonnet(Part):
    """The diving helmet's bonnet, about 1.4x a Mark V's: a spun-copper dome on a brass neck ring, a big front port (the
    Port part's glass sits in it), two side ports and a top port behind brass guard bars, the air inlet's gooseneck at
    the back, an exhaust valve on the right; verdigris in the creases, dents and polish wear."""
    step = 0.0028
    faces = 22000
    tex = 2048

    def __init__(self, H):
        self.H = H
        self.R = 0.205
        self.c = v3(0.0, H.c[1] + 0.020, H.c[2] + 0.062)
        self.ring_z = self.c[2] - 0.198
        self.ports = []
        for d, r, bars in ((v3(0, -1.0, -0.06), 0.086, 0), (v3(1.0, -0.22, 0.02), 0.060, 3),
                           (v3(-1.0, -0.22, 0.02), 0.060, 3), (v3(0, -0.45, 0.89), 0.042, 2)):
            d = unit(d)
            self.ports.append((self.c + d * self.R, d, r, bars))
        self.goose = [self.c + unit(v3(-0.30, 0.80, 0.52)) * (self.R - 0.01)]
        g0 = self.goose[0]
        self.goose += [g0 + v3(-0.006, 0.040, 0.034), g0 + v3(-0.010, 0.088, 0.018), g0 + v3(-0.012, 0.106, -0.030)]
        self.valve = (self.c + unit(v3(0.62, -0.62, -0.48)) * (self.R - 0.006), unit(v3(0.62, -0.62, -0.48)))
        self.dents = [(self.c + unit(v3(0.5, 0.3, 0.6)) * self.R, 0.035, 0.004),
                      (self.c + unit(v3(-0.6, -0.2, 0.5)) * self.R, 0.028, 0.003),
                      (self.c + unit(v3(0.2, 0.9, -0.1)) * self.R, 0.030, 0.0035)]

    def dome(self, P):
        d = norm(P - self.c) - self.R
        for p, r, depth in self.dents:
            d = d + depth * np.exp(-(norm(P - p) / r) ** 2)
        # The neck: the dome narrows into a short skirt on the ring.
        skirt = sd_capped_cone(P, v3(self.c[0], self.c[1], self.ring_z), v3(self.c[0], self.c[1], self.c[2] - 0.14),
                               0.118, 0.140)
        return smin(d, skirt, 0.03)

    def port_local(self, P, port):
        p, d, r, bars = port
        q = P - p
        h = q @ d
        rho = norm(q - h[:, None] * d)
        return h, rho

    def rims(self, P):
        out = np.full(len(P), 1.0)
        for port in self.ports:
            p, d, r, bars = port
            h, rho = self.port_local(P, port)
            rim = np.maximum(np.abs(rho - (r + 0.010)) - 0.011, np.abs(h - 0.006) - 0.016)
            out = np.minimum(out, rim)
            if bars:
                F = port_frame(d)
                for k in range(bars):
                    x = (k - (bars - 1) / 2) * r * (0.70 if bars == 3 else 0.62)
                    a = p + F[:, 0] * x + F[:, 1] * (r + 0.012) + d * 0.020
                    b = p + F[:, 0] * x - F[:, 1] * (r + 0.012) + d * 0.020
                    out = np.minimum(out, sd_capsule(P, a, b, 0.0062))
        return out

    def fittings(self, P):
        g = self.goose
        d = np.full(len(P), 1.0)
        for a, b in zip(g[:-1], g[1:]):
            d = np.minimum(d, sd_capsule(P, a, b, 0.017))
        d = np.minimum(d, torus(P, g[-1], unit(g[-1] - g[-2]), 0.019, 0.006))
        p, n = self.valve
        d = np.minimum(d, sd_cylinder(P, p - n * 0.01, p + n * 0.030, 0.020) - 0.002)
        d = np.minimum(d, sd_cylinder(P, p + n * 0.030, p + n * 0.040, 0.012))
        ring = torus(P, v3(self.c[0], self.c[1], self.ring_z + 0.006), v3(0, 0, 1.0), 0.128, 0.013)
        return np.minimum(d, ring)

    def field(self, P):
        d = self.dome(P)
        for port in self.ports:
            p, dd, r, bars = port
            h, rho = self.port_local(P, port)
            d = smax(d, -np.maximum(rho - r, -(h + 0.014)), 0.002)
        d = smin(d, self.rims(P), 0.004)
        d = smin(d, self.fittings(P), 0.004)
        d = smax(d, (self.ring_z - 0.004) - P[:, 2], 0.004)
        return d

    def bounds(self):
        lo = self.c - self.R - 0.05
        hi = self.c + self.R + 0.05
        hi[1] += 0.08
        lo[2] = self.ring_z - 0.04
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(COPPER, (n, 1)) * (1 + 0.06 * fbm(X, 0.03, 401))[:, None]
        sm = np.full(n, 0.62)
        me = np.ones(n)
        brass = (self.rims(X) < 0.004) | (self.fittings(X) < 0.004)
        col = np.where(brass[:, None], BRASS * (1 + 0.05 * fbm(X, 0.02, 403))[:, None], col)
        sm = np.where(brass, 0.70, sm)
        # Glass in the side and top ports: dark, glossy (not lit).
        glass = np.zeros(n, dtype=bool)
        for port in self.ports[1:]:
            h, rho = self.port_local(X, port)
            glass |= (rho < port[2] - 0.001) & (h < -0.006)
        col = np.where(glass[:, None], np.array([0.04, 0.06, 0.07]), col)
        me = np.where(glass, 0.0, me)
        sm = np.where(glass, 0.95, sm)
        # Verdigris in the creases round the fittings and low on the dome; polish wear on the top.
        near = np.exp(-np.maximum(np.minimum(self.rims(X), self.fittings(X)), 0) / 0.010)
        low = 1 - sstep(X[:, 2] - self.c[2], -0.16, -0.06)
        g = np.clip(0.8 * near + 0.5 * low, 0, 1) * sstep(fbm(X, 0.012, 405), 0.45, 0.75) * ~glass
        col = mix(col, VERDIGRIS, 0.75 * g)
        me = me * (1 - 0.8 * g)
        sm = sm - 0.4 * g
        polish = sstep(X[:, 2] - self.c[2], 0.10, 0.20) * ~brass
        col = mix(col, COPPER * 1.25, 0.35 * polish)
        sc = scratches(X, 407, 0.3, 0.012) * ~glass
        col = mix(col, np.array([0.95, 0.72, 0.55]), 0.35 * sc)
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me, self.height(X)

    def height(self, X):
        h = 0.00015 * value_noise(X, 0.004, 409)
        # Hammer marks on the copper.
        h += 0.00025 * value_noise(X, 0.011, 411)
        return h

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class DiverPort(Part):
    """The front port's glass: the character's eyes peeking out of the dark inside, a greenish tint, reflections."""
    step = 0.0012
    faces = 4000
    smooth = 2
    tex = 1024

    def __init__(self, bonnet, expression="bright"):
        self.b = bonnet
        self.port = bonnet.ports[0]
        self.expression = expression
        self.F = port_frame(self.port[1])

    def field(self, P):
        p, d, r, bars = self.port
        h, rho = self.b.port_local(P, self.port)
        dome = h - (-0.008 + 0.006 * (1 - (rho / r) ** 2))
        return np.maximum(np.maximum(np.abs(dome) - 0.0025, rho - (r + 0.004)), 0)  + \
            np.minimum(np.maximum(np.abs(dome) - 0.0025, rho - (r + 0.004)), 0)

    def bounds(self):
        p, d, r, bars = self.port
        return p - r - 0.03, p + r + 0.03

    def paint(self, X, N, team):
        n = len(X)
        p, d, r, bars = self.port
        q = (X - p) @ self.F
        face = np.stack([q[:, 0], q[:, 1] + 0.004], 1)
        L = face_layers(face, self.expression, 0.074, 0.0, -9.0, 1.35, 1.0)
        col = np.tile(np.array([0.025, 0.04, 0.05]), (n, 1))
        tint = np.array([0.93, 0.97, 0.90])
        col = mix(col, tint, L["white"])
        col = mix(col, INK, L["pupil"])
        col = mix(col, tint, L["line"])
        col = mix(col, np.array([1.0, 1.0, 1.0]), L["shine"])
        u = q[:, 0] * 0.6 + q[:, 1]
        streak = np.exp(-((u - 0.045) / 0.008) ** 2) + 0.6 * np.exp(-((u - 0.020) / 0.003) ** 2)
        col = mix(col, np.array([0.85, 0.95, 0.92]), 0.30 * np.clip(streak, 0, 1))
        return np.clip(col, 0, 1), np.full(n, 0.96), np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Corselet(RegionShell):
    """The diving dress's breastplate: copper over the shoulders, chest and back (an oval seen from above), brass
    brails along its edge held by wing nuts, a brass neck ring for the bonnet."""
    tex = 2048
    faces = 14000

    def __init__(self, ctx, bonnet):
        self.bn = bonnet
        self.axis = v3(0.0, bonnet.c[1] - 0.004, 0.0)
        self.top = bonnet.ring_z + 0.004
        super().__init__(ctx, 0.016, 0.012, v3(-0.36, -0.30, 1.18), v3(0.36, 0.30, self.top + 0.04), k=0.006)
        self.nuts = []
        for k in range(12):
            th = (k + 0.5) / 12 * TAU
            d = v3(math.sin(th), -math.cos(th), 0)
            z = self.edge_z(np.array([th]))[0] + 0.030
            c0 = v3(self.axis[0], self.axis[1], z)
            r = surface_along(ctx, c0, d, 0.5)
            self.nuts.append((c0 + d * (r + self.off + self.th + 0.004), d))

    def edge_z(self, th):
        return 1.300 + 0.115 * np.sin(th) ** 2

    def edge_r(self, th):
        return 1.0 / np.sqrt((np.sin(th) / 0.290) ** 2 + (np.cos(th) / 0.235) ** 2)

    def polar(self, P):
        rel = P - self.axis
        th = np.arctan2(rel[:, 0], -rel[:, 1])
        return th, np.hypot(rel[:, 0], rel[:, 1])

    def region(self, P):
        th, rh = self.polar(P)
        return np.maximum(np.maximum(self.edge_z(th) - P[:, 2], rh - self.edge_r(th)), P[:, 2] - self.top)

    def extras(self, P):
        d = np.full(len(P), 1.0)
        for c, n in self.nuts:
            d = np.minimum(d, sd_cylinder(P, c - n * 0.006, c + n * 0.008, 0.010))
            F = port_frame(n)
            d = np.minimum(d, sd_box(P, c + n * 0.012, np.array([0.022, 0.006, 0.004]), R=F, rounding=0.002))
        ring = sd_capped_cone(P, v3(self.axis[0], self.axis[1], self.top - 0.030), v3(self.axis[0], self.axis[1],
                                                                                       self.top + 0.002), 0.150, 0.134)
        ring = smax(ring, -sd_cylinder(P, v3(0, self.axis[1], self.top - 0.06), v3(0, self.axis[1], self.top + 0.02),
                                       0.112), 0.003)
        return np.minimum(d, ring)

    def bounds(self):
        lo, hi = super().bounds()
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        th, rh = self.polar(X)
        col = np.tile(COPPER, (n, 1)) * (1 + 0.06 * fbm(X, 0.03, 421))[:, None]
        sm = np.full(n, 0.60)
        me = np.ones(n)
        edge = (X[:, 2] - self.edge_z(th) < 0.034) | (self.edge_r(th) - rh < 0.020)
        nut = np.zeros(n, dtype=bool)
        for c, nn in self.nuts:
            nut |= norm(X - c) < 0.028
        ring = X[:, 2] > self.top - 0.036
        brass = edge | nut | ring
        col = np.where(brass[:, None], BRASS * (1 + 0.05 * fbm(X, 0.02, 423))[:, None], col)
        sm = np.where(brass, 0.72, sm)
        g = sstep(fbm(X, 0.012, 425), 0.5, 0.78) * (edge | nut)
        col = mix(col, VERDIGRIS, 0.7 * g)
        me = me * (1 - 0.8 * g)
        sc = scratches(X, 427, 0.3, 0.012)
        col = mix(col, np.array([0.95, 0.72, 0.55]), 0.3 * sc)
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me, self.height(X)

    def height(self, X):
        return 0.00025 * value_noise(X, 0.011, 429) + 0.00012 * value_noise(X, 0.004, 431)

    def weights(self, V):
        # Rigid copper over the chest and back; only the shoulders' ends bend with the suit.
        return rigid_blend(self.ctx, V, "UpperChest", 1 - sstep(np.abs(V[:, 0]), 0.13, 0.25))


class WeightBelt(RegionShell):
    """A thick leather belt with lead weights round it, a brass buckle at the front and a knife in a brass-tipped
    sheath on the left hip."""
    tex = 1024
    faces = 12000

    def __init__(self, ctx, z0):
        self.z0, self.hh = z0, 0.032
        super().__init__(ctx, 0.004, 0.010, v3(-0.36, -0.34, z0 - 0.26), v3(0.36, 0.34, z0 + 0.08), k=0.003)
        b = ctx.b
        self.axis = v3(0.0, b.hips[1], z0)
        self.weights_at = []
        for th in (-2.45, -1.45, -0.55, 0.55, 1.45, 2.45):
            d = v3(math.sin(th), -math.cos(th), 0)
            r = surface_along(ctx, self.axis, d, 0.5)
            self.weights_at.append((self.axis + d * (r + self.off + self.th + 0.012), d))
        d = v3(0, -1.0, 0)
        r = surface_along(ctx, self.axis, d, 0.5)
        self.buckle = (self.axis + d * (r + self.off + self.th + 0.004), d)
        d = unit(v3(0.95, -0.30, 0))
        r = surface_along(ctx, self.axis + v3(0, 0, -0.08), d, 0.5)
        self.knife = (self.axis + v3(0, 0, -0.085) + d * (r + 0.030), d)

    def region(self, P):
        rel = P - self.axis
        return np.maximum(np.abs(P[:, 2] - self.z0) - self.hh, np.hypot(rel[:, 0], rel[:, 1]) - 0.32)

    def extras(self, P):
        d = np.full(len(P), 1.0)
        for c, n in self.weights_at:
            F = port_frame(n)
            d = np.minimum(d, sd_box(P, c, np.array([0.036, 0.030, 0.012]), R=F, rounding=0.006))
        c, n = self.buckle
        F = port_frame(n)
        frame = sd_box(P, c, np.array([0.034, 0.030, 0.005]), R=F, rounding=0.004)
        frame = smax(frame, -sd_box(P, c, np.array([0.020, 0.018, 0.02]), R=F, rounding=0.003), 0.002)
        d = np.minimum(d, frame)
        c, n = self.knife
        sheath = sd_capsule(P, c + v3(0, 0, 0.060), c - v3(0, 0, 0.090), 0.022, 0.010)
        handle = sd_capsule(P, c + v3(0, 0, 0.070), c + v3(0, 0, 0.140), 0.014)
        guard = sd_box(P, c + v3(0, 0, 0.066), np.array([0.032, 0.012, 0.006]), rounding=0.003)
        return np.minimum(np.minimum(d, sheath), np.minimum(handle, guard))

    def bounds(self):
        return self.lo, self.hi

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(LEATHER, (n, 1)) * (1 + 0.08 * fbm(X, 0.02, 441))[:, None]
        sm = np.full(n, 0.35)
        me = np.zeros(n)
        lead = np.zeros(n, dtype=bool)
        for c, nn in self.weights_at:
            lead |= sd_box(X, c, np.array([0.036, 0.030, 0.012]), R=port_frame(nn), rounding=0.006) < 0.002
        col = np.where(lead[:, None], LEAD * (1 + 0.08 * fbm(X, 0.01, 443))[:, None], col)
        sm = np.where(lead, 0.3, sm)
        me = np.where(lead, 0.6, me)
        c, nn = self.buckle
        bk = sd_box(X, c, np.array([0.034, 0.030, 0.006]), R=port_frame(nn), rounding=0.004) < 0.002
        c, nn = self.knife
        sheath = sd_capsule(X, c + v3(0, 0, 0.060), c - v3(0, 0, 0.090), 0.022, 0.010) < 0.003
        tip = sheath & (X[:, 2] < c[2] - 0.050)
        handle = sd_capsule(X, c + v3(0, 0, 0.070), c + v3(0, 0, 0.140), 0.014) < 0.003
        guard = sd_box(X, c + v3(0, 0, 0.066), np.array([0.032, 0.012, 0.006]), rounding=0.003) < 0.002
        col = np.where(sheath[:, None], LEATHER * 0.8, col)
        brass = bk | tip | guard
        col = np.where(brass[:, None], BRASS, col)
        me = np.where(brass, 1.0, me)
        sm = np.where(brass, 0.65, sm)
        col = np.where(handle[:, None], np.array([0.20, 0.12, 0.07]), col)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        h = 0.0002 * value_noise(X, 0.003, 445)
        h -= 0.0005 * np.exp(-((np.abs(X[:, 2] - self.z0) - (self.hh - 0.006)) / 0.0012) ** 2)
        return h


def make_hose(pts, bones, seed=0):
    from mq.costumes import Duct

    class _Hose(Duct):
        tex = 1024

        def paint(self, X, N, team):
            n = len(X)
            s, i = self.axis_coords(X)
            rel = X - self.C[i]
            rr = norm(rel)
            crease = sstep(rr - self.radius(s, self.L), -self.amp * 0.5, self.amp * 0.35)
            col = np.tile(RUBBER * 1.6, (n, 1)) * (0.75 + 0.25 * crease)[:, None]
            # Brass fittings at both ends, a team-colour tape band in the middle.
            ends = (s < 0.030) | (s > self.L - 0.030)
            col = np.where(ends[:, None], BRASS, col)
            band = np.abs(s - self.L * 0.5) < 0.020
            col = np.where(band[:, None], np.asarray(team), col)
            me = np.where(ends, 1.0, 0.0)
            return np.clip(col, 0, 1), np.where(ends, 0.7, 0.45 + 0.15 * crease), me, self.height(X)

        def height(self, X):
            return 0.00015 * value_noise(X, 0.003, 451 + self.seed)

    return _Hose(pts, (0.019, 0.019), bones, pitch=0.016, around=24, per_pitch=6, amp=0.0030, blend=0.05, seed=seed)


class DiverGlove(Glove2):
    """Thick black rubber gloves with a ribbed rubber cuff and a brass cuff ring."""

    def paint(self, X, N, team):
        n = len(X)
        along, q = self.hand_coords(X)
        col = np.tile(RUBBER * 1.3, (n, 1)) * (1 + 0.05 * value_noise(X, 0.004, 461))[:, None]
        sm = np.full(n, 0.55)
        me = np.zeros(n)
        ring = np.abs(along + 0.050) < 0.006
        col = np.where(ring[:, None], BRASS, col)
        me = np.where(ring, 1.0, me)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        along, q = self.hand_coords(X)
        return np.where(along < -0.012, 0.0005 * np.cos(TAU * along / 0.007), 0.00015 * value_noise(X, 0.003, 463))


class DiverBoot(Boot2):
    """Weighted diving boots: a thick lead sole, a brass toe cap, a leather upper with two buckled straps."""

    def __init__(self, ff, shaft_r, top_z):
        super().__init__(ff, shaft_r, top_z, toe=(0.036, 0.098, 0.064), heel=(0.024, 0.068, 0.068), sole_t=0.056,
                         straps=((0.12, 0.013), (0.62, 0.013)), top_flare=0.006)
        f = ff
        tc, tr = self.toe
        self.cap = (tc + v3(0, -0.018, 0.006), tr * np.array([1.06, 0.80, 0.98]))
        self.buckles = [c + v3(f.sx * (self.shaft_r_at((0.12, 0.62)[k]) + 0.008), -0.006, 0)
                        for k, (c, w) in enumerate(self.straps)]

    def field(self, P):
        d = super().field(P)
        c, r = self.cap
        cap = smax(sd_ellipsoid(P, c, r), P[:, 1] - (c[1] + r[1] * 0.15), 0.01)
        d = smin(d, cap, 0.006)
        for bk in self.buckles:
            d = smin(d, sd_box(P, bk, np.array([0.006, 0.016, 0.013]), rounding=0.003), 0.002)
        return d

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(LEATHER, (n, 1)) * (1 + 0.08 * fbm(X, 0.02, 471))[:, None]
        sm = np.full(n, 0.32)
        me = np.zeros(n)
        c, r = self.cap
        cap = (norm((X - c) / (r + 0.004)) < 1.0) & (X[:, 1] < c[1] + r[1] * 0.15 + 0.002) & (X[:, 2] > self.sole_t - 0.004)
        col = np.where(cap[:, None], BRASS, col)
        me = np.where(cap, 1.0, me)
        sm = np.where(cap, 0.62, sm)
        sole = X[:, 2] < self.sole_t
        col = np.where(sole[:, None], LEAD * (1 + 0.08 * fbm(X, 0.01, 473))[:, None], col)
        me = np.where(sole, 0.7, me)
        sm = np.where(sole, 0.3, sm)
        strap = self.on_strap(X) & ~cap
        col = np.where(strap[:, None], LEATHER * 0.7, col)
        bk = np.zeros(n, dtype=bool)
        for b in self.buckles:
            bk |= sd_box(X, b, np.array([0.006, 0.016, 0.013]), rounding=0.003) < 0.0015
        col = np.where(bk[:, None], BRASS, col)
        me = np.where(bk, 1.0, me)
        col = np.where(self.opening(X, N)[:, None], INK, col)
        g = sstep(fbm(X, 0.012, 475), 0.5, 0.75) * (cap | bk)
        col = mix(col, VERDIGRIS, 0.6 * g)
        silt = (1 - sstep(X[:, 2], self.sole_t, self.sole_t + 0.06)) * (0.5 + 0.5 * fbm(X, 0.02, 477)) * ~sole
        col = mix(col, np.array([0.50, 0.46, 0.38]), 0.35 * silt)
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me, self.height(X)

    def height(self, X):
        z = X[:, 2]
        return np.where(z < self.sole_t - 0.008, 0.0003 * value_noise(X, 0.004, 479), 0.0002 * value_noise(X, 0.003, 481))


def paint_diver(X, N, b, st, team, number):
    n = len(X)
    team = np.asarray(team)
    col = np.tile(team * 0.92, (n, 1)) * (1 + 0.04 * fbm(X, 0.04, 491))[:, None]
    sm = np.full(n, 0.22)
    me = np.zeros(n)
    hips = b.hips
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.12) & (np.abs(X[:, 0]) > 0.19)
    legs = (X[:, 2] < hips[2] - 0.05) & ~on_arm
    # Rubberised patches (darker, glossier) at the knees, elbows and seat; rubber cuffs at the wrists.
    patch = np.zeros(n, dtype=bool)
    for side, sx in (("Left", 1), ("Right", -1)):
        kn = b.B[f"{side}LowerLeg"].head
        rel = X - kn
        patch |= (X[:, 0] * sx > 0) & legs & (np.hypot(rel[:, 0] / 0.075, rel[:, 2] / 0.095) < 1.0) & (rel[:, 1] < 0)
        el = b.B[f"{side}LowerArm"].head
        rel = X - el
        patch |= (X[:, 0] * sx > 0) & on_arm & (np.hypot(rel[:, 0] / 0.080, rel[:, 2] / 0.10) < 1.0) & (rel[:, 1] > 0)
    col = np.where(patch[:, None], team * 0.45, col)
    sm = np.where(patch, 0.45, sm)
    cuff = on_arm & (u > st["wrist_u"] - 0.12)
    col = np.where(cuff[:, None], RUBBER * 1.5, col)
    sm = np.where(cuff, 0.5, sm)
    # A repair patch on the right thigh, sewn on.
    rp = np.stack([X[:, 0] + 0.10, X[:, 2] - 0.74], 1)
    rpm = legs & (X[:, 1] < hips[1] - 0.02) & (rrect(rp[:, 0], rp[:, 1], 0.040, 0.034, 0.004) < 0)
    col = np.where(rpm[:, None], mix(team, CREAM, 0.35) * 0.85, col)
    # The player's number stencilled on the back, between the breastplate and the belt.
    back = X[:, 1] > hips[1] + 0.03
    pb = np.stack([-X[:, 0], X[:, 2] - (st["belt_z"] + 0.120)], 1)
    col, _ = paint_number(col, pb, number, 0.120, NAVY * 1.1, NAVY * 1.1, 0.0, mask=back & ~on_arm)
    # Wet and salt-stained low on the legs.
    wet = legs * (1 - sstep(X[:, 2], 0.18, 0.42 + 0.05 * value_noise(X, 0.05, 493)))
    col = col * (1 - 0.30 * wet)[:, None]
    sm = sm + (0.6 - sm) * wet
    salt = wet * sstep(fbm(X, 0.02, 495), 0.55, 0.8)
    col = mix(col, np.array([0.80, 0.82, 0.78]), 0.35 * salt)
    return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me


def diver_height(X, b, st):
    # Canvas weave, seams down the sides and round the patches, creases.
    w = 0.0020
    weave = 0.00006 * (np.cos(TAU * X[:, 0] / w) * np.cos(TAU * X[:, 2] / w))
    h = weave + 0.00015 * value_noise(X, 0.004, 497)
    hips = b.hips
    h -= 0.0006 * np.exp(-((X[:, 1] - (hips[1] + 0.005)) / 0.0015) ** 2) * (np.abs(X[:, 0]) > 0.10)
    rp = np.stack([X[:, 0] + 0.10, X[:, 2] - 0.74], 1)
    d = rrect(rp[:, 0], rp[:, 1], 0.040, 0.034, 0.004)
    h -= 0.0005 * np.exp(-((d + 0.004) / 0.0012) ** 2) * (X[:, 1] < hips[1] - 0.02)
    h += crease_height(X, b, st, 0.0010)
    return h


def diver_offset(X, b, st):
    return suit_folds(X, b, st)


def diver_parts(ctx):
    H, b, bones = ctx.H, ctx.b, ctx.bones
    bonnet = DiverBonnet(H)
    parts = dict(Bonnet=bonnet, Port=DiverPort(bonnet), Corselet=Corselet(ctx, bonnet))
    parts["Belt"] = WeightBelt(ctx, ctx.sst["belt_z"])
    g = bonnet.goose[-1]
    by = {bn.name: bn for bn in bones}
    belt = ctx.sst["belt_z"]
    pts = [g, g + v3(-0.010, 0.030, -0.060), v3(-0.10, 0.245, 1.52), v3(-0.19, 0.215, 1.33), v3(-0.245, 0.120, 1.20),
           v3(-0.262, 0.030, belt + 0.040)]
    seg = [float(np.linalg.norm(bb - aa)) for aa, bb in zip(pts[:-1], pts[1:])]
    cum = np.concatenate([[0], np.cumsum(seg)])
    parts["Hose"] = make_hose(pts, [("Head", 0.0), ("UpperChest", cum[2]), ("Chest", cum[3]), ("Hips", cum[4])])
    for side in ("Left", "Right"):
        cuff = glove_cuff(ctx, side, 0.20, 0.03, 0.002)
        parts[f"Glove{side[0]}"] = DiverGlove(ctx, side, "glove", 2.2, 0.88, cuff, cuff_len=0.085, flare=0.08)
        sr, top_z = boot_fit(ctx, side, ctx.sst["boot_top_u"], 0.008)
        parts[f"Boot{side[0]}"] = DiverBoot(FootFrame(ctx.hr, bones, ctx.W, side), sr, top_z)
    return parts


# ------------------------------------------------------------------ the bomb-disposal suit

def hazard(u, v, w=0.018):
    """Diagonal hazard stripes: 1 on the accent, 0 on the dark."""
    return (np.floor((u + v) / w) % 2) == 0


def bomb_icon(p, r):
    """A cartoon bomb (a round body, a fuse cap, a curly fuse and a spark) at 2D points p, body radius r: (body,
    cap, fuse, spark) masks."""
    body = np.linalg.norm(p - np.array([0.0, -0.1 * r]), axis=1) < r
    cap = rrect(p[:, 0] - 0.45 * r, p[:, 1] - 0.85 * r, 0.22 * r, 0.16 * r, 0.04 * r) < 0
    fuse = sd_arc2(p, np.array([0.95 * r, 0.95 * r]), 0.45 * r, math.radians(130), math.radians(250)) < 0.07 * r
    spark = sd_star2(p - np.array([0.95 * r, 1.42 * r]), 0.30 * r, 0.12 * r, 6) < 0
    return body, cap, fuse, spark


def bomb_seams(X, b):
    """Distance (metres) to the padding's seams: rings round the arms and legs, two lines down the front and back
    and one round the waist."""
    d = np.full(len(X), 1.0)
    hips = b.hips
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.10) & (np.abs(X[:, 0]) > 0.19)
    for sk in (0.13, 0.27, 0.43):
        d = np.where(on_arm, np.minimum(d, np.abs(s_ - sk)), d)
    for side, sx in (("Left", 1), ("Right", -1)):
        m = (X[:, 0] * sx > 0) & ~on_arm & (X[:, 2] < hips[2] - 0.04)
        if not m.any():
            continue
        J = b.joints(side, "leg")
        s_leg, A, _ = wear.chain_point(X[m], J)
        dl = np.full(m.sum(), 1.0)
        for sk in (0.16, 0.36, 0.52):
            dl = np.minimum(dl, np.abs(s_leg - sk))
        d[m] = np.minimum(d[m], dl)
    body = ~on_arm & (X[:, 2] >= hips[2] - 0.04)
    d = np.where(body, np.minimum(d, np.abs(np.abs(X[:, 0]) - 0.105)), d)
    d = np.where(body, np.minimum(d, np.abs(X[:, 2] - (hips[2] + 0.11))), d)
    d = np.where(body, np.minimum(d, np.abs(X[:, 2] - (hips[2] + 0.34))), d)
    return d


def bomb_offset(X, b, st):
    seam = bomb_seams(X, b)
    return 0.013 * sstep(seam, 0.0, 0.034) - 0.004 + suit_folds(X, b, st)


def paint_bomb(X, N, b, st, team, number):
    n = len(X)
    team = np.asarray(team)
    col = np.tile(team * 0.95, (n, 1)) * (1 + 0.04 * fbm(X, 0.04, 501))[:, None]
    sm = np.full(n, 0.20)
    seam = bomb_seams(X, b)
    col = col * (0.72 + 0.28 * sstep(seam, 0.0, 0.020))[:, None]
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.10) & (np.abs(X[:, 0]) > 0.19)
    cuff = on_arm & (u > st["wrist_u"] - 0.10)
    col = np.where(cuff[:, None], GUNMETAL, col)
    # Scorch marks and dust.
    scorch = sstep(fbm(X, 0.05, 503), 0.62, 0.80) * (X[:, 2] < 0.9)
    col = mix(col, np.array([0.12, 0.10, 0.08]), 0.45 * scorch)
    dust = (1 - sstep(X[:, 2], 0.15, 0.45)) * (0.5 + 0.5 * fbm(X, 0.03, 505))
    col = mix(col, np.array([0.55, 0.50, 0.42]), 0.25 * dust)
    return np.clip(col, 0, 1), sm, np.zeros(n)


def bomb_height(X, b, st):
    seam = bomb_seams(X, b)
    h = -0.0016 * np.exp(-(np.abs(seam - 0.006) / 0.0012) ** 2)
    h -= 0.0004 * np.exp(-(seam / 0.0016) ** 2)
    w = 0.0022
    h += 0.00004 * np.cos(TAU * X[:, 0] / w) * np.cos(TAU * X[:, 2] / w)
    h += 0.00008 * value_noise(X, 0.008, 507)
    return h + crease_height(X, b, st, 0.0008)


class BombHelmet(Part):
    """A giant bomb-disposal helmet: a round shell in the team colour with a flat face, a big visor in a thick dark
    frame (the Visor part sits in it) with hazard stripes along its chin, a headlamp on top, a fan grille at the
    back, the player's number on the sides."""
    step = 0.0028
    faces = 18000
    tex = 2048

    def __init__(self, H, number=1):
        self.H = H
        self.number = number
        self.c = v3(0.0, H.c[1] + 0.004, H.c[2] + 0.078)
        self.radii = np.array([0.205, 0.226, 0.214])
        self.e = 2.5
        self.face_y = self.c[1] - 0.178
        self.win = (0.124, 0.084, 0.040)              # half width, half height, corner
        self.win_z = self.c[2] - 0.032
        self.frame_w = 0.022
        self.lamp = (self.c + v3(0, -0.105, 0.178), unit(v3(0, -1.0, 0.30)))
        self.zcut = self.c[2] - 0.196

    def shell(self, P):
        return superellipsoid(P, self.c, self.radii, self.e)

    def win_d(self, P, grow=0.0):
        return rrect(P[:, 0], P[:, 2] - self.win_z, self.win[0] + grow, self.win[1] + grow, self.win[2] + grow)

    def field(self, P):
        d = self.shell(P)
        d = smax(d, self.face_y - P[:, 1], 0.03)
        # The visor's frame stands out of the flat face; inside it, a recess for the visor.
        fr = np.maximum(self.win_d(P, self.frame_w), -(P[:, 1] - (self.face_y - 0.016)))
        fr = np.maximum(fr, P[:, 1] - (self.face_y + 0.02))
        d = smin(d, fr, 0.006)
        d = smax(d, -np.maximum(self.win_d(P), P[:, 1] - (self.face_y + 0.010)), 0.002)
        c, n = self.lamp
        d = smin(d, sd_cylinder(P, c - n * 0.03, c + n * 0.028, 0.032) - 0.004, 0.012)
        return smax(d, self.zcut - P[:, 2], 0.01)

    def bounds(self):
        lo = self.c - self.radii - 0.04
        hi = self.c + self.radii + 0.05
        lo[2] = self.zcut - 0.03
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        col = np.tile(team, (n, 1)) * (1 + 0.03 * fbm(X, 0.03, 511))[:, None]
        sm = np.full(n, 0.55)
        me = np.zeros(n)
        frame = (self.win_d(X, self.frame_w + 0.002) < 0) & (X[:, 1] < self.face_y + 0.012)
        col = np.where(frame[:, None], GUNMETAL, col)
        sm = np.where(frame, 0.45, sm)
        chin = frame & (X[:, 2] < self.win_z - self.win[1]) & (X[:, 1] < self.face_y - 0.010)
        hz = hazard(X[:, 0], X[:, 2], 0.020)
        col = np.where((chin & hz)[:, None], SUN, col)
        c, nn = self.lamp
        lamp = sd_cylinder(X, c - nn * 0.03, c + nn * 0.028, 0.032) < 0.008
        t = (X - c) @ nn
        rad = norm((X - c) - t[:, None] * nn)
        lens = lamp & (t > 0.026) & (rad < 0.024)
        col = np.where(lamp[:, None], GUNMETAL * 1.1, col)
        sm = np.where(lamp, 0.5, sm)
        col = np.where((lamp & (t > 0.026) & (rad >= 0.024) & (rad < 0.031))[:, None], SUN * 0.9, col)
        col = np.where(lens[:, None], np.array([1.0, 0.93, 0.75]), col)
        glow = np.where(lens[:, None], np.array([1.0, 0.85, 0.55])[None] * 0.8, 0.0)
        # The fan grille at the back.
        back = X[:, 1] > self.c[1] + 0.16
        gp = np.stack([X[:, 0], X[:, 2] - (self.c[2] + 0.02)], 1)
        gr = np.linalg.norm(gp, axis=1)
        grille = back & (gr < 0.055)
        col = np.where(grille[:, None], GUNMETAL, col)
        slot = grille & (np.abs(np.sin(gp[:, 1] / 0.0045)) < 0.5) & (gr < 0.048)
        col = np.where(slot[:, None], INK, col)
        # The number on each side.
        for sx in (1, -1):
            p2 = np.stack([(X[:, 1] - (self.c[1] + 0.03)) * -sx, X[:, 2] - (self.c[2] + 0.03)], 1)
            side = X[:, 0] * sx > 0.14
            col, _ = paint_number(col, p2, self.number, 0.085, SUN, GUNMETAL, 0.006, mask=side)
        sc = scratches(X, 513, 0.35, 0.015)
        col = mix(col, np.array([0.75, 0.72, 0.66]), 0.4 * sc)
        soot = (1 - sstep(X[:, 2] - self.c[2], -0.20, -0.08)) * sstep(fbm(X, 0.03, 515), 0.4, 0.7)
        col = mix(col, np.array([0.10, 0.09, 0.08]), 0.35 * soot)
        return np.clip(col, 0, 1), sm, me, self.height(X), glow

    def height(self, X):
        back = X[:, 1] > self.c[1] + 0.16
        gp = np.stack([X[:, 0], X[:, 2] - (self.c[2] + 0.02)], 1)
        gr = np.linalg.norm(gp, axis=1)
        slot = back & (np.abs(np.sin(gp[:, 1] / 0.0045)) < 0.5) & (gr < 0.048)
        return -0.0015 * slot + 0.0001 * value_noise(X, 0.004, 517)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class BombVisor(Part):
    """The bomb helmet's visor: thick dark glass on its flat face, the character's eyes and mouth behind it."""
    step = 0.0016
    faces = 5000
    smooth = 2
    tex = 1024

    def __init__(self, helmet, expression="bright"):
        self.h = helmet
        self.expression = expression

    def field(self, P):
        h = self.h
        slab = np.abs(P[:, 1] - (h.face_y - 0.006)) - 0.005
        return smax(slab, h.win_d(P, 0.003), 0.002)

    def bounds(self):
        h = self.h
        return (v3(-h.win[0] - 0.03, h.face_y - 0.04, h.win_z - h.win[1] - 0.03),
                v3(h.win[0] + 0.03, h.face_y + 0.03, h.win_z + h.win[1] + 0.03))

    def paint(self, X, N, team):
        n = len(X)
        h = self.h
        p = np.stack([X[:, 0], X[:, 2] - h.win_z], 1)
        L = face_layers(p, self.expression, 0.096, 0.014, -0.046, 1.45, 1.05)
        t = sstep(p[:, 1], -h.win[1], h.win[1])
        col = mix(np.array([0.06, 0.08, 0.07]), np.array([0.10, 0.12, 0.10]), t)
        tint = np.array([0.82, 0.90, 0.80])
        col = mix(col, tint, 0.92 * L["white"])
        col = mix(col, INK, L["pupil"])
        col = mix(col, tint, 0.9 * L["line"])
        col = mix(col, np.array([1.0, 1.0, 1.0]), L["shine"])
        col = mix(col, np.array([0.03, 0.03, 0.03]), 0.85 * L["dark"])
        col = mix(col, np.array([0.55, 0.30, 0.32]), 0.8 * L["tongue"])
        col = mix(col, tint * 0.9, 0.85 * L["teeth"])
        u = X[:, 0] * 0.5 + p[:, 1]
        streak = np.exp(-((u - 0.040) / 0.010) ** 2) + 0.5 * np.exp(-((u - 0.012) / 0.004) ** 2)
        col = mix(col, np.array([0.9, 0.95, 0.9]), 0.22 * np.clip(streak, 0, 1))
        return np.clip(col, 0, 1), np.full(n, 0.95), np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class HighCollar(Part):
    """The padded high collar: a thick ring round the helmet's base, tall at the back and sides, lower at the front,
    with a hazard band round its top."""
    step = 0.0030
    faces = 10000
    tex = 1024

    def __init__(self, helmet):
        self.h = helmet
        self.ax = v3(0.0, helmet.c[1] + 0.008, 0.0)
        self.inner = (0.214, 0.236)
        self.wall = 0.052

    def polar(self, P):
        x, y = P[:, 0] - self.ax[0], P[:, 1] - self.ax[1]
        th = np.arctan2(x, -y)
        e = np.hypot(x / self.inner[0], y / self.inner[1])
        return th, (e - 1) * min(self.inner)

    def top(self, th):
        return 1.665 - 0.060 * np.cos(th)

    def field(self, P):
        th, dr = self.polar(P)
        wall = np.abs(dr - self.wall / 2) - self.wall / 2
        hgt = np.maximum(1.44 - P[:, 2], P[:, 2] - self.top(th))
        d = smax(wall, hgt, 0.022)
        roll = np.hypot(dr - self.wall / 2, P[:, 2] - (self.top(th) - 0.018)) - 0.032
        return smin(d, roll, 0.02)

    def bounds(self):
        r = max(self.inner) + self.wall + 0.05
        return v3(-r, self.ax[1] - r, 1.42), v3(r, self.ax[1] + r, 1.78)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        th, dr = self.polar(X)
        col = np.tile(team * 0.92, (n, 1)) * (1 + 0.04 * fbm(X, 0.03, 521))[:, None]
        sm = np.full(n, 0.2)
        band = (X[:, 2] > self.top(th) - 0.030) & (dr > 0.004)
        hz = hazard(th * 0.25, X[:, 2], 0.020)
        col = np.where(band[:, None], np.where(hz[:, None], SUN, INK * 1.6), col)
        inner = dr < 0.004
        col = np.where(inner[:, None], GUNMETAL * 0.8, col)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        th, dr = self.polar(X)
        rib = 0.0006 * np.cos(TAU * th * 0.25 / 0.03) * (X[:, 2] < self.top(th) - 0.035)
        return rib + 0.0002 * value_noise(X, 0.005, 523)

    def weights(self, V):
        w = sstep(V[:, 2], 1.50, 1.60)
        return {"UpperChest": 1 - w, "Neck": w}


class BombPlate(RegionShell):
    """A thick armour plate on the front or back of the torso, following the suit: dark, chunky, with a hazard band
    along its bottom; the front carries a cartoon-bomb badge, the back the player's number."""
    tex = 1024
    faces = 10000

    def __init__(self, ctx, front, half, zc, number=None):
        self.front = front
        self.half, self.zc = half, zc
        hips = ctx.b.hips
        self.y0 = hips[1]
        y_lo, y_hi = (-0.42, hips[1]) if front else (hips[1], 0.40)
        super().__init__(ctx, 0.008, 0.022, v3(-half[0] - 0.05, y_lo, zc - half[1] - 0.05),
                         v3(half[0] + 0.05, y_hi, zc + half[1] + 0.05), k=0.008)
        if number is not None:
            self.number = number

    def uv(self, P):
        u = P[:, 0] if self.front else -P[:, 0]
        return u, P[:, 2] - self.zc

    def region(self, P):
        u, v = self.uv(P)
        side = (P[:, 1] - (self.y0 - 0.03)) if self.front else ((self.y0 + 0.03) - P[:, 1])
        taper = self.half[0] - 0.05 * sstep(-v, 0.0, self.half[1])
        return np.maximum(rrect(u, v, taper, self.half[1], 0.05), side)

    def thickness(self, P):
        u, v = self.uv(P)
        return self.th + 0.010 * np.exp(-(u / 0.12) ** 2 - (v / 0.20) ** 2)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        u, v = self.uv(X)
        col = np.tile(GUNMETAL * 1.25, (n, 1)) * (1 + 0.05 * fbm(X, 0.02, 531))[:, None]
        sm = np.full(n, 0.40)
        bot = v < -self.half[1] + 0.040
        col = np.where((bot & hazard(u, v))[:, None], SUN, col)
        col = np.where((bot & ~hazard(u, v))[:, None], INK * 1.5, col)
        if self.front:
            p = np.stack([u + 0.0, v - 0.095], 1)
            badge = rrect(p[:, 0], p[:, 1], 0.074, 0.074, 0.018) < 0
            col = np.where(badge[:, None], np.asarray(team) * 0.9, col)
            ring = (np.abs(rrect(p[:, 0], p[:, 1], 0.074, 0.074, 0.018)) < 0.004)
            col = np.where(ring[:, None], SUN * 0.95, col)
            body, cap, fuse, spark = bomb_icon(p * 1.0 + np.array([0.010, 0.010]), 0.034)
            col = np.where((badge & body)[:, None], INK * 1.4, col)
            col = np.where((badge & cap)[:, None], INK * 2.2, col)
            col = np.where((badge & fuse)[:, None], INK * 1.4, col)
            col = np.where((badge & spark)[:, None], SUN, col)
            hl = badge & (np.linalg.norm(p + np.array([0.010, 0.010]) - np.array([-0.013, 0.008]), axis=1) < 0.009)
            col = np.where(hl[:, None], np.array([0.5, 0.5, 0.55]), col)
        if hasattr(self, "number"):
            col, on = paint_number(col, np.stack([u, v - 0.03], 1), self.number, 0.17, SUN, INK * 1.2, 0.010)
        sc = scratches(X, 533, 0.4, 0.014)
        col = mix(col, np.array([0.62, 0.62, 0.60]), 0.45 * sc)
        sm = sm - 0.2 * sc
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), np.zeros(n), self.height(X)

    def height(self, X):
        u, v = self.uv(X)
        h = 0.0002 * value_noise(X, 0.006, 535)
        # Rivets along the edges.
        d = rrect(u, v, self.half[0] - 0.022, self.half[1] - 0.022, 0.03)
        ring = np.exp(-(d / 0.002) ** 2)
        per = np.abs(np.sin((u + v) / 0.012)) > 0.9
        return h + 0.0008 * ring * per


class GroinFlap(Part):
    """The front plate's hinged groin flap: a curved slab hanging in front of the thighs."""
    step = 0.0024
    faces = 4000
    tex = 512

    def __init__(self, ctx, top_z):
        b = ctx.b
        self.c = v3(0.0, b.hips[1] + 0.10, 0.0)
        fr = []
        for sx in (1, -1):
            for z in (0.84, 0.92, 1.0):
                p = v3(sx * 0.085, b.hips[1] + 0.02, z)
                fr.append(surface_along(ctx, p, v3(0, -1.0, 0), 0.3) - (p[1] - self.c[1]))
        self.R = max(fr) + 0.028
        self.top_z, self.bot_z = top_z, 0.80

    def field(self, P):
        rel = P - self.c
        rr = np.hypot(rel[:, 0], rel[:, 1])
        th = np.arctan2(rel[:, 0], -rel[:, 1])
        shell = np.abs(rr - self.R) - 0.010
        u = th * self.R
        v = P[:, 2] - 0.5 * (self.top_z + self.bot_z)
        outline = rrect(u, v, 0.108 - 0.02 * sstep(-v, 0, 0.1), 0.5 * (self.top_z - self.bot_z), 0.03)
        return smax(shell, outline, 0.004)

    def bounds(self):
        return (v3(-0.16, self.c[1] - self.R - 0.04, self.bot_z - 0.03),
                v3(0.16, self.c[1] - self.R + 0.06, self.top_z + 0.03))

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(GUNMETAL * 1.25, (n, 1)) * (1 + 0.05 * fbm(X, 0.02, 541))[:, None]
        bot = X[:, 2] < self.bot_z + 0.035
        col = np.where((bot & hazard(X[:, 0], X[:, 2]))[:, None], SUN, col)
        col = np.where((bot & ~hazard(X[:, 0], X[:, 2]))[:, None], INK * 1.5, col)
        return np.clip(col, 0, 1), np.full(n, 0.4), np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"Hips": np.ones(len(V))}


class GuardPlate(LimbPlate):
    """A dark guard on a limb (thigh, shin, forearm), a hazard band at its top end."""
    tex = 512

    def __init__(self, *a, band="top", **k):
        super().__init__(*a, **k)
        self.band = band

    def paint(self, X, N, team):
        n = len(X)
        u, v, d2, rho = self.uv(X)
        col = np.tile(GUNMETAL * 1.25, (n, 1)) * (1 + 0.05 * fbm(X, 0.02, 551))[:, None]
        hv = self.t_half * self.L
        end = (v < -hv + 0.030) if self.band == "top" else (v > hv - 0.030)
        col = np.where((end & hazard(u, v))[:, None], SUN, col)
        col = np.where((end & ~hazard(u, v))[:, None], INK * 1.5, col)
        col = np.where(self.inner_face(X, N)[:, None], INK * 1.5, col)
        sc = scratches(X, 553, 0.4, 0.012)
        col = mix(col, np.array([0.62, 0.62, 0.60]), 0.45 * sc)
        return np.clip(col, 0, 1), np.full(n, 0.4), np.zeros(n), np.zeros(n)


class PadPlate(ShellPlate):
    """A dark armoured shoulder pad in lames, a hazard band along its lower edge."""
    tex = 512

    def paint(self, X, N, team):
        n = len(X)
        u, v, d2, rho = self.uv(X)
        col = np.tile(GUNMETAL * 1.25, (n, 1)) * (1 + 0.05 * fbm(X, 0.02, 561))[:, None]
        low = (v < -self.hv + 0.026) & (d2 < -0.004)
        col = np.where((low & hazard(u, v))[:, None], SUN, col)
        col = np.where((low & ~hazard(u, v))[:, None], INK * 1.5, col)
        if self.lames:
            t = (v + self.hv) / (2 * self.hv) * self.lames
            seam = np.abs(t - np.round(t)) * (2 * self.hv / self.lames) < 0.004
            col = np.where(seam[:, None], col * 0.6, col)
        col = np.where(self.inner_face(X, N)[:, None], INK * 1.5, col)
        sc = scratches(X, 565, 0.4, 0.012)
        col = mix(col, np.array([0.62, 0.62, 0.60]), 0.45 * sc)
        return np.clip(col, 0, 1), np.full(n, 0.4), np.zeros(n), self.height(X)

    def height(self, X):
        return 0.0002 * value_noise(X, 0.005, 563)


class BombGlove(Glove2):
    """Chunky padded gloves: dark, a team-colour pad on the back, a padded flared cuff."""

    def paint(self, X, N, team):
        n = len(X)
        along, q = self.hand_coords(X)
        col = np.tile(GUNMETAL * 1.2, (n, 1))
        back = (q[:, 2] > self.palm_h[2] * 0.4) & (along > 0.0) & (q[:, 0] < 0.08)
        col = np.where(back[:, None], np.asarray(team) * 0.9, col)
        knu = self.on_knuckle(X)
        col = np.where(knu[:, None], GUNMETAL * 0.9, col)
        cuff = along < -0.014
        col = np.where(cuff[:, None], np.asarray(team) * 0.85, col)
        band = (along < -0.060) & (along > -0.075)
        col = np.where(band[:, None], SUN, col)
        return np.clip(col, 0, 1), np.full(n, 0.3), np.zeros(n), self.height(X)


class BombBoot(Boot2):
    """Chunky blast boots: dark, a rubber toe bumper, two team-colour straps, a thick lugged sole."""

    def __init__(self, ff, shaft_r, top_z):
        super().__init__(ff, shaft_r, top_z, toe=(0.036, 0.098, 0.064), heel=(0.024, 0.068, 0.068), sole_t=0.042,
                         straps=((0.40, 0.014),), top_flare=0.004)

    def roll_d(self, P):
        return torus(P, self.top - self.ax * 0.006, self.ax, self.shaft_r + self.top_flare - 0.002, 0.018)

    def field(self, P):
        return smin(super().field(P), self.roll_d(P), 0.008)

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(GUNMETAL * 1.3, (n, 1))
        sm = np.full(n, 0.35)
        strap = self.on_strap(X)
        col = np.where(strap[:, None], INK * 1.6, col)
        tc, tr = self.toe
        bumper = (X[:, 1] < tc[1] - tr[1] * 0.35) & (X[:, 2] < self.sole_t + 0.035)
        col = np.where(bumper[:, None], INK * 1.6, col)
        sole = X[:, 2] < self.sole_t
        col = np.where(sole[:, None], INK * 1.5, col)
        col = np.where((sole & (X[:, 2] > self.sole_t - 0.008))[:, None], SUN * 0.9, col)
        col = np.where(self.opening(X, N)[:, None], INK, col)
        roll = self.roll_d(X) < 0.004
        col = np.where(roll[:, None], np.asarray(team) * 0.88 * (1 + 0.04 * fbm(X, 0.02, 575))[:, None], col)
        sm = np.where(roll, 0.2, sm)
        dust = (1 - sstep(X[:, 2], 0.03, 0.10)) * (0.5 + 0.5 * fbm(X, 0.02, 571)) * ~sole
        col = mix(col, np.array([0.55, 0.50, 0.42]), 0.4 * dust)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        z = X[:, 2]
        lug = -0.0022 * ((np.abs(np.sin(X[:, 1] / 0.008)) < 0.45) | (np.abs(np.sin(X[:, 0] / 0.010)) < 0.2))
        return np.where(z < self.sole_t - 0.010, lug, 0.0001 * value_noise(X, 0.003, 573))


def bomb_parts(ctx):
    H, b, bones = ctx.H, ctx.b, ctx.bones
    by = {bn.name: bn for bn in bones}
    helmet = BombHelmet(H)
    parts = dict(Helmet=helmet, Visor=BombVisor(helmet), Collar=HighCollar(helmet))
    parts["Front"] = BombPlate(ctx, True, (0.215, 0.235), 1.250)
    parts["Back"] = BombPlate(ctx, False, (0.200, 0.205), 1.270, number=1)
    parts["Flap"] = GroinFlap(ctx, 1.030)
    for side, sx in (("Left", 1), ("Right", -1)):
        sh = by[f"{side}UpperArm"].head
        parts[f"Shoulder{side[0]}"] = PadPlate(ctx, sh + v3(-sx * 0.035, 0, -0.06), v3(sx * 0.42, 0, 0.91),
                                               v3(sx * 1.0, 0, -0.2), (0.096, 0.096), 0.004, 0.016, corner=0.045,
                                               r_max=0.22, bulge=0.016, lames=3, lame_h=0.005)
        ul, ll = by[f"{side}UpperLeg"], by[f"{side}LowerLeg"]
        parts[f"Thigh{side[0]}"] = GuardPlate(ctx, ul.head, ll.head, v3(0, -1.0, 0), 0.52, 0.28, 0.0, 0.95, 0.004,
                                              0.016, corner=0.03, ridge=0.006)
        parts[f"Shin{side[0]}"] = GuardPlate(ctx, ll.head, ll.tail, v3(0, -1.0, 0), 0.26, 0.29, 0.0, 0.85, 0.004,
                                             0.016, corner=0.03, ridge=0.008, flare=0.010)
        la, hd = by[f"{side}LowerArm"], by[f"{side}Hand"]
        parts[f"Fore{side[0]}"] = GuardPlate(ctx, la.head, hd.head, v3(0, -1.0, 0), 0.52, 0.30, 0.0, 0.95, 0.004, 0.014,
                                             corner=0.025, ridge=0.004, toward=v3(0, 0, 1.0), band="end")
        cuff = glove_cuff(ctx, side, 0.20, 0.03, 0.004)
        parts[f"Glove{side[0]}"] = BombGlove(ctx, side, "glove", 2.35, 0.88, cuff, cuff_len=0.100, flare=0.14,
                                             knuckle=True)
        sr, top_z = boot_fit(ctx, side, ctx.sst["boot_top_u"], 0.010)
        parts[f"Boot{side[0]}"] = BombBoot(FootFrame(ctx.hr, bones, ctx.W, side), sr, top_z)
    return parts


# ------------------------------------------------------------------ the tin knight

STEEL = np.array([0.66, 0.67, 0.70])
RUST = np.array([0.45, 0.22, 0.10])


def plate_dents(part, k, seed, r=(0.014, 0.026), depth=(0.0025, 0.0045)):
    """k dents at random places on a ShellPlate or LimbPlate (points on its outer face)."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(k):
        if isinstance(part, ShellPlate):
            a = rng.uniform(-0.7, 0.7) * part.hu / part.r0
            e = rng.uniform(-0.7, 0.7) * part.hv / part.r0
            d = part.R @ np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
            rr = surface_along(part.ctx, part.c, d, part.r_max)
            p = part.c + d * (rr + part.off + part.th)
        else:
            t = part.tc + rng.uniform(-0.7, 0.7) * part.t_half
            ang = part.ac + rng.uniform(-0.7, 0.7) * part.a_half
            d = math.cos(ang) * part.e1 + math.sin(ang) * part.e2
            c = part.a + part.ax * part.L * t
            rr = surface_along(part.ctx, c, d, 0.25)
            p = c + d * (rr + part.off + part.th)
        out.append((p, rng.uniform(*r), rng.uniform(*depth)))
    part.dents = tuple(part.dents) + tuple(out)
    return part


def steel_paint(X, N, seed, inner=None):
    """Tin-knight steel: brushed, scratched, a little rust in the dents and creases."""
    n = len(X)
    col = np.tile(STEEL, (n, 1)) * (1 + 0.06 * fbm(X, 0.03, seed))[:, None]
    sm = np.full(n, 0.55)
    me = np.ones(n)
    sc = scratches(X, seed + 2, 0.45, 0.010)
    col = mix(col, np.array([0.88, 0.89, 0.91]), 0.5 * sc)
    sm = sm + 0.2 * sc
    rust = sstep(fbm(X, 0.012, seed + 4), 0.68, 0.85)
    col = mix(col, RUST, 0.55 * rust)
    me = me * (1 - 0.8 * rust)
    sm = sm - 0.35 * rust
    if inner is not None:
        col = np.where(inner[:, None], STEEL * 0.35, col)
    return col, np.clip(sm, 0.05, 1), me


class GreatHelm(Part):
    """An oversized bucket helm (a great helm about 1.35x a real one): a tall flared cylinder with a low domed top,
    an eye slit split by a nasal bar, a cross of raised reinforcing straps, breaths punched low on the right, rivets,
    dents; a painted team-colour stripe over the top. Hollow, open at the bottom."""
    step = 0.0028
    faces = 18000
    tex = 2048

    def __init__(self, H):
        self.H = H
        self.cy = H.c[1] + 0.010
        self.z_bot, self.z_top = H.neck[2] - 0.016, H.top + 0.112
        self.r_top, self.r_bot = (0.160, 0.176), (0.176, 0.194)
        self.z_eye = H.eye[2] + 0.010
        self.slit_h = 0.019
        self.wall = 0.016
        rng = np.random.default_rng(601)
        self.dents = []
        for _ in range(6):
            az = rng.uniform(-2.6, 2.6)
            z = rng.uniform(self.z_bot + 0.06, self.z_top - 0.05)
            rx, ry = self.radii(np.array([z]))
            self.dents.append((v3(math.sin(az) * rx[0], self.cy - math.cos(az) * ry[0], z), rng.uniform(0.018, 0.03),
                               rng.uniform(0.003, 0.0055)))

    def radii(self, z):
        t = np.clip((z - self.z_bot) / (self.z_top - self.z_bot), 0, 1)
        return (self.r_bot[0] + (self.r_top[0] - self.r_bot[0]) * t, self.r_bot[1] + (self.r_top[1] - self.r_bot[1]) * t)

    def polar(self, P):
        rx, ry = self.radii(P[:, 2])
        x, y = P[:, 0], P[:, 1] - self.cy
        e = np.hypot(x / rx, y / ry)
        az = np.arctan2(x, -y)
        return e, az, np.minimum(rx, ry)

    def straps(self, P):
        e, az, r = self.polar(P)
        front = np.cos(az) > 0.5
        vert = (np.abs(P[:, 0]) < 0.024) & front & (P[:, 2] < self.z_eye + 0.03)
        brow = (np.abs(P[:, 2] - self.z_eye) < self.slit_h + 0.020) & (np.abs(az) < 1.15)
        top = P[:, 2] > self.z_top - 0.030
        return vert | brow | top

    def field(self, P):
        e, az, r = self.polar(P)
        dome = self.z_top + 0.030 * (1 - np.clip(e, 0, 1) ** 2)
        d = np.maximum((e - 1) * r, P[:, 2] - dome)
        relief = self.straps(P).astype(float)
        d = d - 0.0035 * relief
        for p, rr, depth in self.dents:
            d = d + depth * np.exp(-(norm(P - p) / rr) ** 2)
        inner = np.maximum((e - (1 - self.wall / r)) * r, P[:, 2] - (self.z_top - 0.02))
        d = smax(d, -inner, 0.003)
        d = smax(d, self.z_bot - P[:, 2], 0.004)
        slit = np.maximum(np.maximum(np.abs(P[:, 2] - self.z_eye) - self.slit_h, np.abs(az) - 1.0),
                          np.maximum(0.017 - np.abs(P[:, 0]), -np.cos(az)))
        return smax(d, -slit, 0.002)

    def bounds(self):
        return (v3(-self.r_bot[0] - 0.04, self.cy - self.r_bot[1] - 0.04, self.z_bot - 0.03),
                v3(self.r_bot[0] + 0.04, self.cy + self.r_bot[1] + 0.04, self.z_top + 0.06))

    def breaths(self, X):
        e, az, r = self.polar(X)
        on = (az < -0.25) & (az > -1.05) & (X[:, 2] < self.z_eye - 0.05) & (X[:, 2] > self.z_bot + 0.05)
        g = 0.016
        q = np.stack([az * 0.17 / g, (X[:, 2] - self.z_bot) / g], 1)
        f = q - np.round(q)
        cross = (np.abs(f[:, 0]) < 0.10) & (np.abs(f[:, 1]) < 0.32) | (np.abs(f[:, 1]) < 0.10) & (np.abs(f[:, 0]) < 0.32)
        return on & cross

    def rivets(self, X):
        e, az, r = self.polar(X)
        rows = [self.z_eye + self.slit_h + 0.010, self.z_eye - self.slit_h - 0.010, self.z_top - 0.016]
        on = np.zeros(len(X), dtype=bool)
        for z in rows:
            k = az * 0.17 / 0.030
            on |= (np.abs(X[:, 2] - z) < 0.005) & (np.abs(k - np.round(k)) * 0.030 < 0.005)
        return on & (e > 0.9)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        e, az, r = self.polar(X)
        inner = (e < 0.97) | (X[:, 2] < self.z_bot + 0.004)
        col, sm, me = steel_paint(X, N, 611, inner)
        stripe = (np.abs(X[:, 0]) < 0.030) & (X[:, 2] > self.z_eye + self.slit_h + 0.022) & ~inner & (X[:, 1] < self.cy
                                                                                                         + 0.3)
        stripe &= (X[:, 2] > self.z_top - 0.01) | (np.cos(az) > 0.6)
        col = np.where(stripe[:, None], team * (0.95 + 0.1 * fbm(X, 0.02, 613))[:, None], col)
        me = np.where(stripe, 0.0, me)
        sm = np.where(stripe, 0.45, sm)
        chip = stripe & (scratches(X, 615, 0.6, 0.008) > 0.5)
        col = np.where(chip[:, None], STEEL, col)
        br = self.breaths(X)
        col = np.where(br[:, None], INK, col)
        rv = self.rivets(X)
        col = np.where(rv[:, None], np.array([0.80, 0.62, 0.28]), col)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        return -0.0012 * self.breaths(X) + 0.0008 * self.rivets(X) + 0.0002 * value_noise(X, 0.006, 617)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class SlitEyes(Part):
    """The dark inside of the helm behind its eye slit, with the character's eyes peeking out."""
    step = 0.0016
    faces = 3000
    smooth = 1
    tex = 512

    def __init__(self, helm, expression="bright"):
        self.h = helm
        self.expression = expression

    def field(self, P):
        h = self.h
        e, az, r = h.polar(P)
        shell = np.abs((e - (1 - (h.wall + 0.005) / r)) * r) - 0.002
        win = np.maximum(np.abs(P[:, 2] - h.z_eye) - h.slit_h - 0.010, np.abs(az) - 1.08)
        return smax(shell, win, 0.002)

    def bounds(self):
        h = self.h
        return (v3(-h.r_bot[0], h.cy - h.r_bot[1] - 0.02, h.z_eye - 0.05), v3(h.r_bot[0], h.cy, h.z_eye + 0.05))

    def paint(self, X, N, team):
        n = len(X)
        h = self.h
        p = np.stack([X[:, 0], X[:, 2] - h.z_eye + 0.002], 1)
        L = face_layers(p, self.expression, 0.100, 0.0, -9.0, 1.05, 1.0)
        col = np.tile(np.array([0.015, 0.015, 0.02]), (n, 1))
        col = mix(col, np.array([0.96, 0.95, 0.90]), L["white"])
        col = mix(col, INK, L["pupil"])
        col = mix(col, np.array([0.96, 0.95, 0.90]), L["line"])
        col = mix(col, np.array([1.0, 1.0, 1.0]), L["shine"])
        return np.clip(col, 0, 1), np.full(n, 0.3), np.zeros(n), np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Plume(Part):
    """A plume of feathers in a brass holder on top of the helm, sweeping up and back."""
    step = 0.0026
    faces = 9000
    tex = 1024

    def __init__(self, helm):
        self.h = helm
        self.base = v3(0.0, helm.cy + 0.020, helm.z_top + 0.026)
        self.feathers = []
        for k, (dx, up, back, ln) in enumerate(((-0.07, 0.70, 0.70, 0.36), (0.07, 0.70, 0.70, 0.36),
                                                (-0.04, 0.85, 0.50, 0.42), (0.04, 0.85, 0.50, 0.42),
                                                (-0.012, 0.95, 0.30, 0.44), (0.012, 0.95, 0.30, 0.44),
                                                (0.0, 0.60, 0.80, 0.40))):
            pts = [self.base + v3(dx * 0.25, 0, 0.02)]
            d = unit(v3(dx, back * 0.35, up))
            for i in range(7):
                t = (i + 1) / 7
                bend = unit(d + v3(dx * 0.9 * t, back * 1.5 * t, -0.35 * t * t))
                pts.append(pts[-1] + bend * ln / 7)
            self.feathers.append(pts)

    def field(self, P):
        d = sd_cylinder(P, self.base - v3(0, 0, 0.030), self.base + v3(0, 0, 0.024), 0.020)
        for pts in self.feathers:
            for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
                t0, t1 = i / 7, (i + 1) / 7
                ra = 0.016 + 0.034 * math.sin(math.pi * min(t0 + 0.10, 1.0)) - 0.014 * t0
                rb = 0.016 + 0.034 * math.sin(math.pi * min(t1 + 0.10, 1.0)) - 0.014 * t1
                d = smin(d, sd_capsule(P, a, b, max(ra, 0.005), max(rb, 0.005)), 0.016)
        return d

    def bounds(self):
        pts = np.concatenate([np.array(f) for f in self.feathers] + [self.base[None]])
        return pts.min(0) - 0.08, pts.max(0) + 0.08

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        barbs = value_noise(X * np.array([1.0, 0.3, 0.3]), 0.0016, 621)
        col = team[None] * (0.85 + 0.18 * barbs)[:, None]
        tip = sstep(norm(X - self.base), 0.26, 0.36)
        col = mix(col, mix(team, CREAM, 0.5) * (0.9 + 0.1 * barbs)[:, None], tip)
        holder = X[:, 2] < self.base[2] + 0.026
        col = np.where(holder[:, None], np.array([0.80, 0.62, 0.28]), col)
        me = np.where(holder, 1.0, 0.0)
        return np.clip(col, 0, 1), np.where(holder, 0.6, 0.08), me, self.height(X)

    def height(self, X):
        return 0.0009 * value_noise(X * np.array([1.0, 0.3, 0.3]), 0.0016, 621)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


def tabard_d(X, b, st):
    """Signed distance (metres, > 0 inside) to the tabard's edges on the torso: the armholes, the round neck, the
    hem under the belt."""
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.06) & (np.abs(X[:, 0]) > 0.17)
    arm = np.where(on_arm, -(u - 0.06) * 0.28 - 0.001, 1.0)
    neck = b.B["Neck"].head
    front = X[:, 1] < b.hips[1]
    nz = np.where(front, neck[2] - 0.050, neck[2] - 0.020) - X[:, 2]
    hem = X[:, 2] - (st["belt_z"] - 0.030)
    return np.minimum(np.minimum(arm, nz), hem)


def mail(X, N, seed):
    """Chainmail: rings in rows (colour, height)."""
    g = 0.0062
    q = np.stack([X[:, 0] + X[:, 1] * 0.7, X[:, 2]], 1) / g
    row = np.floor(q[:, 1])
    q[:, 0] += 0.5 * (row % 2)
    f = q - np.floor(q) - 0.5
    r = np.hypot(f[:, 0], f[:, 1] * 1.25)
    ring = np.exp(-((r - 0.30) / 0.09) ** 2)
    return ring


def knight_offset(X, b, st):
    td = tabard_d(X, b, st)
    inside = sstep(td, -0.0015, 0.0025)
    return st["tabard_lift"] * inside + suit_folds(X, b, st)


def paint_knight(X, N, b, st, team, number):
    n = len(X)
    team = np.asarray(team)
    ring = mail(X, N, 631)
    col = mix(np.array([0.16, 0.16, 0.18]), STEEL * 0.9, ring)
    sm = 0.35 + 0.3 * ring
    me = 0.2 + 0.8 * ring
    td = tabard_d(X, b, st)
    tab = td > 0
    tc = np.tile(team, (n, 1)) * (1 + 0.04 * fbm(X, 0.03, 633))[:, None]
    # Accent trim round the tabard's edges, a big chevron on the front, the number on the back.
    trim = td < 0.016
    tc = np.where(trim[:, None], SUN * 0.95, tc)
    front = X[:, 1] < b.hips[1] - 0.02
    yc = X[:, 2] - 1.22
    chev = front & (np.abs(yc - (0.095 - 0.85 * np.abs(X[:, 0]))) < 0.032) & (np.abs(X[:, 0]) < 0.16)
    tc = np.where(chev[:, None], SUN * 0.95, tc)
    back = X[:, 1] > b.hips[1] + 0.03
    pb = np.stack([-X[:, 0], X[:, 2] - 1.27], 1)
    tc, _ = paint_number(tc, pb, number, 0.20, SUN * 0.95, INK * 1.3, 0.010, mask=back)
    stain = sstep(fbm(X, 0.03, 635), 0.6, 0.8)
    tc = mix(tc, tc * 0.6 + np.array([0.25, 0.20, 0.14]) * 0.4, 0.5 * stain)
    col = np.where(tab[:, None], tc, col)
    sm = np.where(tab, 0.15, sm)
    me = np.where(tab, 0.0, me)
    return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), np.clip(me, 0, 1)


def knight_height(X, b, st):
    td = tabard_d(X, b, st)
    tab = sstep(td, -0.001, 0.001)
    ring = mail(X, None, 631)
    h = (1 - tab) * 0.0010 * ring
    w = 0.0018
    h += tab * (0.00006 * np.cos(TAU * X[:, 0] / w) * np.cos(TAU * X[:, 2] / w) - 0.0005 * np.exp(-((td - 0.017) / 0.0012) ** 2))
    return h + tab * crease_height(X, b, st, 0.0006)


class TabardSkirt(Part):
    """The tabard's front and back panels below the belt: cloth hanging to mid-thigh with a scalloped hem, team colour
    with an accent border."""
    step = 0.0024
    faces = 9000
    tex = 1024

    def __init__(self, ctx, top_z):
        b = ctx.b
        self.ax = v3(0.0, b.hips[1] + 0.004, 0.0)
        self.top_z, self.bot_z = top_z, 0.64
        self.ths = np.linspace(-math.pi, math.pi, 49)
        need = []
        for th in self.ths:
            d = v3(math.sin(th), -math.cos(th), 0)
            need.append(max(surface_along(ctx, v3(0.0, self.ax[1], z), d, 0.5)
                            for z in (0.66, 0.74, 0.82, 0.90, 0.98, top_z - 0.02)))
        need = np.array(need)
        need[-1] = need[0]
        # Smooth round the circle so the cloth doesn't follow every bump.
        ext = np.concatenate([need[-7:-1], need, need[1:7]])
        k = np.exp(-np.linspace(-2, 2, 13) ** 2)
        need = np.convolve(ext, k / k.sum(), mode="same")[6:-6]
        self.need = need + 0.030
        self.R = float(self.need.max())
        self.half = 0.92

    def r_at(self, th):
        return np.interp(th, self.ths, self.need)

    def polar(self, P):
        x, y = P[:, 0] - self.ax[0], P[:, 1] - self.ax[1]
        th = np.arctan2(x, -y)
        return th, np.hypot(x, y)

    def rad(self, th, z):
        return self.r_at(th) + 0.04 * np.clip((self.top_z - z) / (self.top_z - self.bot_z), 0, 1) ** 1.5

    def hem(self, th):
        k = np.abs(np.sin(th * self.R / 0.040 * math.pi))
        return self.bot_z + 0.018 * k

    def field(self, P):
        th, rr = self.polar(P)
        shell = np.abs(rr - self.rad(th, P[:, 2])) - 0.004
        ang = np.minimum(np.abs(th), math.pi - np.abs(th))
        side = (ang - self.half) * self.R
        hgt = np.maximum(self.hem(th) - P[:, 2], P[:, 2] - self.top_z)
        return smax(smax(shell, side, 0.004), hgt, 0.003)

    def bounds(self):
        r = self.R + 0.10
        return v3(-r, self.ax[1] - r, self.bot_z - 0.02), v3(r, self.ax[1] + r, self.top_z + 0.02)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        th, rr = self.polar(X)
        col = np.tile(team, (n, 1)) * (1 + 0.04 * fbm(X, 0.03, 641))[:, None]
        border = X[:, 2] < self.hem(th) + 0.034
        ang = np.minimum(np.abs(th), math.pi - np.abs(th))
        border |= (self.half - ang) * self.R < 0.020
        col = np.where(border[:, None], SUN * 0.95, col)
        inner = rr < self.rad(th, X[:, 2]) - 0.001
        col = np.where(inner[:, None], col * 0.55, col)
        mud = (1 - sstep(X[:, 2], self.bot_z, self.bot_z + 0.10)) * sstep(fbm(X, 0.02, 643), 0.4, 0.7)
        col = mix(col, np.array([0.28, 0.22, 0.15]), 0.4 * mud)
        return np.clip(col, 0, 1), np.full(n, 0.15), np.zeros(n), self.height(X)

    def height(self, X):
        w = 0.0018
        th, rr = self.polar(X)
        folds = 0.0012 * np.sin(th * self.R / 0.05 * TAU)
        return 0.00006 * np.cos(TAU * X[:, 0] / w) * np.cos(TAU * X[:, 2] / w) + folds * 0.3

    def weights(self, V):
        th, rr = self.polar(V)
        drop = np.clip((self.top_z - V[:, 2]) / (self.top_z - self.bot_z), 0, 1)
        w_leg = 0.35 * drop ** 1.5
        left = 0.5 + 0.5 * np.tanh(V[:, 0] / 0.05)
        return {"Hips": 1 - w_leg, "LeftUpperLeg": w_leg * left, "RightUpperLeg": w_leg * (1 - left)}


class SwordBelt(RegionShell):
    """A leather belt over the tabard with a brass buckle and studs, an empty scabbard's frog on the left hip."""
    tex = 512
    faces = 6000

    def __init__(self, ctx, z0):
        self.z0, self.hh = z0, 0.024
        super().__init__(ctx, 0.002, 0.008, v3(-0.36, -0.34, z0 - 0.10), v3(0.36, 0.34, z0 + 0.06), k=0.003)
        self.axis = v3(0.0, ctx.b.hips[1], z0)
        d = v3(0, -1.0, 0)
        r = surface_along(ctx, self.axis, d, 0.5)
        self.buckle = (self.axis + d * (r + self.off + self.th + 0.003), d)

    def region(self, P):
        rel = P - self.axis
        return np.maximum(np.abs(P[:, 2] - self.z0) - self.hh, np.hypot(rel[:, 0], rel[:, 1]) - 0.33)

    def extras(self, P):
        c, n = self.buckle
        F = port_frame(n)
        fr = sd_box(P, c, np.array([0.030, 0.030, 0.005]), R=F, rounding=0.008)
        return smax(fr, -sd_box(P, c, np.array([0.018, 0.018, 0.02]), R=F, rounding=0.004), 0.002)

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(LEATHER, (n, 1)) * (1 + 0.08 * fbm(X, 0.02, 651))[:, None]
        c, nn = self.buckle
        bk = sd_box(X, c, np.array([0.030, 0.030, 0.006]), R=port_frame(nn), rounding=0.008) < 0.002
        stud = (np.abs(np.sin(np.arctan2(X[:, 0], -(X[:, 1] - self.axis[1])) * 9)) > 0.97) & \
            (np.abs(X[:, 2] - self.z0) < 0.007)
        brass = bk | stud
        col = np.where(brass[:, None], BRASS, col)
        return np.clip(col, 0, 1), np.where(brass, 0.6, 0.3), np.where(brass, 1.0, 0.0), self.height(X)

    def height(self, X):
        return 0.0002 * value_noise(X, 0.003, 653)


class KnightPlate(ShellPlate):
    """Dented steel: a pauldron, a couter or a poleyn; rolled edges."""
    tex = 1024

    def paint(self, X, N, team):
        u, v, d2, rho = self.uv(X)
        col, sm, me = steel_paint(X, N, 661 + int(abs(self.c[0]) * 100), self.inner_face(X, N))
        rim = (d2 > -0.006) & ~self.inner_face(X, N)
        col = np.where(rim[:, None], col * 0.82, col)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        u, v, d2, rho = self.uv(X)
        return 0.0007 * np.exp(-((d2 + 0.006) / 0.002) ** 2) + 0.00015 * value_noise(X, 0.006, 663)


class KnightLimb(LimbPlate):
    """Dented steel round a limb: a vambrace, a cuisse or a greave, with a ridge and rolled ends."""
    tex = 1024

    def paint(self, X, N, team):
        col, sm, me = steel_paint(X, N, 671 + int(abs(self.a[0]) * 100), self.inner_face(X, N))
        u, v, d2, rho = self.uv(X)
        rim = (d2 > -0.006) & ~self.inner_face(X, N)
        col = np.where(rim[:, None], col * 0.82, col)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        u, v, d2, rho = self.uv(X)
        return 0.0007 * np.exp(-((d2 + 0.006) / 0.002) ** 2) + 0.00015 * value_noise(X, 0.006, 673)


class Gauntlet(Glove2):
    """A mitten gauntlet: steel lames over the fingers, a knuckle plate, a flared bell cuff."""

    def paint(self, X, N, team):
        along, q = self.hand_coords(X)
        col, sm, me = steel_paint(X, N, 681)
        palm = (N @ self.R[:, 2] < -0.35) & (along > -0.004)
        col = np.where(palm[:, None], LEATHER * 1.1, col)
        me = np.where(palm, 0.0, me)
        sm = np.where(palm, 0.3, sm)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        along, q = self.hand_coords(X)
        lam = (along > 0.05) & (np.abs(((q[:, 0] - 0.05) / 0.017) % 1.0 - 0.5) > 0.42)
        cuff = (along < -0.02) & (np.abs(((along + 0.02) / 0.022) % 1.0 - 0.5) > 0.44)
        return -0.0008 * (lam | cuff) + 0.00012 * value_noise(X, 0.006, 683)


class Sabaton(Boot2):
    """A steel sabaton: lames across the foot, a rounded toe, a dark leather sole."""

    def __init__(self, ff, shaft_r, top_z):
        super().__init__(ff, shaft_r, top_z, toe=(0.028, 0.108, 0.052), heel=(0.020, 0.064, 0.062), sole_t=0.020,
                         straps=(), top_flare=0.006)

    def paint(self, X, N, team):
        col, sm, me = steel_paint(X, N, 691)
        sole = X[:, 2] < self.sole_t
        col = np.where(sole[:, None], LEATHER * 0.8, col)
        me = np.where(sole, 0.0, me)
        col = np.where(self.opening(X, N)[:, None], INK, col)
        mud = (1 - sstep(X[:, 2], 0.02, 0.07)) * sstep(fbm(X, 0.02, 693), 0.4, 0.7) * ~sole
        col = mix(col, np.array([0.28, 0.22, 0.15]), 0.5 * mud)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        f = self.ff
        lam = (X[:, 1] < f.ankle[1] - 0.02) & (np.abs(((X[:, 1] - f.toe_y) / 0.024) % 1.0 - 0.5) > 0.42) & \
            (X[:, 2] > self.sole_t + 0.01)
        return -0.0009 * lam + 0.00012 * value_noise(X, 0.006, 695)


def knight_parts(ctx):
    H, b, bones = ctx.H, ctx.b, ctx.bones
    by = {bn.name: bn for bn in bones}
    helm = GreatHelm(H)
    parts = dict(Helm=helm, Eyes=SlitEyes(helm), Plume=Plume(helm))
    belt_z = ctx.sst["belt_z"]
    parts["Belt"] = SwordBelt(ctx, belt_z)
    parts["Skirt"] = TabardSkirt(ctx, belt_z + 0.004)
    for k, (side, sx) in enumerate((("Left", 1), ("Right", -1))):
        sh = by[f"{side}UpperArm"].head
        parts[f"Pauldron{side[0]}"] = plate_dents(
            KnightPlate(ctx, sh + v3(-sx * 0.035, 0, -0.06), v3(sx * 0.46, 0, 0.89), v3(sx * 1.0, 0, -0.25),
                        (0.098, 0.100), 0.004, 0.007, corner=0.05, r_max=0.22, bulge=0.012, lames=4, lame_h=0.004),
            3, 701 + k)
        el = by[f"{side}LowerArm"].head
        parts[f"Couter{side[0]}"] = plate_dents(
            KnightPlate(ctx, el, v3(0, 1.0, 0.2), v3(sx * 1.0, 0, 0), (0.050, 0.050), 0.004, 0.007, corner=0.045,
                        r_max=0.14, bulge=0.014), 1, 711 + k)
        la, hd = by[f"{side}LowerArm"], by[f"{side}Hand"]
        parts[f"Vambrace{side[0]}"] = plate_dents(
            KnightLimb(ctx, la.head, hd.head, v3(0, -1.0, 0), 0.56, 0.30, 0.0, 2.5, 0.003, 0.006, corner=0.02,
                       ridge=0.003, toward=v3(0, 0, 1.0)), 2, 721 + k)
        ul, ll = by[f"{side}UpperLeg"], by[f"{side}LowerLeg"]
        parts[f"Cuisse{side[0]}"] = plate_dents(
            KnightLimb(ctx, ul.head, ll.head, v3(0, -1.0, 0), 0.56, 0.26, 0.0, 1.2, 0.004, 0.007, corner=0.03,
                       ridge=0.004), 2, 731 + k)
        parts[f"Poleyn{side[0]}"] = plate_dents(
            KnightPlate(ctx, ll.head + v3(0, 0, -0.005), v3(0, -1.0, 0), v3(0, 0, 1.0), (0.060, 0.056), 0.004, 0.008,
                        corner=0.05, r_max=0.16, bulge=0.016), 1, 741 + k)
        parts[f"Greave{side[0]}"] = plate_dents(
            KnightLimb(ctx, ll.head, ll.tail, v3(0, -1.0, 0), 0.52, 0.36, 0.0, 2.7, 0.003, 0.006, corner=0.02,
                       ridge=0.005, flare=0.006), 3, 751 + k)
        cuff = glove_cuff(ctx, side, 0.16, 0.03, 0.010)
        parts[f"Gauntlet{side[0]}"] = Gauntlet(ctx, side, "mitten", 1.9, 0.92, cuff, cuff_len=0.105, flare=0.32,
                                               knuckle=True)
        sr, top_z = boot_fit(ctx, side, ctx.sst["boot_top_u"], 0.004)
        parts[f"Sabaton{side[0]}"] = Sabaton(FootFrame(ctx.hr, bones, ctx.W, side), sr, top_z)
    return parts


# ------------------------------------------------------------------ the beekeeper

STRAW = np.array([0.80, 0.66, 0.40])
CANVAS = np.array([0.80, 0.74, 0.58])
TAN = np.array([0.64, 0.44, 0.24])
HONEY = np.array([0.95, 0.62, 0.08])
TIN = np.array([0.70, 0.71, 0.73])


class BeeHat(Part):
    """A big ventilated beekeeper's hat in woven straw: a round crown with a band, a wide flat brim curling up a
    little at its edge."""
    step = 0.0028
    faces = 14000
    tex = 2048

    def __init__(self, H):
        self.H = H
        self.ax = v3(0.0, H.c[1] + 0.010, 0.0)
        self.brim_z = H.top - 0.020
        self.crown = (v3(0.0, H.c[1] + 0.010, H.top - 0.010), np.array([0.150, 0.158, 0.152]))
        self.brim_r = 0.272

    def polar(self, P):
        x, y = P[:, 0] - self.ax[0], P[:, 1] - self.ax[1]
        return np.arctan2(x, -y), np.hypot(x, y)

    def field(self, P):
        c, r = self.crown
        crown = smax(sd_ellipsoid(P, c, r), self.brim_z - 0.004 - P[:, 2], 0.01)
        th, rr = self.polar(P)
        lift = 0.020 * sstep(rr, self.brim_r - 0.06, self.brim_r)
        brim = np.maximum(np.abs(P[:, 2] - (self.brim_z + lift)) - 0.006, rr - self.brim_r)
        band = np.maximum(np.abs(P[:, 2] - (self.brim_z + 0.046)) - 0.020,
                          (norm((P - c) / (r + 0.006)) - 1.0) * 0.12)
        d = smin(smin(crown, brim, 0.012), band, 0.004)
        hollow = smax(sd_ellipsoid(P, c, r - 0.012), self.brim_z - 0.03 - P[:, 2], 0.004)
        return smax(d, -np.maximum(hollow, P[:, 2] - (c[2] + r[2] - 0.02)), 0.004)

    def bounds(self):
        r = self.brim_r + 0.04
        return v3(-r, self.ax[1] - r, self.brim_z - 0.06), v3(r, self.ax[1] + r, self.crown[0][2] + 0.20)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        th, rr = self.polar(X)
        weave = np.sin(X[:, 0] / 0.0022) * np.sin(X[:, 1] / 0.0022 + X[:, 2] / 0.0022)
        col = np.tile(STRAW, (n, 1)) * (0.92 + 0.08 * weave + 0.05 * fbm(X, 0.02, 801))[:, None]
        c, r = self.crown
        band = (np.abs(X[:, 2] - (self.brim_z + 0.046)) < 0.021) & (rr < self.brim_r - 0.08)
        col = np.where(band[:, None], team * 0.85, col)
        col = np.where((band & (np.abs(X[:, 2] - (self.brim_z + 0.046)) > 0.016))[:, None], HONEY * 0.85, col)
        vent = (X[:, 2] > self.brim_z + 0.08) & (np.abs(np.sin(th * 4)) < 0.25) & \
            (np.abs(X[:, 2] - (self.brim_z + 0.100)) < 0.016)
        col = np.where(vent[:, None], INK * 2, col)
        under = (N[:, 2] < -0.5) & (rr > 0.12)
        col = np.where(under[:, None], col * 0.75, col)
        return np.clip(col, 0, 1), np.full(n, 0.12), np.zeros(n), self.height(X)

    def height(self, X):
        th, rr = self.polar(X)
        w = 0.0042
        a = np.sin(TAU * (X[:, 0] + X[:, 1]) / w)
        b = np.sin(TAU * (X[:, 0] - X[:, 1] + X[:, 2]) / w)
        rings = np.sin(TAU * rr / 0.0055)
        brim = rr > self.crown[1][0] + 0.01
        return 0.00035 * np.where(brim, rings, a * b) + 0.0001 * value_noise(X, 0.003, 803)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Veil(Part):
    """The mesh veil hanging from under the brim to the shoulders, gathered by a team-colour elastic band; dark mesh
    with the character's face seen through it (painted: it changes with the expression)."""
    step = 0.0024
    faces = 12000
    tex = 2048

    def __init__(self, ctx, hat, expression="bright"):
        self.hat = hat
        self.expression = expression
        self.ax = hat.ax
        self.z_top = hat.brim_z - 0.002
        self.r_top = 0.212
        self.r_bot = 0.160
        # The bottom: just above the suit's shoulders round the neck.
        tops = []
        for th in np.linspace(0, TAU, 16, endpoint=False):
            d = v3(math.sin(th), -math.cos(th), 0)
            p = v3(0.0, self.ax[1], 0.0) + d * (self.r_bot - 0.012)
            lo, hi = 1.2, 1.9
            for _ in range(24):
                mid = 0.5 * (lo + hi)
                if suit_distance(ctx, (p + v3(0, 0, mid))[None], 0.2)[0] < 0:
                    lo = mid
                else:
                    hi = mid
            tops.append(hi)
        self.z_bot = max(tops) + 0.012
        self.H = hat.H

    def polar(self, P):
        x, y = P[:, 0] - self.ax[0], P[:, 1] - self.ax[1]
        return np.arctan2(x, -y), np.hypot(x, y)

    def rad(self, th, z):
        t = np.clip((self.z_top - z) / (self.z_top - self.z_bot), 0, 1)
        r = self.r_top + (self.r_bot - self.r_top) * t ** 1.6
        return r + 0.011 * np.sin(9 * th + 0.6) * t ** 0.8 + 0.006 * np.sin(5 * th) * t

    def field(self, P):
        th, rr = self.polar(P)
        shell = np.abs(rr - self.rad(th, P[:, 2])) - 0.0025
        hgt = np.maximum(self.z_bot - P[:, 2], P[:, 2] - self.z_top)
        d = smax(shell, hgt, 0.002)
        band = torus(P, v3(self.ax[0], self.ax[1], self.z_bot + 0.008), v3(0, 0, 1.0), self.r_bot + 0.002, 0.010)
        return smin(d, band, 0.004)

    def bounds(self):
        r = self.r_top + 0.04
        return v3(-r, self.ax[1] - r, self.z_bot - 0.03), v3(r, self.ax[1] + r, self.z_top + 0.02)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        th, rr = self.polar(X)
        g = 0.0030
        q = np.stack([th * 0.2 / g, X[:, 2] / g], 1)
        f = np.abs(q - np.round(q))
        grid = np.maximum(sstep(0.16 - f[:, 0], 0, 0.06), sstep(0.16 - f[:, 1], 0, 0.06))
        # Behind the mesh: the suit's hood in a dim team colour, rounder-looking in the middle; the folds shade it.
        t = np.clip((self.z_top - X[:, 2]) / (self.z_top - self.z_bot), 0, 1)
        fold = 0.5 + 0.5 * np.sin(9 * th + 0.6 + 1.2)
        shade = (0.55 + 0.45 * np.clip(np.cos(th), 0, 1)) * (1 - 0.25 * fold * t)
        inside = team[None] * 0.34 * shade[:, None]
        thread = np.array([0.05, 0.05, 0.055])
        # The face behind the mesh.
        front = np.cos(th) > 0.2
        p = np.stack([X[:, 0], X[:, 2] - (self.H.eye[2] - 0.004)], 1)
        L = face_layers(p, self.expression, 0.092, 0.0, -0.090, 1.20, 1.1)
        face = inside.copy()
        tint = np.array([0.92, 0.90, 0.85])
        face = mix(face, tint, L["white"])
        face = mix(face, INK, L["pupil"])
        face = mix(face, tint, L["line"])
        face = mix(face, np.array([1.0, 1.0, 1.0]), L["shine"])
        face = mix(face, np.array([0.02, 0.01, 0.015]), L["dark"])
        face = mix(face, PINK * 0.8, L["tongue"])
        face = mix(face, tint, L["teeth"])
        behind = np.where(front[:, None], face, inside)
        col = mix(behind, thread, 0.62 * grid)
        band = X[:, 2] < self.z_bot + 0.020
        col = np.where(band[:, None], team * 0.85, col)
        top = X[:, 2] > self.z_top - 0.016
        col = np.where(top[:, None], CANVAS * 0.9, col)
        return np.clip(col, 0, 1), np.full(n, 0.15), np.zeros(n), self.height(X)

    def height(self, X):
        th, rr = self.polar(X)
        g = 0.0030
        q = np.stack([th * 0.2 / g, X[:, 2] / g], 1)
        f = np.abs(q - np.round(q))
        return 0.0002 * np.maximum(f[:, 0] < 0.16, f[:, 1] < 0.16)

    def weights(self, V):
        w = sstep(V[:, 2], self.z_bot + 0.02, self.z_bot + 0.10)
        return {"Head": w, "Neck": (1 - w) * 0.5, "UpperChest": (1 - w) * 0.5}


def bee_icon(p, r):
    """A cartoon bee at 2D points p (body radius r): (stripes, black, wings) masks; body = stripes | black."""
    body = sd_ellipse2(p, (0, 0), r * 1.3, r) < 0
    stripe = body & ((np.floor((p[:, 0] + r * 1.3) / (r * 0.55)) % 2) == 1)
    head = np.linalg.norm(p - np.array([r * 1.45, r * 0.15]), axis=1) < r * 0.55
    wings = (sd_ellipse2(p, (-r * 0.2, r * 1.15), r * 0.55, r * 0.75) < 0) | \
        (sd_ellipse2(p, (r * 0.45, r * 1.05), r * 0.45, r * 0.65) < 0)
    sting = (p[:, 0] < -r * 1.2) & (np.abs(p[:, 1]) < r * 0.15 * (1 + (p[:, 0] + r * 1.2) / (r * 0.4))) & \
        (p[:, 0] > -r * 1.65)
    return body & ~stripe, stripe | head | sting, wings & ~body


def bee_offset(X, b, st):
    return suit_folds(X, b, st)


def bee_pockets(X, b):
    """Patch pockets: two on the chest, one on each thigh; (inside mask, distance to the edge)."""
    hips = b.hips
    front = X[:, 1] < hips[1] - 0.02
    d = np.full(len(X), 1.0)
    for cx, cz, hw, hh in ((0.095, 1.36, 0.050, 0.058), (-0.095, 1.36, 0.050, 0.058),
                           (0.14, 0.78, 0.055, 0.070), (-0.14, 0.78, 0.055, 0.070)):
        d = np.minimum(d, rrect(X[:, 0] - cx, X[:, 2] - cz, hw, hh, 0.010))
    side = np.abs(X[:, 0]) > 0.10
    thigh = (X[:, 2] < hips[2] - 0.06) & side
    d = np.where(front | thigh, d, 1.0)
    return d < 0, d


def paint_bee(X, N, b, st, team, number):
    n = len(X)
    team = np.asarray(team)
    col = np.tile(team, (n, 1)) * (1 + 0.035 * fbm(X, 0.04, 811))[:, None]
    sm = np.full(n, 0.18)
    me = np.zeros(n)
    hips = b.hips
    u, s_ = arm_coords(X, b)
    on_arm = (u > 0.12) & (np.abs(X[:, 0]) > 0.19)
    legs = (X[:, 2] < hips[2] - 0.05) & ~on_arm
    # Pockets a shade darker with accent zips; knee pads.
    pk, pd = bee_pockets(X, b)
    col = np.where(pk[:, None], team * 0.85, col)
    top_zip = pk & (pd > -0.006) & (X[:, 2] > 1.0)
    col = np.where(top_zip[:, None], INK * 1.6, col)
    for side, sx in (("Left", 1), ("Right", -1)):
        kn = b.B[f"{side}LowerLeg"].head
        rel = X - kn
        pad = (X[:, 0] * sx > 0) & legs & (np.hypot(rel[:, 0] / 0.070, rel[:, 2] / 0.090) < 1.0) & (rel[:, 1] < 0)
        col = np.where(pad[:, None], team * 0.78, col)
    # The front zip, elastic cuffs at the wrists and ankles.
    front = X[:, 1] < hips[1] - 0.03
    zip_ = front & ~on_arm & ~legs & (np.abs(X[:, 0]) < 0.0055) & (X[:, 2] > hips[2] - 0.02)
    col = np.where(zip_[:, None], INK * 1.6, col)
    cuff = (on_arm & (u > st["wrist_u"] - 0.08)) | (legs & (X[:, 2] < 0.16))
    col = np.where(cuff[:, None], team * 0.7, col)
    # A bee badge on the left upper arm.
    J = b.joints("Left", "arm")
    left = (X[:, 0] > 0.18) & on_arm
    if left.any():
        Q = X[left]
        _, A, _ = wear.chain_point(Q, J)
        rel = Q - A
        pc = np.stack([s_[left] - 0.12, rel[:, 1] * -1], 1)
        disc = np.linalg.norm(pc, axis=1) < 0.036
        up = rel[:, 2] > 0.0
        sub = col[left]
        sub = np.where((disc & up)[:, None], CREAM * 0.95, sub)
        ring = (np.abs(np.linalg.norm(pc, axis=1) - 0.034) < 0.003) & up
        sub = np.where(ring[:, None], INK * 1.5, sub)
        yel, blk, wings = bee_icon(pc - np.array([0.002, -0.004]), 0.010)
        sub = np.where((yel & up)[:, None], HONEY, sub)
        sub = np.where((blk & up)[:, None], INK * 1.2, sub)
        sub = np.where((wings & up & disc)[:, None], np.array([0.75, 0.85, 0.92]), sub)
        col[left] = sub
    # The number on the back.
    back = X[:, 1] > hips[1] + 0.03
    pb = np.stack([-X[:, 0], X[:, 2] - 1.30], 1)
    col, _ = paint_number(col, pb, number, 0.19, INK * 1.4, HONEY, 0.010, mask=back & ~on_arm)
    # Honey smudges, propolis stains, dust low down.
    honey = sstep(fbm(X, 0.035, 813), 0.66, 0.80) * (np.abs(X[:, 0]) < 0.25)
    col = mix(col, HONEY * 0.8, 0.55 * honey)
    sm = sm + 0.5 * honey
    dust = legs * (1 - sstep(X[:, 2], 0.12, 0.42)) * (0.5 + 0.5 * fbm(X, 0.03, 815))
    col = mix(col, np.array([0.50, 0.44, 0.34]), 0.3 * dust)
    return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), me


def bee_height(X, b, st):
    w = 0.0019
    h = 0.00006 * np.cos(TAU * X[:, 0] / w) * np.cos(TAU * X[:, 2] / w) + 0.00015 * value_noise(X, 0.004, 817)
    pk, pd = bee_pockets(X, b)
    h += 0.0007 * sstep(-pd, 0.0, 0.003) - 0.0005 * np.exp(-((pd + 0.004) / 0.001) ** 2)
    hips = b.hips
    front = X[:, 1] < hips[1] - 0.03
    h -= 0.0010 * np.exp(-(X[:, 0] / 0.0025) ** 2) * front * (X[:, 2] > hips[2] - 0.02)
    return h + crease_height(X, b, st, 0.0011)


class LongGlove(Glove2):
    """A beekeeper's glove: tan leather hand, a long canvas sleeve to the elbow gathered by elastic at its top."""

    def field(self, P):
        d = super().field(P)
        a = self.wrist - self.fore * 0.02
        b = self.wrist - self.fore * self.cuff_len
        top = torus(P, b + self.fore * 0.012, self.fore, self.cuff_r * (1 + self.flare) - 0.004, 0.010)
        return smin(d, top, 0.008)

    def paint(self, X, N, team):
        n = len(X)
        along, q = self.hand_coords(X)
        col = np.tile(TAN, (n, 1)) * (1 + 0.08 * fbm(X, 0.01, 821))[:, None]
        sm = np.full(n, 0.3)
        sleeve = along < -0.018
        col = np.where(sleeve[:, None], CANVAS * (1 + 0.04 * fbm(X, 0.02, 823))[:, None], col)
        sm = np.where(sleeve, 0.12, sm)
        top = along < -(self.cuff_len - 0.026)
        col = np.where(top[:, None], np.asarray(team) * 0.8, col)
        stain = sstep(fbm(X, 0.012, 825), 0.6, 0.78) * ~sleeve
        col = mix(col, HONEY * 0.6, 0.5 * stain)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        along, q = self.hand_coords(X)
        w = 0.0018
        canvas = 0.00006 * np.cos(TAU * X[:, 0] / w) * np.cos(TAU * X[:, 2] / w)
        gather = 0.0007 * np.cos(TAU * along / 0.009) * (along < -(self.cuff_len - 0.026))
        return np.where(along < -0.018, canvas + gather, 0.00025 * value_noise(X, 0.003, 827))


class Wellie(Boot2):
    """A dark rubber welly with a honey-coloured sole stripe and a pull tab."""

    def __init__(self, ff, shaft_r, top_z):
        super().__init__(ff, shaft_r, top_z, toe=(0.030, 0.092, 0.056), heel=(0.020, 0.064, 0.064), sole_t=0.030,
                         straps=(), top_flare=0.010)

    def rim_d(self, P):
        return torus(P, self.top - self.ax * 0.004, self.ax, self.shaft_r + self.top_flare - 0.001, 0.008)

    def field(self, P):
        return smin(super().field(P), self.rim_d(P), 0.004)

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(np.array([0.10, 0.12, 0.10]), (n, 1)) * (1 + 0.05 * fbm(X, 0.02, 831))[:, None]
        sm = np.full(n, 0.72)
        sole = X[:, 2] < self.sole_t
        col = np.where(sole[:, None], INK * 1.4, col)
        col = np.where((sole & (X[:, 2] > self.sole_t - 0.009))[:, None], HONEY * 0.9, col)
        sm = np.where(sole, 0.3, sm)
        col = np.where(self.opening(X, N)[:, None], INK, col)
        rim = (self.rim_d(X) < 0.003) & ~self.opening(X, N)
        col = np.where(rim[:, None], HONEY * 0.9, col)
        mud = (1 - sstep(X[:, 2], 0.03, 0.12)) * sstep(fbm(X, 0.02, 833), 0.35, 0.65) * ~sole
        col = mix(col, np.array([0.30, 0.24, 0.15]), 0.6 * mud)
        sm = sm - 0.4 * mud
        return np.clip(col, 0, 1), np.clip(sm, 0.05, 1), np.zeros(n), self.height(X)

    def height(self, X):
        z = X[:, 2]
        tread = -0.0018 * (np.abs(np.sin((X[:, 1] + 0.3 * np.abs(X[:, 0])) / 0.005)) < 0.40)
        return np.where(z < self.sole_t - 0.008, tread, 0.00005 * value_noise(X, 0.01, 835))


class Smoker(Part):
    """A bee smoker hanging from the belt on the back of the right hip: a tin can with a perforated heat guard, a
    domed lid with a bent spout, leather bellows between two wooden boards, a hook."""
    step = 0.0022
    faces = 9000
    tex = 1024

    def __init__(self, ctx, z_belt):
        th = math.radians(-118)
        d = v3(math.sin(th), -math.cos(th), 0)
        c0 = v3(0.0, ctx.b.hips[1], z_belt - 0.10)
        r = surface_along(ctx, c0, d, 0.5)
        self.out = d
        self.c = c0 + d * (r + 0.062)
        self.r, self.h = 0.050, 0.150
        self.side = unit(np.cross(v3(0, 0, 1.0), d))
        self.top = self.c + v3(0, 0, self.h / 2)

    def field(self, P):
        c, r, h = self.c, self.r, self.h
        can = sd_cylinder(P, c - v3(0, 0, h / 2), c + v3(0, 0, h / 2), r) - 0.002
        lid = sd_ellipsoid(P, self.top + v3(0, 0, 0.004), (r + 0.004, r + 0.004, 0.032))
        lid = smax(lid, self.top[2] - 0.004 - P[:, 2], 0.004)
        sp0 = self.top + v3(0, 0, 0.028)
        sp1 = sp0 + v3(0, 0, 0.030) + self.out * 0.020
        spout = sd_capsule(P, sp0, sp1, 0.016, 0.010)
        b0 = c - self.out * 0.0 + self.side * (r + 0.016)
        board = sd_box(P, b0 + v3(0, 0, -0.01), np.array([0.006, 0.040, 0.072]),
                       R=np.stack([self.side, np.cross(v3(0, 0, 1.0), self.side), v3(0, 0, 1.0)], 1), rounding=0.004)
        bel = sd_box(P, b0 + self.side * 0.026 + v3(0, 0, -0.01), np.array([0.020, 0.036, 0.062]),
                     R=np.stack([self.side, np.cross(v3(0, 0, 1.0), self.side), v3(0, 0, 1.0)], 1), rounding=0.010)
        board2 = sd_box(P, b0 + self.side * 0.052 + v3(0, 0, -0.01), np.array([0.006, 0.040, 0.072]),
                        R=np.stack([self.side, np.cross(v3(0, 0, 1.0), self.side), v3(0, 0, 1.0)], 1), rounding=0.004)
        hook = torus(P, self.top + v3(0, 0, 0.040) - self.out * 0.050, self.side, 0.026, 0.004)
        guard = np.abs(norm((P - c) * np.array([1, 1, 0])) - (r + 0.010)) - 0.002
        guard = smax(guard, np.abs(P[:, 2] - c[2]) - h * 0.42, 0.002)
        d = smin(can, lid, 0.006)
        d = smin(d, spout, 0.006)
        d = np.minimum(np.minimum(d, board), np.minimum(bel, board2))
        d = np.minimum(d, hook)
        return np.minimum(d, guard)

    def bounds(self):
        return self.c - 0.16, self.c + 0.16

    def paint(self, X, N, team):
        n = len(X)
        c, r, h = self.c, self.r, self.h
        col = np.tile(TIN, (n, 1)) * (1 + 0.06 * fbm(X, 0.01, 841))[:, None]
        me = np.ones(n)
        sm = np.full(n, 0.45)
        rad = norm((X - c) * np.array([1, 1, 0]))
        guard = (rad > r + 0.006) & (np.abs(X[:, 2] - c[2]) < h * 0.43)
        holes = guard & (np.sin(X[:, 2] / 0.004) * np.sin(np.arctan2((X - c)[:, 0], (X - c)[:, 1]) * 18) > 0.5)
        col = np.where(holes[:, None], INK, col)
        rel = X - (c + self.side * (r + 0.016))
        along = rel @ self.side
        wood = (along > -0.012) & (along < 0.062) & (np.abs(X[:, 2] - c[2] + 0.01) < 0.08)
        bel = wood & (along > 0.006) & (along < 0.046)
        col = np.where(wood[:, None], np.array([0.55, 0.36, 0.18]) * (1 + 0.1 * np.sin(X[:, 2] / 0.002))[:, None], col)
        col = np.where(bel[:, None], LEATHER * 1.2, col)
        me = np.where(wood, 0.0, me)
        sm = np.where(wood, 0.25, sm)
        soot = sstep(X[:, 2] - (self.top[2] - 0.02), 0.0, 0.05) * (1 - wood)
        col = mix(col, np.array([0.08, 0.07, 0.06]), 0.7 * soot)
        rust = sstep(fbm(X, 0.01, 843), 0.62, 0.8) * (1 - wood)
        col = mix(col, RUST, 0.5 * rust)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        rel = X - (self.c + self.side * (self.r + 0.016))
        along = rel @ self.side
        pleat = (along > 0.006) & (along < 0.046)
        return 0.0012 * np.sin(TAU * X[:, 2] / 0.012) * pleat + 0.0002 * value_noise(X, 0.004, 845)

    def weights(self, V):
        return {"Hips": np.ones(len(V))}


class PlainBelt(RegionShell):
    """A webbing belt with a buckle and the smoker's hook."""
    tex = 512
    faces = 5000

    def __init__(self, ctx, z0):
        self.z0, self.hh = z0, 0.020
        super().__init__(ctx, 0.002, 0.006, v3(-0.38, -0.36, z0 - 0.05), v3(0.38, 0.36, z0 + 0.05), k=0.003)
        self.axis = v3(0.0, ctx.b.hips[1], z0)
        d = v3(0, -1.0, 0)
        r = surface_along(ctx, self.axis, d, 0.5)
        self.buckle = (self.axis + d * (r + self.off + self.th + 0.003), d)

    def region(self, P):
        rel = P - self.axis
        return np.maximum(np.abs(P[:, 2] - self.z0) - self.hh, np.hypot(rel[:, 0], rel[:, 1]) - 0.36)

    def extras(self, P):
        c, n = self.buckle
        return sd_box(P, c, np.array([0.026, 0.024, 0.005]), R=port_frame(n), rounding=0.006)

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(INK * 2.0, (n, 1))
        c, nn = self.buckle
        bk = sd_box(X, c, np.array([0.026, 0.024, 0.006]), R=port_frame(nn), rounding=0.006) < 0.002
        col = np.where(bk[:, None], TIN, col)
        return np.clip(col, 0, 1), np.full(n, 0.3), np.where(bk, 1.0, 0.0), np.zeros(n)


def bee_parts(ctx):
    hat = BeeHat(ctx.H)
    parts = dict(Hat=hat, Veil=Veil(ctx, hat))
    z_belt = ctx.sst["belt_z"]
    parts["Belt"] = PlainBelt(ctx, z_belt)
    parts["Smoker"] = Smoker(ctx, z_belt)
    for side in ("Left", "Right"):
        cuff = glove_cuff(ctx, side, 0.62, 0.03, 0.008)
        parts[f"Glove{side[0]}"] = LongGlove(ctx, side, "glove", 2.05, 0.90, cuff, cuff_len=0.235, flare=0.16)
        sr, top_z = boot_fit(ctx, side, ctx.sst["boot_top_u"], 0.010)
        parts[f"Boot{side[0]}"] = Wellie(FootFrame(ctx.hr, ctx.bones, ctx.W, side), sr, top_z)
    return parts


# ------------------------------------------------------------------ registries

SUITS = {
    "stunt2": dict(
        label="Stunt rider",
        wrist_u=1.86, ankle_u=1.58, neck=(0.040, 0.050, 0.065),
        ease=dict(torso=0.040, shoulder=0.034, neck=0.016, arm=0.030, leg=0.034), belly=0.012,
        chest_slope=0.03, sleeve_slope=-0.01, leg_slope=0.0, rounds=10, passes=5, hull=True, relax=12,
        pads=False, baffles=None, boot_top_u=1.48,
        folds=dict(elbow=0.004, knee=0.004, waist=0.002), belt_z=None,
        offset=stunt_offset, paint=paint_stunt, height=stunt_height,
    ),
    "mascot2": dict(
        label="Mascot",
        wrist_u=1.86, ankle_u=1.84, neck=(0.030, 0.040, 0.050),
        ease=dict(torso=0.074, shoulder=0.046, neck=0.026, arm=0.050, leg=0.066), belly=0.085,
        chest_slope=0.0, sleeve_slope=0.0, leg_slope=0.02, rounds=10, passes=5, hull=True, relax=16,
        pads=False, baffles=None, jersey_hem=0.95, sleeve_u=0.62, jersey_lift=0.007,
        folds=dict(elbow=0.0, waist=0.0), offset=mascot_offset, paint=paint_mascot, height=mascot_height,
    ),
    "diver": dict(
        label="Deep-sea diver",
        wrist_u=1.86, ankle_u=1.70, neck=(0.030, 0.040, 0.050),
        ease=dict(torso=0.050, shoulder=0.040, neck=0.026, arm=0.042, leg=0.050), belly=0.030,
        chest_slope=0.0, sleeve_slope=-0.01, leg_slope=0.0, rounds=10, passes=5, hull=True, relax=14,
        pads=False, baffles=None, boot_top_u=1.60, belt_z=1.10,
        folds=dict(cuff=(0.006, 0.34), elbow=0.006, hem=(0.006, 0.30), knee=0.006, waist=0.005),
        offset=diver_offset, paint=paint_diver, height=diver_height,
    ),
    "bomb": dict(
        label="Bomb-disposal suit",
        wrist_u=1.86, ankle_u=1.66, neck=(0.030, 0.040, 0.050),
        ease=dict(torso=0.086, shoulder=0.070, neck=0.030, arm=0.066, leg=0.070), belly=0.040,
        chest_slope=0.0, sleeve_slope=0.0, leg_slope=-0.01, rounds=10, passes=5, hull=True, relax=16,
        pads=False, baffles=None, boot_top_u=1.60,
        folds=dict(cuff=(0.006, 0.30), elbow=0.006, knee=0.006),
        offset=bomb_offset, paint=paint_bomb, height=bomb_height,
    ),
    "knight": dict(
        label="Tin knight",
        wrist_u=1.86, ankle_u=1.84, neck=(0.030, 0.040, 0.050),
        ease=dict(torso=0.040, shoulder=0.030, neck=0.020, arm=0.026, leg=0.030), belly=0.020,
        chest_slope=0.02, sleeve_slope=0.0, leg_slope=0.03, rounds=10, passes=5, hull=True, relax=12,
        pads=False, baffles=None, boot_top_u=1.80, belt_z=1.07, tabard_lift=0.006,
        folds=dict(), offset=knight_offset, paint=paint_knight, height=knight_height,
    ),
    "beekeeper": dict(
        label="Beekeeper",
        wrist_u=1.86, ankle_u=1.58, neck=(0.025, 0.035, 0.050),
        ease=dict(torso=0.066, shoulder=0.048, neck=0.030, arm=0.056, leg=0.062), belly=0.030,
        chest_slope=0.0, sleeve_slope=-0.02, leg_slope=0.03, rounds=10, passes=5, hull=True, relax=16,
        pads=False, baffles=None, boot_top_u=1.50, belt_z=1.09,
        folds=dict(cuff=(0.008, 0.36), elbow=0.008, hem=(0.008, 0.32), knee=0.008, waist=0.006),
        offset=bee_offset, paint=paint_bee, height=bee_height,
    ),
}

STYLES = {
    "stunt": dict(
        label="Stunt rider", suit="stunt2", parts=stunt_parts, arm_down=60.0,
        head_keys=("Helmet_", "Visor_"), hand_keys=("GloveR_",), feet_keys=("BootL_", "BootR_"),
    ),
    "mascot": dict(
        label="Mascot", suit="mascot2", parts=mascot_parts, arm_down=58.0,
        head_keys=("Head_",), hand_keys=("GloveR_",), feet_keys=("FootL_", "FootR_"),
    ),
    "diver": dict(
        label="Deep-sea diver", suit="diver", parts=diver_parts, arm_down=58.0,
        head_keys=("Bonnet_", "Port_"), hand_keys=("GloveR_",), feet_keys=("BootL_", "BootR_"),
    ),
    "bomb": dict(
        label="Bomb-disposal suit", suit="bomb", parts=bomb_parts, arm_down=52.0, hip_hand=(0.330, -0.05, 1.10),
        head_keys=("Helmet_", "Visor_", "Collar_"), hand_keys=("GloveR_",), feet_keys=("BootL_", "BootR_"),
    ),
    "knight": dict(
        label="Tin knight", suit="knight", parts=knight_parts, arm_down=60.0,
        head_keys=("Helm_", "Eyes_", "Plume_"), hand_keys=("GauntletR_",), feet_keys=("SabatonL_", "SabatonR_"),
    ),
    "beekeeper": dict(
        label="Beekeeper", suit="beekeeper", parts=bee_parts, arm_down=58.0, hip_hand=(0.300, -0.045, 1.115),
        head_keys=("Hat_", "Veil_"), hand_keys=("GloveR_",), feet_keys=("BootL_", "BootR_"),
    ),
}
