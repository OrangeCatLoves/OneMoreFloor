"""Muscle definition for the new designs (Claude Code, 18 Dec 2026): a tangent-space normal map for the skin and a
matching cavity shade for its tint, numpy only.

Owner, 17 Dec 2026: better physiques. The body's mass comes from MakeHuman's shape; this adds the grooves and edges a
lean, trained body shows on top of it, as games do with a normal map (Unity: the skin's Lit material, Normal Map).
Each feature is placed from this body's own joints and landmarks (nipples, navel, sternal notch, scapulae, hips), so
it follows every build:

- chest: the pectorals' lower border (a groove with the muscle's edge above it), the groove between them, the
  clavicles, the sternal notch and the sternocleidomastoids up the neck;
- abs: the linea alba, three tendinous intersections above the navel (the "six-pack"), the outer borders of the
  rectus (linea semilunaris), the ribcage's lower edge, the inguinal "V" lines and the serratus on the sides;
- arms: the deltoids' borders down to their insertion, the grooves between biceps and triceps, the biceps' and
  triceps' bulk, the brachioradialis on the forearm;
- back: the spine's groove between the erector ridges, the scapulae's inner borders and spines;
- legs: the vastus medialis "teardrop" above the knee, the sartorius line, the outer quad and iliotibial grooves, the
  calf's two heads.

Anatomy after standard references (Gray's Anatomy; surface anatomy of the rectus abdominis: three tendinous
intersections, at the xiphoid's tip, at the navel and midway). Every feature is a groove, ridge or bump of a few
millimetres with a smooth (Gaussian) profile; its 3D gradient is analytic, so the normal map has no seams. Strength
per design and group: DESIGNS[name]["definition"] (mq/designs.py).
"""
from types import SimpleNamespace

import numpy as np

from mq import anthro, geo, mh, skin

FRONT = np.array([0.0, -1.0, 0.0])        # the body faces -Y in Blender


def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ------------------------------------------------------------------ the texels

_RASTER = {}


def texels(S):
    """Per covered texel of the skin's S x S texture: (covered mask, triangle corners (n x 3), barycentrics (n x 3),
    the triangles' UV tangents T and bitangents B (per triangle, metres per UV unit; v up))."""
    if S not in _RASTER:
        b = mh.base()
        body = [(f, t) for f, t, g in zip(b.faces, b.face_uv, b.face_group) if g == "body"]
        tri_v, tri_f, ids, bary = skin.raster(S, [f for f, _ in body], [t for _, t in body], b.VT)
        tri_t = []
        for f, t in body:
            for k in range(1, len(f) - 1):
                tri_t.append((t[0], t[k], t[k + 1]))
        covered = ids >= 0
        _RASTER[S] = SimpleNamespace(covered=covered, tri=ids[covered], bary=bary[covered].astype(np.float64),
                                     tri_v=tri_v, tri_t=np.array(tri_t), VT=np.asarray(b.VT, dtype=np.float64))
    return _RASTER[S]


def _frames(P, R):
    """Per triangle: UV tangent T (dX/du) and bitangent B (dX/dv)."""
    X = P[R.tri_v]
    W = R.VT[R.tri_t]
    e1, e2 = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]
    d1, d2 = W[:, 1] - W[:, 0], W[:, 2] - W[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    T = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]
    B = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
    return T, B


# ------------------------------------------------------------------ features

