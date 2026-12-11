"""Small mesh-geometry tools in numpy (Claude Code, 12 Dec 2026): triangles, normals, ray casts, smoothing."""
import numpy as np


def triangles(faces):
    """Quads and triangles to triangles (quads split along their 0-2 diagonal); also each triangle's face index."""
    T, src = [], []
    for i, f in enumerate(faces):
        for k in range(1, len(f) - 1):
            T.append((f[0], f[k], f[k + 1]))
            src.append(i)
    return np.array(T, dtype=np.int64), np.array(src, dtype=np.int64)


def vertex_normals(V, T):
    """Area-weighted vertex normals of a triangle mesh (vertices without faces get zero)."""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    L = np.linalg.norm(N, axis=1, keepdims=True)
    return np.where(L > 0, N / np.where(L > 0, L, 1), 0.0)


def raycast(O, D, V, T, chunk=1500, eps=1e-9):
    """The first hit of each ray (origins O, directions D, both n x 3) on triangles T of V. Returns (points, triangle
    ids, distances, barycentrics (u, v) of corners 1 and 2); misses get triangle -1 and distance inf."""
    O = np.atleast_2d(O).astype(np.float64)
    D = np.atleast_2d(D).astype(np.float64)
    if len(D) == 1 and len(O) > 1:
        D = np.repeat(D, len(O), 0)
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    e1, e2 = B - A, C - A
    n = len(O)
    best_t = np.full(n, np.inf)
    best_i = np.full(n, -1, dtype=np.int64)
    best_u = np.zeros(n)
    best_v = np.zeros(n)
    for s in range(0, n, chunk):
        o = O[s:s + chunk, None, :]
        d = D[s:s + chunk, None, :]
        p = np.cross(d, e2[None])
        det = (e1[None] * p).sum(-1)
        ok = np.abs(det) > eps
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = o - A[None]
        u = (tv * p).sum(-1) * inv
        q = np.cross(tv, e1[None])
        v = (d * q).sum(-1) * inv
        t = (e2[None] * q).sum(-1) * inv
        hit = ok & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7) & (t > 1e-7)
        t = np.where(hit, t, np.inf)
        j = np.argmin(t, axis=1)
        r = np.arange(len(j))
        tt = t[r, j]
        good = np.isfinite(tt)
        best_t[s:s + chunk] = tt
        best_i[s:s + chunk] = np.where(good, j, -1)
        best_u[s:s + chunk] = u[r, j]
        best_v[s:s + chunk] = v[r, j]
    pts = O + D * np.where(np.isfinite(best_t), best_t, 0.0)[:, None]
    return pts, best_i, best_t, np.stack([best_u, best_v], 1)


def adjacency(n, faces):
    """Each vertex's neighbours (through face edges), as a list of arrays."""
    nb = [set() for _ in range(n)]
    for f in faces:
        k = len(f)
        for i in range(k):
            a, b = f[i], f[(i + 1) % k]
            nb[a].add(b)
            nb[b].add(a)
    return [np.fromiter(s, dtype=np.int64) for s in nb]


def smooth_values(x, nb, iterations=2, keep=0.5):
    """Average per-vertex values with their neighbours (keep = the vertex's own share each pass)."""
    x = np.asarray(x, dtype=np.float64).copy()
    for _ in range(iterations):
        avg = np.array([x[a].mean(0) if len(a) else x[i] for i, a in enumerate(nb)])
        x = keep * x + (1 - keep) * avg
    return x


def sstep(x, a, b):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)
