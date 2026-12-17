"""Eyes, lashes and brows for the MakeHuman bodies (Claude Code, 12 Dec 2026), numpy only.

- Eyes: a sphere per eye where MakeHuman's eye helper sits (its lids are shaped around it), the front mapped to an
  iris texture: sclera, iris fibres in the body's colour, pupil, and the upper lid's shadow painted in.
- Lashes: the upper lashes as thin tapered clumps along MakeHuman's lash helper strip (which follows the lid edge on
  every body), curling up and out. Opaque, so they read as a dark lash line from a distance.
- Brows: short hair strands laid on the skin (each sample point cast onto the face from the front), in a brow shape
  per design, flowing up at the inner end and out along the arch. They take the hair colour.
Positions are the body's (Blender axes, metres). Shapes are in each eye's frame: x out from the nose (mirrored for the
right eye), z up, relative to the eye centre, in units of the eye's radius.
"""
import math
from collections import Counter, deque
from types import SimpleNamespace

import numpy as np

from mq import geo, mh

EYE_FIT = 0.985          # the eyeball's radius against the helper's (the lids sit on the helper)
EYE_CAP = 112.0          # degrees of the eyeball kept, from the front (the back is inside the head)
IRIS_MM = 6.1            # iris radius (a real one is about 5.9 mm: slightly bigger reads friendlier)
PUPIL_MM = 2.1


def eye_frames(h):
    """Per side ('l', 'r'): centre, radius, gaze (forward), up, out (away from the nose) and the side's sign."""
    b = mh.base()
    out = {}
    for s, sx in (("l", 1.0), ("r", -1.0)):
        E = h.P[b.groups[f"helper-{s}-eye"]]
        c = E.mean(0)
        r = np.linalg.norm(E - c, axis=1).mean()
        out[s] = SimpleNamespace(side=s, sx=sx, centre=c, radius=r, gaze=np.array([0.0, -1.0, 0.0]),
                                 up=np.array([0.0, 0.0, 1.0]), out=np.array([sx, 0.0, 0.0]))
    return out


# ------------------------------------------------------------------ eyeballs

def _uv_of(theta, phi, cap=math.radians(EYE_CAP), gamma=0.7):
    r = 0.5 * (theta / cap) ** gamma
    return 0.5 + r * np.cos(phi), 0.5 + r * np.sin(phi)


def eyeball(f, rings=14, segments=28):
    """A sphere cap facing forward: (verts, faces, uv). phi = 0 points out from the nose, 90 degrees up."""
    R = f.radius * EYE_FIT
    cap = math.radians(EYE_CAP)
    verts, uvs = [], []
    verts.append(f.centre + f.gaze * R)
    uvs.append((0.5, 0.5))
    for i in range(1, rings + 1):
        th = cap * (i / rings) ** 1.15            # denser rings near the front, where the iris is
        for j in range(segments):
            ph = 2 * math.pi * j / segments
            d = math.cos(th) * f.gaze + math.sin(th) * (math.cos(ph) * f.out + math.sin(ph) * f.up)
            verts.append(f.centre + d * R)
            uvs.append(_uv_of(th, ph))
    faces = []
    for j in range(segments):
        faces.append((0, 1 + j, 1 + (j + 1) % segments))
    for i in range(rings - 1):
        a, b = 1 + i * segments, 1 + (i + 1) * segments
        for j in range(segments):
            j2 = (j + 1) % segments
            faces.append((a + j, b + j, b + j2, a + j2))
    V = np.array(verts)
    # Faces must face outward: check one and flip all if needed.
    q = faces[segments + 3]
    n = np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]])
    if np.dot(n, V[q[0]] - f.centre) < 0:
        faces = [tuple(reversed(x)) for x in faces]
    return V, faces, np.array(uvs)


