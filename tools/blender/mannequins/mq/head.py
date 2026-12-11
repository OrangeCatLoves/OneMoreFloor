"""Heads and faces for the five designs (Claude Code, 10 Dec 2026).

The owner's pick (10 Dec 2026): simple stylised faces with eyes, brows, nose and a closed mouth, and a calm,
friendly look, in stylised realism. Each body type has its own face:
- Lean: narrow face, high cheekbones, long straight nose, slim lips.
- Athletic: square jaw, strong brow, straight nose.
- Stocky: broad face, round cheeks, wide nose, full lips (and a beard: mq/hair.py).
- Tall: long face, defined chin, prominent nose.
- Compact: round face, soft chin, small nose, slightly bigger eyes.

`head_field(body)` is the skin of the head (it becomes part of the body template, so its rings are shared).
`face_parts(body)` are separate small meshes with a fixed layout: eyeballs, lids, brows and ears.
Head-local coordinates: origin between the eyes, x to the character's left, -y forward, z up; scaled by the body's
head_scale and placed at its eye point.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq.sdf import Field, rot, sd_capsule, sd_ellipsoid, sd_sphere, unit, v3

BASE = dict(face_w=0.064, cheek=1.0, jaw_w=0.056, jaw_z=-0.074, jaw_angle=1.0, chin_w=0.020, chin_fwd=0.0, chin_z=-0.100,
            brow=1.0, nose_len=0.0, nose_tip=0.0125, nose_w=1.0, mouth_w=1.0, lips=1.0, eye_r=0.0122, eye_x=0.032,
            crown=1.0, iris=(0.24, 0.14, 0.07))

HEADS = {
    "Lean": dict(BASE, face_w=0.059, cheek=1.1, jaw_w=0.050, chin_w=0.018, chin_fwd=0.003, nose_len=0.004, nose_tip=0.0115,
                 nose_w=0.9, mouth_w=0.94, lips=0.85, iris=(0.20, 0.26, 0.12)),
    "Athletic": dict(BASE, face_w=0.064, jaw_w=0.060, jaw_angle=1.25, chin_w=0.022, chin_fwd=0.002, brow=1.15, nose_len=0.002,
                     iris=(0.22, 0.12, 0.05)),
    "Stocky": dict(BASE, face_w=0.070, cheek=1.25, jaw_w=0.063, jaw_angle=1.1, chin_w=0.023, brow=1.2, nose_tip=0.0145,
                   nose_w=1.25, mouth_w=1.06, lips=1.15, iris=(0.12, 0.07, 0.035)),
    "Tall": dict(BASE, face_w=0.060, jaw_w=0.054, jaw_z=-0.080, chin_w=0.019, chin_fwd=0.004, chin_z=-0.107, brow=0.9,
                 nose_len=0.006, nose_tip=0.0125, mouth_w=0.98, iris=(0.16, 0.30, 0.48)),
    "Compact": dict(BASE, face_w=0.066, cheek=1.2, jaw_w=0.057, jaw_angle=0.7, chin_w=0.021, chin_fwd=-0.002, chin_z=-0.097,
                    nose_len=-0.004, nose_tip=0.0118, nose_w=0.95, mouth_w=0.95, lips=1.05, eye_r=0.0128, iris=(0.25, 0.14, 0.06)),
}


def mirror(fn):
    flip = np.array([-1.0, 1.0, 1.0])
    return lambda P: np.minimum(fn(P), fn(P * flip))


class Head:
    """One design's head: its field, landmarks (eyes, ears) and the transform from head-local to body space."""

    def __init__(self, body):
        self.body = body
        self.q = SimpleNamespace(**HEADS[body.name])
        self.k = body.p.head_scale
        self.origin = body.L.eye
        q = self.q
        self.eye_r = q.eye_r * self.k
        self.eye_local = [v3(s * q.eye_x, -0.066, 0.0) for s in (1, -1)]
        self.field = self._field()

    def to_body(self, P):
        return np.asarray(P) * self.k + self.origin

    def _field(self):
        q, k, o = self.q, self.k, self.origin
        f = Field("head")
        local = lambda fn: (lambda P: fn((P - o) / k) * k)
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, 0.014, 0.020), v3(0.078, 0.096, 0.094) * (1.0, 1.0, q.crown))))
        # The face narrows from the cheekbones to the jaw: an upper-face volume, the muzzle around the mouth, a jaw
        # with defined angles under the ears, and the chin.
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, -0.030, -0.012), (q.face_w, 0.068, 0.056))), 0.026 * k)
        f.add(local(mirror(lambda P: sd_ellipsoid(P, v3(0.044, -0.056, -0.016), v3(0.020, 0.016, 0.014) * q.cheek))), 0.022 * k)
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, -0.062, -0.056), (0.034, 0.040, 0.030))), 0.020 * k)
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, -0.026, q.jaw_z), (q.jaw_w, 0.060, 0.032))), 0.024 * k)
        f.add(local(mirror(lambda P: sd_ellipsoid(P, v3(q.jaw_w - 0.006, -0.004, q.jaw_z + 0.006),
                                                  v3(0.015, 0.022, 0.020) * (0.7 + 0.3 * q.jaw_angle)))), 0.020 * k)
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, -0.072 - q.chin_fwd, q.chin_z), (q.chin_w, 0.016, 0.018))), 0.020 * k)
        # A soft muscle at the nape, so the skull flows into the neck instead of overhanging it.
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, 0.046, -0.082), (0.044, 0.030, 0.046))), 0.036 * k)
        # Brow ridge.
        b = q.brow
        f.add(local(mirror(lambda P: sd_capsule(P, v3(0.008, -0.088, 0.019), v3(0.050, -0.079, 0.021), 0.0105 * b, 0.0085 * b))),
              0.018 * k)
        # Nose: bridge, tip, wings; nostrils cut under the tip.
        nl, nt, nw = q.nose_len, q.nose_tip + 0.0005, q.nose_w
        tip = v3(0, -0.110 - nl, -0.033 - 0.3 * nl)
        f.add(local(lambda P: sd_capsule(P, v3(0, -0.090, 0.012), tip + v3(0, 0.004, 0.004), 0.0068, nt * 0.85)), 0.010 * k)
        f.add(local(lambda P: sd_sphere(P, tip, nt)), 0.008 * k)
        f.add(local(mirror(lambda P: sd_sphere(P, v3(0.0140 * nw, tip[1] + 0.010, tip[2] - 0.004), 0.0088 * nw))), 0.006 * k)
        f.cut(local(mirror(lambda P: sd_ellipsoid(P, v3(0.0074 * nw, tip[1] + 0.002, tip[2] - 0.0108), (0.0040, 0.0052, 0.0027)))),
              0.002 * k)
        # Lips and the line between them (a calm, closed mouth with corners just lifted).
        mw, lp = q.mouth_w, q.lips
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, -0.0965, -0.0558), (0.021 * mw, 0.0085 * lp, 0.0064 * lp))), 0.006 * k)
        f.add(local(lambda P: sd_ellipsoid(P, v3(0, -0.0950, -0.0672), (0.0185 * mw, 0.0092 * lp, 0.0070 * lp))), 0.006 * k)
        f.cut(local(lambda P: sd_ellipsoid(P, v3(0, -0.1045, -0.0615), (0.0215 * mw, 0.0105, 0.0011))), 0.0015 * k)
        f.cut(local(mirror(lambda P: sd_sphere(P, v3(0.0215 * mw, -0.0945, -0.0605), 0.0022))), 0.003 * k)
        # Eye sockets: the lids (separate pieces) sit in front of this surface.
        er = q.eye_r
        f.cut(local(mirror(lambda P: sd_ellipsoid(P, v3(q.eye_x, -0.072, 0.0010), (er * 1.40, er * 1.05, er * 0.98)))), 0.010 * k)
        return f


