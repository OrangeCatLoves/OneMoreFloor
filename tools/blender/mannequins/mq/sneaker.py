"""Sneakers fitted to each MakeHuman foot (Claude Code, 12 Dec 2026). The owner (10 Dec): the same sneakers on
every body.

Built the way a shoe is modelled, not as a blob:
- The body stands on the insole: build_humans lifts every body by LIFT, so the shoe has real proportions (the
  barefoot heights stay as specified; shoes add LIFT, like real ones).
- The sole unit (outsole and midsole) is swept around an outline taken from the foot's own footprint (its convex
  hull, room for the toes, a pinched waist on the inside), with toe spring and a rounded heel.
- The upper rises from the sole in columns, one per outline point: walls around the heel ending at a collar that
  follows the ankle a few millimetres off the skin, and a rounded shoulder around the toe box.
- The top over the toes and instep is a membrane laid over the foot (it never dips into it), domed a little, ending
  at the tongue, which leans on the shin.
- A padded collar rolls into the shoe all round the opening and the tongue's top, with a lining going down.
- Bar laces with a bow, as separate pieces.
- Panels, seams, stitching, eyelets and the tread are painted per texel from the 3D position (sneaker_paint), so
  they stay crisp whatever the mesh.

Frame: metres, z up, the foot points -y, the left foot (+x). The right shoe is the left one mirrored.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq import geo

LIFT = 0.024          # the foot's sole stands this high inside the shoe
MM = 0.001
N_COLS = 56           # columns around the shoe
K_UP = 6              # rows up each column (above the sole)
WALL_GAP = 0.0035     # skin to the inside of the walls
COLLAR_GAP = 0.0085   # skin to the collar's outer edge (the padding rolls 5.6 mm in from there)
TONGUE_GAP = 0.0080   # shin to the tongue's front edge
CLEAR = 0.0065        # top of the foot to the outside of the upper
TOE_FROM = 0.68       # the shoe's own toe shape starts here (fraction of the foot's length from the heel)
TOE_BOX = (0.56, 0.70)  # from the instep (shaped by the foot) to the toe box (the shoe's own arch), along u


def ring_height(u):
    """The toe box's shoulder line (where the walls turn into the top), above the ground."""
    return LIFT + np.interp(u, [0.55, 0.70, 0.85, 0.95, 1.0], [0.032, 0.026, 0.021, 0.018, 0.016])


def centre_height(u):
    """The toe box's crown along the middle, above the ground."""
    return LIFT + np.interp(u, [0.55, 0.65, 0.75, 0.85, 0.93, 1.0], [0.058, 0.050, 0.043, 0.037, 0.030, 0.020])


def toe_arch(G, ug, ring):
    """Heights of a rounded arch across the toe box at plan points G: the shoulder line at the sides, the crown in
    the middle, elliptical between."""
    ur = None
    out = np.zeros(len(G))
    yr = ring[:, 1]
    for i, (q, uu) in enumerate(zip(G, ug)):
        # The ring's two sides at this point's y: the crossing x's.
        xs = _crossings(ring[:, :2], q[1])
        if len(xs) < 2:
            out[i] = ring_height(uu)
            continue
        a, b = min(xs), max(xs)
        half = 0.5 * (b - a)
        w = (q[0] - 0.5 * (a + b)) / max(half, 1e-6)
        zr, zc = ring_height(uu), centre_height(uu)
        out[i] = zr + (zc - zr) * math.sqrt(max(0.0, 1 - min(1.0, w * w)))
    return out


def _crossings(poly, y):
    a = poly
    b = np.roll(poly, -1, 0)
    m = (a[:, 1] - y) * (b[:, 1] - y) <= 0
    m &= a[:, 1] != b[:, 1]
    t = (y - a[m, 1]) / (b[m, 1] - a[m, 1])
    return list(a[m, 0] + t * (b[m, 0] - a[m, 0]))

# Parts (one per face), for materials in the preview and for the texture.
SOLE, BOTTOM, UPPER, CAP, PAD, LINING, LACE, PAD_IN = range(8)
PART_NAMES = ["sole", "bottom", "upper", "cap", "pad", "lining", "lace", "pad_in"]


def sstep(x, a, b):
    return geo.sstep(x, a, b)


# ------------------------------------------------------------------ 2D helpers

def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def hull2d(p):
    """Convex hull of 2D points, counter-clockwise (seen from +z)."""
    pts = np.unique(np.round(np.asarray(p, float), 7), axis=0)
    if len(pts) < 3:
        return pts

    def half(points):
        out = []
        for q in points:
            while len(out) >= 2 and _cross(out[-2], out[-1], q) <= 0:
                out.pop()
            out.append(q)
        return out
    lo = half(pts)
    hi = half(pts[::-1])
    return np.array(lo[:-1] + hi[:-1])


def resample_closed(poly, n):
    P = np.vstack([poly, poly[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0.0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])], 1)


def resample_open(pts, n):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0.0, s[-1], n)
    return np.stack([np.interp(t, s, pts[:, i]) for i in range(pts.shape[1])], 1)


def smooth_closed(poly, iters, lam=0.5):
    for _ in range(iters):
        poly = poly + lam * (0.5 * (np.roll(poly, 1, 0) + np.roll(poly, -1, 0)) - poly)
    return poly