def eye_texture(iris, radius, size=512, seed=0):
    """The eye texture for `eyeball`'s mapping (an RGBA array, row 0 = top). iris: linear RGB. radius: the eyeball's
    radius in metres (sets the iris's angular size)."""
    rng = np.random.default_rng(seed)
    cap = math.radians(EYE_CAP)
    y, x = np.mgrid[0:size, 0:size]
    u = (x + 0.5) / size - 0.5
    v = 0.5 - (y + 0.5) / size
    r = np.sqrt(u * u + v * v)
    phi = np.arctan2(v, u)
    theta = cap * np.clip(2 * r, 0, 1) ** (1 / 0.7)
    th_i = math.asin(min(IRIS_MM * 1e-3 / radius, 0.9))
    th_p = math.asin(min(PUPIL_MM * 1e-3 / radius, 0.5))
    img = np.ones((size, size, 4))
    # Sclera: a soft warm white, darker toward the sides (it turns away), pinker toward the corners.
    side = np.abs(np.cos(phi))
    sclera = np.array([0.80, 0.77, 0.73])
    pink = np.array([0.80, 0.60, 0.58])
    t_side = geo.sstep(theta, th_i * 1.2, th_i * 3.0) * side ** 2
    col = sclera[None, None] * (1 - 0.35 * t_side[..., None]) + pink[None, None] * 0.35 * t_side[..., None]
    col *= (1 - 0.25 * geo.sstep(theta, th_i * 2.0, cap))[..., None]
    # Iris: fibres (radial streaks), lighter and warmer near the pupil (the collarette), a dark ring at the rim.
    ti = np.clip((theta - th_p) / (th_i - th_p), 0, 1)
    fib = np.zeros_like(phi)
    for k in range(18):
        f_ = rng.integers(20, 90)
        fib += np.sin(phi * f_ + rng.uniform(0, 6.28) + ti * rng.uniform(-2, 2)) * rng.uniform(0.3, 1.0)
    fib = fib / 18 * 0.9
    iris = np.asarray(iris, dtype=np.float64)
    warm = np.array([0.36, 0.22, 0.08])
    base = iris[None, None] * (0.85 + 0.35 * fib)[..., None]
    collar = np.exp(-((ti - 0.28) / 0.12) ** 2)
    base = base * (1 + 0.45 * collar[..., None]) + warm[None, None] * 0.25 * collar[..., None] * iris.max()
    base *= (1 - 0.6 * geo.sstep(ti, 0.80, 1.0))[..., None]
    a_iris = 1 - geo.sstep(theta, th_i - 0.006, th_i + 0.010)
    col = col * (1 - a_iris[..., None]) + base * a_iris[..., None]
    a_pupil = 1 - geo.sstep(theta, th_p - 0.004, th_p + 0.006)
    col = col * (1 - a_pupil[..., None]) + np.array([0.012, 0.010, 0.010]) * a_pupil[..., None]
    # The upper lid's shadow and the lashes' shade over the top of the eye.
    up = np.clip(np.sin(phi), 0, 1)
    shade = 1 - 0.55 * geo.sstep(theta * up, th_i * 0.30, th_i * 1.20)
    shade *= 1 - 0.15 * geo.sstep(theta, th_i * 1.5, th_i * 3.5)
    img[..., :3] = np.clip(col * shade[..., None], 0, 1)
    return img


# ------------------------------------------------------------------ lashes

def strip_grid(group):
    """A helper strip's vertices as a grid [row][column]: row 0 is the long side nearest the eye (the lash roots)."""
    F, _ = mh.faces_of(group)
    verts = sorted({i for f in F for i in f})
    count = Counter(i for f in F for i in f)
    corners = [v for v in verts if count[v] == 1]
    ecount = Counter()
    nb = {v: set() for v in verts}
    for f in F:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            ecount[(min(a, b), max(a, b))] += 1
            nb[a].add(b)
            nb[b].add(a)
    bnb = {v: set() for v in verts}
    for (a, b), n in ecount.items():
        if n == 1:
            bnb[a].add(b)
            bnb[b].add(a)
    # Walk the boundary from a corner, cutting it into sides at the corners.
    sides, side = [], [corners[0]]
    prev, cur = None, corners[0]
    while True:
        nxt = [w for w in bnb[cur] if w != prev]
        if not nxt:
            break
        prev, cur = cur, nxt[0]
        side.append(cur)
        if cur in corners:
            sides.append(side)
            if cur == corners[0]:
                break
            side = [cur]
    return sides, nb


