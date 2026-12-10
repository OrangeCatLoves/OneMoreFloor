"""Signed distance fields: the smooth shapes the mannequins are wrapped onto (Claude Code, 10 Dec 2026).

A field maps points (an (n, 3) numpy array) to signed distances: negative inside, positive outside. Shapes are
blended with smooth minimum/maximum so muscles and limbs flow into each other. The mesh builder only needs two
operations on a field: march a ray from inside out to the surface, and pull a point onto the nearest surface.

Coordinates are Blender's: metres, z up, the character faces -y, its left is +x.
"""
import math

import numpy as np


def v3(x, y, z):
    return np.array([x, y, z], dtype=np.float64)


def norm(a):
    return np.sqrt(np.sum(a * a, axis=-1))


def unit(a):
    a = np.asarray(a, dtype=np.float64)
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    return a / np.maximum(n, 1e-12)


def rot(rx=0.0, ry=0.0, rz=0.0):
    """Rotation matrix from Euler angles in degrees (applied x, then y, then z)."""
    a, b, c = (math.radians(t) for t in (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


def basis_from(direction, up=(0.0, 0.0, 1.0)):
    """A rotation whose local x axis points along `direction`."""
    x = unit(direction)
    u = np.asarray(up, dtype=np.float64)
    if abs(float(x @ u)) > 0.95:
        u = np.array([0.0, 1.0, 0.0])
    y = unit(np.cross(u, x))
    z = np.cross(x, y)
    return np.stack([x, y, z], axis=1)


# ------------------------------------------------------------------ primitives

def sd_sphere(P, c, r):
    return norm(P - c) - r


def sd_ellipsoid(P, c, radii, R=None):
    """Ellipsoid (a close bound, exact on the axes). R rotates the ellipsoid: its columns are the local axes."""
    Q = P - c
    if R is not None:
        Q = Q @ R
    r = np.asarray(radii, dtype=np.float64)
    k0 = norm(Q / r)
    k1 = norm(Q / (r * r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-12)


def sd_capsule(P, a, b, ra, rb=None):
    """A capsule from a to b whose radius goes from ra to rb (a round cone; exact enough for gentle tapers)."""
    rb = ra if rb is None else rb
    ba = b - a
    pa = P - a
    h = np.clip((pa @ ba) / float(ba @ ba), 0.0, 1.0)
    return norm(pa - h[:, None] * ba) - (ra + (rb - ra) * h)


def sd_box(P, c, half, R=None, rounding=0.0):
    Q = P - c
    if R is not None:
        Q = Q @ R
    q = np.abs(Q) - (np.asarray(half, dtype=np.float64) - rounding)
    return norm(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=1), 0.0) - rounding


def sd_plane(P, point, normal):
    return (P - point) @ unit(normal)


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


class Field:
    """Shapes combined in order: add = smooth union, cut = smooth subtraction, keep = smooth intersection."""

    def __init__(self, name=""):
        self.name = name
        self.ops = []

    def add(self, fn, k=0.0):
        self.ops.append(("add", fn, k))
        return self

    def cut(self, fn, k=0.0):
        self.ops.append(("cut", fn, k))
        return self

    def keep(self, fn, k=0.0):
        self.ops.append(("keep", fn, k))
        return self

    def __call__(self, P):
        P = np.atleast_2d(P)
        d = np.full(len(P), 1e3)
        for op, fn, k in self.ops:
            v = fn(P)
            if op == "add":
                d = smin(d, v, k)
            elif op == "cut":
                d = smax(d, -v, k)
            else:
                d = smax(d, v, k)
        return d


def union(fields, k):
    f = Field("+".join(x.name for x in fields))
    for x in fields:
        f.add(x, k)
    return f


# ------------------------------------------------------------------ surface queries

def gradient(f, P, h=2e-4):
    g = np.empty_like(P)
    for i in range(3):
        e = np.zeros(3)
        e[i] = h
        g[:, i] = (f(P + e) - f(P - e)) / (2.0 * h)
    return g


def project(f, P, iters=8, max_step=0.006):
    """Pull points onto the field's surface along its gradient (each step capped, so they can't jump across)."""
    P = np.array(P, dtype=np.float64)
    for _ in range(iters):
        d = f(P)
        n = unit(gradient(f, P))
        P -= np.clip(d, -max_step, max_step)[:, None] * n
    return P


def march_out(f, A, D, t_max=0.6):
    """For start points A inside the field, the surface point along unit directions D."""
    A = np.asarray(A, dtype=np.float64)
    D = unit(D)
    t = np.zeros(len(A))
    for _ in range(200):
        d = f(A + t[:, None] * D)
        if np.all(d >= -2e-5):
            break
        t = np.minimum(t + np.where(d < 0, np.maximum(-d * 0.9, 2e-4), 0.0), t_max)
    # Two Newton steps along the ray to land on the surface.
    for _ in range(2):
        Q = A + t[:, None] * D
        d = f(Q)
        g = np.sum(gradient(f, Q) * D, axis=1)
        t = np.clip(t - d / np.where(np.abs(g) < 0.2, np.sign(g + 1e-9) * 0.2, g), 0.0, t_max)
    return A + t[:, None] * D


# ------------------------------------------------------------------ small meshes from fields

def surface_nets(f, lo, hi, step):
    """A closed mesh of a small field (ears, pets): surface nets on a dense grid. Returns (verts, quads)."""
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    n = np.maximum(np.ceil((hi - lo) / step).astype(int) + 1, 2)
    xs, ys, zs = (lo[i] + step * np.arange(n[i]) for i in range(3))
    G = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), axis=-1).reshape(-1, 3)
    d = f(G).reshape(n)
    inside = d < 0
    # Cells with a sign change get one vertex: the average of the edge crossings.
    cell = np.zeros(tuple(n - 1), dtype=bool)
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    any_in = np.zeros(tuple(n - 1), dtype=bool)
    all_in = np.ones(tuple(n - 1), dtype=bool)
    for (i, j, k) in corners:
        s = inside[i:n[0] - 1 + i, j:n[1] - 1 + j, k:n[2] - 1 + k]
        any_in |= s
        all_in &= s
    cell = any_in & ~all_in
    idx = -np.ones(tuple(n - 1), dtype=np.int64)
    cells = np.argwhere(cell)
    idx[tuple(cells.T)] = np.arange(len(cells))
    acc = np.zeros((len(cells), 3))
    cnt = np.zeros(len(cells))
    edges = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
    ci, cj, ck = cells.T
    for a, b in edges:
        da = d[ci + a[0], cj + a[1], ck + a[2]]
        db = d[ci + b[0], cj + b[1], ck + b[2]]
        cross = (da < 0) != (db < 0)
        t = np.clip(da / np.where(da - db == 0, 1e-12, da - db), 0, 1)
        pa = lo + step * np.stack([ci + a[0], cj + a[1], ck + a[2]], 1)
        pb = lo + step * np.stack([ci + b[0], cj + b[1], ck + b[2]], 1)
        p = pa + (pb - pa) * t[:, None]
        acc[cross] += p[cross]
        cnt[cross] += 1
    verts = acc / np.maximum(cnt, 1)[:, None]
    quads = []
    # A quad for every grid edge whose ends differ in sign, joining the 4 cells around it.
    for axis in range(3):
        o1, o2 = [a for a in range(3) if a != axis]
        sl = [slice(1, n[a] - 1) if a != axis else slice(0, n[a] - 1) for a in range(3)]
        A = inside[tuple(sl)]
        sl2 = list(sl)
        sl2[axis] = slice(1, n[axis])
        B = inside[tuple(sl2)]
        crossing = A != B
        pts = np.argwhere(crossing)
        for p in pts:
            g = [p[0] + (1 if 0 != axis else 0), p[1] + (1 if 1 != axis else 0), p[2] + (1 if 2 != axis else 0)]
            g[axis] = p[axis]
            def c(d1, d2):
                q = list(g)
                q[o1] -= d1
                q[o2] -= d2
                return idx[q[0], q[1], q[2]]
            quad = [c(1, 1), c(0, 1), c(0, 0), c(1, 0)]
            if min(quad) < 0:
                continue
            if A[tuple(p)]:
                quad = quad[::-1]
            quads.append(quad)
    return verts, np.array(quads, dtype=np.int64).reshape(-1, 4)