def outward(poly):
    """Outward unit normals of a counter-clockwise closed polygon."""
    t = np.roll(poly, -1, 0) - np.roll(poly, 1, 0)
    n = np.stack([t[:, 1], -t[:, 0]], 1)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def signed_area(poly):
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def inside_polygon(Q, poly):
    """Even-odd test of points Q (n x 2) against a closed polygon."""
    x, y = Q[:, 0][:, None], Q[:, 1][:, None]
    a = poly[None, :, :]
    b = np.roll(poly, -1, 0)[None, :, :]
    cond = (a[..., 1] > y) != (b[..., 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = a[..., 0] + (y - a[..., 1]) * (b[..., 0] - a[..., 0]) / (b[..., 1] - a[..., 1])
    return (cond & (x < xi)).sum(1) % 2 == 1


def dist_to_polyline(Q, poly, closed=True):
    A = poly
    B = np.roll(poly, -1, 0) if closed else poly[1:]
    if not closed:
        A = poly[:-1]
    AB = B - A
    L2 = np.maximum((AB ** 2).sum(1), 1e-18)
    AQ = Q[:, None, :] - A[None]
    t = np.clip((AQ * AB[None]).sum(2) / L2[None], 0, 1)
    C = A[None] + t[..., None] * AB[None]
    return np.linalg.norm(Q[:, None, :] - C, axis=2).min(1)


def ray_entry(O, D, poly):
    """Rays O + s D (n x 2): the smallest s at which each line meets the convex polygon; +inf where it misses."""
    if poly is None or len(poly) < 3:
        return np.full(len(O), np.inf)
    A = poly
    E = np.roll(poly, -1, 0) - A
    det = -D[:, None, 0] * E[None, :, 1] + D[:, None, 1] * E[None, :, 0]
    R = A[None] - O[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (-R[..., 0] * E[None, :, 1] + R[..., 1] * E[None, :, 0]) / det
        r = (D[:, None, 0] * R[..., 1] - D[:, None, 1] * R[..., 0]) / det
    ok = (np.abs(det) > 1e-12) & (r >= -1e-9) & (r <= 1 + 1e-9)
    return np.where(ok, s, np.inf).min(1)


def front_of(poly, x):
    """The smallest y of a convex polygon along the vertical line at x (nan if the line misses)."""
    s = ray_entry(np.array([[x, -10.0]]), np.array([[0.0, 1.0]]), poly)[0]
    return -10.0 + s if np.isfinite(s) else np.nan


# ------------------------------------------------------------------ body measurements

def mesh_edges(faces):
    E = set()
    for f in faces:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            E.add((a, b) if a < b else (b, a))
    return np.array(sorted(E))


def sections(P, E, zs, keep):
    """The body's cross-section at each height in zs, as a convex hull (left leg only: keep)."""
    a, b = P[E[:, 0]], P[E[:, 1]]
    out = []
    for z in zs:
        m = (a[:, 2] - z) * (b[:, 2] - z) < 0
        t = (z - a[m, 2]) / (b[m, 2] - a[m, 2])
        X = a[m] + (b[m] - a[m]) * t[:, None]
        X = X[keep(X)]
        out.append(hull2d(X[:, :2]) if len(X) >= 3 else None)
    return out


def surface_samples(P, faces, keep, n=5):
    """Points spread over the body faces whose vertices pass keep (for the foot's top surface)."""
    T, _ = geo.triangles(faces)
    T = T[keep(P[T].mean(1))]
    w = [(i / n, j / n) for i in range(n + 1) for j in range(n + 1 - i)]
    w = np.array([(a, b, 1 - a - b) for a, b in w])
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    return (w[None, :, 0, None] * A[:, None] + w[None, :, 1, None] * B[:, None] + w[None, :, 2, None] * C[:, None]).reshape(-1, 3)


class Heightmap:
    """A plan grid of heights with bilinear lookup."""

    def __init__(self, lo, hi, cell):
        self.lo = np.asarray(lo, float)
        self.cell = cell
        self.n = np.ceil((np.asarray(hi) - self.lo) / cell).astype(int) + 1
        self.z = np.full((self.n[0], self.n[1]), np.nan)

    def splat_max(self, X):
        i = np.clip(np.round((X[:, 0] - self.lo[0]) / self.cell).astype(int), 0, self.n[0] - 1)
        j = np.clip(np.round((X[:, 1] - self.lo[1]) / self.cell).astype(int), 0, self.n[1] - 1)
        z = np.full(self.z.shape, -np.inf)
        np.maximum.at(z, (i, j), X[:, 2])
        self.z = np.where(np.isfinite(z), z, np.nan)

    def dilate_max(self, r):
        z = np.where(np.isnan(self.z), -np.inf, self.z)
        out = z.copy()
        for di in range(-r, r + 1):
            for dj in range(-r, r + 1):
                if di * di + dj * dj > r * r:
                    continue
                out = np.maximum(out, np.roll(np.roll(z, di, 0), dj, 1))
        self.z = np.where(np.isfinite(out), out, np.nan)

    def blur(self, sigma_cells):
        r = int(3 * sigma_cells)
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_cells) ** 2)
        valid = ~np.isnan(self.z)
        z = np.where(valid, self.z, 0.0)
        w = valid.astype(float)
        for axis in (0, 1):
            z = sum(k[i] * np.roll(z, i - r, axis) for i in range(2 * r + 1))
            w = sum(k[i] * np.roll(w, i - r, axis) for i in range(2 * r + 1))
        self.z = np.where(w > 0.05, z / np.maximum(w, 1e-9), np.nan)

    def __call__(self, Q, default=-np.inf):
        f = (np.asarray(Q)[:, :2] - self.lo) / self.cell
        i0 = np.clip(np.floor(f[:, 0]).astype(int), 0, self.n[0] - 2)
        j0 = np.clip(np.floor(f[:, 1]).astype(int), 0, self.n[1] - 2)
        a = np.clip(f[:, 0] - i0, 0, 1)
        b = np.clip(f[:, 1] - j0, 0, 1)
        z = self.z
        v = ((1 - a) * (1 - b) * z[i0, j0] + a * (1 - b) * z[i0 + 1, j0] + (1 - a) * b * z[i0, j0 + 1]
             + a * b * z[i0 + 1, j0 + 1])
        return np.where(np.isnan(v), default, v)


# ------------------------------------------------------------------ the fit

def fit(P, faces, ball_y, edges=None):
    """Everything the left shoe is shaped from. P: the body at rest, already lifted by LIFT; faces: body faces."""
    E = mesh_edges(faces) if edges is None else edges
    left = lambda X: (X[:, 0] > 0.03) & (X[:, 1] > -0.40) & (X[:, 1] < 0.25)   # noqa: E731
    zs = np.arange(0.0, 0.200, 0.002)
    secs = sections(P, E, zs, left)
    base = P[left(P) & (P[:, 2] < LIFT + 0.045)]
    hull = hull2d(base[:, :2])
    heel_y0, toe_y0 = hull[:, 1].max(), hull[:, 1].min()
    Lf = heel_y0 - toe_y0
    # The upper's outline at its base: the footprint's hull 4.5 mm out from the heel to the ball, then a shoemaker's
    # toe (rounded, its tip toward the big toe, 12 mm past the toes); the bare toes it cuts across are hidden.
    H = resample_closed(hull, 480)
    H = H + outward(smooth_closed(H, 4)) * 0.0045
    if signed_area(H) < 0:
        H = H[::-1]
    u0 = (heel_y0 - H[:, 1]) / Lf
    y_ball = heel_y0 - TOE_FROM * Lf
    near = np.abs(H[:, 1] - y_ball) < 0.004
    x_mb, x_lb = H[near, 0].min(), H[near, 0].max()
    toe_tip_y = toe_y0 - 0.012
    x_tip = 0.5 * (x_mb + x_lb) - 0.10 * 0.5 * (x_lb - x_mb)
    back = H[u0 <= TOE_FROM]
    # back runs counter-clockwise; cut it open at the ball on each side and put the toe in between.
    i_med = int(np.argmin(np.where(np.abs(back[:, 1] - y_ball) < 0.006, back[:, 0], np.inf)))
    i_lat = int(np.argmax(np.where(np.abs(back[:, 1] - y_ball) < 0.006, back[:, 0], -np.inf)))
    ordered = np.roll(back, -i_lat, 0)                       # from the outside ball point round the heel ...
    j = int(np.where((ordered == back[i_med]).all(1))[0][0])
    heel_arc = ordered[: j + 1]                               # ... to the inside ball point
    s_ = np.linspace(0, 1, 60)[1:-1]
    yy = y_ball - s_ * (y_ball - toe_tip_y)
    med = np.stack([x_tip + (x_mb - x_tip) * (1 - s_ ** 2.6) ** (1 / 2.6), yy], 1)
    lat = np.stack([x_tip + (x_lb - x_tip) * (1 - s_ ** 2.0) ** (1 / 2.0), yy], 1)
    U = np.vstack([heel_arc, med, [[x_tip, toe_tip_y]], lat[::-1]])
    U = resample_closed(U, 480)
    cy0, cx0s = _centre_line(U)
    u0 = (U[:, 1].max() - U[:, 1]) / (U[:, 1].max() - U[:, 1].min())
    medial = U[:, 0] < np.interp(U[:, 1], cy0, cx0s)
    pinch = np.exp(-0.5 * ((u0 - 0.45) / 0.10) ** 2)
    U[:, 0] += np.where(medial, 0.0030 * pinch, -0.0008 * pinch)
    U = smooth_closed(U, 60)
    if signed_area(U) < 0:
        U = U[::-1]
    # Start at the back of the heel (the largest y), then counter-clockwise: the inside (medial) first.
    U = np.roll(U, -int(np.argmax(U[:, 1] - 0.3 * np.abs(U[:, 0] - U[:, 0].mean()))), 0)
    U = resample_closed(U, N_COLS)
    heel_y, toe_y = U[:, 1].max(), U[:, 1].min()
    L = heel_y - toe_y
    u = (heel_y - U[:, 1]) / L
    n_out = outward(smooth_closed(U, 2))
    f = SimpleNamespace(P=P, E=E, zs=zs, secs=secs, U=U, n_out=n_out, u=u, heel_y=heel_y, toe_y=toe_y, L=L,
                        ball_y=ball_y, foot_len=Lf)
    cy, cxs = _centre_line(U)
    f.cx = lambda y: np.interp(y, cy, cxs)                                               # noqa: E731
    hy = np.linspace(toe_y, heel_y, 80)
    hws = np.array([0.5 * (max(c) - min(c)) if len(c := _crossings(U, yy)) >= 2 else 0.0 for yy in hy])
    f.half = lambda y: np.interp(y, hy, hws)                                             # noqa: E731
    # Heights (metres above the ground).
    f.bottom = lambda uu: (0.011 * np.clip((np.asarray(uu) - 0.78) / 0.22, 0, 1) ** 2          # toe spring
                           + 0.0035 * np.clip((0.06 - np.asarray(uu)) / 0.06, 0, 1) ** 2)      # heel bevel
    f.sole_top = lambda uu: f.bottom(uu) + np.interp(uu, [0, 0.3, 0.65, 0.88, 1.0],
                                                     [0.033, 0.032, 0.029, 0.027, 0.026])
    f.lip = np.interp(u, [0, 0.3, 0.7, 1.0], [0.0040, 0.0045, 0.0055, 0.0045])
    # The foot's top (below the tongue's top), for the top of the shoe.
    top = Heightmap(U.min(0) - 0.02, U.max(0) + 0.02, 0.002)
    S = surface_samples(P, faces, lambda X: left(X) & (X[:, 2] < LIFT + 0.13))
    top.splat_max(S[S[:, 2] < LIFT + 0.098])
    top.dilate_max(2)
    top.blur(2.0)
    f.foot_top = top
    # Clearance: for each column, how far in along its inward normal the body starts, at each slice height.
    O, D = U, -n_out
    f.entry = np.stack([ray_entry(O, D, s) for s in secs], 1)            # (N_COLS, len(zs))
    return f


def _centre_line(U):
    ys = np.linspace(U[:, 1].min(), U[:, 1].max(), 60)
    H = hull2d(U)
    cx = []
    for y in ys:
        lo = ray_entry(np.array([[-10.0, y]]), np.array([[1.0, 0.0]]), H)[0]
        hi = -ray_entry(np.array([[10.0, y]]), np.array([[-1.0, 0.0]]), H)[0]
        cx.append(0.5 * ((-10 + lo) + (10 + hi)) if np.isfinite(lo) and np.isfinite(hi) else np.nan)
    cx = np.array(cx)
    ok = ~np.isnan(cx)
    return ys[ok], cx[ok]


def room(f, t, z, gap):
    """How far a column may move in at height z and keep `gap` to the body (negative: it must move out)."""
    lo, hi = np.searchsorted(f.zs, z - 0.003), np.searchsorted(f.zs, z + 0.003)
    e = f.entry[t, max(lo, 0):max(hi, lo + 1)]
    return float(e.min()) - gap if len(e) else np.inf


# ------------------------------------------------------------------ the shoe

def build(f, detail=1.0):
    """The left shoe: verts, faces, part of each face, the column grid and the pieces' ids (for painting)."""
    N, U, u = N_COLS, f.U, f.u
    n_in = -f.n_out
    zs_top = f.sole_top(u)
    # Where the collar meets the tongue: just behind the shin's front at the tongue's height.
    z_tongue = LIFT + 0.093
    sec_t = f.secs[int(np.searchsorted(f.zs, z_tongue))]
    cx_t = f.cx(np.array([f.heel_y - 0.4 * f.L]))[0]
    y_shin = front_of(sec_t, cx_t)
    y_tongue = y_shin - TONGUE_GAP
    u_f = (f.heel_y - y_tongue) / f.L - 0.015
    heel = u < u_f
    # The forefoot columns' tops: a shoulder of radius rho in from the outline, at the height of the top there.
    rho = np.interp(u, [0.0, 0.5, 0.75, 0.92, 1.0], [0.012, 0.014, 0.019, 0.023, 0.025])
    R0 = U + n_in * rho[:, None]
    design = LIFT + np.interp(u, [0.0, 0.40, 0.55, 0.70, 0.85, 0.95, 1.0],
                              [0.070, 0.070, 0.050, 0.036, 0.028, 0.022, 0.018])
    T_R = np.maximum(design, f.foot_top(R0, default=-1) + CLEAR)
    # Over the toes the shape is the shoe's own (the bare toes under it are hidden): a rounded arch.
    toe = sstep(u, TOE_BOX[0], TOE_BOX[1])
    T_R = T_R + (ring_height(u) - T_R) * toe
    for _ in range(4):                       # an even shoulder line (the foot under it is lumpy)
        T_R = np.maximum(0.25 * np.roll(T_R, 1) + 0.5 * T_R + 0.25 * np.roll(T_R, -1), T_R - 0.0015)
    # The collar's height round the ankle: highest at the back, lowest under the ankle bones, sweeping up to meet
    # the top at the front.
    z_c = LIFT + np.interp(u, [0.0, 0.06, 0.16, 0.24, 0.30], [0.074, 0.071, 0.058, 0.056, 0.058])
    ramp = sstep(u, u_f - 0.12, u_f)
    z_c = z_c + (T_R - z_c) * ramp ** 1.5
    tops = np.where(heel, z_c, T_R)
    # Rows up each column.
    rows_z = np.zeros((N, K_UP + 1))
    rows_in = np.zeros((N, K_UP + 1))
    for t in range(N):
        k = np.arange(K_UP + 1) / K_UP
        if heel[t]:
            z = zs_top[t] + (tops[t] - zs_top[t]) * k
            r_top = room(f, t, tops[t], COLLAR_GAP)
            r_top = min(r_top, 0.012) if np.isfinite(r_top) else 0.002
            inset = r_top * k ** 2
            gap = WALL_GAP + (COLLAR_GAP - WALL_GAP) * k ** 3
        else:
            phi = 0.5 * math.pi * k ** 0.85
            z = zs_top[t] + (tops[t] - zs_top[t]) * np.sin(phi)
            inset = rho[t] * (1 - np.cos(phi))
            gap = np.full(len(k), WALL_GAP)
        room_k = np.array([room(f, t, zk, g) for zk, g in zip(z, gap)])
        rows_z[t] = z
        rows_in[t] = np.minimum(inset, room_k)
    # Smooth the insets round the shoe (the clamps differ column to column), then clamp again.
    for _ in range(3):
        sm = 0.25 * np.roll(rows_in, 1, 0) + 0.5 * rows_in + 0.25 * np.roll(rows_in, -1, 0)
        rows_in = np.minimum(sm, rows_in + 0.0006)
    rows_in[:, 0] = 0.0
    upper = U[:, None, :] + n_in[:, None, :] * rows_in[..., None]           # (N, K+1, 2)
    upper = np.concatenate([upper, rows_z[..., None]], 2)
    # The sole: from its bottom edge up to the upper's base (same columns).
    b = f.bottom(u)
    lip = f.lip
    # (outward from the upper's base, height) from the bottom edge up: the outsole's rounded edge, its top, a
    # groove, the midsole's wall, its rounded top edge and the lip the upper sits in.
    prof = [(lip - 2.5 * MM, b), (lip - 0.6 * MM, b + 0.5 * MM), (lip + 0.5 * MM, b + 2.5 * MM),
            (lip + 0.6 * MM, b + 0.45 * (zs_top - b)), (lip, zs_top - 2.5 * MM), (lip - 1.0 * MM, zs_top - 0.4 * MM),
            (0.45 * lip, zs_top + 0.4 * MM)]
    sole = np.zeros((N, len(prof), 3))
    for j, (off, z) in enumerate(prof):
        sole[:, j, :2] = U + f.n_out * off[:, None]
        sole[:, j, 2] = z
    cols = np.concatenate([sole, upper], 1)                                   # (N, rows, 3)
    n_sole = len(prof)
    V = [cols.reshape(-1, 3)]
    nrow = cols.shape[1]
    cid = np.arange(N * nrow).reshape(N, nrow)
    F, part = [], []
    for t in range(N):
        t2 = (t + 1) % N
        for j in range(nrow - 1):
            F.append((cid[t, j], cid[t2, j], cid[t2, j + 1], cid[t, j + 1]))
            part.append(SOLE if j < n_sole else UPPER)
    nv = N * nrow
    R = cols[:, -1, :]                                                        # the top ring
    # The tongue's top edge: from the inside corner (last heel column on the medial side) to the outside one,
    # bowing forward to stand in front of the shin.
    t_m = int(np.max(np.where(heel[: N // 2])[0]))
    t_l = int(N // 2 + np.min(np.where(heel[N // 2:])[0]))
    Rm, Rl = R[t_m], R[t_l]
    M = 9
    s = np.linspace(0, 1, M)
    mid_y = y_tongue
    ctrl = np.array([0.5 * (Rm[0] + Rl[0]), 2 * mid_y - 0.5 * (Rm[1] + Rl[1])])
    xy = ((1 - s) ** 2)[:, None] * Rm[None, :2] + (2 * s * (1 - s))[:, None] * ctrl[None] + (s ** 2)[:, None] * Rl[None, :2]
    ze = Rm[2] + (Rl[2] - Rm[2]) * s + (z_tongue - 0.5 * (Rm[2] + Rl[2])) * np.sin(math.pi * s) ** 0.8
    for i in range(1, M - 1):                       # stand clear of the shin at each point's height
        sec = f.secs[int(np.clip(np.searchsorted(f.zs, ze[i]), 0, len(f.zs) - 1))]
        yf = front_of(sec, xy[i, 0])
        if np.isfinite(yf):
            xy[i, 1] = min(xy[i, 1], yf - TONGUE_GAP)
    tongue = np.concatenate([xy, ze[:, None]], 1)
    tongue_ids = [cid[t_m, -1]] + list(range(nv, nv + M - 2)) + [cid[t_l, -1]]
    V.append(tongue[1:-1])
    nv += M - 2
    # The top: the forefoot part of the ring, then the tongue's edge back to the start.
    ring_ids = [cid[t, -1] for t in range(t_m, t_l + 1)] + tongue_ids[::-1][1:-1]
    Vall = np.vstack(V)
    ring = Vall[ring_ids]
    if signed_area(ring[:, :2]) < 0:
        raise RuntimeError("the top's outline runs the wrong way")
    sp = 0.0080 / detail
    lo, hi = ring[:, :2].min(0), ring[:, :2].max(0)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], sp), np.arange(lo[1], hi[1], sp * 0.866))
    gx[1::2] += sp * 0.5
    G = np.stack([gx.ravel(), gy.ravel()], 1)
    G = G[inside_polygon(G, ring[:, :2]) & (dist_to_polyline(G, ring[:, :2]) > 0.6 * sp)]
    tris = triangulate(ring[:, :2], G)
    cap_ids = np.array(ring_ids + list(range(nv, nv + len(G))))
    zmin = np.maximum(f.foot_top(G, default=-1) + CLEAR, 0.0)
    ug = (f.heel_y - G[:, 1]) / f.L
    toe_g = sstep(ug, TOE_BOX[0], TOE_BOX[1])
    zmin = zmin + (toe_arch(G, ug, ring) - zmin) * toe_g
    z0 = np.full(len(G), ring[:, 2].mean())
    Vcap = np.concatenate([ring, np.concatenate([G, z0[:, None]], 1)])
    fixed = np.zeros(len(Vcap), bool)
    fixed[: len(ring)] = True
    zmin_all = np.concatenate([ring[:, 2], zmin])
    Vcap[:, 2] = membrane(len(Vcap), tris, fixed, Vcap[:, 2], zmin_all, pressure=0.00012 + 0.0002 * np.concatenate([np.zeros(len(ring)), 1 - toe_g]))
    V.append(Vcap[len(ring):])
    nv += len(G)
    for a, b_, c in tris:
        F.append((cap_ids[a], cap_ids[b_], cap_ids[c]))
        part.append(CAP)
    # The collar: round the opening (heel columns' tops, then the tongue's edge), the padding rolls in and the
    # lining goes down.
    loop_ids = [cid[t, -1] for t in list(range(t_m, -1, -1)) + list(range(N - 1, t_l - 1, -1))] + tongue_ids[::-1][1:-1]
    Vall = np.vstack(V)
    loop = Vall[loop_ids]
    lp = smooth_closed(loop[:, :2], 3)
    into = -(outward(lp) if signed_area(lp) > 0 else outward(lp[::-1])[::-1])     # into the opening
    for _ in range(2):
        into = 0.25 * np.roll(into, 1, 0) + 0.5 * into + 0.25 * np.roll(into, -1, 0)
    into /= np.linalg.norm(into, axis=1, keepdims=True)
    roll = [(1.2, 2.6), (3.2, 3.4), (5.0, 1.6), (5.6, -2.0), (4.8, -12.0), (4.0, -28.0)]
    nl = len(loop)
    rid = np.zeros((nl, len(roll) + 1), dtype=int)
    rid[:, 0] = loop_ids
    for j, (di, dz) in enumerate(roll):
        Pj = loop.copy()
        Pj[:, :2] += into * di * MM
        Pj[:, 2] += dz * MM
        V.append(Pj)
        rid[:, j + 1] = np.arange(nv, nv + nl)
        nv += nl
    for i in range(nl):
        i2 = (i + 1) % nl
        for j in range(len(roll)):
            F.append((rid[i, j], rid[i, j + 1], rid[i2, j + 1], rid[i2, j]))
            part.append(PAD if j < 2 else PAD_IN if j < 4 else LINING)
    # The bottom: the sole's bottom edge, filled.
    edge = cols[:, 0, :]
    spb = 0.016 / detail
    lo, hi = edge[:, :2].min(0), edge[:, :2].max(0)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], spb), np.arange(lo[1], hi[1], spb * 0.866))
    gx[1::2] += spb * 0.5
    G = np.stack([gx.ravel(), gy.ravel()], 1)
    G = G[inside_polygon(G, edge[:, :2]) & (dist_to_polyline(G, edge[:, :2]) > 0.6 * spb)]
    tris = triangulate(edge[:, :2], G)
    ub = (f.heel_y - G[:, 1]) / f.L
    V.append(np.concatenate([G, f.bottom(ub)[:, None]], 1))
    bot_ids = np.array(list(cid[:, 0]) + list(range(nv, nv + len(G))))
    nv += len(G)
    for a, b_, c in tris:
        F.append((bot_ids[a], bot_ids[c], bot_ids[b_]))
        part.append(BOTTOM)
    V = np.vstack(V)
    shoe = SimpleNamespace(verts=V, faces=F, part=np.array(part), cols=cid, n_sole=n_sole, loop=rid,
                           t_m=t_m, t_l=t_l, u_f=u_f, z_tongue=z_tongue, y_tongue=y_tongue)
    shoe.cap_z = CapLookup(V, [fc for fc, p in zip(F, part) if p == CAP])
    lace_parts(f, shoe)
    return shoe


