"""Hair cards for the new mannequins (Claude Code, 18 Dec 2026), numpy only.

Owner, 17 Dec 2026: new modern cuts instead of the originals' moulded hair shells. Games draw hair as cards: narrow
strips, each textured with many strands whose alpha cuts them out (Unity: Alpha Clipping; with the PC's 4x MSAA the
cut edges are smoothed by alpha-to-coverage). Here every card is grown from a root on the scalp:

- The head's frame (`Frame`): the skull's centre from a sphere fitted to the cranium, and the natural hairline from
  this head's own landmarks: the forehead's hairline 60 mm above the brow ridge, slight recession at the temples,
  sideburns in front of the ears, an arc 6-7 degrees above each ear, down behind the ears to the nape just below the
  ear lobes' level.
- The scalp: rays toward the skull's centre find its surface (ears left out) on a grid of polar angle and azimuth,
  so any point "h metres above the scalp" is quick to find.
- Flow: each style has a whorl (the pole hair grows away from); hair runs down the meridians away from it, with a
  little swirl; the fringe carries on over the forehead, sweeping slightly to one side.
- Strands follow the scalp at a height set by the style's volume and their layer (inner layers lie closer and are
  darker). They stop at their length, at the fringe's (uneven) cut, or just past a clipped side's cut. Neighbouring
  strands are drawn together toward their tips into locks, and the outer layer's tips lift a little, so the
  surface and the outline break up instead of reading as a shell.
- Cards: a strip along each strand, flat to the head (its width runs across the flow), tapering to the tip, with a
  slight twist. Their normals are the scalp's, so light rolls smoothly over the hairdo instead of flickering card by
  card.
- Texture: an atlas of strand strips (grey; Unity multiplies it by the hair colour), alpha for the cut-out, darker
  at the roots, strands grouped into small locks; plus a flat patch for the brows (groom.BROW_UV).
- The scalp under the hair, and clipped sides, are painted on the skin (`scalp_mask`).

Angles are degrees: polar from straight up, azimuth 0 = forward, 90 = the character's left (groom.angles); in this
module they are measured around the fitted skull centre.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq import anthro, face, geo, groom, mh

# ------------------------------------------------------------------ the styles

# pole: the whorl (polar, azimuth). swirl: degrees of azimuth gained per degree down the meridian.
# cut: where clipped sides start: heights above the ears' tops (m) at azimuths (mirrored), a level line around the
#     head; None = long hair down to the natural hairline there. overhang: degrees the top hair hangs past the cut.
# length: the hair's length (m). fringe: the fringe's cut as heights above the eyes' centres (m), middle and
#     temples, and its unevenness (m). sweep: the fringe's sideways drift (degrees of azimuth per degree down).
# volume: the outer layer's height above the scalp (m) at the crown and near the edges. lift: the outer tips' rise.
# layers: each layer's share of the volume; spacing: their roots' spacing (m). width: cards' width at root and tip.
# clump: how strongly strands gather into locks toward their tips. side: "undercut" (short, even) or "fade".
STYLES = {
    "two-block": dict(
        pole=(30.0, 180.0), swirl=0.08,
        cut=[(0, None), (40, None), (55, 0.034), (75, 0.024), (90, 0.022), (130, 0.024), (180, 0.026)], overhang=5.0,
        length=0.105, fringe=(0.030, 0.024, 0.006), sweep=0.35,
        volume=(0.019, 0.008), lift=0.004, layers=(0.30, 0.62, 1.0), spacing=(0.014, 0.012, 0.0100),
        width=(0.016, 0.005), clump=0.65, side="undercut"),
}

FOREHEAD = 0.060          # the hairline's height above the brow ridge (glabella), m


# ------------------------------------------------------------------ the head's frame and the scalp

def _sphere_fit(X):
    A = np.c_[2 * X, np.ones(len(X))]
    sol, *_ = np.linalg.lstsq(A, (X ** 2).sum(1), rcond=None)
    c = sol[:3]
    return c, float(np.sqrt(sol[3] + c @ c))


class Frame:
    """The head: skull centre C, the eyes' midpoint, the scalp's radius on a (polar, azimuth) grid, and the natural
    hairline (polar by azimuth)."""

    def __init__(self, h, step=1.0):
        P = h.P
        B = P[:mh.NB]
        e = face.eye_frames(h)
        self.mid = 0.5 * (e["l"].centre + e["r"].centre)
        M = anthro.marks()
        ear = np.zeros(mh.NB, bool)
        ear[M.ear] = True
        vault = (B[:, 2] > self.mid[2] + 0.035) & ~ear & (np.linalg.norm(B[:, :2] - self.mid[:2], axis=1) < 0.20)
        self.C, self.Rs = _sphere_fit(B[vault])
        T = anthro.body_tris()
        c = B[T].mean(1)
        T = T[(c[:, 2] > self.mid[2] - 0.20) & ~ear[T].any(1)]
        self.th = np.arange(0.0, 150.0 + step, step)
        self.ph = np.arange(-180.0, 180.0 + 2 * step, 2 * step)
        TH, PH = np.meshgrid(self.th, self.ph, indexing="ij")
        D = groom.direction(TH.ravel(), PH.ravel())
        O = self.C + D * 0.35
        _, _, t, _ = geo.raycast(O, -D, B, T)
        r = 0.35 - np.where(np.isfinite(t), t, 0.35)
        self.R = r.reshape(TH.shape)
        for i in range(1, len(self.th)):
            bad = self.R[i] <= 0.01
            self.R[i, bad] = self.R[i - 1, bad]
        self._hairline(h, B, ear)

    # -- geometry
    def angles(self, X):
        return groom.angles(groom.unit(np.asarray(X) - self.C))

    def radius(self, th, ph):
        th = np.clip(np.asarray(th, dtype=np.float64), self.th[0], self.th[-1])
        ph = (np.asarray(ph, dtype=np.float64) + 180.0) % 360.0 - 180.0
        fi = (th - self.th[0]) / (self.th[1] - self.th[0])
        fj = (ph - self.ph[0]) / (self.ph[1] - self.ph[0])
        i0 = np.clip(np.floor(fi).astype(int), 0, len(self.th) - 2)
        j0 = np.clip(np.floor(fj).astype(int), 0, len(self.ph) - 2)
        a, b = fi - i0, fj - j0
        R = self.R
        return ((1 - a) * (1 - b) * R[i0, j0] + a * (1 - b) * R[i0 + 1, j0] + (1 - a) * b * R[i0, j0 + 1]
                + a * b * R[i0 + 1, j0 + 1])

    def point(self, th, ph, height=0.0):
        return self.C + groom.direction(th, ph) * (self.radius(th, ph) + height)[..., None]

    def normal(self, th, ph, e=0.6):
        p0 = self.point(th, ph)
        a = self.point(th + e, ph) - self.point(th - e, ph)
        b = self.point(th, ph + e) - self.point(th, ph - e)
        n = np.cross(a, b)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        flip = (n * (p0 - self.C)).sum(-1) < 0
        n[flip] *= -1
        return n

    # -- the natural hairline, from this head's landmarks
    def _hairline(self, h, B, ear):
        pr = anthro.profile(h.P)
        tz = pr.glabella[1] + FOREHEAD
        col = np.argmin(np.abs(self.ph - 0.0))
        zs = self.C[2] + np.cos(np.radians(self.th)) * self.R[:, col]
        front = self.th[np.argmin(np.abs(np.where(self.th < 100, zs, 9) - tz))]
        th_e, ph_e = self.angles(B[ear])
        self.ear_top_z = float(B[ear, 2].max())
        left = ph_e > 0
        th_e, ph_e = th_e[left], ph_e[left]
        top = th_e.min()
        bottom = th_e.max()
        ef, eb = ph_e.min(), ph_e.max()
        mid_e = 0.5 * (top + bottom)
        # The nape: at the back, just below the ear lobes' height.
        lobe_z = B[ear, 2].min()
        col = np.argmin(np.abs(self.ph - 180.0))
        zs = self.C[2] + np.cos(np.radians(self.th)) * self.R[:, col]
        nape = self.th[np.argmin(np.abs(np.where(self.th > 60, zs, 9) - (lobe_z - 0.008)))]
        self.ear = SimpleNamespace(top=top, bottom=bottom, front=ef, back=eb, mid=mid_e)
        self.front, self.nape = float(front), float(nape)
        temple = front + 0.55 * (top - 6 - front)
        self.line_pts = [(0, front), (18, front + 0.5), (32, front + 2.0), (44, front + 8.0), (ef - 14, temple + 6),
                         (ef - 9, top - 3), (ef - 7, mid_e), (ef - 2, mid_e), (ef + 1, top - 5), (0.5 * (ef + eb), top - 6.5),
                         (eb - 1, top - 4), (eb + 6, 0.5 * (top + bottom) - 2), (150, nape - 4), (180, nape)]

    def hairline(self, ph):
        return groom.periodic(ph, list(groom._mirrored(self.line_pts).items()))

    def level(self, z, ph):
        """The polar angle where the scalp is at height z, at azimuths ph (searching below the crown)."""
        ph = np.atleast_1d(np.asarray(ph, dtype=np.float64))
        th = np.linspace(20.0, 140.0, 241)
        Z = self.C[2] + np.cos(np.radians(th))[None, :] * self.radius(th[None, :], ph[:, None])
        Z = np.where(th[None, :] > 20.0, Z, np.inf)
        return th[np.argmin(np.abs(Z - np.atleast_1d(z)[:, None] if np.ndim(z) else np.abs(Z - z)), axis=1)]

    def cut(self, style, ph):
        """Where the long hair stops (polar): the natural hairline, or a level line above the ears on clipped sides."""
        key = (style,)
        if not hasattr(self, "_cuts"):
            self._cuts = {}
        if key not in self._cuts:
            spec = STYLES[style]["cut"]
            az = np.arange(0.0, 181.0, 3.0)
            line = self.hairline(az)
            known = [(a, v) for a, v in spec if v is not None]
            hz = np.interp(az, [a for a, _ in known], [v for _, v in known])
            lv = self.level(self.ear_top_z + hz, az)
            first = min(a for a, _ in known)
            last_free = max([a for a, v in spec if v is None], default=-1.0)
            # Between the last free azimuth and the first clipped one, the cut rises smoothly into the hairline.
            t = np.clip((az - last_free) / max(first - last_free, 1e-6), 0, 1) if last_free >= 0 else np.ones_like(az)
            t = t * t * (3 - 2 * t)
            c = np.minimum(line, line + (lv - line) * t)
            self._cuts[key] = list(zip(az, c))
        return groom.periodic(ph, list(groom._mirrored(self._cuts[key]).items()))


def _pole_frame(th0, ph0):
    z = groom.direction(np.array(th0), np.array(ph0))
    a = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.95 else np.array([0.0, -1.0, 0.0])
    x = np.cross(a, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def _from_pole(Rp, tp, pp):
    t, p = np.radians(tp), np.radians(pp)
    d = np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], -1) @ Rp.T
    return groom.angles(d)


# ------------------------------------------------------------------ strands

def strands(h, style, seed=11):
    """The strands: namespaces with points P (n x 3), normals N, layer, and root angles."""
    st = STYLES[style]
    fr = Frame(h)
    rng = np.random.default_rng(seed)
    Rp = _pole_frame(*st["pole"])
    f_mid, f_side, f_jit = st["fringe"]
    vol_top, vol_edge = st["volume"]
    out = []
    for li, (frac, spacing) in enumerate(zip(st["layers"], st["spacing"])):
        dtp = math.degrees(spacing / 0.10)
        roots = []
        for tp in np.arange(dtp * 0.5, 125.0, dtp):
            ring = 2 * math.pi * 0.10 * math.sin(math.radians(tp))
            n = max(1, int(ring / spacing))
            for j in range(n):
                pp = 360.0 * (j + rng.uniform(0.15, 0.85)) / n
                t = tp + rng.uniform(-0.4, 0.4) * dtp
                gt, gp = _from_pole(Rp, np.array(t), np.array(pp))
                if gt < fr.cut(style, gp) - 0.5:
                    roots.append((t, pp))
        layer = []
        for t0, p0 in roots:
            gt0, gp0 = _from_pole(Rp, np.array(t0), np.array(p0))
            L = st["length"] * rng.uniform(0.80, 1.05) * (0.85 + 0.15 * frac)
            cut_jit = rng.normal(0.0, f_jit)
            over = st["overhang"] + rng.uniform(-2.5, 2.5) + (rng.uniform(2.0, 5.0) if rng.uniform() < 0.12 else 0.0)
            pts, nrm, ss = [], [], []
            s, tp, pp = 0.0, t0, p0
            step = 0.004
            while s < L:
                gt, gp = _from_pole(Rp, np.array(tp), np.array(pp))
                gt, gp = float(gt), float(gp)
                line = float(fr.hairline(gp))
                edge = float(fr.cut(style, gp))
                front = abs(gp) < 55
                fall = np.clip((gt - (edge - 25.0)) / 25.0, 0.0, 1.0)
                hgt = (vol_top + (vol_edge - vol_top) * fall) * frac
                past = gt - line
                if front and past > 0:
                    hgt = max(0.002 + 0.002 * frac, hgt * (1 - np.clip(past / 10.0, 0, 0.75)))
                p = fr.point(np.array(gt), np.array(gp), np.array(hgt))
                if front and past > 0:
                    cut_z = fr.mid[2] + f_mid + (f_side - f_mid) * min(abs(gp) / 45.0, 1.0) + cut_jit
                    if p[2] < cut_z:
                        break
                elif gt > edge + over:
                    break
                pts.append(p)
                nrm.append(fr.normal(np.array(gt), np.array(gp)))
                ss.append(s)
                r = fr.radius(np.array(gt), np.array(gp)) + hgt
                dt = math.degrees(step / r)
                tp += dt
                pp += st["swirl"] * dt + (st["sweep"] * dt if (front and past > -3) else 0.0)
                s += step
                if gt > 140:
                    break
            if len(pts) >= 4:
                layer.append(SimpleNamespace(P=np.array(pts), N=np.array(nrm), s=np.array(ss), layer=li, th=gt0,
                                             ph=gp0, frac=frac))
        _clump(layer, spacing * 2.4, st["clump"], rng)
        for sd in layer:
            f = sd.s / max(sd.s[-1], 1e-6)
            sd.P = sd.P + sd.N * (st["lift"] * frac * f ** 2 * rng.uniform(0.2, 1.0))[:, None]
        out += layer
    return out, fr


def _clump(layer, size, strength, rng):
    """Gather strands into locks: each strand moves toward its lock's guide (the member nearest the lock's centre),
    more toward the tip."""
    if not layer:
        return
    roots = np.array([sd.P[0] for sd in layer])
    seeds = roots[rng.permutation(len(roots))[:max(1, int(len(roots) / 4))]]
    for _ in range(4):                                   # a few rounds of k-means on the roots
        lab = np.argmin(((roots[:, None] - seeds[None]) ** 2).sum(-1), 1)
        for c in range(len(seeds)):
            if (lab == c).any():
                seeds[c] = roots[lab == c].mean(0)
    lab = np.argmin(((roots[:, None] - seeds[None]) ** 2).sum(-1), 1)
    for c in range(len(seeds)):
        members = np.nonzero(lab == c)[0]
        if len(members) < 2:
            continue
        g = layer[members[np.argmin(((roots[members] - seeds[c]) ** 2).sum(-1))]]
        for m in members:
            sd = layer[m]
            if sd is g:
                continue
            s = sd.s
            G = np.stack([np.interp(s, g.s, g.P[:, i]) for i in range(3)], 1)
            over = s > g.s[-1]
            if over.any():                               # past the guide's tip: carry on along its last direction
                tdir = g.P[-1] - g.P[-2]
                tdir /= max(np.linalg.norm(tdir), 1e-9)
                G[over] = g.P[-1] + tdir * (s[over] - g.s[-1])[:, None]
            f = s / max(s[-1], 1e-6)
            w = strength * rng.uniform(0.7, 1.0) * f ** 1.4
            sd.P = sd.P + (G - sd.P) * w[:, None] * (1 - np.exp(-np.linalg.norm(G - sd.P, axis=1) / size))[:, None]


# ------------------------------------------------------------------ cards

def cards(strs, style, segs=8, seed=5):
    """Ribbons along the strands: (verts, faces, uvs, normals, layer per vertex)."""
    st = STYLES[style]
    rng = np.random.default_rng(seed)
    w0, w1 = st["width"]
    V, F, UV, N, LY = [], [], [], [], []
    for s in strs:
        P = s.P
        d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        u = np.linspace(0.0, d[-1], segs + 1)
        Q = np.stack([np.interp(u, d, P[:, i]) for i in range(3)], 1)
        Nn = np.stack([np.interp(u, d, s.N[:, i]) for i in range(3)], 1)
        Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        T = np.gradient(Q, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        Bn = np.cross(T, Nn)
        Bn /= np.linalg.norm(Bn, axis=1, keepdims=True)
        tw = rng.uniform(-0.35, 0.35)
        f = np.linspace(0, 1, segs + 1)
        Bt = Bn * np.cos(tw * f)[:, None] + Nn * np.sin(tw * f)[:, None]
        width = (w0 + (w1 - w0) * f ** 0.8) * rng.uniform(0.75, 1.2) * (0.8 + 0.2 * s.frac)
        col = rng.integers(0, INNER_STRIPS) if s.layer == 0 else rng.integers(INNER_STRIPS, ATLAS_STRIPS)
        u0, u1 = col / ATLAS_STRIPS, (col + 1) / ATLAS_STRIPS
        base = len(V)
        for i in range(segs + 1):
            for side in (-0.5, 0.5):
                V.append(Q[i] + Bt[i] * width[i] * side)
                UV.append((u0 + (u1 - u0) * (side + 0.5), ATLAS_V0 + (ATLAS_V1 - ATLAS_V0) * (1 - f[i])))
                N.append(Nn[i])
                LY.append(s.layer)
        for i in range(segs):
            a = base + 2 * i
            F.append((a, a + 1, a + 3, a + 2))
    return np.array(V), F, np.array(UV), np.array(N), np.array(LY)


# ------------------------------------------------------------------ the texture

ATLAS_STRIPS = 8
INNER_STRIPS = 2                          # the first strips are darker and denser, for the inner layer
ATLAS_V0, ATLAS_V1 = 0.06, 1.0            # strands use v in this range (root at the top); the brows' patch below


def texture(S=2048, seed=3):
    """The hair atlas (S x S RGBA, row 0 = top): ATLAS_STRIPS strips of strands, roots at the top, grey with alpha,
    the strands grouped in small locks whose tips separate. The bottom band holds a flat patch for the brows."""
    rng = np.random.default_rng(seed)
    img = np.zeros((S, S, 4))
    img[..., :3] = 0.5
    top = int((1 - ATLAS_V1) * S)
    bot = int((1 - ATLAS_V0) * S)
    H = bot - top
    w = S // ATLAS_STRIPS
    yy = np.arange(H)[:, None] / H                       # 0 at the root, 1 at the tip
    x = np.arange(w)[None, :]
    for c in range(ATLAS_STRIPS):
        inner = c < INNER_STRIPS
        acc = np.zeros((H, w))
        lum = np.zeros((H, w))
        locks = rng.uniform(0.15, 0.85, size=rng.integers(3, 6)) * w
        for _ in range(int(w * (0.75 if inner else 0.6))):
            home = locks[rng.integers(len(locks))]
            cx = home + rng.normal(0, 0.10 * w)
            if not 0.03 * w < cx < 0.97 * w:
                continue
            edge = 1 - abs(cx / w - 0.5) * 2
            length = np.clip(rng.uniform(0.55, 1.0) * (0.55 + 0.45 * edge ** 0.5), 0.25, 1.0)
            wave = rng.uniform(0.4, 1.6) * np.sin(yy[:, 0] * rng.uniform(4, 9) + rng.uniform(0, 6.28))
            px = cx + (home - cx) * 0.55 * yy[:, 0] ** 1.3 + wave        # strands gather toward their lock's tip
            thick = rng.uniform(0.6, 1.3)
            a = np.clip(1.2 - np.abs(x - px[:, None]) / thick, 0, 1)
            a *= (1 - geo.sstep(yy[:, 0], length * 0.80, length))[:, None]
            shade = rng.uniform(0.55, 1.0)
            lum = np.maximum(lum, a * shade)
            acc = 1 - (1 - acc) * (1 - a * 0.85)
        root = 0.70 + 0.30 * geo.sstep(yy, 0.0, 0.30)
        col = (0.30 + 0.62 * lum) * root * (0.72 if inner else 1.0)
        img[top:bot, c * w:(c + 1) * w, :3] = col[..., None]
        img[top:bot, c * w:(c + 1) * w, 3] = np.clip(acc * (1.5 if inner else 1.1), 0, 1)
    img[bot:, :, :3] = 0.62
    img[bot:, :, 3] = 1.0
    return img


# ------------------------------------------------------------------ the scalp under and around the hair

def scalp_mask(h, style, Pt, fr=None):
    """How much of the hair colour shows on the scalp at skin points Pt (0..1): dense under the long hair, a short
    clipped texture on undercut sides (a fade thins toward the bottom), a soft edge at the natural hairline."""
    from mq import skin
    st = STYLES[style]
    fr = fr or Frame(h)
    th, ph = fr.angles(Pt)
    line = fr.hairline(ph)
    cut = fr.cut(style, ph)
    s = 0.35 * (1 - geo.sstep(th, line - 0.5, line + 3.0))             # thinning just past the hairline
    under = 1 - geo.sstep(th, cut - 1.5, cut + 1.5)
    if st["side"] == "undercut":
        side = 0.95 * (1 - geo.sstep(th, line - 1.5, line + 1.0))
    else:
        side = 0.95 * geo.sstep(line - th, 0.0, 14.0)
    grain = 0.04 * np.clip(skin.value_noise(Pt, 0.0012, 5), -1, 1)
    s = np.maximum(s, np.maximum(0.94 * under, side + grain * (side > 0.05)))
    rel = Pt - fr.C
    near = (np.linalg.norm(rel, axis=1) < 0.17) & (Pt[:, 2] > fr.mid[2] - 0.13)
    return np.where(near, np.clip(s, 0, 1), 0.0)