def lash_root_rows(h, group):
    """The strip as rows of points: [row][column] positions in the body, row 0 the roots, ordered from the inner
    corner (near the nose) outward."""
    sides, nb = strip_grid(group)
    P = h.P
    s = "l" if "-l-" in group else "r"
    eye = eye_frames(h)[s]
    long_sides = sorted(sides, key=len)[-2:]
    root = min(long_sides, key=lambda sd: np.linalg.norm(P[sd] - eye.centre, axis=1).mean())
    # Rows by breadth-first distance from the root side, columns by the order along the root side.
    dist = {v: 0 for v in root}
    col = {v: i for i, v in enumerate(root)}
    q = deque(root)
    while q:
        v = q.popleft()
        for w in nb[v]:
            if w not in dist:
                dist[w] = dist[v] + 1
                q.append(w)
    rows = max(dist.values()) + 1
    grid = [[None] * len(root) for _ in range(rows)]
    for v in root:
        grid[0][col[v]] = v
    for r in range(1, rows):
        for c in range(len(root)):
            prev = grid[r - 1][c]
            cand = [w for w in nb[prev] if dist[w] == r]
            # The neighbour one row up that isn't claimed by the neighbouring columns.
            if len(cand) > 1:
                cand.sort(key=lambda w: np.linalg.norm(P[w] - P[prev]))
            grid[r][c] = cand[0]
    G = np.array([[P[grid[r][c]] for c in range(len(root))] for r in range(rows)])
    # Order columns from the nose outward.
    if abs(G[0, 0, 0]) > abs(G[0, -1, 0]):
        G = G[:, ::-1]
    return G


def lashes(h, length=0.58, thickness=0.00022):
    """Upper lashes for both eyes: (verts, faces). Clumps every half column, tapering to points; longest a little
    past the middle of the lid, short at the inner corner."""
    verts, faces = [], []
    eyes = eye_frames(h)
    for s in ("l", "r"):
        G = lash_root_rows(h, f"helper-{s}-eyelashes-2")
        eye = eyes[s]
        rows, cols = G.shape[:2]
        n_clumps = 2 * (cols - 1) + 1
        for k in range(n_clumps):
            c = k / 2.0
            u = c / (cols - 1)                                   # 0 at the inner corner, 1 at the outer
            c0 = int(math.floor(c))
            c1 = min(c0 + 1, cols - 1)
            fr = c - c0
            spine = G[:, c0] * (1 - fr) + G[:, c1] * fr          # the strip's curve at this column
            # Length along the strip: short at the corners, longest at u ~ 0.65; alternate long and short clumps.
            L = length * (0.30 + 0.70 * math.sin(math.pi * min(1.0, 0.15 + 0.85 * u)) ** 0.8)
            L *= 1.0 if k % 2 == 0 else 0.78
            seg = np.linalg.norm(np.diff(spine, axis=0), axis=1)
            cum = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
            ts = np.linspace(0, L, 5)
            pts = np.array([np.array([np.interp(t, cum, spine[:, i]) for i in range(3)]) for t in ts])
            # Width across the lid (half the column spacing at the root), thickness away from the strip's face.
            if c0 < cols - 1:
                along = G[0, c1] - G[0, c0]
            else:
                along = G[0, c0] - G[0, c0 - 1]
            span = np.linalg.norm(along)
            along = along / span
            d = pts[-1] - pts[0]
            normal = np.cross(along, d)
            normal /= np.linalg.norm(normal)
            if np.dot(normal, eye.up + 0.3 * eye.gaze) < 0:
                normal = -normal
            base = len(verts)
            prof = []
            for i, p in enumerate(pts):
                t = i / (len(pts) - 1)
                w = span * 0.62 * (1 - t) ** 1.2 + 1e-5
                th = thickness * (1 - t) + 2e-5
                for sw in (-1, 1):
                    for st in (-1, 1):
                        prof.append(p + along * sw * w * 0.5 + normal * st * th * 0.5)
            verts.extend(prof)
            # Rings of 4 (left-back, left-front, right-back, right-front) joined into a closed tube.
            ring = [0, 1, 3, 2]
            for i in range(len(pts) - 1):
                a, b = base + 4 * i, base + 4 * (i + 1)
                for j in range(4):
                    p0, p1 = ring[j], ring[(j + 1) % 4]
                    faces.append((a + p0, a + p1, b + p1, b + p0))
            faces.append((base + 0, base + 2, base + 3, base + 1))
            last = base + 4 * (len(pts) - 1)
            faces.append((last + 0, last + 1, last + 3, last + 2))
    V = np.array(verts)
    return V, _outward(V, faces)