class Field:
    """The relief: height h (metres, + outward) and its 3D gradient g at the texels X with normals N."""

    def __init__(self, X, N):
        self.X, self.N = X, N
        self.h = np.zeros(len(X))
        self.g = np.zeros((len(X), 3))

    def _near(self, lo, hi):
        X = self.X
        return np.nonzero(np.all((X >= lo) & (X <= hi), axis=1))[0]

    def curve(self, Q, QN, sigma, amount, fade=(0.0, 0.0), offset=0.0):
        """A groove (amount < 0) or ridge (amount > 0) along the surface polyline Q (k x 3) with surface normals QN.
        fade: the fractions of its length over which it fades in at the start and out at the end. offset: shifts
        the profile's centre sideways (metres; + toward the polyline's left seen from outside)."""
        if len(Q) < 2 or amount == 0:
            return
        pad = 3.2 * sigma + abs(offset)
        idx = self._near(Q.min(0) - pad, Q.max(0) + pad)
        if not len(idx):
            return
        X, N = self.X[idx], self.N[idx]
        seg = np.diff(Q, axis=0)
        slen = np.linalg.norm(seg, axis=1)
        cum = np.r_[0.0, np.cumsum(slen)]
        L = cum[-1]
        best = np.full(len(X), np.inf)
        foot = np.zeros_like(X)
        s_at = np.zeros(len(X))
        fn = np.zeros_like(X)
        side = np.zeros_like(X)
        for i in range(len(seg)):
            a, ab = Q[i], seg[i]
            t = np.clip(((X - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            F = a + t[:, None] * ab
            d = np.linalg.norm(X - F, axis=1)
            m = d < best
            best[m] = d[m]
            foot[m] = F[m]
            s_at[m] = cum[i] + t[m] * slen[i]
            nrm = QN[i] * (1 - t[m, None]) + QN[i + 1] * t[m, None]
            fn[m] = nrm
            side[m] = np.cross(nrm, ab / max(slen[i], 1e-12))
        u = s_at / max(L, 1e-9)
        w = np.ones(len(X))
        if fade[0] > 0:
            w *= geo.sstep(u, 0.0, fade[0])
        if fade[1] > 0:
            w *= 1 - geo.sstep(u, 1 - fade[1], 1.0)
        # Only the surface the curve lies on (not a limb or the other side of a thin part).
        w *= geo.sstep((N * _unit(fn)).sum(1), 0.35, 0.7)
        R = X - foot
        if offset:
            R = R - _unit(side) * offset
        d2 = (R * R).sum(1)
        val = amount * np.exp(-0.5 * d2 / sigma ** 2) * w
        self.h[idx] += val
        self.g[idx] += -val[:, None] * R / sigma ** 2

    def bump(self, C, axes, radii, amount, CN=None):
        """An ellipsoidal bump (amount > 0) or dip at C with orthonormal axes (3 x 3 rows) and radii (3)."""
        radii = np.asarray(radii, dtype=np.float64)
        pad = 3.2 * radii.max()
        idx = self._near(C - pad, C + pad)
        if not len(idx):
            return
        X, N = self.X[idx], self.N[idx]
        R = X - C
        c = R @ np.asarray(axes).T                       # coordinates along the axes
        q = ((c / radii) ** 2).sum(1)
        w = np.ones(len(X)) if CN is None else geo.sstep((N * CN).sum(1), 0.35, 0.7)
        val = amount * np.exp(-0.5 * q) * w
        self.h[idx] += val
        self.g[idx] += -val[:, None] * ((c / radii ** 2) @ np.asarray(axes))


# ------------------------------------------------------------------ the body's landmarks

class Body:
    def __init__(self, P, bones):
        self.P = P
        self.B = P[:mh.NB]
        self.T = anthro.body_tris()
        self.FN = _unit(np.cross(self.B[self.T[:, 1]] - self.B[self.T[:, 0]], self.B[self.T[:, 2]] - self.B[self.T[:, 0]]))
        self.bn = {b.name: b for b in bones}
        B = self.B
        bn = self.bn
        self.stature = B[:, 2].max() - B[:, 2].min()
        self.S = {s: bn[f"{s}UpperArm"].head for s in ("Left", "Right")}
        self.C = bn["LeftShoulder"].head
        self.neck = bn["Neck"].head
        self.head = bn["Neck"].tail
        self.hip = bn["LeftUpperLeg"].head
        self.pelvis = bn["Hips"].head
        self.spine = {k: bn[k].head for k in ("Spine", "Chest", "UpperChest")}
        self.scap = mh.joint(P, "joint-l-scapula")
        M = anthro.marks()
        self.navel = B[M.navel].copy()
        # The nipple: the pectoral's most forward point.
        S = self.S["Left"]
        sel = (B[:, 0] > 0.05) & (B[:, 0] < S[0] - 0.04) & (B[:, 2] > S[2] - 0.30) & (B[:, 2] < S[2] - 0.06)
        i = np.nonzero(sel)[0][np.argmin(B[sel, 1])]
        self.nip = B[i].copy()
        # The waist's half width at the navel (trunk only).
        band = (np.abs(B[:, 2] - self.navel[2]) < 0.01) & (np.abs(B[:, 0]) < 0.25)
        self.waist = float(np.abs(B[band, 0]).max())
        self.notch_z = self.C[2] - 0.006

    def front(self, xz, out=FRONT):
        """Points on the front (or, with out=+Y, the back) surface at (x, z) pairs: (points, surface normals)."""
        xz = np.asarray(xz, dtype=np.float64)
        O = np.stack([xz[:, 0], np.full(len(xz), 0.6 * np.sign(out[1])), xz[:, 1]], 1)
        return self._cast(O, -out)

    def side(self, yz, sign=1.0):
        yz = np.asarray(yz, dtype=np.float64)
        O = np.stack([np.full(len(yz), 0.6 * sign), yz[:, 0], yz[:, 1]], 1)
        return self._cast(O, np.array([-sign, 0.0, 0.0]))

    def limb(self, bone, tth, second=None, reach=0.22):
        """Points on a limb at (t along the bone 0..1, theta degrees around it): theta 0 = forward, 90 = toward
        `second` (default: up for arms, outward for legs), 180 = back."""
        b = self.bn[bone]
        a = _unit(b.tail - b.head)
        f = _unit(FRONT - (FRONT @ a) * a)
        if second is None:
            if "Arm" in bone:
                second = np.array([0.0, 0.0, 1.0])
            else:
                second = np.array([1.0 if bone.startswith("Left") else -1.0, 0.0, 0.0])
        m = _unit(second - (second @ a) * a - (second @ f) * f)
        tth = np.asarray(tth, dtype=np.float64)
        th = np.radians(tth[:, 1])
        r = np.cos(th)[:, None] * f + np.sin(th)[:, None] * m
        axis = b.head + tth[:, 0:1] * (b.tail - b.head)
        return self._cast(axis + r * reach, -r)

    def _cast(self, O, D):
        D = np.broadcast_to(D, O.shape) if D.ndim == 1 else D
        _, tri, t, _ = geo.raycast(O, D, self.B, self.T)
        ok = np.isfinite(t)
        X = O[ok] + D[ok] * t[ok, None]
        n = self.FN[tri[ok]]
        n = np.where(((n * -D[ok]).sum(1) < 0)[:, None], -n, n)
        return X, n


def _poly(pts, n=24):
    """A smooth polyline through control points (Catmull-Rom), n points."""
    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) < 3:
        t = np.linspace(0, 1, n)[:, None]
        return pts[0] * (1 - t) + pts[-1] * t
    P = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    segs = len(pts) - 1
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(int(u), segs - 1)
        t = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


# ------------------------------------------------------------------ the anatomy

def relief(F, body, k):
    """Add every feature to field F. k: strength per group (chest, abs, arms, back, legs), 0..1+."""
    bd = body
    mm = 0.001
    zn, xn = bd.nip[2], bd.nip[0]
    zb = zn - 0.060                                     # the pectorals' lower border near the sternum
    zv = bd.navel[2]
    L = zb - zv
    I = [zb - 0.27 * L, zb - 0.62 * L, zv + 0.03 * L]   # the tendinous intersections
    xs = lambda z: np.interp(z, [zv - 0.09, zv - 0.05, zv, I[1], zb], [0.040, 0.060, 0.080, 0.085, 0.074]) \
        * bd.waist / 0.145                               # the rectus's outer border (linea semilunaris)
    S = bd.S["Left"]
    for sgn in (1.0, -1.0):
        X = lambda x: x * sgn

        def fr(pts, out=FRONT):
            q = _poly([(X(x), z) for x, z in pts])
            return bd.front(q, out)

        # ---- chest
        c = k["chest"]
        if c:
            pts = [(0.010, zb + 0.008), (0.035, zb), (0.065, zb + 0.002), (0.095, zb + 0.014), (xn + 0.030, zb + 0.032),
                   (xn + 0.050, zn - 0.004), (xn + 0.060, zn + 0.026)]
            Q, QN = fr(pts)
            F.curve(Q, QN, 4.5 * mm, -2.4 * mm * c, fade=(0.0, 0.25))
            F.curve(Q + np.array([0, 0, 0.011]), QN, 9.0 * mm, 1.3 * mm * c, fade=(0.0, 0.3))
            if sgn > 0:
                Q, QN = fr([(0.0, zb + 0.006), (0.0, bd.notch_z - 0.035)])
                F.curve(Q, QN, 6.0 * mm, -1.7 * mm * c, fade=(0.2, 0.3))
                Q, QN = bd.front(np.array([[0.0, bd.notch_z - 0.002]]))
                if len(Q):
                    F.bump(Q[0], np.eye(3), (0.012, 0.012, 0.010), -2.0 * mm * c, CN=QN[0])
            # The clavicle and the hollow below its outer half.
            cl = [(0.018, bd.C[2] + 0.004), (0.5 * (0.018 + S[0]), 0.5 * (bd.C[2] + S[2]) + 0.020),
                  (S[0] - 0.028, S[2] + 0.034)]
            Q, QN = fr(cl)
            F.curve(Q, QN, 5.0 * mm, 2.0 * mm * c, fade=(0.1, 0.2))
            Q, QN = fr([(x, z - 0.016) for x, z in cl[1:]])
            F.curve(Q, QN, 7.0 * mm, -0.9 * mm * c, fade=(0.2, 0.4))
            # The sternocleidomastoid: the sternal notch up and back to behind the ear.
            nb = bd.bn["Neck"]
            t0 = (bd.notch_z + 0.008 - nb.head[2]) / max(nb.tail[2] - nb.head[2], 1e-6)
            second = np.array([sgn, 0.0, 0.0])
            Q, QN = bd.limb("Neck", np.array([(t0, 8), (0.5 * t0 + 0.05, 40), (0.25, 70), (0.70, 100), (0.95, 112)]),
                            second=second, reach=0.15)
            if len(Q) >= 3:
                Q, QN = _poly(Q, 30), _unit(_poly(QN, 30))
                F.curve(Q, QN, 6.0 * mm, 1.8 * mm * c, fade=(0.1, 0.35))

        # ---- abs
        c = k["abs"]
        if c:
            if sgn > 0:
                Q, QN = fr([(0.0, zb - 0.005), (0.0, zv + 0.014)])
                F.curve(Q, QN, 3.5 * mm, -2.1 * mm * c, fade=(0.15, 0.05))
                Q, QN = fr([(0.0, zv - 0.016), (0.0, zv - 0.070)])
                F.curve(Q, QN, 3.5 * mm, -0.4 * mm * c, fade=(0.1, 0.6))
            for j, z in enumerate(I):
                x1 = xs(z) - 0.004
                pts = [(0.003, z), (0.4 * x1, z + 0.003), (x1, z + 0.007 + 0.002 * j)]
                Q, QN = fr(pts)
                F.curve(Q, QN, 3.6 * mm, -(1.7 if j < 2 else 1.3) * mm * c, fade=(0.08, 0.2))
            zz = np.linspace(zb - 0.004, zv - 0.06, 7)
            Q, QN = fr([(xs(z), z) for z in zz])
            F.curve(Q, QN, 5.0 * mm, -1.7 * mm * c, fade=(0.15, 0.45))
            # The ribcage's lower edge, outside the rectus.
            x0 = xs(I[0])
            Q, QN = fr([(x0 + 0.004, I[0] + 0.004), (x0 + 0.030, I[0] - 0.026), (x0 + 0.055, I[1] - 0.030)])
            F.curve(Q, QN, 7.0 * mm, -1.0 * mm * c, fade=(0.3, 0.4))
            # The inguinal V: from the front of the hip bone down toward the pubis.
            asis = (bd.hip[0] * 1.02, bd.hip[2] + 0.088)
            pts = [asis, (0.5 * (asis[0] + 0.035) + 0.006, 0.5 * (asis[1] + bd.hip[2] - 0.01)), (0.035, bd.hip[2] - 0.01)]
            Q, QN = fr(pts)
            F.curve(Q, QN, 5.5 * mm, -2.4 * mm * c, fade=(0.15, 0.2))
            F.curve(Q + np.array([sgn * 0.006, 0, 0.006]), QN, 8.0 * mm, 0.9 * mm * c, fade=(0.2, 0.3))
            # The serratus anterior: four short slips on the side of the ribcage, below the armpit.
            ym = bd.S["Left"][1]
            for j in range(4):
                z0 = zn - 0.004 - 0.022 * j
                Q, QN = bd.side(_poly([(ym - 0.006, z0), (ym - 0.026, z0 - 0.014), (ym - 0.046, z0 - 0.024)], 10), sgn)
                F.curve(Q, QN, 3.6 * mm, -1.0 * mm * c, fade=(0.3, 0.4))

        # ---- back
        c = k["back"]
        if c:
            bk = np.array([0.0, 1.0, 0.0])
            if sgn > 0:
                sp = bd.spine
                Q, QN = fr([(0.0, bd.neck[2] - 0.035), (0.0, sp["UpperChest"][2]), (0.0, sp["Chest"][2]),
                            (0.0, sp["Spine"][2]), (0.0, bd.pelvis[2] + 0.04)], out=bk)
                F.curve(Q, QN, 6.0 * mm, -2.8 * mm * c, fade=(0.15, 0.15))
            Q, QN = fr([(0.032, bd.spine["Chest"][2] + 0.03), (0.036, bd.spine["Spine"][2]),
                        (0.030, bd.pelvis[2] + 0.03)], out=bk)
            F.curve(Q, QN, 11.0 * mm, 2.0 * mm * c, fade=(0.3, 0.3))
            sc = bd.scap
            Q, QN = fr([(0.066, sc[2] - 0.010), (0.073, sc[2] - 0.075), (0.087, sc[2] - 0.130), (0.110, sc[2] - 0.140)],
                       out=bk)
            F.curve(Q, QN, 6.0 * mm, -1.4 * mm * c, fade=(0.2, 0.3))
            Q, QN = fr([(0.072, sc[2] - 0.026), (0.5 * (0.072 + S[0] - 0.035), 0.5 * (sc[2] - 0.026 + S[2] + 0.03)),
                        (S[0] - 0.035, S[2] + 0.030)], out=bk)
            F.curve(Q, QN, 6.0 * mm, 1.2 * mm * c, fade=(0.2, 0.3))

        # ---- arms
        side = "Left" if sgn > 0 else "Right"
        c = k["arms"]
        if c:
            ua = f"{side}UpperArm"

            def arm(pts, bone=ua):
                Q, QN = bd.limb(bone, np.array(_poly(pts, 20)))
                return Q, QN
            # The deltoid's front and back borders, meeting at its insertion halfway down the outside of the arm.
            Q, QN = arm([(0.02, -15), (0.20, 35), (0.45, 84)])
            F.curve(Q, QN, 5.0 * mm, -1.9 * mm * c, fade=(0.1, 0.15))
            Q, QN = arm([(0.02, 195), (0.20, 145), (0.45, 96)])
            F.curve(Q, QN, 5.0 * mm, -1.7 * mm * c, fade=(0.1, 0.15))
            # Its three heads' faint separations.
            for th in (55, 125):
                Q, QN = arm([(0.03, th), (0.17, 0.5 * (th + 90)), (0.30, 0.25 * th + 67)])
                F.curve(Q, QN, 4.0 * mm, -0.7 * mm * c, fade=(0.3, 0.5))
            # Biceps and triceps: the grooves between them inside and outside, and their bulk.
            Q, QN = arm([(0.25, -90), (0.55, -95), (0.90, -100)])
            F.curve(Q, QN, 5.0 * mm, -1.6 * mm * c, fade=(0.2, 0.25))
            Q, QN = arm([(0.48, 100), (0.70, 112), (0.92, 120)])
            F.curve(Q, QN, 5.0 * mm, -1.4 * mm * c, fade=(0.2, 0.3))
            for (t, th, ra, amt) in ((0.62, 0, (0.050, 0.030, 0.02), 1.8), (0.42, 160, (0.055, 0.030, 0.02), 1.4)):
                Q, QN = bd.limb(ua, np.array([(t, th)]))
                if len(Q):
                    b = bd.bn[ua]
                    a = _unit(b.tail - b.head)
                    n = QN[0]
                    tng = _unit(np.cross(n, a))
                    F.bump(Q[0], np.stack([a, tng, n]), ra, amt * mm * c, CN=n)
            Q, QN = bd.limb(f"{side}LowerArm", np.array([(0.16, 60)]))
            if len(Q):
                b = bd.bn[f"{side}LowerArm"]
                a = _unit(b.tail - b.head)
                F.bump(Q[0], np.stack([a, _unit(np.cross(QN[0], a)), QN[0]]), (0.045, 0.022, 0.02), 1.3 * mm * c, CN=QN[0])

        # ---- legs
        c = k["legs"]
        if c:
            ul, ll = f"{side}UpperLeg", f"{side}LowerLeg"

            def leg(pts, bone=ul, reach=0.11):
                return bd.limb(bone, np.array(_poly(pts, 22)), reach=reach)
            # The sartorius: from the front of the hip, spiralling to the inside of the knee.
            Q, QN = leg([(0.08, 20), (0.40, -30), (0.70, -80), (0.95, -120)])
            F.curve(Q, QN, 5.0 * mm, -1.5 * mm * c, fade=(0.2, 0.25))
            Q, QN = leg([(0.30, 38), (0.55, 36), (0.80, 32)])
            F.curve(Q, QN, 5.0 * mm, -1.0 * mm * c, fade=(0.3, 0.35))
            Q, QN = leg([(0.35, 98), (0.65, 100), (0.92, 104)])
            F.curve(Q, QN, 6.0 * mm, -1.2 * mm * c, fade=(0.3, 0.3))
            for (bone, t, th, ra, amt) in ((ul, 0.84, -48, (0.065, 0.035, 0.02), 2.6),
                                           (ll, 0.28, -150, (0.085, 0.035, 0.02), 2.4),
                                           (ll, 0.24, 155, (0.075, 0.030, 0.02), 1.8),
                                           (ll, 0.26, 28, (0.080, 0.018, 0.02), 1.2)):
                Q, QN = bd.limb(bone, np.array([(t, th)]), reach=0.11)
                if len(Q):
                    b = bd.bn[bone]
                    a = _unit(b.tail - b.head)
                    F.bump(Q[0], np.stack([a, _unit(np.cross(QN[0], a)), QN[0]]), ra, amt * mm * c, CN=QN[0])
            Q, QN = leg([(0.12, 180), (0.28, 180), (0.44, 178)], bone=ll)
            F.curve(Q, QN, 4.5 * mm, -1.4 * mm * c, fade=(0.25, 0.35))


def maps(P, bones, S=2048, strength=None):
    """The relief at the skin's texels: (tangent-space normal map S x S x 4 (RGB = normal, A = 1, row 0 = top),
    the height map S x S in metres)."""
    k = dict(chest=1.0, abs=1.0, arms=1.0, back=1.0, legs=1.0)
    k.update(strength or {})
    R = texels(S)
    B = P[:mh.NB]
    VN = geo.vertex_normals(B, anthro.body_tris())
    corners = R.tri_v[R.tri]
    X = (B[corners] * R.bary[..., None]).sum(1)
    N = _unit((VN[corners] * R.bary[..., None]).sum(1))
    F = Field(X, N)
    relief(F, Body(P, bones), k)
    T, Bt = _frames(B, R)
    T, Bt = T[R.tri], Bt[R.tri]
    g = F.g - (F.g * N).sum(1)[:, None] * N
    n2 = _unit(N - g)
    Th = _unit(T - (T * N).sum(1)[:, None] * N)
    Bh = np.cross(N, Th)
    Bh *= np.sign((Bh * Bt).sum(1) + 1e-12)[:, None]
    nts = np.stack([(n2 * Th).sum(1), (n2 * Bh).sum(1), (n2 * N).sum(1)], 1)
    img = np.zeros((S, S, 4))
    img[..., 0] = 0.5
    img[..., 1] = 0.5
    img[..., 2] = 1.0
    img[..., 3] = 1.0
    img[R.covered, :3] = 0.5 + 0.5 * nts
    img = skin.dilate(img, R.covered, steps=12)
    H = np.zeros((S, S))
    H[R.covered] = F.h
    return img, H


def cavity(H, depth=0.0025, amount=0.06):
    """A tint multiplier from the height map: grooves a little darker (as ambient occlusion would make them)."""
    return 1.0 - amount * np.clip(-H / depth, 0, 1)
