"""The shared body template: one grid of four-sided faces, wrapped onto any body's fields (Claude Code, 10 Dec 2026).

Every body type gets exactly the same vertices and faces, in the same order. Only positions differ. That is what
lets skin weights, clothing and blendshapes carry over from one body to another.

The grid is built like an artist's base mesh: rings of vertices around each part (torso 32, legs and arms 20,
fingers 8, neck 32, head 48), with patches where parts meet:
- each arm grows out of a 6 x 6 window cut in the side of the upper torso (its 20 border vertices);
- the legs share the torso's bottom ring and three vertices along the crotch;
- the palm's end is a 3 x 9 grid whose blocks start the four fingers; the thumb grows from a 3 x 3 window;
- the neck's 32 vertices become the head's 48 through a row of quads and triangles under the jaw.
Each vertex records the part it belongs to (for skin weights and for hiding parts under clothes).
"""
import math
from types import SimpleNamespace

import numpy as np

from mq.sdf import gradient, march_out, project, unit, v3

NT, NA, NL, NF, NN, NH = 32, 20, 20, 8, 32, 48

TORSO_F = [0.0, 0.07, 0.14, 0.21, 0.28, 0.35, 0.42, 0.49, 0.56, 0.63, 0.70, 0.765, 0.83, 0.895, 0.96, 1.025, 1.09]
W_ROWS = list(range(11, 17))            # the six torso rings that frame each arm's window
W_COLS = list(range(6, 12))             # the six columns on the left side (the right side mirrors them)
ARM_ROOT_T = [0.36, 0.70]             # the extra rings between the window and the arm
ARM_F = [0.05, 0.16, 0.28, 0.40, 0.52, 0.64, 0.76, 0.86, 0.94, 1.0, 1.06, 1.14, 1.26, 1.40, 1.55, 1.70, 1.84, 1.95, 2.0]
PALM_T = [0.16, 0.36, 0.56, 0.78, 1.0]   # palm rings, wrist to knuckles; the last is the knuckle ring
LEG_F = [0.12, 0.24, 0.36, 0.48, 0.60, 0.72, 0.82, 0.91, 1.0, 1.09, 1.18, 1.30, 1.42, 1.54, 1.66, 1.78, 1.88, 2.0]
FINGER_T = [0.10, 0.25, 0.40, 0.47, 0.55, 0.68, 0.76, 0.86, 0.95]
THUMB_T = [0.12, 0.26, 0.40, 0.50, 0.60, 0.70, 0.79, 0.88, 0.96]
NECK_F = [0.0, 0.38, 0.72]
HEAD_LEVELS = ([(-0.118 + 0.0075 * i, -0.066 + 0.0045 * i) for i in range(18)] +     # tilted along the jaw
               [(z, z) for z in (0.019, 0.028, 0.038, 0.049, 0.061, 0.073, 0.085)])       # level, up to the crown


class Mesh:
    """Vertices, faces (quads, plus the few triangles under the jaw) and per-vertex tags."""

    def __init__(self):
        self.P = []
        self.faces = []
        self.part = []
        self.side = []
        self.u = []          # where along its part the vertex sits (0 at the part's root)
        self.k = []          # which finger (0-3), thumb (4), or -1

    def add(self, pts, part, side, u, k=-1):
        pts = np.atleast_2d(pts)
        start = len(self.P)
        u = np.broadcast_to(np.asarray(u, dtype=np.float64), (len(pts),))
        for i, q in enumerate(pts):
            self.P.append(np.array(q, dtype=np.float64))
            self.part.append(part)
            self.side.append(side)
            self.u.append(float(u[i]))
            self.k.append(k)
        return list(range(start, start + len(pts)))

    def quad(self, a, b, c, d):
        self.faces.append((a, b, c, d))

    def bridge(self, A, B, closed=True):
        """Quads between two loops of equal length, A[i] facing B[i]."""
        n = len(A)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            self.faces.append((A[i], A[j], B[j], B[i]))

    def positions(self):
        return np.array(self.P)

    def set_positions(self, P):
        self.P = [np.array(q) for q in P]

    def compact(self):
        """Drop vertices no face uses (the centre of each thumb window) and renumber."""
        used = sorted({i for f in self.faces for i in f})
        remap = {old: new for new, old in enumerate(used)}
        self.P = [self.P[i] for i in used]
        for name in ("part", "side", "u", "k"):
            vals = getattr(self, name)
            setattr(self, name, [vals[i] for i in used])
        self.faces = [tuple(remap[i] for i in f) for f in self.faces]