# ------------------------------------------------------------------ parametric face pieces

def _sphere_dir(h, v, side):
    """Direction from an eye's centre: h = angle across (outward positive), v = elevation, both radians."""
    return np.stack([side * np.cos(v) * np.sin(h), -np.cos(v) * np.cos(h), np.sin(v)], -1)


def eyeball(centre, r, rows=12, cols=20):
    """A sphere whose pole looks forward (-y): a front pole, rings, a back pole. UVs are a front-on projection, so a
    round iris painted at the texture's centre sits on the front of the eye. Returns verts, faces, uvs."""
    verts = [centre + v3(0, -r, 0)]
    uvs = [(0.5, 0.5)]
    for i in range(1, rows):
        a = math.pi * i / rows
        for j in range(cols):
            b = 2 * math.pi * j / cols
            d = v3(math.sin(a) * math.cos(b), -math.cos(a), math.sin(a) * math.sin(b))
            verts.append(centre + d * r)
            uvs.append((0.5 + 0.5 * d[0], 0.5 + 0.5 * d[2]))
    verts.append(centre + v3(0, r, 0))
    uvs.append((0.5, 0.5))
    ring = lambda i, j: 1 + (i - 1) * cols + j % cols
    faces = [(0, ring(1, j), ring(1, j + 1)) for j in range(cols)]
    for i in range(1, rows - 1):
        for j in range(cols):
            faces.append((ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1)))
    last = len(verts) - 1
    faces += [(last, ring(rows - 1, j + 1), ring(rows - 1, j)) for j in range(cols)]
    return np.array(verts), faces, np.array(uvs)