def triangulate(boundary, interior):
    """Constrained Delaunay triangles of a polygon (counter-clockwise) with points inside; indices into
    boundary + interior."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    pts = [Vector((float(x), float(y))) for x, y in np.vstack([boundary, interior])]
    nb = len(boundary)
    edges = [(i, (i + 1) % nb) for i in range(nb)]
    out = delaunay_2d_cdt(pts, edges, [list(range(nb))], 1, 1e-9, True)
    orig = out[3]
    ids = [ov[0] if len(ov) else -1 for ov in orig]
    tris = []
    for fc in out[2]:
        tri = [ids[i] for i in fc]
        if min(tri) < 0 or len(tri) != 3:
            raise RuntimeError("triangulation added points")
        a, b, c = (np.vstack([boundary, interior])[i] for i in tri)
        if _cross(a, b, c) < 0:
            tri = [tri[0], tri[2], tri[1]]
        tris.append(tuple(tri))
    return tris


def membrane(n, tris, fixed, z, zmin, pressure, iters=500):
    """Heights of a stretched skin over the foot: each free point at its neighbours' mean plus a little pressure
    (a dome), never below zmin; fixed points stay."""
    nb = [set() for _ in range(n)]
    for a, b, c in tris:
        nb[a] |= {b, c}
        nb[b] |= {a, c}
        nb[c] |= {a, b}
    src = np.concatenate([np.full(len(s), i) for i, s in enumerate(nb)])
    dst = np.concatenate([np.array(sorted(s), dtype=int) for s in nb])
    deg = np.array([len(s) for s in nb], float)
    z = z.copy()
    free = ~fixed
    pr = np.broadcast_to(np.asarray(pressure, float), (n,))[free]
    z[free] = np.maximum(z[free], zmin[free])
    for _ in range(iters):
        acc = np.zeros(n)
        np.add.at(acc, src, z[dst])
        avg = acc / np.maximum(deg, 1)
        z[free] = np.maximum(zmin[free], avg[free] + pr)
    return z


class CapLookup:
    """Height of the top surface at plan points (nan off it)."""

    def __init__(self, V, faces):
        self.V = V
        self.T = np.array(faces)
        self.A = V[self.T[:, 0], :2]
        self.B = V[self.T[:, 1], :2]
        self.C = V[self.T[:, 2], :2]

    def __call__(self, Q):
        Q = np.atleast_2d(Q)[:, :2]
        out = np.full(len(Q), np.nan)
        for i, q in enumerate(Q):
            v0, v1, v2 = self.B - self.A, self.C - self.A, q[None] - self.A
            d = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
            with np.errstate(divide="ignore", invalid="ignore"):
                l1 = (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / d
                l2 = (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / d
            ok = (l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)
            if ok.any():
                k = int(np.argmax(ok))
                T = self.T[k]
                out[i] = (1 - l1[k] - l2[k]) * self.V[T[0], 2] + l1[k] * self.V[T[1], 2] + l2[k] * self.V[T[2], 2]
        return out


# ------------------------------------------------------------------ laces

def tube(path, half_w, half_h, sides=6, up=None, close_ends=True):
    """A tube along `path` (n x 3) with an elliptical section (half_w across, half_h up); returns verts, quads."""
    n = len(path)
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    upv = np.array([0, 0, 1.0]) if up is None else up
    W = np.cross(np.broadcast_to(upv, T.shape), T)
    W /= np.maximum(np.linalg.norm(W, axis=1, keepdims=True), 1e-9)
    H = np.cross(T, W)
    th = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    hw = np.broadcast_to(np.asarray(half_w, float), (n,))
    hh = np.broadcast_to(np.asarray(half_h, float), (n,))
    V = (path[:, None, :] + W[:, None, :] * (hw[:, None, None] * np.cos(th)[None, :, None])
         + H[:, None, :] * (hh[:, None, None] * np.sin(th)[None, :, None])).reshape(-1, 3)
    F = []
    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            F.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
    if close_ends:
        c0, c1 = len(V), len(V) + 1
        V = np.vstack([V, path[0], path[-1]])
        for k in range(sides):
            k2 = (k + 1) % sides
            F.append((c0, k2, k))
            F.append((c1, (n - 1) * sides + k, (n - 1) * sides + k2))
    return V, F


def lace_parts(f, shoe):
    """Bar laces across the throat and a bow at the top, lying on the top surface."""
    V, F, part = [shoe.verts], list(shoe.faces), list(shoe.part)
    nv = len(shoe.verts)
    cap = shoe.cap_z
    u_top = shoe.u_f + 0.045
    us = np.linspace(u_top, 0.665, 5)
    eyes = []

    def centre(uu):
        y = f.heel_y - uu * f.L
        return f.cx(np.array([y]))[0], y

    def lay(path, lift):
        z = cap(path[:, :2])
        z = np.where(np.isnan(z), np.nanmin(z) if np.isfinite(np.nanmin(z)) else LIFT + 0.08, z)
        return np.concatenate([path[:, :2], (z + lift)[:, None]], 1)

    for i, uu in enumerate(us):
        x0, y0 = centre(uu)
        g = 0.0135 - 0.003 * (uu - u_top) / (0.665 - u_top)
        s = np.linspace(-1, 1, 9)
        path = np.stack([x0 + s * (g + 0.0015), np.full(9, y0)], 1)
        lift = 0.0022 + 0.0012 * (1 - s ** 2)
        lift[[0, -1]] = -0.0008
        P = lay(path, lift)
        tv, tf = tube(P, 0.0032, 0.0011, sides=6)
        F += [tuple(int(a) + nv for a in q) for q in tf]
        part += [LACE] * len(tf)
        V.append(tv)
        nv += len(tv)
        eyes += [(x0 - g, y0), (x0 + g, y0)]
    # The bow: two loops lying over the top bar and a knot.
    x0, y0 = centre(us[0])
    for side in (-1, 1):
        th = np.linspace(0, 2 * math.pi, 15)[:-1]
        path = np.stack([x0 + side * 0.0135 + 0.0115 * np.cos(th), y0 - 0.0015 + 0.0058 * np.sin(th)], 1)
        P = lay(path, 0.0045)
        tv, tf = tube(np.vstack([P, P[:1]]), 0.0026, 0.0010, sides=5, close_ends=False)
        F += [tuple(int(a) + nv for a in q) for q in tf]
        part += [LACE] * len(tf)
        V.append(tv)
        nv += len(tv)
        # A loose end hanging forward and out over the eyestay.
        s = np.linspace(0, 1, 8)
        end = np.stack([x0 + side * (0.003 + 0.011 * s), y0 - 0.005 - 0.026 * s], 1)
        P = lay(end, 0.0038 - 0.0010 * s)
        tv, tf = tube(P, 0.0026, 0.0010, sides=5)
        F += [tuple(int(a) + nv for a in q) for q in tf]
        part += [LACE] * len(tf)
        V.append(tv)
        nv += len(tv)
    knot = lay(np.array([[x0 - 0.0045, y0 - 0.0005], [x0, y0 - 0.0005], [x0 + 0.0045, y0 - 0.0005]]), 0.0048)
    tv, tf = tube(knot, np.array([0.0030, 0.0040, 0.0030]), np.array([0.0020, 0.0026, 0.0020]), sides=6)
    F += [tuple(int(a) + nv for a in q) for q in tf]
    part += [LACE] * len(tf)
    V.append(tv)
    shoe.verts = np.vstack(V)
    shoe.faces = F
    shoe.part = np.array(part)
    shoe.eyelets = np.array(eyes)
    shoe.lace_us = us


# ------------------------------------------------------------------ binding and hiding

def weights(V, ball_y):
    """(foot, toes) weights: the front bends with the toes, blended across the ball."""
    t = geo.sstep(ball_y + 0.015 - V[:, 1], 0.0, 0.040)
    return 1 - t, t


def mirror(V, F):
    """The right shoe from the left one."""
    W = V.copy()
    W[:, 0] *= -1
    return W, [tuple(reversed(q)) for q in F]


def hidden_body(P, shoe, f, side=1, foot_w=None):
    """Body vertices the shoe covers: under the shoe's top (a ray straight up hits the shoe an odd number of times),
    or inside the sole's outline below the sole's top."""
    V = shoe.verts.copy()
    if side < 0:
        V[:, 0] *= -1
    Fs = [q for q, p in zip(shoe.faces, shoe.part) if p != LACE]
    T, _ = geo.triangles(Fs)
    near = (P[:, 0] * side > 0.02) & (P[:, 2] < 0.20) & (P[:, 1] > f.toe_y - 0.03) & (P[:, 1] < f.heel_y + 0.03)
    idx = np.where(near)[0]
    out = np.zeros(len(P), bool)
    if len(idx) == 0:
        return out
    hits = _count_hits(P[idx], V, T)
    Q = P[idx].copy()
    Q[:, 0] *= side
    edge = shoe.verts[shoe.cols[:, 0], :2]
    in_sole = inside_polygon(Q[:, :2], edge) & (Q[:, 2] < f.sole_top((f.heel_y - Q[:, 1]) / f.L))
    out[idx] = (hits % 2 == 1) | in_sole
    if foot_w is not None:
        # The bare foot where the shoe's shape departs from it (the toes): anything of the foot below the shoe's top
        # at its station.
        top = shoe_top(shoe, f)
        uq = (f.heel_y - Q[:, 1]) / f.L
        under = (foot_w[idx] > 0.3) & (Q[:, 2] < np.interp(uq, *top) - 0.006) & (uq > -0.05) & (uq < 1.05)
        under |= (foot_w[idx] > 0.3) & (uq > shoe.u_f + 0.03) & (Q[:, 2] < shoe.z_tongue)
        out[idx] |= under
    return out


def shoe_top(shoe, f, bins=40):
    """The top of the upper (the collar, the tongue, the top surface) along the shoe: (u, height)."""
    keep = np.isin(np.arange(len(shoe.verts)), np.unique([i for q, p in zip(shoe.faces, shoe.part)
                                                             if p in (UPPER, CAP, PAD, PAD_IN) for i in q]))
    V = shoe.verts[keep]
    u = (f.heel_y - V[:, 1]) / f.L
    edges = np.linspace(0, 1, bins + 1)
    zc, uc = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (u >= a) & (u < b)
        if m.any():
            zc.append(V[m, 2].max())
            uc.append(0.5 * (a + b))
    return np.array(uc), np.array(zc)


def outside_foot(P, W_foot, shoe, f):
    """Left-foot vertices (foot or toe weight > 0.5) that the shoe doesn't cover, with how far below the collar."""
    idx = np.where((W_foot > 0.5) & (P[:, 0] > 0.02))[0]
    hid = hidden_body(P, shoe, f, 1, W_foot)[idx]
    return idx[~hid]