# ------------------------------------------------------------------ small helpers

def frame(axis_dir, ref):
    """Two unit vectors across a tube whose axis points along axis_dir; e1 is as close to ref as possible."""
    t = unit(axis_dir)
    e1 = unit(ref - (ref @ t) * t)
    e2 = np.cross(t, e1)
    return t, e1, e2


def polyline_at(points, t):
    """A point and direction at fraction t of a polyline's length."""
    pts = np.asarray(points)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    total = seg.sum()
    s = np.clip(t, 0, 1) * total
    acc = 0.0
    for i, L in enumerate(seg):
        if s <= acc + L or i == len(seg) - 1:
            f = 0.0 if L == 0 else (s - acc) / L
            return pts[i] + (pts[i + 1] - pts[i]) * f, unit(pts[i + 1] - pts[i])
        acc += L
    return pts[-1], unit(pts[-1] - pts[-2])


def loop_angles(P, centre, e1, e2):
    d = P - centre
    return np.arctan2(d @ e2, d @ e1)


def blend_angles(start, n, w):
    """Angles that start as `start` (measured around a tube) and drift toward an even spread as w goes 0 -> 1."""
    start = np.unwrap(np.asarray(start))
    step = (start[-1] - start[0]) / (n - 1) if n > 1 else 0.0
    sign = 1.0 if step >= 0 else -1.0
    even = start[0] + sign * 2 * math.pi * np.arange(n) / n
    return (1 - w) * start + w * even


def rect_points(n, w, t, power, start_deg=225.0):
    """n points evenly spread along the outline of a rounded rectangle |y/w|^p + |z/t|^p = 1, as (y, z), starting at
    the outline's point in the direction start_deg and going bottom -> back -> top -> front (angle increasing)."""
    a = np.radians(np.linspace(0, 360, 2048, endpoint=False) + start_deg)
    c, s = np.cos(a), np.sin(a)
    r = 1.0 / (np.abs(c / w) ** power + np.abs(s / t) ** power) ** (1.0 / power)
    pts = np.stack([r * c, r * s], 1)
    seg = np.linalg.norm(np.diff(np.vstack([pts, pts[:1]]), axis=0), axis=1)
    s_acc = np.concatenate([[0], np.cumsum(seg)])[:-1] / seg.sum()
    out = []
    for i in range(n):
        j = np.searchsorted(s_acc, i / n)
        out.append(pts[min(j, len(pts) - 1)])
    return np.array(out)


# ------------------------------------------------------------------ the template