def orient(verts, faces, away_from):
    """Flip faces so each one's normal points away from `away_from` (a point)."""
    V = np.asarray(verts)
    out = []
    for f in faces:
        p = V[list(f)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if (p.mean(0) - away_from) @ n < 0:
            f = tuple(reversed(f))
        out.append(f)
    return out


def lid(centre, r, side, upper, cols=16, rows=7):
    """An upper or lower eyelid: a thin shell over the eyeball whose edge is an arc; the lids meet at the corners
    (almond-shaped opening). A rolled rim gives the edge some thickness."""
    hm = math.radians(66.0)
    hs = np.linspace(-math.radians(78), math.radians(78), cols)
    tilt = math.radians(3.0)
    def edge(h):
        t = (h / hm) ** 2
        if upper:
            return math.radians(23.0) - math.radians(35.0) * t + tilt * h / hm
        return math.radians(-28.0) + math.radians(16.0) * t + tilt * h / hm
    rings = []
    r_out = r + 0.0021
    r_in = r + 0.0008
    for i in range(rows + 2):
        row = []
        for h in hs:
            e = edge(h)
            far = math.radians(80.0) if upper else math.radians(-80.0)
            if i < rows:
                v = e + (far - e) * (i / (rows - 1)) ** 1.3
                rr = r_out
            else:
                # The rim: roll from the outer surface at the edge back in toward the eyeball.
                v = e - (math.radians(1.2) if upper else -math.radians(1.2)) * (i - rows + 1)
                rr = r_out - (r_out - r_in) * (i - rows + 1) / 2.0
            row.append(centre + _sphere_dir(h, v, side) * rr)
        rings.append(row)
    # Order: the rim rows first so the strip runs inner rim -> edge -> outer shell.
    order = [rows + 1, rows] + list(range(rows))
    verts = []
    for i in order:
        verts.extend(rings[i])
    faces = []
    for a in range(len(order) - 1):
        for j in range(cols - 1):
            p0, p1 = a * cols + j, a * cols + j + 1
            faces.append((p0, p1, p1 + cols, p0 + cols))
    return np.array(verts), faces


def sweep(points, widths, thick, n_around=6):
    """A flat strip of rounded cross-section along `points` (a brow): width varies per point, constant thickness.
    The cross-section lies across the surface: its width along the local 'up', its thickness along the normal."""
    pts = np.asarray(points)
    verts = []
    m = len(pts)
    for i in range(m):
        t = unit(pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)])
        nrm = unit(np.cross(t, v3(0, 0, 1)))                         # roughly forward/out of the face
        if nrm[1] > 0:
            nrm = -nrm
        up = unit(np.cross(nrm, t))
        w = widths[i]
        for j in range(n_around):
            a = 2 * math.pi * j / n_around
            verts.append(pts[i] + up * math.cos(a) * w / 2 + nrm * math.sin(a) * thick / 2)
    faces = []
    for i in range(m - 1):
        for j in range(n_around):
            a, b = i * n_around + j, i * n_around + (j + 1) % n_around
            faces.append((a, b, b + n_around, a + n_around))
    # Close both ends with a fan-free cap: two quads per end for 6 around.
    for i, flip in ((0, True), (m - 1, False)):
        base = i * n_around
        quads = [(base + 0, base + 1, base + 2, base + 3), (base + 3, base + 4, base + 5, base + 0)]
        faces.extend([tuple(reversed(f)) if flip else f for f in quads])
    return np.array(verts), faces


