"""Signed-distance modelling for the player characters (Claude Code, 4 Dec 2026).

A part (a head, a hoodie, a hair style) is a list of shapes: ellipsoids, tapered capsules, rounded boxes, tori and
custom functions, each added (smooth union) or carved (smooth subtraction) with its own blend radius, the way a
sculptor blocks out soft forms. A signed distance is negative inside, positive outside. `mesh_part` samples a part
on a grid near its surface, builds a quad mesh with surface nets, then pulls every vertex onto the true surface.

Every added shape can name a bone: `skin_weights` blends a vertex's bones by how close each shape is, so joints
bend softly where shapes meet (a sleeve's elbow, a trouser's hip).

Only numpy: runs inside Blender's Python. Units are metres; z is up; the character faces -y.
"""
import math

import numpy as np


# ------------------------------------------------------------------ vectors

def norm(v, axis=-1):
    return np.sqrt(np.sum(v * v, axis=axis))


def v3(x, y, z):
    return np.array([x, y, z], dtype=np.float64)


def rotation(x=0.0, y=0.0, z=0.0):
    """Rotation matrix from Euler angles in degrees (applied x, then y, then z). Columns are the local axes."""
    rx, ry, rz = (math.radians(a) for a in (x, y, z))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return mz @ my @ mx


# ------------------------------------------------------------------ primitives (P is an (N, 3) array)

def sd_sphere(P, c, r):
    return norm(P - c) - r


def sd_ellipsoid(P, c, radii, R=None):
    """Inigo Quilez's bound for an ellipsoid: exact on the surface, smooth around it."""
    q = P - c
    if R is not None:
        q = q @ R
    radii = np.asarray(radii, dtype=np.float64)
    k0 = norm(q / radii)
    k1 = norm(q / (radii * radii))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-12)


def sd_capsule(P, a, b, ra, rb=None):
    """A capsule from a to b whose radius goes from ra to rb (a tapered capsule)."""
    rb = ra if rb is None else rb
    pa = P - a
    ba = b - a
    t = np.clip((pa @ ba) / max(float(ba @ ba), 1e-12), 0.0, 1.0)
    return norm(pa - t[:, None] * ba) - (ra + (rb - ra) * t)


def sd_box(P, c, half, R=None, rounding=0.0):
    q = P - c
    if R is not None:
        q = q @ R
    q = np.abs(q) - (np.asarray(half, dtype=np.float64) - rounding)
    outside = norm(np.maximum(q, 0.0))
    inside = np.minimum(np.max(q, axis=1), 0.0)
    return outside + inside - rounding


def sd_torus(P, c, major, minor, R=None):
    """A torus around the local z axis."""
    q = P - c
    if R is not None:
        q = q @ R
    xy = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - major
    return np.sqrt(xy * xy + q[:, 2] ** 2) - minor


def sd_plane(P, point, normal):
    n = np.asarray(normal, dtype=np.float64)
    n = n / np.linalg.norm(n)
    return (P - point) @ n


def sd_polyline(P, points, radii):
    """A chain of tapered capsules through points, with a radius at each point."""
    d = None
    for i in range(len(points) - 1):
        di = sd_capsule(P, np.asarray(points[i], float), np.asarray(points[i + 1], float), radii[i], radii[i + 1])
        d = di if d is None else np.minimum(d, di)
    return d


# ------------------------------------------------------------------ blends

def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


# ------------------------------------------------------------------ parts

class Shape:
    """One shape in a part: a distance function, how it combines, its blend radius and its bone."""

    def __init__(self, fn, op="add", k=0.0, bone=None, weight=1.0):
        self.fn, self.op, self.k, self.bone, self.weight = fn, op, k, bone, weight


class Part:
    """A list of shapes combined in order. 'add' = smooth union, 'cut' = smooth subtraction,
    'keep' = smooth intersection (keep only what is inside the shape)."""

    def __init__(self, name):
        self.name = name
        self.shapes = []

    def add(self, fn, k=0.0, bone=None, weight=1.0):
        self.shapes.append(Shape(fn, "add", k, bone, weight))
        return self

    def cut(self, fn, k=0.0):
        self.shapes.append(Shape(fn, "cut", k))
        return self

    def keep(self, fn, k=0.0):
        self.shapes.append(Shape(fn, "keep", k))
        return self

    def __call__(self, P):
        d = np.full(len(P), 1e3)
        for s in self.shapes:
            v = s.fn(P)
            if s.op == "add":
                d = smin(d, v, s.k)
            elif s.op == "cut":
                d = smax(d, -v, s.k)
            else:
                d = smax(d, v, s.k)
        return d


def offset(part, amount):
    """The part grown (positive) or shrunk (negative) by an amount: a shell's outer surface."""
    return lambda P: part(P) - amount


# ------------------------------------------------------------------ meshing

def _evaluate(fn, P, chunk=400000):
    out = np.empty(len(P), dtype=np.float64)
    for i in range(0, len(P), chunk):
        out[i:i + chunk] = fn(P[i:i + chunk])
    return out


