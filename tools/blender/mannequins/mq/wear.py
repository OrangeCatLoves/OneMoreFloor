"""Clothes, scarves and hats for the five MakeHuman bodies (Claude Code, 12 Dec 2026; the item list is the owner's,
10 Dec 2026: beanie, cap, bucket hat; chunky wrap, striped scarf with fringe, bandana; tee, sweater, button-up;
jeans, cargo pants, knee shorts).

One mesh per item fits all five bodies. The bodies share MakeHuman's topology, so each item is laid out once, on the
reference body (Athletic): which skin it covers, where its edges and seams run, how loose it is. Every body then gets
the same vertices in the same order, placed over its own skin, and Unity gets the Athletic shape plus a blendshape
per other body.

- Clothes are cut from the skin along smooth edges (`clip`), so a garment vertex sits over the same skin on every
  body and takes that skin's weights. Each body's copy is then pushed out by the ease, smoothed into an envelope that
  bridges the skin's hollows (navel, spine, between the buttocks), draped (a shirt falls from the chest, trouser legs
  fall from the knee), kept clear of the skin and the shoes, and given a hem that folds back to the skin, so its
  edges have thickness and you never see inside. Seams split the faces where the UV mapping changes, as on real
  clothes (the armholes; the centre seams of trousers). Pockets and plackets are raised patches cut from the garment
  the same way. Skin well inside a garment isn't drawn while it's worn (`hidden`).
- Scarves are swept around each body's neck, measured by rays from its neck's axis, and their ends hang down its
  chest, clear of any shirt.
- Hats are shells over each body's scalp, measured by rays from inside the skull on a fixed grid, rigid on the Head
  bone. Each hat has its own cut of each body's hairstyle with the hair under the hat removed (see hat_rim and
  groom.build_hair's `hat`), so hair never pokes through.

Coordinates: metres, z up, the character faces -y, its left is +x. Rest = the T-pose the bodies are exported in.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq import geo, groom, mh

TAU = 2 * math.pi
unit = groom.unit
sstep = geo.sstep

# Every item is laid out on this body first; the others reuse the layout, so all five have the same vertices.
REFERENCE = "Athletic"
_REF = {}


def on_reference(key, body, make):
    if key not in _REF:
        if body.name != REFERENCE:
            raise RuntimeError(f"{key}: build {REFERENCE} first (the items are laid out on it)")
        _REF[key] = make()
    return _REF[key]


def reset():
    _REF.clear()


class Piece:
    """One mesh of an item on one body: verts, faces, per-face-corner UVs (the reference body's), the body vertex
    each vertex sits over (Unity's fit check measures against it), and its skin weights (n x bones)."""

    def __init__(self, name, verts, faces, corner_uv, src, weights):
        self.name = name
        self.verts = np.asarray(verts, dtype=np.float64)
        self.faces = [tuple(int(i) for i in f) for f in faces]
        self.corner_uv = corner_uv
        self.src = np.asarray(src, dtype=np.int64)
        self.weights = np.asarray(weights, dtype=np.float64)


# ------------------------------------------------------------------ the body

def _part(bone):
    if bone in ("Hips", "Spine", "Chest", "UpperChest"):
        return "torso"
    if bone in ("Neck", "Head"):
        return bone.lower()
    for key, part in (("Shoulder", "shoulder"), ("UpperArm", "arm"), ("LowerArm", "arm"), ("UpperLeg", "leg"),
                      ("LowerLeg", "leg"), ("Foot", "foot"), ("Toes", "foot")):
        if bone.endswith(key):
            return part
    return "hand"


CHAINS = {"arm": ("UpperArm", "LowerArm", "Hand"), "leg": ("UpperLeg", "LowerLeg", "Foot")}


def chain_u(P, J):
    """Position along a chain of joints J for points P: i + t on segment i (the nearest), extended past both ends."""
    best = np.full(len(P), np.inf)
    u = np.zeros(len(P))
    m = len(J) - 1
    for i in range(m):
        a, ab = J[i], J[i + 1] - J[i]
        t = (P - a) @ ab / (ab @ ab)
        d = np.linalg.norm(P - (a + np.clip(t, 0, 1)[:, None] * ab), axis=1)
        tt = np.clip(t, -np.inf if i == 0 else 0.0, np.inf if i == m - 1 else 1.0)
        better = d < best - 1e-12
        u = np.where(better, i + tt, u)
        best = np.minimum(best, d)
    return u


def chain_point(P, J):
    """For points P: the arc length along the chain J, the nearest point on it and the chain's direction there."""
    best = np.full(len(P), np.inf)
    s = np.zeros(len(P))
    A = np.zeros_like(P)
    D = np.zeros_like(P)
    acc = 0.0
    m = len(J) - 1
    for i in range(m):
        a, ab = J[i], J[i + 1] - J[i]
        L = float(np.linalg.norm(ab))
        t = (P - a) @ ab / (L * L)
        tc = np.clip(t, -np.inf if i == 0 else 0.0, np.inf if i == m - 1 else 1.0)
        q = a + tc[:, None] * ab
        d = np.linalg.norm(P - (a + np.clip(t, 0, 1)[:, None] * ab), axis=1)
        better = d < best - 1e-12
        s = np.where(better, acc + tc * L, s)
        A = np.where(better[:, None], q, A)
        D = np.where(better[:, None], ab / L, D)
        best = np.minimum(best, d)
        acc += L
    return s, A, D


class Body:
    """One body at rest, ready for gear: skin positions and normals, part labels, limb coordinates, landmarks, and
    distance and ray queries against its skin (and its shoes)."""

    def __init__(self, hr, bones, W, faces, shoes=None):
        self.name = hr.name
        self.hr = hr
        self.P = np.asarray(hr.P[:mh.NB], dtype=np.float64)
        self.n = len(self.P)
        self.faces = [tuple(int(i) for i in f) for f in faces]
        T, _ = geo.triangles(self.faces)
        self.N = geo.vertex_normals(self.P, T)
        self.bones = bones
        self.B = {b.name: b for b in bones}
        self.bone_names = [b.name for b in bones]
        self.W = np.asarray(W[:mh.NB], dtype=np.float64)
        parts = sorted({_part(b) for b in self.bone_names})
        S = np.zeros((self.n, len(parts)))
        for j, bn in enumerate(self.bone_names):
            S[:, parts.index(_part(bn))] += self.W[:, j]
        self.part = np.array(parts)[S.argmax(1)]

        def leg(side):
            return sum(self.W[:, self.bone_names.index(f"{side}{k}")] for k in ("UpperLeg", "LowerLeg", "Foot", "Toes"))
        self.leg_side = np.where(leg("Left") > 0.5, 1, np.where(leg("Right") > 0.5, -1, 0))
        self.hips = 0.5 * (self.B["LeftUpperLeg"].head + self.B["RightUpperLeg"].head)
        self.u = {k: self._chain_u(k) for k in CHAINS}
        self.shoes = shoes
        self._trees = {}

    def joints(self, side, chain):
        J = [self.B[f"{side}{b}"].head for b in CHAINS[chain]]
        return J

    def seg(self, chain, i=0):
        J = self.joints("Left", chain)
        return float(np.linalg.norm(J[i + 1] - J[i]))

    def _chain_u(self, chain):
        u = np.zeros(self.n)
        for side, sx in (("Left", 1), ("Right", -1)):
            mine = self.P[:, 0] * sx >= 0
            u[mine] = chain_u(self.P[mine], self.joints(side, chain))
        return u

    def tree(self, key=0):
        """A BVH of the skin and the shoes; key +1 / -1 leaves out the other leg (thighs that touch at rest would
        otherwise push one trouser leg into the other)."""
        if key not in self._trees:
            from mathutils.bvhtree import BVHTree
            F = self.faces if key == 0 else [f for f in self.faces if not (self.leg_side[list(f)] == -key).all()]
            V = [tuple(p) for p in self.P]
            F = [tuple(f) for f in F]
            if self.shoes is not None:
                sv, sf = self.shoes
                base = len(V)
                V += [tuple(p) for p in sv]
                F += [tuple(int(i) + base for i in f) for f in sf]
            self._trees[key] = BVHTree.FromPolygons(V, F)
        return self._trees[key]

    def nearest(self, V, keys=None):
        """Signed distance from the skin and shoes (> 0 outside) and the surface's normal there, for points V."""
        from mathutils import Vector
        V = np.asarray(V, dtype=np.float64)
        keys = np.zeros(len(V), dtype=np.int64) if keys is None else np.asarray(keys)
        d = np.ones(len(V))
        n = np.zeros((len(V), 3))
        for key in np.unique(keys):
            tree = self.tree(int(key))
            for i in np.nonzero(keys == key)[0]:
                loc, nrm, _, dist = tree.find_nearest(Vector(V[i]))
                if loc is None:
                    continue
                nv = np.array(nrm)
                d[i] = dist if np.dot(V[i] - np.array(loc), nv) >= 0 else -dist
                n[i] = nv
        return d, n

    def cast(self, O, D, key=0):
        """Where rays from O along D first meet the skin (nan where they miss), the face normals there, and the
        body vertex nearest each hit."""
        from mathutils import Vector
        tree = self.tree(key)
        O = np.broadcast_to(np.asarray(O, dtype=np.float64), np.shape(D))
        H = np.full(np.shape(D), np.nan)
        Nn = np.full(np.shape(D), np.nan)
        for i in range(len(D)):
            hit = tree.ray_cast(Vector(O[i]), Vector(D[i]))
            if hit[0] is not None:
                H[i] = np.array(hit[0])
                Nn[i] = np.array(hit[1])
        return H, Nn

    def nearest_vertex(self, V, parts=None):
        """The body vertex nearest each point (among those with the given part labels)."""
        from mathutils.kdtree import KDTree
        cand = np.arange(self.n) if parts is None else np.nonzero(np.isin(self.part, parts))[0]
        kd = KDTree(len(cand))
        for i, c in enumerate(cand):
            kd.insert(self.P[c], i)
        kd.balance()
        return np.array([cand[kd.find(v)[1]] for v in np.asarray(V)], dtype=np.int64)


# ------------------------------------------------------------------ layouts: vertices as blends of other vertices

def compact(idx, w, k=8):
    """Rows of (index, weight) with duplicate indices merged, the k largest kept, renormalised."""
    n = len(idx)
    oi = np.zeros((n, k), dtype=np.int64)
    ow = np.zeros((n, k))
    width = 1
    for r in range(n):
        acc = {}
        for i, x in zip(idx[r], w[r]):
            if x > 1e-12:
                acc[int(i)] = acc.get(int(i), 0.0) + float(x)
        items = sorted(acc.items(), key=lambda kv: -kv[1])[:k]
        s = sum(x for _, x in items)
        for j, (i, x) in enumerate(items):
            oi[r, j] = i
            ow[r, j] = x / s
        oi[r, len(items):] = items[0][0]
        width = max(width, len(items))
    return oi[:, :width], ow[:, :width]


class Layout:
    """Vertices as fixed blends of another mesh's vertices (the body's, or a garment's): idx and w (n x k), each row
    summing to 1; and faces over them. A layout is the same on every body; `at` places it on one."""

    def __init__(self, idx, w, faces):
        self.idx = np.asarray(idx, dtype=np.int64)
        self.w = np.asarray(w, dtype=np.float64)
        self.faces = [tuple(int(i) for i in f) for f in faces]

    def __len__(self):
        return len(self.idx)

    def at(self, X):
        """Per-vertex values X of the mesh blended (positions, normals, weights, fields) at these vertices."""
        X = np.asarray(X)
        return np.einsum("nk,nk...->n...", self.w, X[self.idx])

    def main(self):
        """Each vertex's largest source."""
        return self.idx[np.arange(len(self.idx)), self.w.argmax(1)]

    def over(self, outer):
        """These vertices (a layout over `outer`'s vertices) as blends of outer's own source."""
        k1, k2 = self.idx.shape[1], outer.idx.shape[1]
        idx = outer.idx[self.idx].reshape(len(self), k1 * k2)
        w = (self.w[:, :, None] * outer.w[self.idx]).reshape(len(self), k1 * k2)
        return Layout(*compact(idx, w), self.faces)

    @staticmethod
    def identity(n, faces):
        return Layout(np.arange(n)[:, None], np.ones((n, 1)), faces)


def clip(L, g, both=False):
    """L's faces cut along g = 0 (g per vertex of L): the part where g > 0; or, with both, every face split into its
    two sides (also returns each face's side, +1 or -1). A cut edge's new vertex is shared by the faces on both
    sides, so the halves stay joined. Polygons of more than four corners become triangle fans."""
    g = np.asarray(g, dtype=np.float64)
    g = np.where(np.abs(g) < 1e-9, 1e-9, g)
    rows, key_id, out, sides = [], {}, [], []

    def vid(key, p, q, t):
        if key not in key_id:
            key_id[key] = len(rows)
            rows.append((p, q, t))
        return key_id[key]

    for f in L.faces:
        for s in ((1.0, -1.0) if both else (1.0,)):
            poly = []
            n = len(f)
            for i in range(n):
                a, b = f[i], f[(i + 1) % n]
                if s * g[a] > 0:
                    poly.append(vid(("v", a), a, a, 0.0))
                if (g[a] > 0) != (g[b] > 0):
                    p, q = min(a, b), max(a, b)
                    poly.append(vid(("e", p, q), p, q, float(g[p] / (g[p] - g[q]))))
            if len(poly) < 3:
                continue
            tris = [tuple(poly)] if len(poly) <= 4 else [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)]
            out.extend(tris)
            sides.extend([s] * len(tris))
    p = np.array([r[0] for r in rows], dtype=np.int64)
    q = np.array([r[1] for r in rows], dtype=np.int64)
    t = np.array([r[2] for r in rows])
    idx = np.concatenate([L.idx[p], L.idx[q]], 1)
    w = np.concatenate([L.w[p] * (1 - t)[:, None], L.w[q] * t[:, None]], 1)
    new = Layout(*compact(idx, w), out)
    return (new, np.array(sides)) if both else new


# ------------------------------------------------------------------ mesh helpers

def edge_list(faces):
    """Each undirected edge once, and how many faces use it."""
    count = {}
    for f in faces:
        for i in range(len(f)):
            a, c = f[i], f[(i + 1) % len(f)]
            key = (min(a, c), max(a, c))
            count[key] = count.get(key, 0) + 1
    return count


def boundary_edges(faces):
    """Directed edges used by one face only (in that face's winding)."""
    count = edge_list(faces)
    out = []
    for f in faces:
        for i in range(len(f)):
            a, c = f[i], f[(i + 1) % len(f)]
            if count[(min(a, c), max(a, c))] == 1:
                out.append((a, c))
    return out


def neighbours(n, faces):
    I, J = [], []
    for (a, c) in edge_list(faces):
        I += [a, c]
        J += [c, a]
    I, J = np.array(I, dtype=np.int64), np.array(J, dtype=np.int64)
    return I, J, np.bincount(I, minlength=n)


def smooth(V, nbr, fixed, rounds, lam=0.5):
    I, J, deg = nbr
    V = V.copy()
    for _ in range(rounds):
        S = np.stack([np.bincount(I, weights=V[J, c], minlength=len(V)) for c in range(3)], 1)
        avg = S / np.maximum(deg, 1)[:, None]
        V = np.where(fixed[:, None], V, V + lam * (avg - V))
    return V


def mesh_normals(V, faces):
    T, _ = geo.triangles(faces)
    return geo.vertex_normals(V, T)


def keep_clear(b, V, clear, keys=None, iters=3):
    """Push points out until each sits at least `clear` outside the skin (and shoes)."""
    V = V.copy()
    clear = np.broadcast_to(np.asarray(clear, dtype=np.float64), (len(V),))
    for _ in range(iters):
        d, n = b.nearest(V, keys)
        bad = d < clear
        if not bad.any():
            break
        V[bad] += n[bad] * (clear[bad] - d[bad])[:, None]
    return V


def face_corner_uvs(faces, uv, wrap_u=None):
    """Per-face-corner UVs from per-vertex UVs. A face across the wrap seam (u jumps by more than half of wrap_u, one
    value or one per face) gets its small u values moved up by wrap_u."""
    out = []
    for fi, f in enumerate(faces):
        c = [list(uv[i]) for i in f]
        if wrap_u is not None:
            w = float(wrap_u[fi]) if np.ndim(wrap_u) else float(wrap_u)
            us = [q[0] for q in c]
            if w > 0 and max(us) - min(us) > w * 0.5:
                for q in c:
                    if q[0] < w * 0.5:
                        q[0] += w
        out.append([tuple(q) for q in c])
    return out


def orient_out(V, faces, centre):
    """Flip faces whose normal points toward `centre` (open sheets around a point)."""
    out = []
    for f in faces:
        p = V[list(f)]
        nrm = np.cross(p[1] - p[0], p[-1] - p[0])
        out.append(f if nrm @ (p.mean(0) - centre) >= 0 else tuple(reversed(f)))
    return out


def thicken(V, F, uv, src, t):
    """An open sheet as a closed slab: a copy `t` back along the vertex normals, faces reversed, edges joined."""
    n = mesh_normals(V, F)
    m = len(V)
    V2 = np.vstack([V, V - n * t])
    F2 = list(F) + [tuple(i + m for i in reversed(f)) for f in F]
    F2 += [(b, a, a + m, b + m) for a, b in boundary_edges(F)]
    return V2, F2, np.vstack([uv, uv]), np.concatenate([src, src])


def merge(parts):
    V, F = [], []
    for v, f in parts:
        base = len(V)
        V.extend(list(v))
        F.extend([tuple(i + base for i in q) for q in f])
    return np.array(V), F


def disc(centre, normal, r, h, seg=12):
    """A small closed cylinder (a button, a rivet) with a slightly domed top."""
    n = unit(normal)
    a = unit(np.cross(n, np.array([0, 0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0, 0])))
    b = np.cross(n, a)
    V, F = [], []
    for k, (off, rr) in enumerate(((0.0, r), (h * 0.8, r), (h, r * 0.75))):
        for i in range(seg):
            t = TAU * i / seg
            V.append(centre + n * off + (a * math.cos(t) + b * math.sin(t)) * rr)
    top = len(V)
    V.append(centre + n * h * 1.05)
    bot = len(V)
    V.append(centre)
    for i in range(seg):
        i2 = (i + 1) % seg
        F.append((i, i2, seg + i2, seg + i))
        F.append((seg + i, seg + i2, 2 * seg + i2, 2 * seg + i))
        F.append((2 * seg + i, 2 * seg + i2, top))
        F.append((bot, i2, i))
    return np.array(V), F


def ellipsoid_mesh(centre, radii, seg=10, rings=6):
    V, F = [centre + np.array([0, 0, -radii[2]])], []
    for r in range(1, rings):
        a = math.pi * r / rings - math.pi / 2
        for s in range(seg):
            t = TAU * s / seg
            V.append(centre + np.array([radii[0] * math.cos(a) * math.cos(t), radii[1] * math.cos(a) * math.sin(t),
                                        radii[2] * math.sin(a)]))
    V.append(centre + np.array([0, 0, radii[2]]))
    top = len(V) - 1
    for s in range(seg):
        s2 = (s + 1) % seg
        F.append((0, 1 + s2, 1 + s))
        base = 1 + (rings - 2) * seg
        F.append((top, base + s, base + s2))
    for r in range(rings - 2):
        for s in range(seg):
            s2 = (s + 1) % seg
            a, b = 1 + r * seg + s, 1 + r * seg + s2
            F.append((a, b, b + seg, a + seg))
    return np.array(V), F


def limited(W, k=4):
    """At most k bones per vertex, renormalised."""
    W = np.asarray(W, dtype=np.float64).copy()
    if W.shape[1] > k:
        cut = np.argsort(-W, axis=1)[:, k:]
        np.put_along_axis(W, cut, 0.0, axis=1)
    s = W.sum(1, keepdims=True)
    return W / np.where(s > 0, s, 1)


# ------------------------------------------------------------------ clothes cut from the skin

def neckline(b, front, side, back, flare=1.5, reach=0.10):
    """> 0 below a neckline (metres): its height above the neck joint at the front, the sides and the back, eased
    between by the angle around the neck. Past `reach` from the neck's axis it turns up, so it never cuts the
    shoulders."""
    c = b.B["Neck"].head
    rel = b.P - c
    az = np.degrees(np.arctan2(rel[:, 0], -rel[:, 1]))
    h = groom.periodic(az, [(0, front), (90, side), (180, back), (-90, side)])
    r = np.hypot(rel[:, 0], rel[:, 1])
    return c[2] + h + flare * np.maximum(r - reach, 0) - b.P[:, 2]


class Cloth:
    """A garment's layout (made on the reference body) and what every body's copy needs: the ease, which vertices
    are on its edges, the seams' UV zones, the skin it hides."""


def lay_out(b, name, g, ease, zones, seams=(), hide=0.015, clear=0.003, hem_in=0.0018, rounds=4, passes=3,
            drapes=(), tile=0.12):
    """A garment on the reference body: the skin where g > 0 (g, ease: per body vertex), split along the seams
    (fields per body vertex); zones(b, centres) names each face's UV zone from its centre on the skin."""
    cl = Cloth()
    cl.name = name
    L = clip(Layout.identity(b.n, b.faces), g)
    for s in seams:
        L, _ = clip(L, L.at(s), both=True)
    cl.L = L
    cl.ease = L.at(ease)
    pos = L.at(b.P)
    cent = np.array([pos[list(f)].mean(0) for f in L.faces])
    fu = {k: np.array([L.at(b.u[k])[list(f)].mean() for f in L.faces]) for k in CHAINS}
    cl.zone = zones(b, cent, fu)
    cl.vu = {k: L.at(b.u[k]) for k in CHAINS}
    cl.bedges = boundary_edges(L.faces)
    cl.edge = np.zeros(len(L), dtype=bool)
    for a, c in cl.bedges:
        cl.edge[a] = cl.edge[c] = True
    cl.nbr = neighbours(len(L), L.faces)
    cl.keys = b.leg_side[L.main()]
    cl.hidden = np.nonzero(g > hide)[0]
    cl.clear, cl.hem_in, cl.rounds, cl.passes, cl.drapes, cl.tile = clear, hem_in, rounds, passes, drapes, tile
    cl.uv = None
    cl.patches = []
    return cl


def dress(b, cl):
    """The garment's vertices on body b, and the skin under them (positions, normals)."""
    L = cl.L
    pos = L.at(b.P)
    nrm = unit(L.at(b.N))
    V = pos + nrm * cl.ease[:, None]
    clear = np.maximum(cl.clear, 0.6 * cl.ease)
    for _ in range(cl.rounds):
        V = smooth(V, cl.nbr, cl.edge, cl.passes)
        V = keep_clear(b, V, clear, cl.keys)
    for d in cl.drapes:
        V = d(b, cl, V)
    V = smooth(V, cl.nbr, cl.edge, 2)
    V = keep_clear(b, V, clear, cl.keys)
    return V, pos, nrm


# ---- drapes

def _blur_ring(R, k):
    """Average each row (around a circle) over +-k bins, ignoring empty bins."""
    ok = np.isfinite(R)
    X = np.where(ok, R, 0.0)
    S = np.zeros_like(X)
    C = np.zeros_like(X)
    for d in range(-k, k + 1):
        S += np.roll(X, d, axis=0)
        C += np.roll(ok, d, axis=0)
    out = np.where(C > 0, S / np.maximum(C, 1), -np.inf)
    return np.where(ok, np.maximum(out, -np.inf), out)


def _envelope(ang, s, r, s_start, slope, bins, ds, blur=2):
    """The radius each point may not go under: per angle bin, past s_start the radius can't shrink faster than
    `slope` per metre of s. Bilinear in angle and s."""
    a = (ang + math.pi) / TAU * bins
    ia = np.floor(a).astype(int) % bins
    s0 = s.min()
    k = ((s - s0) / ds)
    ik = np.floor(k).astype(int)
    nk = ik.max() + 2
    R = np.full((bins, nk), -np.inf)
    np.maximum.at(R, (ia, ik), r)
    k_start = max(1, int((s_start - s0) / ds))
    for j in range(k_start, nk):
        R[:, j] = np.maximum(R[:, j], R[:, j - 1] - slope * ds)
    R = _blur_ring(R, blur)
    R = np.where(np.isfinite(R), R, 0.0)
    fa, fk = a - np.floor(a), k - ik
    ia2 = (ia + 1) % bins
    ik2 = np.minimum(ik + 1, nk - 1)
    need = ((1 - fa) * ((1 - fk) * R[ia, ik] + fk * R[ia, ik2]) + fa * ((1 - fk) * R[ia2, ik] + fk * R[ia2, ik2]))
    return np.where(s > s_start, need, 0.0)


def torso_drape(start, slope, zone="body", bins=72, dz=0.004):
    """Below `start(b)` (a height), a shirt's body can't come in faster than `slope` (m per m of drop): it falls from
    the chest and the back instead of following the waist in."""
    def fn(b, cl, V):
        V = V.copy()
        vz = np.zeros(len(V), dtype=bool)
        for fi, f in enumerate(cl.L.faces):
            if cl.zone[fi] == zone:
                vz[list(f)] = True
        sel = np.nonzero(vz)[0]
        c = np.array([0.0, b.hips[1] + 0.012])
        Q = V[sel]
        rel = Q[:, :2] - c
        ang = np.arctan2(rel[:, 0], -rel[:, 1])
        r = np.hypot(rel[:, 0], rel[:, 1])
        drop = Q[:, 2].max() - Q[:, 2]                    # s: down from the top
        z0 = start(b)
        need = _envelope(ang, drop, r, Q[:, 2].max() - z0, slope, bins, dz)
        grow = np.maximum(need / np.maximum(r, 1e-6), 1.0)
        V[sel, 0] = c[0] + rel[:, 0] * grow
        V[sel, 1] = c[1] + rel[:, 1] * grow
        return V
    return fn


def limb_drape(chain, u_start, slope, ref, bins=48, ds=0.004, zone=None):
    """Along a limb past u_start, a sleeve's or trouser leg's radius around the limb's axis can't shrink faster than
    `slope` per metre (negative: it must widen), column by column: a straight trouser leg, a sleeve that doesn't
    cling."""
    ref = np.asarray(ref, dtype=np.float64)

    def fn(b, cl, V):
        V = V.copy()
        u = cl.vu[chain]
        vz = None
        if zone is not None:
            vz = np.zeros(len(V), dtype=bool)
            for fi, f in enumerate(cl.L.faces):
                if cl.zone[fi] in zone:
                    vz[list(f)] = True
        for side, sx in (("Left", 1), ("Right", -1)):
            J = b.joints(side, chain)
            sel = (V[:, 0] * sx > 0) & (u > u_start - 0.25)
            if vz is not None:
                sel &= vz
            sel = np.nonzero(sel)[0]
            if len(sel) == 0:
                continue
            Q = V[sel]
            s, A, D = chain_point(Q, J)
            Rv = Q - A
            e1 = unit(ref[None] - (D @ ref)[:, None] * D)
            e2 = np.cross(D, e1)
            ang = np.arctan2((Rv * e2).sum(1), (Rv * e1).sum(1))
            r = np.linalg.norm(Rv, axis=1)
            seg0 = float(np.linalg.norm(J[1] - J[0]))
            s_start = (u_start if u_start <= 1 else 1) * seg0 + max(0.0, u_start - 1) * float(np.linalg.norm(J[2] - J[1]))
            need = _envelope(ang, s, r, s_start, slope, bins, ds)
            grow = np.maximum(need / np.maximum(r, 1e-6), 1.0)
            new = A + Rv * grow[:, None]
            if chain == "leg":                             # never across the middle into the other leg
                over = (new[:, 0] * sx < 0.004) & (Q[:, 0] * sx >= 0.004)
                new[over, 0] = 0.004 * sx
            V[sel] = new
        return V
    return fn


# ---- UVs

def cylinder_uv(Q, centre, axis_dir, ref, tile, around, along):
    """UVs around an axis (through `centre`, along axis_dir) in tiles: u by the angle from `ref` (one turn = `around`
    tiles), v along the axis (metres / tile)."""
    a = unit(np.asarray(axis_dir, dtype=np.float64))
    e1 = unit(np.asarray(ref, dtype=np.float64) - (np.asarray(ref) @ a) * a)
    e2 = np.cross(a, e1)
    R = Q - centre
    ang = np.arctan2(R @ e2, R @ e1)
    return np.stack([(ang / TAU % 1.0) * around, (R @ a) * along / tile], 1)


def cloth_uvs(b, cl, V):
    """Per-face-corner UVs on the reference body's copy, by each face's zone."""
    t = cl.tile
    uv = np.zeros((len(V), 2))
    fuv = []
    hips = b.hips
    for fi, f in enumerate(cl.L.faces):
        z = cl.zone[fi]
        Q = V[list(f)]
        if z == "body":
            m = max(1, round(1.00 / t))
            c = np.array([0.0, hips[1] + 0.012, 0.0])
            q = cylinder_uv(Q, c, [0, 0, 1.0], [0, 1.0, 0], t, m, 1.0)
            w = m
        elif z in ("sleeve_L", "sleeve_R"):
            sx = 1 if z.endswith("L") else -1
            sh = b.B["LeftUpperArm" if sx > 0 else "RightUpperArm"].head
            m = max(1, round(0.36 / t))
            q = cylinder_uv(Q, sh, [sx, 0, 0], [0, 0, -1.0], t, m, 1.0)
            q[:, 0] = (q[:, 0] * sx) % m
            w = m
        else:                                              # leg_L / leg_R: around each leg, the wrap on the inside
            sx = 1 if z.endswith("L") else -1
            hip = b.B["LeftUpperLeg" if sx > 0 else "RightUpperLeg"].head
            m = max(1, round(0.62 / t))
            q = cylinder_uv(Q, hip, [0, 0, 1.0], [-sx, 0, 0], t, m, 1.0)
            q[:, 0] = (q[:, 0] * sx) % m
            w = m
        c = [list(p) for p in q]
        us = [p[0] for p in c]
        if max(us) - min(us) > w * 0.5:
            for p in c:
                if p[0] < w * 0.5:
                    p[0] += w
        fuv.append([tuple(p) for p in c])
    return fuv


# ---- patches (pockets, plackets): raised parts of a garment, cut from it the same way

def lay_patch(cl, V, g, lift, key):
    """A patch on a garment (laid out on the reference body's copy V): the garment where g > 0 (g per garment
    vertex), lifted `lift` off it with a wall round its edge."""
    P = clip(Layout(np.arange(len(cl.L))[:, None], np.ones((len(cl.L), 1)), cl.L.faces), g)
    cl.patches.append(SimpleNamespace(L=P, lift=lift, edges=boundary_edges(P.faces), key=key))


def patch_geometry(cl, V, Ng, uv_of):
    """The garment's patches on one body: extra verts, faces, corner UVs and each vertex's garment-layout row."""
    verts, faces, cuv, rows = [], [], [], []
    for p in cl.patches:
        top = p.L.at(V) + unit(p.L.at(Ng)) * p.lift
        bottom = p.L.at(V)
        base = len(V) + len(verts)
        verts.extend(top)
        rows.append(p.L)
        uv = uv_of(top)
        faces.extend([tuple(base + i for i in f) for f in p.L.faces])
        cuv.extend([[tuple(uv[i]) for i in f] for f in p.L.faces])
        wall = {}
        for a, c in p.edges:
            for v in (a, c):
                if v not in wall:
                    wall[v] = len(V) + len(verts)
                    verts.append(bottom[v])
                    rows.append(SimpleNamespace(single=v, L=p.L))
            faces.append((base + c, base + a, wall[a], wall[c]))
            cuv.append([tuple(uv[c]), tuple(uv[a]), tuple(uv[a]), tuple(uv[c])])
    return verts, faces, cuv


def finish(b, cl, V, pos, nrm, name):
    """The garment as a Piece: its surface, the hem folding back to the skin at every open edge, and its patches."""
    if b.name == REFERENCE or cl.uv is None:
        if cl.uv is None:
            cl.uv = cloth_uvs(b, cl, V)
    n = len(V)
    verts = list(V)
    rows = [cl.L]                         # layouts over the body, in vertex order
    hem = {}
    faces = list(cl.L.faces)
    cuv = list(cl.uv)
    # The UV each edge vertex had in its faces (for the hem strip).
    vuv = {}
    for f, c in zip(cl.L.faces, cl.uv):
        for i, q in zip(f, c):
            vuv.setdefault(i, q)
    hem_ids = []
    for a, c in cl.bedges:
        for v in (a, c):
            if v not in hem:
                hem[v] = n + len(hem_ids)
                hem_ids.append(v)
        faces.append((c, a, hem[a], hem[c]))
        cuv.append([vuv[c], vuv[a], vuv[a], vuv[c]])
    hem_ids = np.array(hem_ids, dtype=np.int64)
    verts.extend(pos[hem_ids] + nrm[hem_ids] * cl.hem_in)
    # Patches: over the garment's surface.
    Ng = mesh_normals(V, cl.L.faces)
    pv, pf, puv, pl = [], [], [], []
    for p in cl.patches:
        top = p.L.at(V) + unit(p.L.at(Ng)) * p.lift
        bottom = p.L.at(V)
        if p.key not in cl.__dict__.setdefault("patch_uv", {}):
            cl.patch_uv[p.key] = _patch_uvs(cl, p, top)
        base = len(verts) + len(pv)
        pv.extend(top)
        pl.append(p.L.over(cl.L))
        faces.extend([tuple(base + i for i in f) for f in p.L.faces])
        puvs = cl.patch_uv[p.key]
        cuv.extend(puvs)
        vu = {}
        for f, cq in zip(p.L.faces, puvs):
            for i, q in zip(f, cq):
                vu.setdefault(i, q)
        wall = {}
        wl = []
        for a, c in p.edges:
            for v in (a, c):
                if v not in wall:
                    wall[v] = base + len(top) + len(wl)
                    wl.append(v)
            faces.append((base + c, base + a, wall[a], wall[c]))
            cuv.append([vu[c], vu[a], vu[a], vu[c]])
        wl = np.array(wl, dtype=np.int64)
        pv.extend(bottom[wl])
        sub = Layout(p.L.idx[wl], p.L.w[wl], [])
        pl.append(sub.over(cl.L))
    verts.extend(pv)
    # Everything's source on the body, for the weights and the fit check.
    idx_rows = [cl.L.idx, cl.L.idx[hem_ids]] + [x.idx for x in pl]
    w_rows = [cl.L.w, cl.L.w[hem_ids]] + [x.w for x in pl]
    width = max(r.shape[1] for r in idx_rows)
    idx = np.vstack([np.pad(r, ((0, 0), (0, width - r.shape[1])), mode="edge") for r in idx_rows])
    w = np.vstack([np.pad(r, ((0, 0), (0, width - r.shape[1]))) for r in w_rows])
    src = idx[np.arange(len(idx)), w.argmax(1)]
    W = limited(np.einsum("nk,nkb->nb", w, b.W[idx]))
    return Piece(name, np.array(verts), faces, cuv, src, W)


def _patch_uvs(cl, p, top):
    """A patch's corner UVs: planar across it (in tiles), so pocket stitching would sit square."""
    c = top.mean(0)
    n = unit(np.cross(top.max(0) - top.min(0), [0, 0, 1.0])) if False else None
    span = top - c
    # Pick the two directions the patch spreads along most.
    _, _, vt = np.linalg.svd(span, full_matrices=False)
    uv = np.stack([span @ vt[0], span @ vt[1]], 1) / cl.tile
    return [[tuple(uv[i]) for i in f] for f in p.L.faces]
