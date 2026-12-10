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


def march_out(f, A, D, t_max=0.6, min_step=0.001):
    """For start points A inside the field, the first surface point along unit directions D. Steps by the distance
    to the surface but at least min_step (so rays grazing a nearby surface can't stall), then bisects the step that
    crossed it."""
    A = np.asarray(A, dtype=np.float64)
    D = unit(D)
    n = len(A)
    t = np.zeros(n)
    prev = np.zeros(n)
    done = np.zeros(n, dtype=bool)
    for _ in range(2000):
        d = f(A + t[:, None] * D)
        crossed = (d >= 0) & ~done
        done |= crossed | (t >= t_max)
        if done.all():
            break
        step = np.maximum(-d * 0.9, min_step)
        prev = np.where(done, prev, t)
        t = np.where(done, t, np.minimum(t + step, t_max))
    lo, hi = prev, t
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        inside = f(A + mid[:, None] * D) < 0
        lo = np.where(inside, mid, lo)
        hi = np.where(inside, hi, mid)
    return A + hi[:, None] * D


# ------------------------------------------------------------------ small meshes from fields

def surface_nets(f, lo, hi, step, chunk=2_000_000):
    """A closed mesh of a field inside the box lo..hi (hair, beards, small parts): surface nets on a grid of the
    given step, fully vectorised. Returns (verts, quads), quads facing out."""
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    n = np.maximum(np.ceil((hi - lo) / step).astype(int) + 1, 2)
    axes = [lo[i] + step * np.arange(n[i]) for i in range(3)]
    G = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    d = np.empty(len(G))
    for i in range(0, len(G), chunk):
        d[i:i + chunk] = f(G[i:i + chunk])
    d = d.reshape(n)
    s = d < 0
    nx, ny, nz = n
    # Cells (between grid points) whose corners don't all agree get a vertex.
    c = [s[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    anyin = np.logical_or.reduce(c)
    allin = np.logical_and.reduce(c)
    active = anyin & ~allin
    cell_id = -np.ones(active.shape, dtype=np.int64)
    cells = np.argwhere(active)
    cell_id[tuple(cells.T)] = np.arange(len(cells))
    # Vertex = mean of the crossings on the cell's 12 edges.
    acc = np.zeros((len(cells), 3))
    cnt = np.zeros(len(cells))
    ci, cj, ck = cells.T
    corners = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
    for a_, b_ in edges:
        A = corners[a_]
        B = corners[b_]
        da = d[ci + A[0], cj + A[1], ck + A[2]]
        db = d[ci + B[0], cj + B[1], ck + B[2]]
        cross = (da < 0) != (db < 0)
        t = np.clip(da / np.where(da == db, 1e-12, da - db), 0.0, 1.0)
        pa = np.stack([ci + A[0], cj + A[1], ck + A[2]], 1).astype(np.float64)
        pb = np.stack([ci + B[0], cj + B[1], ck + B[2]], 1).astype(np.float64)
        p = pa + (pb - pa) * t[:, None]
        acc[cross] += p[cross]
        cnt[cross] += 1
    verts = lo + step * (acc / np.maximum(cnt, 1)[:, None])
    # A quad for each grid edge whose two ends differ, joining the four cells around that edge.
    quads = []
    for axis in range(3):
        o1, o2 = [x for x in range(3) if x != axis]
        sl_a = [slice(None)] * 3
        sl_b = [slice(None)] * 3
        sl_a[axis] = slice(0, n[axis] - 1)
        sl_b[axis] = slice(1, n[axis])
        ea = s[tuple(sl_a)]
        eb = s[tuple(sl_b)]
        crossing = ea != eb
        # Edges on the box's outer faces have fewer than four cells around them; skip those.
        crossing_idx = np.argwhere(crossing)
        g = crossing_idx
        ok = (g[:, o1] >= 1) & (g[:, o1] <= n[o1] - 2) & (g[:, o2] >= 1) & (g[:, o2] <= n[o2] - 2)
        g = g[ok]
        inside_first = ea[tuple(g.T)]
        def cell(d1, d2):
            q = g.copy()
            q[:, o1] -= d1
            q[:, o2] -= d2
            return cell_id[q[:, 0], q[:, 1], q[:, 2]]
        quad = np.stack([cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)], 1)
        # The quad as built faces +axis for x and z, -axis for y; it must face from inside to outside.
        flip = ~inside_first if axis != 1 else inside_first
        quad[flip] = quad[flip][:, ::-1]
        quad = quad[(quad >= 0).all(1)]
        quads.append(quad)
    return verts, np.concatenate(quads) if quads else np.zeros((0, 4), dtype=np.int64)