def sample_grid(fn, lo, hi, step, coarse=4):
    """Distances on a grid over the box lo..hi. Only points near the surface (found on a coarser grid) are
    evaluated exactly; the rest keep the coarse value, whose sign is right and which has no surface nearby."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.maximum(np.ceil((hi - lo) / step).astype(int) + 1, 2)
    cs = step * coarse
    nc = np.maximum(np.ceil((hi - lo) / cs).astype(int) + 2, 2)
    gc = np.stack(np.meshgrid(*[lo[i] + cs * np.arange(nc[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
    dc = _evaluate(fn, gc).reshape(tuple(nc))
    idx = [np.minimum(np.round(np.arange(n[i]) * step / cs).astype(int), nc[i] - 1) for i in range(3)]
    D = dc[np.ix_(idx[0], idx[1], idx[2])].copy()
    near = np.abs(D) < cs * 1.9
    pts = np.argwhere(near)
    if len(pts):
        P = lo + pts * step
        D[near] = _evaluate(fn, P)
    return D, lo, step


_CORNERS = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1], [1, 1, 1]])
_EDGES = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def surface_nets(D, lo, step):
    """Quad mesh of the zero surface of a sampled distance grid (naive surface nets)."""
    nx, ny, nz = D.shape
    c = [D[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k] for i, j, k in _CORNERS]
    inside = [ci < 0 for ci in c]
    any_in = np.logical_or.reduce(inside)
    all_in = np.logical_and.reduce(inside)
    active = any_in & ~all_in
    cells = np.argwhere(active)
    if len(cells) == 0:
        return np.zeros((0, 3)), np.zeros((0, 4), dtype=np.int64)
    vals = np.stack([ci[active] for ci in c], 1)
    acc = np.zeros((len(cells), 3))
    cnt = np.zeros(len(cells))
    for a, b in _EDGES:
        da, db = vals[:, a], vals[:, b]
        cross = (da < 0) != (db < 0)
        t = np.where(cross, da / np.where(cross, da - db, 1.0), 0.0)
        pa, pb = _CORNERS[a], _CORNERS[b]
        acc += cross[:, None] * (pa + t[:, None] * (pb - pa))
        cnt += cross
    verts = lo + (cells + acc / np.maximum(cnt, 1)[:, None]) * step

    index = -np.ones((nx - 1, ny - 1, nz - 1), dtype=np.int64)
    index[tuple(cells.T)] = np.arange(len(cells))
    faces = []
    neg = D < 0
    # An edge with a sign change along an axis gets a quad from the four cells around it.
    for axis in range(3):
        s0 = [slice(None)] * 3
        s1 = [slice(None)] * 3
        s0[axis] = slice(0, -1)
        s1[axis] = slice(1, None)
        change = neg[tuple(s0)] != neg[tuple(s1)]
        e = np.argwhere(change)
        u, w = [a for a in range(3) if a != axis]
        ok = (e[:, u] >= 1) & (e[:, w] >= 1) & (e[:, u] < D.shape[u] - 1) & (e[:, w] < D.shape[w] - 1)
        e = e[ok]
        if len(e) == 0:
            continue
        flip = neg[tuple(e.T)]
        quad = []
        for du, dw in [(-1, -1), (0, -1), (0, 0), (-1, 0)]:
            cidx = e.copy()
            cidx[:, u] += du
            cidx[:, w] += dw
            quad.append(index[tuple(cidx.T)])
        quad = np.stack(quad, 1)
        if axis == 1:
            flip = ~flip
        quad[flip] = quad[flip][:, ::-1]
        faces.append(quad)
    faces = np.concatenate(faces) if faces else np.zeros((0, 4), dtype=np.int64)
    faces = faces[(faces >= 0).all(1)][:, ::-1]   # wound so normals face outward
    return verts, np.ascontiguousarray(faces)


def gradient(fn, P, h=1e-4):
    g = np.zeros_like(P)
    for i in range(3):
        e = np.zeros(3)
        e[i] = h
        g[:, i] = (fn(P + e) - fn(P - e)) / (2 * h)
    return g


def project(fn, P, iterations=3, max_step=0.0015):
    """Pulls points onto the zero surface along the distance gradient. Each move is capped (the mesher's points
    are already within a grid step of the surface), so a part whose distance isn't exact can't fling them away."""
    for _ in range(iterations):
        d = fn(P)
        g = gradient(fn, P)
        gl = np.maximum(norm(g), 1e-9)
        move = (d / (gl * gl))[:, None] * g
        length = norm(move)
        move *= (np.minimum(length, max_step) / np.maximum(length, 1e-12))[:, None]
        P = P - move
    return P


def mesh_part(fn, lo, hi, step):
    D, lo, step = sample_grid(fn, lo, hi, step)
    verts, faces = surface_nets(D, lo, step)
    if len(verts):
        verts = project(fn, verts)
    return verts, faces


# ------------------------------------------------------------------ skinning

def skin_weights(part, P, spread=0.012, max_bones=4):
    """Per-vertex bone weights from the part's added shapes: the closer a shape, the more its bone counts.
    Returns (bone names, (N, B) weights) with each row summing to 1 and at most max_bones non-zero."""
    bones = sorted({s.bone for s in part.shapes if s.op == "add" and s.bone})
    if not bones:
        return [], np.zeros((len(P), 0))
    col = {b: i for i, b in enumerate(bones)}
    best = np.full((len(P), len(bones)), np.inf)
    for s in part.shapes:
        if s.op != "add" or not s.bone:
            continue
        d = s.fn(P)
        i = col[s.bone]
        best[:, i] = np.minimum(best[:, i], np.maximum(d, 0.0) / max(s.weight, 1e-6))
    W = np.exp(-(best - best.min(1, keepdims=True)) / spread)
    if len(bones) > max_bones:
        cutoff = -np.sort(-W, axis=1)[:, max_bones - 1:max_bones]
        W[W < cutoff] = 0.0
    W /= W.sum(1, keepdims=True)
    return bones, W