def build(body):
    """The template wrapped onto `body` (mq.body.Body). Returns a Mesh with every position on the body's surface."""
    m = Mesh()
    L, p = body.L, body.p
    span = p.shoulder_z - p.hip_z
    yc = 0.012

    # --- torso rings, bottom (hip ring shared with the legs) to top (shoulder ring)
    th = 2 * math.pi * np.arange(NT) / NT
    dirs = np.stack([np.sin(th), -np.cos(th), np.zeros(NT)], 1)
    torso = []
    window = {1: set(), -1: set()}
    for s in (1, -1):
        for r in W_ROWS[1:-1]:
            for c in W_COLS[1:-1]:
                window[s].add((r, c if s > 0 else (NT - c) % NT))
    for r, f in enumerate(TORSO_F):
        z = p.hip_z + f * span
        zk = np.full(NT, z)
        if r == 0:
            cz = np.cos(th)
            zk = p.hip_z + 0.005 - 0.060 * np.maximum(cz, 0) ** 1.5 - 0.025 * np.maximum(-cz, 0) ** 1.5
        if r == len(TORSO_F) - 1:
            drop = max(0.0, z - (p.neck_front_z - 0.006))
            zk = z - drop * np.maximum(np.cos(th), 0) ** 2
        A = np.stack([np.zeros(NT), np.full(NT, yc), zk], 1)
        ring = [-1] * NT
        keep = [k for k in range(NT) if (r, k) not in window[1] and (r, k) not in window[-1]]
        pts = march_out(body.torso, A[keep], dirs[keep])
        ids = m.add(pts, "torso", 0, f)
        for k, i in zip(keep, ids):
            ring[k] = i
        torso.append(ring)
    for r in range(len(torso) - 1):
        for k in range(NT):
            k2 = (k + 1) % NT
            q = (torso[r][k], torso[r][k2], torso[r + 1][k2], torso[r + 1][k])
            if min(q) >= 0:
                m.quad(*q)

    # --- arms: the window's border, then rings along the arm to the wrist
    phi = np.radians(225.0 + 360.0 / NA * np.arange(NA))
    arm_dirs = np.stack([np.zeros(NA), np.cos(phi), np.sin(phi)], 1)
    wrists = {}
    for s in (1, -1):
        col = (lambda c: c) if s > 0 else (lambda c: (NT - c) % NT)
        R, C = W_ROWS, W_COLS
        loop = ([torso[R[0]][col(c)] for c in C] + [torso[r][col(C[-1])] for r in R[1:-1]] +
                [torso[R[-1]][col(c)] for c in reversed(C)] + [torso[r][col(C[0])] for r in reversed(R[1:-1])])
        prev = loop
        for i, f in enumerate(ARM_F):
            x = f * p.upper_arm if f <= 1 else p.upper_arm + (f - 1) * p.forearm
            c0 = L.shoulder + v3(x, 0, 0)
            centre = np.tile(v3(c0[0] * s, c0[1], c0[2]), (NA, 1))
            pts = march_out(body.arm[s], centre, arm_dirs)
            if i == 0:
                # Two rings between the torso's window and the arm, so lowering the arm can spread its turn over
                # several rows of faces instead of folding one.
                P = m.positions()
                for t in ARM_ROOT_T:
                    mid = project(body.full, P[loop] * (1 - t) + pts * t, iters=8)
                    ring = m.add(mid, "armroot", s, t)
                    m.bridge(prev, ring)
                    prev = ring
            ring = m.add(pts, "arm", s, f)
            m.bridge(prev, ring)
            prev = ring
        wrists[s] = prev

    # --- hands
    for s in (1, -1):
        _hand(m, body, s, wrists[s])

    # --- legs: the torso's bottom ring and the crotch, then rings to the ankle and a cap
    crotch_pts = np.array([[0, 0.030, p.hip_z - 0.062], [0, 0.0, p.hip_z - 0.070], [0, -0.030, p.hip_z - 0.066]])
    crotch = m.add(project(body.full, crotch_pts), "crotch", 0, 0.0)
    for s in (1, -1):
        bottom = torso[0]
        side_ks = list(range(0, NT // 2 + 1)) if s > 0 else [0] + list(range(NT - 1, NT // 2 - 1, -1))
        top = [bottom[k] for k in side_ks] + crotch          # front -> outer side -> back -> crotch (back to front)
        P = m.positions()
        hip = v3(L.hip[0] * s, L.hip[1], L.hip[2])
        axis = [hip, v3(L.knee[0] * s, L.knee[1], L.knee[2]), v3(L.ankle[0] * s, L.ankle[1], L.ankle[2])]
        t0, e1, e2 = frame(axis[1] - axis[0], v3(0, -1, 0))
        a0 = loop_angles(P[top], hip, e1, e2)
        prev = top
        for i, f in enumerate(LEG_F):
            c, d = polyline_at(axis, f / 2.0)
            t, e1, e2 = frame(d, v3(0, -1, 0))
            w = min(1.0, (i + 1) / 4.0)
            ang = blend_angles(a0, NL, w)
            D = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
            C = np.tile(c, (NL, 1))
            drop = [0.040, 0.020, 0.008][i] if i < 3 else 0.0
            if drop:
                inner = np.maximum(-s * D[:, 0], 0) ** 2
                C = C - np.outer(drop * inner, v3(0, 0, 1))
            pts = march_out(body.leg[s], C, D)
            ring = m.add(pts, "leg", s, f)
            m.bridge(prev, ring)
            prev = ring
        _cap(m, body.leg[s], prev, axis[2] - v3(0, 0, 0.03), "leg", s, 2.1)

    # --- neck and head. Rings follow the jawline: each ring's plane runs from a low front (throat, under the chin)
    # to a high back (nape, skull base), easing to level by the nose. Over the shoulders, between the torso's top
    # ring and the neck, the rings are found by dropping onto the surface from above.
    top = torso[-1]
    nb = L.neck_base
    k = p.head_scale
    e = L.eye[2]
    head_field = _union2(body.neck, body.head, 0.03)

    def tilted(front_z, back_z, y_mid, n, field, bunch=0.0):
        t = 2 * math.pi * np.arange(n) / n
        ang = t - bunch * np.sin(t)
        depth = 0.16
        tilt = math.atan2(back_z - front_z, depth)
        ef = unit(v3(0, -math.cos(tilt), -math.sin(tilt)))
        es = v3(1.0, 0.0, 0.0)
        D = np.cos(ang)[:, None] * ef + np.sin(ang)[:, None] * es
        C = np.tile(v3(0, y_mid, 0.5 * (front_z + back_z)), (n, 1))
        return march_out(field, C, D)

    # The neck's rings: horizontal rays from the neck's axis at heights that vary around the ring. The base ring
    # sits where the neck rises out of the shoulders: low at the throat, higher over the trapezius at the sides and
    # back, found per angle as the lowest height where a ray leaves through the neck instead of the shoulder.
    th_n = 2 * math.pi * np.arange(NN) / NN
    D = np.stack([np.sin(th_n), -np.cos(th_n), np.zeros(NN)], 1)
    zs = np.arange(p.neck_front_z - 0.010, nb[2] + 0.10, 0.002)
    A = np.array([[0.0, nb[1], z] for z in zs])
    base_z = np.empty(NN)
    for i in range(NN):
        hit = march_out(body.full, A, np.tile(D[i], (len(zs), 1)), t_max=0.25)
        radius = np.linalg.norm((hit - A)[:, :2], axis=1)
        ok = radius < 1.25 * p.neck_r
        # The lowest height where the ray leaves through the neck (three in a row, scanning up from the shoulders;
        # higher up, the skull is wider than the neck, so rays there don't count).
        run = ok[:-2] & ok[1:-1] & ok[2:]
        j = int(np.argmax(run)) if run.any() else len(zs) // 2
        base_z[i] = zs[j] + 0.003
    for _ in range(3):                                       # smooth the height around the ring
        base_z = 0.5 * base_z + 0.25 * (np.roll(base_z, 1) + np.roll(base_z, -1))
    top_z = e - (0.113 + 0.027 * np.cos(th_n)) * k             # under the jaw: low at the throat, high at the nape
    base_z = np.minimum(base_z, top_z - 0.025)
    neck_rings = []
    for i, f in enumerate((0.0, 0.5, 1.0)):
        zk = base_z * (1 - f) + top_z * f
        y_mid = nb[1] + (L.head_base[1] - nb[1]) * f
        C = np.stack([np.zeros(NN), np.full(NN, y_mid), zk], 1)
        neck_rings.append(m.add(march_out(body.full, C, D, t_max=0.25), "neck", 0, f))
    P = m.positions()
    traps = []
    for i, f in enumerate((0.34, 0.67)):
        xy = P[top] * (1 - f) + P[neck_rings[0]] * f
        traps.append(m.add(_drop(_union2(body.torso, body.neck, 0.045), xy[:, :2], max(xy[:, 2]) + 0.12), "shoulder", 0, f))
    chain = [top] + traps + neck_rings
    for a, b in zip(chain, chain[1:]):
        m.bridge(a, b)

    rings = []
    for i, (fz, bz) in enumerate(HEAD_LEVELS):
        bunch = 0.35 * min(1.0, i / 4.0)
        pts = tilted(e + fz * k, e + bz * k, 0.002, NH, body.full, bunch)
        rings.append(m.add(pts, "head", 0, 0.5 * (fz + bz)))
    a, b = neck_rings[-1], rings[0]
    for u in range(NN // 2):
        a0, a1, a2 = a[2 * u], a[2 * u + 1], a[(2 * u + 2) % NN]
        b0, b1, b2, b3 = b[3 * u], b[3 * u + 1], b[3 * u + 2], b[(3 * u + 3) % NH]
        m.quad(a0, a1, b1, b0)
        m.faces.append((a1, b2, b1))
        m.quad(a1, a2, b3, b2)
    for a, b in zip(rings, rings[1:]):
        m.bridge(a, b)
    _cap(m, body.head, rings[-1], L.crown, "head", 0, 0.12)

    m.compact()
    _relax(m, body)
    return m


def _drop(field, xy, z_start, step=0.002, z_min=0.0):
    """Points on the field's surface found by dropping straight down from z_start at each (x, y): fixed small steps
    until inside, then bisection."""
    n = len(xy)
    z_hi = np.full(n, float(z_start))
    z = z_hi.copy()
    done = np.zeros(n, dtype=bool)
    while not done.all() and z.min() > z_min:
        P = np.column_stack([xy, z])
        inside = (field(P) < 0) & ~done
        done |= inside
        z = np.where(done, z, z - step)
    lo = z
    hi = z + step
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        inside = field(np.column_stack([xy, mid])) < 0
        lo = np.where(inside, mid, lo)
        hi = np.where(inside, hi, mid)
    return np.column_stack([xy, hi])


def _union2(f, g, k):
    from mq.sdf import smin
    return lambda P: smin(f(P), g(P), k)


def _hand(m, body, s, wrist):
    L, p = body.L, body.p
    sx = lambda q: v3(q[0] * s, q[1], q[2])
    w, t = L.palm_half_w, L.palm_half_t
    field = body.hand[s]
    prev = wrist
    palm = []
    for i, f in enumerate(PALM_T):
        x = L.wrist[0] + f * L.palm_len
        c = sx(v3(x, L.wrist[1] - 0.004, L.wrist[2] - 0.001))
        if f < 1.0:
            ww = p.wrist[0] + (w - p.wrist[0]) * min(1.0, f * 1.6)
            tt = p.wrist[1] + (t - p.wrist[1]) * min(1.0, f * 1.6)
            yz = rect_points(NA, ww, tt, 2.0 + 4.0 * f)
        else:
            # The knuckle ring: 9 along the palm, 1 on the little-finger side, 9 along the back, 1 on the index side.
            ys = np.linspace(-w * 0.94, w * 0.94, 9)
            yz = np.array([[y, -t] for y in ys] + [[w, 0.0]] + [[y, t] for y in ys[::-1]] + [[-w, 0.0]])
        D = np.stack([np.zeros(NA), yz[:, 0], yz[:, 1]], 1)
        C = np.tile(c, (NA, 1))
        if f == 1.0:
            C = C + np.stack([np.zeros(NA), yz[:, 0] * 0.6, np.zeros(NA)], 1)
        ring = m.add(march_out(field, C, D), "hand", s, f)
        palm.append(ring)
    # Faces between palm rings, leaving the thumb's 3 x 3 window open (rings 0-2, around index 19).
    thumb_cols = [18, 19, 0]
    chain = [prev] + palm
    for r in range(len(chain) - 1):
        for k in range(NA):
            k2 = (k + 1) % NA
            if 1 <= r <= 2 and k in (18, 19):
                continue                                   # the four quads around the window's centre
            m.quad(chain[r][k], chain[r][k2], chain[r + 1][k2], chain[r + 1][k])
    # Remove the window's centre vertex: it is not used by any face (it's simply never referenced).
    K = palm[-1]
    bottom = K[0:9]
    top = K[10:19][::-1]                                   # index side first, like `bottom`
    P = m.positions()
    webs = []
    for j in (2, 4, 6):
        q = 0.5 * (P[bottom[j]] + P[top[j]]) + sx(v3(0.004, 0, 0))
        webs.append(q)
    web = m.add(project(field, np.array(webs), iters=6, max_step=0.002), "hand", s, 1.02)
    mid = {0: K[19], 2: web[0], 4: web[1], 6: web[2], 8: K[9]}
    for i, fing in enumerate(L.fingers):
        c0 = 2 * i
        base = [top[c0], top[c0 + 1], top[c0 + 2], mid[c0 + 2], bottom[c0 + 2], bottom[c0 + 1], bottom[c0], mid[c0]]
        pts = [sx(q) for q in fing.points]
        _tube(m, field, base, pts, FINGER_T, NF, "finger", s, i)
    # The thumb, from the window: rows 0-2 of the palm rings, columns 18, 19, 0.
    r0, r1, r2 = palm[0], palm[1], palm[2]
    base = [r0[18], r0[19], r0[0], r1[0], r2[0], r2[19], r2[18], r1[18]]
    pts = [sx(q) for q in L.thumb.points]
    _tube(m, field, base, pts, THUMB_T, NF, "thumb", s, 4)


def _tube(m, field, base, axis_pts, ts, n, part, s, k):
    """Rings along a polyline from an existing loop of n vertices, then a cap at the end."""
    P = m.positions()
    c0, d0 = polyline_at(axis_pts, 0.0)
    _, e1, e2 = frame(d0, v3(0, 0, 1))
    a0 = loop_angles(P[base], c0, e1, e2)
    prev = base
    for i, tt in enumerate(ts):
        c, d = polyline_at(axis_pts, tt)
        _, e1, e2 = frame(d, v3(0, 0, 1))
        ang = blend_angles(a0, n, min(1.0, (i + 1) / 3.0))
        D = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
        ring = m.add(march_out(field, np.tile(c, (n, 1)), D), part, s, tt, k)
        m.bridge(prev, ring)
        prev = ring
    tip, d = polyline_at(axis_pts, 1.0)
    _cap(m, field, prev, tip + d * 0.004, part, s, 1.0, k)


def _cap(m, field, loop, centre, part, s, u, k=-1):
    """Close a loop of 4m vertices with an (m+1) x (m+1) grid, bulged toward `centre` and laid on the surface."""
    n = len(loop)
    mm = n // 4
    P = m.positions()
    B = P[loop]
    # The loop as the square's border: side 0 is loop[0..m], side 1 loop[m..2m], etc.
    grid = {}
    def border(i, j):
        if j == 0:
            return loop[i]
        if i == mm:
            return loop[mm + j]
        if j == mm:
            return loop[3 * mm - i]
        if i == 0:
            return loop[(4 * mm - j) % n]
        return None
    for i in range(mm + 1):
        for j in range(mm + 1):
            b = border(i, j)
            if b is not None:
                grid[i, j] = b
    interior = []
    coords = []
    for i in range(1, mm):
        for j in range(1, mm):
            u_, v_ = i / mm, j / mm
            # Coons patch from the four sides.
            s0 = (1 - v_) * P[grid[i, 0]] + v_ * P[grid[i, mm]]
            s1 = (1 - u_) * P[grid[0, j]] + u_ * P[grid[mm, j]]
            s2 = ((1 - u_) * (1 - v_) * P[grid[0, 0]] + u_ * (1 - v_) * P[grid[mm, 0]] +
                  (1 - u_) * v_ * P[grid[0, mm]] + u_ * v_ * P[grid[mm, mm]])
            q = s0 + s1 - s2
            bulge = math.sin(math.pi * u_) * math.sin(math.pi * v_)
            q = q + (centre - B.mean(axis=0)) * bulge
            interior.append((i, j))
            coords.append(q)
    if coords:
        ids = m.add(project(field, np.array(coords), iters=10), part, s, u, k)
        for (i, j), idx in zip(interior, ids):
            grid[i, j] = idx
    for i in range(mm):
        for j in range(mm):
            m.quad(grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1])


def _relax(m, body, rounds=4):
    """Even out the spacing (tangential smoothing) and settle every vertex on the body's surface."""
    P = m.positions()
    n = len(P)
    nbr = [set() for _ in range(n)]
    for f in m.faces:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            nbr[a].add(b)
            nbr[b].add(a)
    part = np.array(m.part)
    junction = np.isin(part, ["shoulder", "crotch", "armroot"])
    lam = np.where(np.isin(part, ["finger", "thumb", "hand"]), 0.06, np.where(junction, 0.5, 0.2))
    idx = [np.fromiter(s, dtype=np.int64) for s in nbr]
    hands = np.isin(part, ["finger", "thumb", "hand"])
    for _ in range(rounds):
        avg = np.array([P[i].mean(axis=0) if len(i) else P[k] for k, i in enumerate(idx)])
        nrm = unit(gradient(body.full, P))
        delta = avg - P
        delta -= (delta * nrm).sum(1)[:, None] * nrm
        P = P + lam[:, None] * delta
        Q = P.copy()
        Q[~hands] = project(body.full, P[~hands], iters=4, max_step=0.004)
        for s in (1, -1):
            sel = hands & (np.array(m.side) == s)
            Q[sel] = project(body.hand[s], P[sel], iters=4, max_step=0.0015)
        P = Q
    m.set_positions(P)