def _outward(V, faces):
    """Flip faces of small closed pieces so they face away from each piece's centre (pieces = runs of faces that
    share vertices, found by union-find)."""
    parent = list(range(len(V)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for f in faces:
        for i in f[1:]:
            ra, rb = find(f[0]), find(i)
            if ra != rb:
                parent[ra] = rb
    roots = np.array([find(i) for i in range(len(V))])
    centre = {}
    for r in np.unique(roots):
        centre[r] = V[roots == r].mean(0)
    out = []
    for f in faces:
        p = V[list(f)]
        n = np.zeros(3)
        for i in range(len(f)):
            n += np.cross(p[i], p[(i + 1) % len(f)])
        if np.dot(n, p.mean(0) - centre[roots[f[0]]]) < 0:
            f = tuple(reversed(f))
        out.append(tuple(f))
    return out


# ------------------------------------------------------------------ brows

# Each design's brow, in its eye's frame (units of eye radius): the centreline's inner end, peak and tail as (x, z),
# the peak's place along it (0..1), and the thickness at the inner end, peak and tail.
BROWS = {
    "Lean": dict(inner=(-0.95, 0.98), peak=(0.55, 1.30), tail=(1.55, 0.98), at=0.66, thick=(0.52, 0.42, 0.13)),
    "Athletic": dict(inner=(-0.95, 0.90), peak=(0.50, 1.16), tail=(1.55, 0.98), at=0.64, thick=(0.66, 0.54, 0.18)),
    "Stocky": dict(inner=(-0.92, 0.92), peak=(0.45, 1.18), tail=(1.50, 0.98), at=0.62, thick=(0.66, 0.54, 0.19)),
    "Tall": dict(inner=(-0.95, 0.96), peak=(0.55, 1.26), tail=(1.58, 1.02), at=0.66, thick=(0.54, 0.44, 0.15)),
    "Compact": dict(inner=(-0.92, 0.96), peak=(0.48, 1.26), tail=(1.48, 1.02), at=0.62, thick=(0.56, 0.46, 0.15)),
    # The new five: groomed, fairly straight, low-set men's brows (a gentle arch two-thirds out), fuller at the head.
    "Lean2": dict(inner=(-0.95, 0.92), peak=(0.55, 1.14), tail=(1.55, 0.96), at=0.66, thick=(0.62, 0.50, 0.16)),
    "Athletic2": dict(inner=(-0.95, 0.90), peak=(0.55, 1.10), tail=(1.55, 0.94), at=0.66, thick=(0.50, 0.40, 0.13)),
    "Stocky2": dict(inner=(-0.92, 0.88), peak=(0.50, 1.08), tail=(1.50, 0.94), at=0.64, thick=(0.70, 0.56, 0.18)),
    "Tall2": dict(inner=(-0.95, 0.92), peak=(0.55, 1.12), tail=(1.58, 0.98), at=0.66, thick=(0.58, 0.46, 0.15)),
    "Compact2": dict(inner=(-0.92, 0.92), peak=(0.50, 1.12), tail=(1.48, 0.98), at=0.64, thick=(0.62, 0.50, 0.16)),
}


def brow_curve(spec, u):
    """The brow's centreline (x, z) and thickness at u in 0..1 (eye-radius units)."""
    u = np.asarray(u, dtype=np.float64)
    (x0, z0), (x1, z1), (x2, z2) = spec["inner"], spec["peak"], spec["tail"]
    a = spec["at"]
    t1 = np.clip(u / a, 0, 1)
    t2 = np.clip((u - a) / (1 - a), 0, 1)
    x = np.where(u <= a, x0 + (x1 - x0) * t1, x1 + (x2 - x1) * t2)
    # Rise eases into the peak; the fall after it is a little curved.
    z = np.where(u <= a, z0 + (z1 - z0) * np.sin(t1 * math.pi / 2), z1 + (z2 - z1) * t2 ** 1.4)
    k0, k1, k2 = spec["thick"]
    th = np.where(u <= a, k0 + (k1 - k0) * t1, k1 + (k2 - k1) * t2 ** 0.8)
    # The inner end is square-ish: full thickness for the first 8%, then the profile above.
    return x, z, th


def brow_mask(spec, x, z, soft=0.08):
    """How much a point (x, z in the eye's frame, eye-radius units) is inside the brow: 1 inside, falling to 0 over
    `soft`. Used to paint the brow's shadow on the skin."""
    us = np.linspace(0, 1, 64)
    cx, cz, th = brow_curve(spec, us)
    x = np.asarray(x)[..., None]
    z = np.asarray(z)[..., None]
    # Distance to the centreline, measured across against half the thickness.
    d = np.sqrt((x - cx) ** 2 + ((z - cz) / np.maximum(th / 2, 1e-3)) ** 2 * (th / 2) ** 2)
    rel = d / np.maximum(th / 2, 1e-3)
    best = rel.min(-1)
    # Ends: fade beyond the first and last centreline points.
    end = np.minimum(np.hypot(x[..., 0] - cx[0], z[..., 0] - cz[0]), np.hypot(x[..., 0] - cx[-1], z[..., 0] - cz[-1]))
    m = 1 - geo.sstep(best, 1 - soft * 4, 1 + soft * 4)
    return m


def head_triangles(h, P=None):
    """The front of the head's skin as triangles (for casting onto the face)."""
    P = h.P if P is None else P
    b = mh.base()
    F = [f for f, g in zip(b.faces, b.face_group) if g == "body"]
    T, _ = geo.triangles(F)
    eyes = eye_frames(h)
    mid = 0.5 * (eyes["l"].centre + eyes["r"].centre)
    c = P[T].mean(1)
    keep = (c[:, 2] > mid[2] - 0.13) & (c[:, 1] < mid[1] + 0.09)
    return T[keep]


def cast_front(P, T, xz, y_front):
    """Points on the skin seen from the front: rays along +y from in front of the face at (x, z)."""
    O = np.stack([xz[:, 0], np.full(len(xz), y_front), xz[:, 1]], 1)
    pts, tri, dist, bary = geo.raycast(O, np.array([[0.0, 1.0, 0.0]]), P, T)
    return pts, tri, bary


def brows(h, name, seed=7, density=1.0, width=0.034):
    """Brow strands for both eyes: (verts, faces). Ribbons lying on the skin, facing out."""
    rng = np.random.default_rng(seed)
    spec = BROWS[name]
    P = h.P
    T = head_triangles(h)
    TN = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    TN /= np.linalg.norm(TN, axis=1, keepdims=True)
    eyes = eye_frames(h)
    y_front = P[:, 1].min() - 0.05
    verts, faces = [], []
    n_roots = int(420 * density)
    for s in ("l", "r"):
        e = eyes[s]
        R = e.radius
        # Roots: along the brow (denser in the middle), across its thickness.
        u = rng.uniform(0, 1, n_roots * 3) ** 0.9
        cx, cz, th = brow_curve(spec, u)
        v = rng.uniform(-0.5, 0.5, len(u))
        # Denser in the brow's body, sparse at its edges, its inner end and its tail (skin shows through there).
        along = np.interp(u, [0.0, 0.10, 0.25, 0.75, 1.0], [0.35, 0.65, 1.0, 1.0, 0.45])
        keep = rng.uniform(0, 1, len(u)) < along * (0.25 + 0.75 * (1 - np.abs(v) * 2.0).clip(0, 1) ** 0.7)
        u, v, cx, cz, th = u[keep][:n_roots], v[keep][:n_roots], cx[keep][:n_roots], cz[keep][:n_roots], th[keep][:n_roots]
        # Across = the centreline's normal in the frontal plane.
        du = 1e-3
        x2, z2, _ = brow_curve(spec, np.clip(u + du, 0, 1))
        x1, z1, _ = brow_curve(spec, np.clip(u - du, 0, 1))
        tx, tz = x2 - x1, z2 - z1
        tl = np.hypot(tx, tz) + 1e-9
        tx, tz = tx / tl, tz / tl
        nx, nz = -tz, tx                                   # 90 degrees anticlockwise: up across the brow
        rx = cx + nx * v * th
        rz = cz + nz * v * th
        # Direction: up and slightly out at the inner end, out along the arch, out and down at the tail; hairs on
        # the lower edge lean up, those on the upper edge lean down (they meet along the middle).
        base_ang = np.interp(u, [0.0, 0.12, 0.30, spec["at"], 1.0], [80.0, 62.0, 30.0, 12.0, -14.0])
        ang = np.radians(base_ang - 34.0 * v + rng.normal(0, 6.0, len(u)))
        L = np.interp(u, [0, 0.15, 0.6, 1.0], [0.30, 0.42, 0.46, 0.36]) * rng.uniform(0.75, 1.15, len(u))
        width_k = width * rng.uniform(0.8, 1.2, len(u))
        n_pts = 5
        for k in range(len(u)):
            ts = np.linspace(0, 1, n_pts)
            # A slight curve: the strand turns toward the brow's direction as it grows.
            a = ang[k] - np.radians(10.0) * ts * np.sign(ang[k] - np.radians(base_ang[k]) + 1e-9)
            stepx = np.cos(a) * L[k] / (n_pts - 1)
            stepz = np.sin(a) * L[k] / (n_pts - 1)
            px = rx[k] + np.concatenate([[0], np.cumsum(stepx[:-1])])
            pz = rz[k] + np.concatenate([[0], np.cumsum(stepz[:-1])])
            wx = e.centre[0] + e.sx * px * R
            wz = e.centre[2] + pz * R
            pts, tri, _ = cast_front(P, T, np.stack([wx, wz], 1), y_front)
            if (tri < 0).any():
                continue
            nrm = TN[tri]
            nrm = np.where((nrm[:, 1:2] > 0), -nrm, nrm)          # face the viewer (outward, toward -y)
            lift = R * (0.012 + 0.050 * ts ** 1.3) * (1.0 + 0.6 * (u[k] < 0.15))
            spine = pts + nrm * lift[:, None]
            d = np.gradient(spine, axis=0)
            side = np.cross(nrm, d)
            side /= np.linalg.norm(side, axis=1, keepdims=True)
            w = width_k[k] * R * (1 - 0.85 * ts)
            base = len(verts)
            for i in range(n_pts):
                verts.append(spine[i] - side[i] * w[i] * 0.5)
                verts.append(spine[i] + side[i] * w[i] * 0.5)
            for i in range(n_pts - 1):
                q = (base + 2 * i, base + 2 * i + 1, base + 2 * i + 3, base + 2 * i + 2)
                pq = [verts[j] for j in q]
                fn = np.cross(pq[1] - pq[0], pq[3] - pq[0])
                if np.dot(fn, nrm[i]) < 0:
                    q = tuple(reversed(q))
                faces.append(q)
    return np.array(verts), faces