def _count_hits(O, V, T, chunk=400):
    """How many triangles a ray straight up from each point crosses."""
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    lo = np.minimum(np.minimum(A, B), C)
    hi = np.maximum(np.maximum(A, B), C)
    out = np.zeros(len(O), int)
    for s in range(0, len(O), chunk):
        o = O[s:s + chunk]
        m = ((o[:, None, 0] >= lo[None, :, 0]) & (o[:, None, 0] <= hi[None, :, 0]) &
             (o[:, None, 1] >= lo[None, :, 1]) & (o[:, None, 1] <= hi[None, :, 1]) & (hi[None, :, 2] > o[:, None, 2]))
        pi, ti = np.nonzero(m)
        p = o[pi, :2]
        a, b, c = A[ti, :2], B[ti, :2], C[ti, :2]
        v0, v1, v2 = b - a, c - a, p - a
        d = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            l1 = (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / d
            l2 = (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / d
        ok = (np.abs(d) > 1e-14) & (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
        z = (1 - l1 - l2) * A[ti, 2] + l1 * B[ti, 2] + l2 * C[ti, 2]
        ok &= z > o[pi, 2]
        np.add.at(out, s + pi[ok], 1)
    return out


# ------------------------------------------------------------------ the texture

WHITE = np.array([0.94, 0.94, 0.93])
GREY = np.array([0.80, 0.81, 0.83])        # the overlays
TONGUE = np.array([0.88, 0.88, 0.89])
MIDSOLE = np.array([0.93, 0.92, 0.88])
OUTSOLE = np.array([0.24, 0.24, 0.25])
LINING_C = np.array([0.21, 0.21, 0.23])
DARK = np.array([0.27, 0.28, 0.30])        # heel tab, tongue label
EYELET = np.array([0.36, 0.36, 0.38])
LACE_C = np.array([0.97, 0.97, 0.96])


def _noise(P, scale, seed):
    from mq import skin
    return skin.value_noise(P, scale, seed)


def _dashes(along, on=0.55, period=0.0022):
    return (np.mod(along / period, 1.0) < on).astype(float)


def paint(shoe, f, P, part, N):
    """sRGB colour and smoothness (alpha) for surface points P (n x 3) of the left shoe, given each point's part and
    normal: panels, seams, stitching, perforations, eyelets, labels, tread and a little ambient shading."""
    n = len(P)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    u = (f.heel_y - y) / f.L
    w = x - f.cx(y)
    hw = np.maximum(f.half(y), 1e-3)
    b = f.bottom(u)
    zs = f.sole_top(u)
    h = z - zs
    # The top of the upper at each point's column (collar, or the top at the toe), and the outline's arc length.
    dense = resample_closed(f.U, 560)
    seg = np.linalg.norm(np.roll(dense, -1, 0) - dense, axis=1)
    arc_d = np.concatenate([[0.0], np.cumsum(seg)[:-1]])
    tops = shoe.verts[shoe.cols[:, -1], 2]
    t_d = np.linspace(0, N_COLS, 560, endpoint=False)
    arc = np.zeros(n)
    top = np.zeros(n)
    for s in range(0, n, 20000):
        d = np.linalg.norm(P[s:s + 20000, None, :2] - dense[None], axis=2)
        k = d.argmin(1)
        arc[s:s + 20000] = arc_d[k]
        top[s:s + 20000] = np.interp(t_d[k], np.arange(N_COLS + 1), np.append(tops, tops[0]))
    col = np.tile(WHITE, (n, 1))
    smooth = np.full(n, 0.42)
    shade = np.ones(n)
    up = np.isin(part, (UPPER, CAP))
    grain = _noise(P, 0.0012, 3) - 0.5

    def put(mask, c, sm=None):
        col[mask] = c
        if sm is not None:
            smooth[mask] = sm

    # Sole: outsole band, a seam, the midsole with a groove, a shadow in the crease under the upper.
    sole = part == SOLE
    zb = z - b
    put(sole, MIDSOLE, 0.32)
    put(sole & (zb < 0.0050), OUTSOLE, 0.12)
    shade[sole & (np.abs(zb - 0.0050) < 0.00035)] *= 0.55
    shade[sole & (np.abs(zb - 0.62 * (zs - b)) < 0.00040)] *= 0.86
    crease = sole & (z > zs - 0.0006)
    shade[crease] *= 0.80
    # Bottom: herringbone tread inside a plain border.
    bot = part == BOTTOM
    put(bot, OUTSOLE, 0.10)
    band = np.floor((y - f.toe_y) / 0.012)
    dirn = np.where(np.mod(band, 2) == 0, 1.0, -1.0)
    g = (x * 0.7071 * dirn + y * 0.7071) / 0.0034
    edge = shoe.verts[shoe.cols[:, 0], :2]
    if bot.any():
        dd = dist_to_polyline(P[bot][:, :2], edge)
        groove = (np.mod(g[bot], 1.0) < 0.32) & (dd > 0.0045)
        sh = shade[bot]
        sh[groove] *= 0.55
        shade[bot] = sh
    # Upper and top: overlays.
    H = np.maximum(top - zs, 0.01)
    mud = up & (h < 0.0075)
    u_tc = 0.83 + 0.07 * (w / hw) ** 2
    toecap = up & (u > u_tc)
    u_hc = 0.19 - 0.08 * np.clip(h / H, 0, 1) ** 1.5
    heelc = up & (u < u_hc)
    u_top = shoe.u_f + 0.045
    ge = 0.0135 - 0.003 * np.clip((u - u_top) / (0.665 - u_top), 0, 1)
    es_d = np.abs(np.abs(w) - ge)
    lacing = (u > shoe.u_f - 0.03) & (u < 0.695)
    eyestay = up & lacing & (es_d < 0.0065) & (h > 0.012)
    throat = up & lacing & (np.abs(w) < ge - 0.0065) & (u > u_top - 0.012)
    tongue = (part == CAP) & (u < u_top - 0.012)
    for m in (mud, toecap, heelc, eyestay):
        put(m, GREY, 0.48)
    put(throat | tongue, TONGUE, 0.40)
    put(tongue & (np.abs(w) < 0.0075) & (u > shoe.u_f - 0.004) & (u < shoe.u_f + 0.028), DARK, 0.35)
    put(up & (np.abs(w) < 0.0070) & (u < 0.035) & (z > top - 0.022), DARK, 0.35)
    # Seams (thin dark lines) and stitching (dashes just inside each overlay's edge).
    L = f.L

    def seam(d, along, inside=1.0):
        line = np.abs(d) < 0.00038
        st = (inside * d > 0.0015) & (inside * d < 0.0021) & (_dashes(along) > 0)
        return line, st

    seams, stitches = np.zeros(n, bool), np.zeros(n, bool)
    for d, along, region, inside in (
            (0.0075 - h, arc, up, 1.0),
            ((u - u_tc) * L, w + np.sign(w) * h, up & (u > 0.70), 1.0),
            ((u_hc - u) * L, h, up & (u < 0.30), 1.0),
            (0.0065 - es_d, y, up & lacing & (h > 0.012), 1.0),
            (top - z - 0.0050, arc, up & (u < shoe.u_f), -1.0)):
        line, st = seam(d, along, inside)
        if inside > 0 and d is not None:
            seams |= region & line
        stitches |= region & st
    shade[seams] *= 0.62
    shade[stitches & ~seams] *= 0.72
    # Perforations across the toe cap.
    perf_r = (u - u_tc) * L > 0.004
    gy = np.round((y - f.toe_y) / 0.004)
    gx = np.round((w - np.where(np.mod(gy, 2) == 0, 0.0, 0.002)) / 0.004)
    dx = w - (gx * 0.004 + np.where(np.mod(gy, 2) == 0, 0.0, 0.002))
    dy = (y - f.toe_y) - gy * 0.004
    dot = np.hypot(dx, dy) < 0.00075
    perf = up & toecap & perf_r & (np.abs(w) < hw - 0.007) & (h > 0.010) & dot
    shade[perf] *= 0.50
    # Eyelets: a metal ring round a dark hole at each bar's ends.
    for ex, ey in shoe.eyelets:
        d = np.hypot(x - ex, y - ey)
        ring = up & (d < 0.0026)
        put(ring & (d >= 0.0014), EYELET, 0.75)
        put(ring & (d < 0.0014), np.array([0.07, 0.07, 0.08]), 0.2)
    # Shading: the crease above the sole, under the laces, the gap between the eyestays.
    shade[up] *= 0.78 + 0.22 * np.clip(h[up] / 0.0025, 0, 1)
    for uu in shoe.lace_us:
        yl = f.heel_y - uu * L
        near = up & (np.abs(y - yl) < 0.0055) & (np.abs(w) < ge + 0.002)
        shade[near] *= 0.82 + 0.18 * np.clip(np.abs(y[near] - yl) / 0.0055, 0, 1)
    shade[throat] *= 0.93
    shade[up] *= 1 + 0.035 * grain[up]
    # Collar padding, its inside and the lining (darker deeper in).
    put(part == PAD, np.array([0.90, 0.90, 0.91]), 0.30)
    put(part == PAD_IN, np.array([0.30, 0.30, 0.32]), 0.22)
    lin = part == LINING
    put(lin, LINING_C, 0.18)
    shade[lin] *= 0.55 + 0.45 * np.clip((z[lin] - (top[lin] - 0.028)) / 0.028, 0, 1)
    put(part == LACE, LACE_C, 0.22)
    rgb = np.clip(col * shade[:, None], 0, 1)
    return np.concatenate([rgb, smooth[:, None]], 1)