def ear(centre, side, size=1.0, rows=6, cols=18):
    """A stylised ear with a fixed layout: a leaf-shaped plate, wider at the top, attached along its front edge and
    flaring out toward the back, with a raised rim (helix) around the top and back, a hollow bowl (concha) in front
    and a soft lobe at the bottom; closed at the back. a = angle around the outline: 0 = back edge, pi/2 = top."""
    verts, faces = [], []
    h, w, t = 0.031 * size, 0.0175 * size, 0.0030 * size
    R = rot(0, 0, side * -14.0) @ rot(-14.0, 0, 0)
    def point(r_, a, out):
        top = 1.0 + 0.18 * max(0.0, math.sin(a))                    # wider at the top
        lobe = 1.0 - 0.22 * max(0.0, -math.sin(a)) * max(0.0, math.cos(a + 0.4))
        y = w * r_ * math.cos(a) * top * lobe
        z = h * r_ * math.sin(a)
        return centre + R @ v3(side * out, y, z)
    def lift(r_, a):
        flare = 0.012 * size * (0.5 + 0.5 * math.cos(a)) * r_          # flares out toward the back edge
        rim = 0.0030 * size * max(0.0, 1 - abs(r_ - 0.88) / 0.12) * (0.35 + 0.65 * max(0.0, math.cos(a - 0.6)))
        bowl = -0.0034 * size * max(0.0, 1 - ((r_ - 0.42) / 0.32) ** 2) * (0.5 - 0.5 * math.cos(a))
        return flare + rim + bowl
    front, back = [], []
    for i in range(1, rows + 1):
        rr = i / rows
        ring_f, ring_b = [], []
        for j in range(cols):
            a = 2 * math.pi * j / cols
            o = lift(rr, a)
            ring_f.append(point(rr, a, o + t * 0.5))
            ring_b.append(point(rr * 0.97, a, o - t * 0.5 - (0.004 * size * (1 - rr))))
        front.append(ring_f)
        back.append(ring_b)
    verts.append(point(0, 0, lift(0, 0) + t * 0.5))
    verts.append(point(0, 0, -0.004 * size))
    for ring in front:
        verts.extend(ring)
    fb = len(verts)
    for ring in back:
        verts.extend(ring)
    fi = lambda i, j: 2 + i * cols + j % cols
    bi = lambda i, j: fb + i * cols + j % cols
    for j in range(cols):
        faces.append((0, fi(0, j), fi(0, j + 1)))
        faces.append((1, bi(0, j + 1), bi(0, j)))
    for i in range(rows - 1):
        for j in range(cols):
            faces.append((fi(i, j), fi(i + 1, j), fi(i + 1, j + 1), fi(i, j + 1)))
            faces.append((bi(i, j + 1), bi(i + 1, j + 1), bi(i + 1, j), bi(i, j)))
    for j in range(cols):
        faces.append((fi(rows - 1, j), bi(rows - 1, j), bi(rows - 1, j + 1), fi(rows - 1, j + 1)))
    return np.array(verts), faces


def face_parts(head):
    """The face's separate pieces in body space: (name, material, verts, faces, uvs or None)."""
    from mq.sdf import gradient, project
    q, k = head.q, head.k
    out = []
    er = head.eye_r
    skull = head.to_body(v3(0, 0.010, 0.0))
    for s, local in zip((1, -1), head.eye_local):
        c = head.to_body(local)
        v, f, uv = eyeball(c, er)
        out.append(("Eye", "eye", v, orient(v, f, c), uv))
        for upper in (True, False):
            v, f = lid(c, er, s, upper)
            out.append(("Lid", "skin", v, orient(v, f, c), None))
        # Brow: laid on the brow ridge, slightly lifted at the tail for a calm, open look.
        pts = [v3(s * x, y, z) for x, y, z in ((0.011, -0.0975, 0.0200), (0.024, -0.0990, 0.0255), (0.038, -0.0955, 0.0275),
                                              (0.050, -0.0885, 0.0255), (0.058, -0.0810, 0.0205))]
        pts = project(head.field, np.array([head.to_body(p) for p in pts]), iters=10, max_step=0.004)
        pts = pts + unit(gradient(head.field, pts)) * 0.0008 * k
        widths = [w * k * (0.85 + 0.25 * q.brow) for w in (0.0058, 0.0062, 0.0055, 0.0045, 0.0028)]
        v, f = sweep(pts, widths, 0.0026 * k)
        out.append(("Brow", "brow", v, orient(v, f, skull), None))
        ec = head.to_body(v3(s * 0.0760, 0.016, -0.012))
        v, f = ear(ec, s, size=k)
        out.append(("Ear", "skin", v, orient(v, f, ec - v3(s * 0.004, 0, 0)), None))
    return out
