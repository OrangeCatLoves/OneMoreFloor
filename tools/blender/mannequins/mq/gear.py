"""Modular gear for the five mannequins (Claude Code, 11 Dec 2026; the owner's item list, 10 Dec 2026).

Every item is built for each body with the same vertices in the same order, so one mesh fits all five: the
Athletic shape is the base and the other four are blendshapes named after their body. Each vertex also records the
body-template vertex it sits over (`src`), which gives it that vertex's skin weights and lets Unity's fit checker
measure, in any pose, how far the item sits outside the skin.

- Clothes (shirts, pants) are cut from the body template itself: chosen faces, pushed out by an ease (looser where a
  garment hangs), draped (a shirt falls straight from the chest instead of following the waist in), smoothed, kept a
  minimum distance outside the body, and finished with a hem that folds back toward the skin so edges have thickness.
  The body's faces well inside a garment are listed in `hidden` so the game can skip drawing them.
- Scarves are swept along each body's own neck ring and hang their ends down its chest.
- Hats are shells over each body's skull, rigid on the Head bone; each hat has a trimmed hairstyle per body
  (hair_under_hat) so hair never pokes through.
- Pets don't depend on the body; they sit on anchors (see anchors()).

Coordinates are the builder's: metres, z up, the character faces -y, its left is +x.
"""
import math

import numpy as np

from mq.sdf import (gradient, march_out, project, sd_box, sd_capsule, sd_ellipsoid, sd_plane, sd_sphere, smax, smin,
                    unit, v3)

TAU = 2 * math.pi

# Index selections (pocket faces, button vertices) are made once, on the reference body, and reused for the others,
# so every body's version of an item has the same vertices: the builder builds Athletic first (REFERENCE).
REFERENCE = "Athletic"
_REF = {}


def ref_select(key, make):
    if key not in _REF:
        _REF[key] = make()
    return _REF[key]


def sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Piece:
    """One mesh part of an item: verts, faces, per-face-corner UVs, the template vertex under each vertex (or -1),
    and optionally explicit weights {bone: array}."""

    def __init__(self, name, verts, faces, corner_uv, src, bones=None):
        self.name = name
        self.verts = np.asarray(verts, dtype=np.float64)
        self.faces = [tuple(int(i) for i in f) for f in faces]
        self.corner_uv = corner_uv
        self.src = np.asarray(src, dtype=np.int64)
        self.bones = bones


class Ctx:
    """One body's template, prepared for gear: positions, outward normals, tags, rings and part axes."""

    def __init__(self, body, mesh, faces):
        self.b = body
        self.m = mesh
        self.P = mesh.positions()
        self.faces = [tuple(f) for f in faces]
        self.part = np.array(mesh.part)
        self.u = np.array(mesh.u)
        self.side = np.array(mesh.side)
        self.N = unit(gradient(body.full, self.P))
        self.n = len(self.P)
        nb = [set() for _ in range(self.n)]
        for f in self.faces:
            for i in range(len(f)):
                a, c = f[i], f[(i + 1) % len(f)]
                nb[a].add(c)
                nb[c].add(a)
        self.nbr = [np.fromiter(s, dtype=np.int64) for s in nb]

    def where(self, part, umin=-9.0, umax=9.0, side=None):
        sel = (self.part == part) & (self.u >= umin - 1e-9) & (self.u <= umax + 1e-9)
        if side is not None:
            sel &= self.side == side
        return sel

    def rings(self, part, side):
        """The part's rings in order from its root: lists of vertex ids in creation order (the same in every body)."""
        sel = np.where((self.part == part) & (self.side == side))[0]
        out = []
        for uu in sorted(set(self.u[sel])):
            out.append(sel[self.u[sel] == uu])
        return out


# ------------------------------------------------------------------ mesh helpers

def laplacian(V, faces, fixed, rounds=2, lam=0.5):
    n = len(V)
    nb = [set() for _ in range(n)]
    for f in faces:
        for i in range(len(f)):
            a, c = f[i], f[(i + 1) % len(f)]
            nb[a].add(c)
            nb[c].add(a)
    idx = [np.fromiter(s, dtype=np.int64) for s in nb]
    for _ in range(rounds):
        avg = np.array([V[i].mean(0) if len(i) else V[k] for k, i in enumerate(idx)])
        V = np.where(fixed[:, None], V, V + lam * (avg - V))
    return V


def keep_clear(field, V, clear, iters=4):
    """Push points out until they sit at least `clear` outside the field's surface."""
    V = V.copy()
    clear = np.broadcast_to(np.asarray(clear, dtype=np.float64), (len(V),))
    for _ in range(iters):
        d = field(V)
        bad = d < clear
        if not bad.any():
            break
        g = unit(gradient(field, V[bad]))
        V[bad] += (clear[bad] - d[bad])[:, None] * g
    return V


def boundary_edges(faces):
    """Directed edges used by one face only (in that face's winding)."""
    count = {}
    for f in faces:
        for i in range(len(f)):
            a, c = f[i], f[(i + 1) % len(f)]
            key = (min(a, c), max(a, c))
            count[key] = count.get(key, 0) + 1
    out = []
    for f in faces:
        for i in range(len(f)):
            a, c = f[i], f[(i + 1) % len(f)]
            if count[(min(a, c), max(a, c))] == 1:
                out.append((a, c))
    return out


def face_corner_uvs(faces, uv, wrap_u=None):
    """Per-face-corner UVs from per-vertex UVs; a face that straddles the wrap seam (u jumps by more than half of
    wrap_u) gets its small u values moved up by wrap_u. wrap_u: one value, or one per vertex."""
    out = []
    for f in faces:
        c = [list(uv[i]) for i in f]
        if wrap_u is not None:
            w = float(wrap_u[f[0]]) if np.ndim(wrap_u) else float(wrap_u)
            us = [q[0] for q in c]
            if w > 0 and max(us) - min(us) > w * 0.5:
                for q in c:
                    if q[0] < w * 0.5:
                        q[0] += w
        out.append([tuple(q) for q in c])
    return out


# ------------------------------------------------------------------ garments cut from the template

class Garment:
    """A garment from template faces. ease: per-template-vertex offset (m). Returns a Piece via build()."""

    def __init__(self, ctx, keep_v, ease):
        self.c = ctx
        self.keep_v = keep_v
        self.ease = ease

    def build(self, name, drapes=(), smooth=2, clear=0.003, hem_in=0.0018, tile=0.10, extra=()):
        c = self.c
        faces = [f for f in c.faces if self.keep_v[list(f)].all()]
        used = np.unique(np.concatenate([np.array(f) for f in faces]))
        remap = -np.ones(c.n, dtype=np.int64)
        remap[used] = np.arange(len(used))
        F = [tuple(remap[i] for i in f) for f in faces]
        V = c.P[used] + c.N[used] * self.ease[used][:, None]
        for d in drapes:
            V = d(c, used, remap, V)
        edges = boundary_edges(F)
        on_edge = np.zeros(len(used), dtype=bool)
        for a, b in edges:
            on_edge[a] = on_edge[b] = True
        V = laplacian(V, F, on_edge, rounds=smooth)
        V = keep_clear(c.b.full, V, np.maximum(clear, 0.6 * self.ease[used]))
        src = list(used)
        verts = list(V)
        # Hem: each open edge folds back toward the skin, so the edge has thickness and hides the gap.
        inner = {}
        for a, b in edges:
            for v in (a, b):
                if v not in inner:
                    inner[v] = len(verts)
                    s = used[v]
                    verts.append(c.P[s] + c.N[s] * hem_in)
                    src.append(s)
            F.append((b, a, inner[a], inner[b]))
        verts = np.array(verts)
        src = np.array(src)
        for fn in extra:                      # pockets, plackets: added geometry over this garment
            verts, F, src = fn(c, verts, F, src)
        uv, wrap = garment_uvs(c, verts, src, tile)
        return Piece(name, verts, F, face_corner_uvs(F, uv, wrap_u=wrap), src)


def garment_uvs(c, V, src, tile):
    """Cylindrical UVs in metres / tile: around each part's axis (u) and along it (v)."""
    part = c.part[src]
    uv = np.zeros((len(V), 2))
    wrap = np.zeros(len(V))
    for name in np.unique(part):
        sel = part == name
        Q = V[sel]
        if name in ("torso", "shoulder", "neck", "crotch"):
            ang = np.arctan2(Q[:, 0], -(Q[:, 1] - 0.02))
            uv[sel, 0] = (ang / TAU % 1.0) * 1.0
            uv[sel, 1] = Q[:, 2] / tile
            wrap[sel] = 1.0 / tile
        elif name in ("leg",):
            ang = np.arctan2(Q[:, 0] - c.b.L.hip[0] * np.sign(Q[:, 0]), -(Q[:, 1]))
            uv[sel, 0] = (ang / TAU % 1.0) * 0.5
            uv[sel, 1] = Q[:, 2] / tile
            wrap[sel] = 0.5 / tile
        else:                                  # arms, arm roots: around the x axis
            ang = np.arctan2(Q[:, 2] - c.b.L.shoulder[2], -(Q[:, 1]))
            uv[sel, 0] = (ang / TAU % 1.0) * 0.33
            uv[sel, 1] = np.abs(Q[:, 0]) / tile
            wrap[sel] = 0.33 / tile
    uv[:, 0] /= tile
    return uv, wrap


def torso_drape(u_start, slope, axis_y=0.015):
    """Below u_start, a torso column can't come in faster than `slope` (m per m of drop): the cloth falls from the
    chest and back instead of following the waist in."""
    def fn(c, used, remap, V):
        V = V.copy()
        sel = np.where(np.isin(c.part[used], ["torso"]))[0]
        tv = used[sel]
        ang = np.arctan2(c.P[tv, 0], -(c.P[tv, 1] - axis_y))
        k = np.round(ang / (TAU / 32)).astype(int) % 32          # columns (the window rings skip some)
        for col in np.unique(k):
            ids = sel[k == col]
            order = ids[np.argsort(-c.u[used[ids]])]            # top to bottom
            prev = None
            for i in order:
                q = V[i]
                r = math.hypot(q[0], q[1] - axis_y)
                if prev is not None and c.u[used[i]] <= u_start + 1e-9:
                    pr, pz = prev
                    need = pr - slope * (pz - q[2])
                    if r < need:
                        f = need / max(r, 1e-6)
                        V[i, 0] = q[0] * f
                        V[i, 1] = axis_y + (q[1] - axis_y) * f
                        r = need
                prev = (r, q[2])
        return V
    return fn


def limb_drape(part, root_u, slope, sides=(1, -1)):
    """Along a limb, from rings at or past root_u: a ring's radius (around its own centre) can't shrink faster than
    `slope` per metre along the limb, column by column (a straight trouser leg, a sleeve that doesn't cling)."""
    def fn(c, used, remap, V):
        V = V.copy()
        for s in sides:
            rings = [r for r in c.rings(part, s) if remap[r[0]] >= 0]
            prev = None
            for ring in rings:
                gi = remap[ring]
                if (gi < 0).any():
                    prev = None
                    continue
                centre = c.P[ring].mean(0)
                d = V[gi] - centre
                r = np.linalg.norm(d, axis=1)
                if prev is not None and c.u[ring[0]] >= root_u - 1e-9:
                    pr, pc = prev
                    need = pr - slope * np.linalg.norm(centre - pc)
                    grow = np.maximum(need / np.maximum(r, 1e-6), 1.0)
                    V[gi] = centre + d * grow[:, None]
                    r = r * grow
                prev = (r, centre)
        return V
    return fn


def patch(key, name_sel, lift, border=0.0015):
    """A raised patch over part of a garment (pocket, placket): the chosen garment faces copied `lift` further out,
    with a border strip down to the garment."""
    def fn(c, V, F, src):
        sel = ref_select(key, lambda: name_sel(c, V, F, src))
        faces = [F[i] for i in sel]
        if not faces:
            return V, F, src
        used = np.unique(np.concatenate([np.array(f) for f in faces]))
        # Normals of the garment at those vertices (from its faces).
        n = np.zeros_like(V)
        for f in F:
            p = V[list(f)]
            fn_ = np.cross(p[1] - p[0], p[2] - p[0])
            for i in f:
                n[i] += fn_
        n = unit(n)
        base = len(V)
        remap = {int(u): base + j for j, u in enumerate(used)}
        V = np.vstack([V, V[used] + n[used] * lift])
        src = np.concatenate([src, src[used]])
        F = list(F)
        newf = [tuple(remap[i] for i in f) for f in faces]
        F.extend(newf)
        for a, b in boundary_edges(newf):
            oa = [k for k, v in remap.items() if v == a][0]
            ob = [k for k, v in remap.items() if v == b][0]
            F.append((b, a, oa, ob))
        return V, F, src
    return fn


def faces_where(test):
    """Select garment faces whose centre passes test(centre, src_part, src_u)."""
    def sel(c, V, F, src):
        out = []
        for i, f in enumerate(F):
            if len(f) != 4:
                continue
            q = V[list(f)].mean(0)
            s = src[list(f)]
            if test(q, c.part[s[0]], c.u[s].mean(), c):
                out.append(i)
        return out
    return sel


def ease_by(c, rules, default=0.0):
    e = np.full(c.n, default)
    for part, umin, umax, val in rules:
        sel = c.where(part, umin, umax)
        e[sel] = val(c.u[sel]) if callable(val) else val
    return e


# ---- shirts

def tee(c):
    keep = c.where("torso", 0.07) | c.where("shoulder") | c.where("neck", 0, 0) | c.where("armroot") | c.where("arm", 0, 0.40)
    e = ease_by(c, [("torso", 0, 9, lambda u: 0.012 + 0.004 * sstep(-u, -0.30, -0.07)), ("shoulder", 0, 9, 0.008),
                    ("neck", 0, 0, 0.006), ("armroot", 0, 9, 0.011), ("arm", 0, 9, lambda u: 0.013 + 0.010 * u)])
    g = Garment(c, keep, e)
    return [g.build("Tee", drapes=[torso_drape(0.70, 0.20), limb_drape("arm", 0.05, -0.04)], tile=0.20)]


def sweater(c):
    keep = (c.where("torso") | c.where("shoulder") | c.where("neck", 0, 0) | c.where("armroot") | c.where("arm", 0, 1.95))
    e = ease_by(c, [("torso", 0, 9, lambda u: 0.017 - 0.008 * (u < 0.071)), ("shoulder", 0, 9, 0.013),
                    ("neck", 0, 0, 0.010), ("armroot", 0, 9, 0.015),
                    ("arm", 0, 9, lambda u: 0.016 - 0.008 * (u > 1.80))])
    g = Garment(c, keep, e)
    return [g.build("Sweater", drapes=[torso_drape(0.70, 0.12)], smooth=3, clear=0.006, tile=0.12)]


def button_up(c):
    keep = c.where("torso", 0.0) | c.where("shoulder") | c.where("neck", 0, 0) | c.where("armroot") | c.where("arm", 0, 0.52)
    e = ease_by(c, [("torso", 0, 9, 0.016), ("shoulder", 0, 9, 0.009), ("neck", 0, 0, 0.007), ("armroot", 0, 9, 0.013),
                    ("arm", 0, 9, lambda u: 0.016 + 0.014 * u)])
    pocket = patch("ButtonUp.pocket", faces_where(lambda q, part, u, c: part == "torso" and 0.035 < q[0] < 0.090 and q[1] < -0.03
                               and c.b.L.upper_chest[2] - 0.075 < q[2] < c.b.L.upper_chest[2] + 0.015), 0.0025)
    placket = patch("ButtonUp.placket", faces_where(lambda q, part, u, c: part == "torso" and abs(q[0]) < 0.014 and q[1] < -0.03), 0.0018)
    g = Garment(c, keep, e)
    shirt = g.build("ButtonUp", drapes=[torso_drape(0.70, 0.16), limb_drape("arm", 0.05, -0.08)], tile=0.18,
                    extra=[pocket, placket])
    return [shirt, collar(c, "ButtonUp_Collar"), buttons(c, shirt, "ButtonUp_Buttons")]


def collar(c, name, height=0.030):
    """A shirt collar on the neck ring: a band standing up the neck, folded down over itself, with points at the
    front and a gap at the throat. Sampled at fixed angles, so every body's collar has the same vertices."""
    Q, out, t, centre = neck_loop(c, 0.0, count=48)
    gap = 0.30                                                   # radians left open at the throat
    keep = np.abs(t) > gap * 0.5
    P, out, ang = Q[keep], out[keep], t[keep]
    order = np.argsort(np.where(ang < 0, ang + TAU, ang))         # one run from one side of the gap to the other
    P, out, ang = P[order], out[order], ang[order]
    m = len(P)
    prof = [(0.0, 0.006), (height * 0.55, 0.007), (height, 0.009), (height * 0.85, 0.016), (height * 0.35, 0.020),
            (-0.004, 0.024)]
    front = np.clip(1 - (np.abs(np.arctan2(np.sin(ang), np.cos(ang))) - gap * 0.5) / 0.9, 0, 1)
    verts = []
    for j, (dz, dr) in enumerate(prof):
        for i in range(m):
            drop = (0.018 * front[i] if j >= 3 else 0.0) * (j - 2) / 3
            verts.append(P[i] + out[i] * (dr + 0.004) + v3(0, 0, dz - drop))
    faces = []
    for j in range(len(prof) - 1):
        for i in range(m - 1):
            a_, b_ = j * m + i, j * m + i + 1
            faces.append((a_, b_, b_ + m, a_ + m))
    V = np.array(verts)
    uv = np.stack([np.repeat(np.arange(len(prof)), m) * 0.2, np.tile(np.arange(m) / m, len(prof)) * 3], 1)
    faces = orient_out(V, faces, c.b.L.neck_base + v3(0, 0, 0.01))
    src = nearest_src(c, V, ["neck", "shoulder", "torso"])
    V, faces, uv, src = thicken(V, faces, uv, src, 0.0025)
    return Piece(name, V, faces, face_corner_uvs(faces, uv), src)


def orient_out(V, faces, centre):
    """Flip faces whose normal points toward `centre` (for open sheets around a point)."""
    out = []
    for f in faces:
        p = V[list(f)]
        nrm = np.cross(p[1] - p[0], p[2] - p[0])
        out.append(f if nrm @ (p.mean(0) - centre) >= 0 else tuple(reversed(f)))
    return out


def thicken(V, F, uv, src, t):
    """Turn an open sheet into a closed slab: a copy pushed `t` back along the vertex normals, faces reversed, and
    the open edges joined."""
    n = np.zeros_like(V)
    for f in F:
        p = V[list(f)]
        fn_ = np.cross(p[1] - p[0], p[2] - p[0])
        for i in f:
            n[i] += fn_
    n = unit(n)
    m = len(V)
    V2 = np.vstack([V, V - n * t])
    F2 = list(F) + [tuple(i + m for i in reversed(f)) for f in F]
    F2 += [(b, a, a + m, b + m) for a, b in boundary_edges(F)]
    return V2, F2, np.vstack([uv, uv]), np.concatenate([src, src])


def disc(centre, normal, r, h, seg=10):
    """A small closed cylinder (button, rivet)."""
    n = unit(normal)
    a = unit(np.cross(n, v3(0, 0, 1) if abs(n[2]) < 0.9 else v3(1, 0, 0)))
    b = np.cross(n, a)
    V, F = [], []
    for k, off in enumerate((0.0, h)):
        V.append(centre + n * off)
        for i in range(seg):
            t = TAU * i / seg
            V.append(centre + n * off + (a * math.cos(t) + b * math.sin(t)) * r)
    for i in range(seg):
        i2 = (i + 1) % seg
        F.append((0, 1 + i2, 1 + i))
        F.append((seg + 1, seg + 2 + i, seg + 2 + i2))
        F.append((1 + i, 1 + i2, seg + 2 + i2, seg + 2 + i))
    return np.array(V), F


def nearest_src(c, V, parts=None):
    sel = np.arange(c.n) if parts is None else np.where(np.isin(c.part, parts))[0]
    d = np.linalg.norm(V[:, None, :] - c.P[sel][None, :, :], axis=2)
    return sel[d.argmin(1)]


def merge(pieces_vf):
    V, F = [], []
    for v, f in pieces_vf:
        base = len(V)
        V.extend(list(v))
        F.extend([tuple(i + base for i in q) for q in f])
    return np.array(V), F


def surface_points(piece, test, count, axis=2):
    """`count` points on a piece along its front: vertices passing test, spread evenly along `axis` (top first)."""
    V = piece.verts
    ids = np.where(test(V))[0]
    zs = V[ids, axis]
    targets = np.linspace(zs.max() - 0.01, zs.min() + 0.04, count)
    return [ids[np.argmin(np.abs(zs - t))] for t in targets]


def buttons(c, shirt, name):
    """Buttons down the placket (one at the collar)."""
    V = shirt.verts
    front = np.where((np.abs(V[:, 0]) < 0.012) & (V[:, 1] < -0.03))[0]
    zs = np.linspace(V[front, 2].max() - 0.012, V[front, 2].min() + 0.05, 6)
    def pick():
        ids = []
        for zt in zs:
            # The frontmost placket point near that height (rings are a few cm apart, so take the closest ones).
            dz = np.abs(V[front, 2] - zt)
            near = front[dz <= dz.min() + 0.004]
            ids.append(int(near[np.argmin(V[near, 1])]))
        return ids
    ids = ref_select(name, pick)
    out = []
    for i in ids:
        n = unit(V[i] - (c.b.L.chest * np.array([0, 1, 0]) + v3(0, 0, V[i][2])))
        out.append(disc(V[i] + n * 0.0016, n, 0.0052, 0.0022))
    BV, BF = merge(out)
    uv = np.zeros((len(BV), 2)) + 0.5
    return Piece(name, BV, BF, face_corner_uvs(BF, uv), nearest_src(c, BV, ["torso", "shoulder"]))


# ---- pants

def pants_keep(c, leg_umax, waist_u=0.14):
    return c.where("torso", 0, waist_u) | c.where("crotch") | c.where("leg", 0, leg_umax)


def jeans(c):
    keep = pants_keep(c, 1.91)
    e = ease_by(c, [("torso", 0, 9, lambda u: 0.0065 + 0.002 * (u > 0.13)), ("crotch", 0, 9, 0.010),
                    ("leg", 0, 9, lambda u: 0.008 + 0.002 * u)])
    back_pockets = patch("Jeans.back", faces_where(lambda q, part, u, c: q[1] > 0.04 and 0.025 < abs(q[0]) < 0.120
                                     and c.b.p.hip_z - 0.085 < q[2] < c.b.p.hip_z + 0.025), 0.0022)
    g = Garment(c, keep, e)
    pants = g.build("Jeans", drapes=[limb_drape("leg", 1.0, 0.035)], tile=0.12, extra=[back_pockets])
    return [pants, waist_trim(c, pants, "Jeans_Rivets")]


def cargo(c):
    keep = pants_keep(c, 1.91)
    e = ease_by(c, [("torso", 0, 9, lambda u: 0.0075 + 0.002 * (u > 0.13)), ("crotch", 0, 9, 0.016),
                    ("leg", 0, 9, lambda u: 0.012 + 0.006 * np.minimum(u, 1.0))])
    side_pockets = patch("Cargo.side", faces_where(lambda q, part, u, c: part == "leg" and 0.42 < u < 0.86
                                     and abs(q[0]) > abs(c.b.L.hip[0]) + 0.035 and abs(q[1] - 0.0) < 0.055), 0.006)
    flaps = patch("Cargo.flaps", faces_where(lambda q, part, u, c: part == "leg" and 0.40 < u < 0.50
                              and abs(q[0]) > abs(c.b.L.hip[0]) + 0.030 and abs(q[1]) < 0.062), 0.009)
    g = Garment(c, keep, e)
    pants = g.build("Cargo", drapes=[limb_drape("leg", 0.60, 0.0)], smooth=3, tile=0.10, extra=[side_pockets, flaps])
    return [pants, waist_trim(c, pants, "Cargo_Buttons")]


def shorts(c):
    keep = pants_keep(c, 1.09)
    e = ease_by(c, [("torso", 0, 9, lambda u: 0.0070 + 0.002 * (u > 0.13)), ("crotch", 0, 9, 0.014),
                    ("leg", 0, 9, lambda u: 0.011 + 0.010 * u)])
    g = Garment(c, keep, e)
    pants = g.build("Shorts", drapes=[limb_drape("leg", 0.36, -0.03)], smooth=3, tile=0.12)
    return [pants, waist_trim(c, pants, "Shorts_Buttons")]


def waist_trim(c, pants, name):
    """The waist button (and rivets for jeans) at the front of the waistband."""
    V = pants.verts

    def pick():
        top = V[:, 2] > np.percentile(V[:, 2], 99.0) - 0.012
        front = np.where(top & (np.abs(V[:, 0]) < 0.010) & (V[:, 1] < 0))[0]
        ids = [int(front[np.argmax(-V[front, 1])]) if len(front) else int(np.argmin(V[:, 1]))]
        for sx in (1, -1):
            j = np.where(top & (V[:, 1] < -0.02) & (np.abs(V[:, 0] - sx * 0.085) < 0.02))[0]
            ids.append(int(j[np.argmax(-V[j, 1])]))
        return ids
    i, *rivets = ref_select(name, pick)
    pt = V[i] - v3(0, 0, 0.012)
    out = [disc(pt + v3(0, -0.001, 0), v3(0, -1, 0), 0.0065, 0.003)]
    for j in rivets:
        n = unit((V[j] - c.b.L.pelvis) * np.array([1, 1, 0]))
        out.append(disc(V[j] - v3(0, 0, 0.022) + n * 0.0008, n, 0.0032, 0.0018))
    BV, BF = merge(out)
    uv = np.zeros((len(BV), 2)) + 0.5
    return Piece(name, BV, BF, face_corner_uvs(BF, uv), nearest_src(c, BV, ["torso", "leg", "crotch"]))


# ------------------------------------------------------------------ scarves (swept around each body's neck)

def sweep(path, side_dir, section, closed=True):
    """A tube along `path` (n, 3): `side_dir` (n, 3) is the section's local x (its local y is along the path's normal
    plane, perpendicular). section: (m, 2) closed profile (x, y). Returns verts, quads, uv (u along path, v around)."""
    n = len(path)
    T = np.gradient(path, axis=0)
    if closed:
        T = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    T = unit(T)
    X = unit(side_dir - (side_dir * T).sum(1)[:, None] * T)
    Y = np.cross(T, X)
    m = len(section)
    V = (path[:, None, :] + section[None, :, 0:1] * X[:, None, :] + section[None, :, 1:2] * Y[:, None, :]).reshape(-1, 3)
    F = []
    rows = n if closed else n - 1
    for i in range(rows):
        i2 = (i + 1) % n
        for j in range(m):
            j2 = (j + 1) % m
            F.append((i * m + j, i * m + j2, i2 * m + j2, i2 * m + j))
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    uv = np.stack([np.repeat(seg, m), np.tile(np.arange(m) / m, n)], 1)
    return V, F, uv


def ellipse(w, h, m=10, squash=0.0):
    t = TAU * np.arange(m) / m
    return np.stack([w * 0.5 * np.cos(t), h * 0.5 * np.sin(t) * (1 - squash * np.cos(t) ** 2)], 1)


def neck_loop(c, ring_u=0.0, lift=0.0, out=0.0, count=40, front_dip=0.0):
    """A closed path around the neck: the template's neck ring (`ring_u`), raised by `lift`, pushed out by `out`
    past the skin; resampled to `count` points evenly by angle (0 = the throat, counter-clockwise from above)."""
    rings = c.rings("neck", 0)
    us = sorted(set(c.u[c.part == "neck"]))
    j = int(np.argmin([abs(x - ring_u) for x in us]))
    ring = rings[j]
    P = c.P[ring]
    centre = P.mean(0)
    ang = np.arctan2(P[:, 0], -(P[:, 1] - centre[1]))
    o = np.argsort(ang)
    ang, P = ang[o], P[o]
    t = np.linspace(-math.pi, math.pi, count, endpoint=False)
    angx = np.r_[ang - TAU, ang, ang + TAU]
    Px = np.vstack([P, P, P])
    Q = np.stack([np.interp(t, angx, Px[:, i]) for i in range(3)], 1)
    radial = unit((Q - centre) * np.array([1, 1, 0]))
    Q = Q + radial * out + v3(0, 0, lift)
    Q[:, 2] -= front_dip * np.clip(np.cos(t), 0, 1) ** 2
    return Q, radial, t, centre


def chest_path(c, x, z_top, length, clear, steps=14, sway=0.0):
    """A path hanging down the front of the chest at body-x `x`, from z_top, `clear` outside the skin."""
    zs = z_top - np.linspace(0, length, steps)
    A = np.stack([np.full(steps, x + sway * np.linspace(0, 1, steps) ** 2), np.full(steps, 0.03), zs], 1)
    D = np.tile(v3(0, -1, 0), (steps, 1))
    S = march_out(c.b.full, A, D, t_max=0.4)
    nrm = unit(gradient(c.b.full, S))
    return S + nrm * clear, nrm


def scarf_tail(c, x, z_top, length, width, thick, clear, fringe=0, steps=14, sway=0.0):
    path, nrm = chest_path(c, x, z_top, length, clear + thick * 0.5, steps, sway)
    side = np.tile(v3(1, 0, 0), (steps, 1))
    sec = ellipse(width, thick, 10, squash=0.0)
    sec[:, 1] *= 1.0
    V, F, uv = sweep(path, side, sec, closed=False)
    # Cap the two ends.
    m = len(sec)
    V = list(V)
    for row in (0, steps - 1):
        cidx = len(V)
        V.append(path[row])
        uv = np.vstack([uv, [[uv[row * m, 0], 0.5]]])
        for j in range(m):
            a, b = row * m + j, row * m + (j + 1) % m
            F.append((cidx, b, a) if row == 0 else (cidx, a, b))
    V = np.array(V)
    extra = []
    if fringe:
        end = path[-1]
        d = unit(path[-1] - path[-2])
        for k in range(fringe):
            off = (k / (fringe - 1) - 0.5) * width * 0.9
            a = end + v3(off, 0, 0) + d * 0.002
            b = a + d * 0.055 + v3(off * 0.15, 0, 0)
            fv, ff = strand(a, b, 0.0022)
            extra.append((fv, ff))
    return V, F, uv, extra


def strand(a, b, r, seg=4):
    d = unit(b - a)
    x = unit(np.cross(d, v3(0, -1, 0)))
    y = np.cross(d, x)
    V, F = [], []
    for k, p in enumerate((a, b)):
        rr = r if k == 0 else r * 0.6
        for i in range(seg):
            t = TAU * i / seg
            V.append(p + (x * math.cos(t) + y * math.sin(t)) * rr)
    for i in range(seg):
        i2 = (i + 1) % seg
        F.append((i, i2, seg + i2, seg + i))
    F.append(tuple(seg + i for i in range(seg)))
    F.append(tuple(reversed(range(seg))))
    return np.array(V), F


def chunky_wrap(c):
    """A chunky knit wrap: two thick loops around the neck base, one end tucked down over the chest."""
    out = []
    Q, radial, t, centre = neck_loop(c, 0.0, lift=0.004, out=0.034, count=40, front_dip=0.010)
    side = np.tile(v3(0, 0, 1), (len(Q), 1))
    V1, F1, uv1 = sweep(Q, side, ellipse(0.060, 0.046, 12, 0.15))
    Q2, _, _, _ = neck_loop(c, 0.5, lift=0.010, out=0.030, count=40, front_dip=0.012)
    Q2 = Q2 + radial * 0.004
    V2, F2, uv2 = sweep(Q2, side, ellipse(0.050, 0.040, 12, 0.15))
    zt = Q[:, 2].min() - 0.010
    TV, TF, tuv, _ = scarf_tail(c, 0.050, zt, 0.15, 0.085, 0.030, clear=0.030, steps=10)
    V, F = merge([(V1, F1), (V2, F2), (TV, TF)])
    uv = np.vstack([uv1, uv2, tuv])
    uv[:, 0] /= 0.08
    return [Piece("ChunkyWrap", V, F, face_corner_uvs(F, uv), nearest_src(c, V, ["neck", "shoulder", "torso"]))]


def striped(c):
    """A long striped scarf: once around the neck, both ends hanging down the front, fringed."""
    Q, radial, t, centre = neck_loop(c, 0.0, lift=0.006, out=0.020, count=40, front_dip=0.006)
    side = np.tile(v3(0, 0, 1), (len(Q), 1))
    V1, F1, uv1 = sweep(Q, side, ellipse(0.062, 0.020, 10, 0.3))
    zt = Q[:, 2].min() - 0.004
    tails = [scarf_tail(c, 0.055, zt, 0.46, 0.110, 0.014, clear=0.030, fringe=9, steps=16, sway=0.010),
             scarf_tail(c, -0.050, zt + 0.004, 0.38, 0.110, 0.014, clear=0.036, fringe=9, steps=14, sway=-0.006)]
    parts = [(V1, F1)] + [(tv, tf) for tv, tf, _, _ in tails]
    uvs = [uv1] + [tuv for _, _, tuv, _ in tails]
    V, F = merge(parts)
    uv = np.vstack(uvs)
    uv = np.stack([uv[:, 0] / 0.30, uv[:, 1]], 1)
    main = Piece("Striped", V, F, face_corner_uvs(F, uv), nearest_src(c, V, ["neck", "shoulder", "torso"]))
    fr = [s for _, _, _, ex in tails for s in ex]
    FV, FF = merge(fr)
    fuv = np.zeros((len(FV), 2)) + 0.5
    fringe = Piece("Striped_Fringe", FV, FF, face_corner_uvs(FF, fuv), nearest_src(c, FV, ["torso"]))
    return [main, fringe]


def bandana(c):
    """A bandana tied round the neck, knotted at the throat, its point hanging over the upper chest."""
    # Pushed out far enough that the band's top and bottom clear the neck where it widens (fit check, 11 Dec 2026).
    Q, radial, t, centre = neck_loop(c, 0.62, lift=0.0, out=0.0090, count=40)
    side = np.tile(v3(0, 0, 1), (len(Q), 1))
    V1, F1, uv1 = sweep(Q, side, ellipse(0.026, 0.0055, 8, 0.0))
    front = Q[np.argmin(np.abs(t))]
    knot = []
    kv, kf = ellipsoid_mesh(front + v3(0, -0.010, -0.004), (0.016, 0.011, 0.013), 8, 6)
    knot.append((kv, kf))
    for sx in (1, -1):
        a = front + v3(sx * 0.006, -0.018, -0.008)                 # in front of the shirt's placket
        b = a + v3(sx * 0.018, -0.012, -0.032)
        tv, tf = flat_tail(a, b, 0.016, 0.004)
        knot.append((tv, tf))
    # The point: a triangle of cloth over the collarbones, hanging from the band.
    rows, cols = 6, 9
    top_z = front[2] - 0.010
    pts = []
    for r in range(rows):
        f = r / (rows - 1)
        z = top_z - 0.105 * f
        half = 0.085 * (1 - f) + 0.004
        xs = np.linspace(-half, half, cols)
        A = np.stack([xs, np.full(cols, 0.02), np.full(cols, z)], 1)
        S = march_out(c.b.full, A, np.tile(v3(0, -1, 0), (cols, 1)), t_max=0.4)
        n = unit(gradient(c.b.full, S))
        pts.append(S + n * (0.026 - 0.012 * f))
    G = np.array(pts).reshape(-1, 3)
    FG = []
    for r in range(rows - 1):
        for k in range(cols - 1):
            a = r * cols + k
            FG.append((a, a + cols, a + cols + 1, a + 1))
    back = G + v3(0, 0.003, 0)
    GV = np.vstack([G, back])
    FB = [tuple(i + len(G) for i in reversed(f)) for f in FG]
    edges = boundary_edges(FG)
    FE = [(b, a, a + len(G), b + len(G)) for a, b in edges]
    V, F = merge([(V1, F1), (GV, FG + FB + FE)] + knot)
    uv = np.zeros((len(V), 2))
    uv[:, 0] = V[:, 0] / 0.05
    uv[:, 1] = V[:, 2] / 0.05
    return [Piece("Bandana", V, F, face_corner_uvs(F, uv), nearest_src(c, V, ["neck", "shoulder", "torso"]))]


def ellipsoid_mesh(centre, radii, seg=10, rings=6):
    V, F = [centre + v3(0, 0, -radii[2])], []
    for r in range(1, rings):
        a = math.pi * r / rings - math.pi / 2
        for s in range(seg):
            t = TAU * s / seg
            V.append(centre + v3(radii[0] * math.cos(a) * math.cos(t), radii[1] * math.cos(a) * math.sin(t), radii[2] * math.sin(a)))
    V.append(centre + v3(0, 0, radii[2]))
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


def flat_tail(a, b, w, t):
    d = unit(b - a)
    x = unit(np.cross(d, v3(0, -1, 0))) * w * 0.5
    y = unit(np.cross(d, x)) * t * 0.5
    V = np.array([a - x - y, a + x - y, a + x + y, a - x + y, b - x * 0.4 - y, b + x * 0.4 - y, b + x * 0.4 + y, b - x * 0.4 + y])
    F = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)]
    return V, F


# ------------------------------------------------------------------ hats (shells over each body's skull)

HATS = {
    #           rim height (head-local z) at the front, sides, back; ease over the scalp
    "Beanie": dict(front=0.042, sides=0.024, back=-0.022, ease=0.009),
    "Cap": dict(front=0.046, sides=0.032, back=0.004, ease=0.008),
    "Bucket": dict(front=0.040, sides=0.026, back=0.006, ease=0.011),
}


def rim_z(spec, phi):
    """The hat's rim height around the head: phi = 0 at the front, pi at the back."""
    c = np.cos(phi)
    return spec["sides"] + (spec["front"] - spec["sides"]) * np.clip(c, 0, 1) ** 1.5 + \
        (spec["back"] - spec["sides"]) * np.clip(-c, 0, 1) ** 1.5


def hat_shell(head, spec, cols=40, rows=12, extra=lambda phi, t: 0.0):
    """Rows of points over the skull from the rim (t=0) to the crown (t=1), `ease` outside the scalp."""
    k, o = head.k, head.origin
    C = v3(0, 0.012, 0.012)
    phi = TAU * np.arange(cols) / cols
    pts = np.zeros((rows, cols, 3))
    for r in range(rows):
        t = r / (rows - 1)
        for i, ph in enumerate(phi):
            zr = rim_z(spec, ph)
            horiz = v3(math.sin(ph), -math.cos(ph), 0.0)
            # Direction from the skull's centre: the rim's elevation, rising to straight up at the crown.
            elev0 = math.atan2(zr - C[2], 0.090)
            elev = elev0 + (math.pi / 2 - elev0) * (1 - (1 - t) ** 1.3)
            d = horiz * math.cos(elev) + v3(0, 0, 1) * math.sin(elev)
            pts[r, i] = C + d * 0.02
    flat = pts.reshape(-1, 3)
    D = unit(flat - C)
    A = np.tile(C, (len(flat), 1))
    S = march_out(lambda P: head.field(P * k + o) / k, A, D, t_max=0.3)
    N = unit(gradient(lambda P: head.field(P * k + o) / k, S))
    ph_t = [(ph, r / (rows - 1)) for r in range(rows) for ph in phi]
    add = np.array([extra(ph, t) for ph, t in ph_t])
    S = S + N * (spec["ease"] + add)[:, None]
    return S.reshape(rows, cols, 3), N.reshape(rows, cols, 3)


def grid_faces(rows, cols, closed=True):
    F = []
    for r in range(rows - 1):
        for i in range(cols if closed else cols - 1):
            i2 = (i + 1) % cols
            a, b = r * cols + i, r * cols + i2
            F.append((a, b, b + cols, a + cols))
    return F


def cap_top(V, F, ring_ids, centre):
    ci = len(V)
    V = np.vstack([V, centre])
    n = len(ring_ids)
    for i in range(n):
        F.append((ring_ids[i], ring_ids[(i + 1) % n], ci))
    return V, F


def shell_piece(head, name, S, N, inner_off, cols, rows, uv_scale=0.06):
    """A hat shell with thickness at the rim: outer grid, a crown cap, and a lip folding in at the rim."""
    k, o = head.k, head.origin
    outer = S.reshape(-1, 3)
    F = grid_faces(rows, cols)
    top = outer[-cols:].mean(0) + unit(N[-1].mean(0)) * 0.0
    V, F = cap_top(outer, F, list(range((rows - 1) * cols, rows * cols)), top)
    # Rim lip: from the outer rim, in toward the scalp.
    lip = S[0] - N[0] * inner_off
    base = len(V)
    V = np.vstack([V, lip])
    for i in range(cols):
        i2 = (i + 1) % cols
        F.append((i2, i, base + i, base + i2))
    F = orient_out(V, F, v3(0, 0.012, 0.012))
    Vb = V * k + o
    uv = np.zeros((len(V), 2))
    ang = np.arctan2(V[:, 0], -V[:, 1])
    uv[:, 0] = ang / TAU * 0.55 / uv_scale
    uv[:, 1] = V[:, 2] / uv_scale
    Fc = face_corner_uvs(F, uv, wrap_u=0.55 / uv_scale)
    return Piece(name, Vb, F, Fc, np.full(len(Vb), -1), bones={"Head": np.ones(len(Vb))})


def beanie(head):
    spec = HATS["Beanie"]
    cols, rows = 40, 12
    def extra(ph, t):
        cuff = 0.006 * (t < 0.30)
        slouch = 0.010 * t ** 2 * (0.5 - 0.5 * math.cos(ph))
        return cuff + slouch
    S, N = hat_shell(head, spec, cols, rows, extra)
    return [shell_piece(head, "Beanie", S, N, spec["ease"] - 0.001, cols, rows, 0.05)]


def cap(head):
    spec = HATS["Cap"]
    cols, rows = 40, 12
    S, N = hat_shell(head, spec, cols, rows, lambda ph, t: 0.006 * max(0.0, math.cos(ph)) * math.sin(math.pi * t))
    crown = shell_piece(head, "Cap", S, N, spec["ease"] - 0.001, cols, rows, 0.06)
    # Brim: from the front half of the rim, out and slightly down, curved at the sides.
    k, o = head.k, head.origin
    phi = TAU * np.arange(cols) / cols
    front = [i for i, ph in enumerate(phi) if math.cos(ph) > math.cos(math.radians(80))]
    front.sort(key=lambda i: math.atan2(math.sin(phi[i]), math.cos(phi[i])))
    rim = S[0, front]
    across = np.array([math.atan2(math.sin(phi[i]), math.cos(phi[i])) for i in front])
    reach = 0.072 * np.cos(np.clip(across / math.radians(80), -1, 1) * math.pi / 2) ** 0.7
    out_dir = unit(np.stack([np.sin(across) * 0.55, -np.cos(across), np.zeros_like(across)], 1))
    tip = rim + out_dir * reach[:, None] + v3(0, 0, -1)[None, :] * (0.010 + 0.012 * np.abs(np.sin(across)))[:, None]
    mid = 0.5 * (rim + tip) + v3(0, 0, 0.003)
    rows_b = [rim, mid, tip]
    m = len(front)
    top = np.vstack(rows_b)
    bot = top - v3(0, 0, 0.004)
    V = np.vstack([top, bot])
    F = grid_faces(3, m, closed=False)
    edges = boundary_edges(F)
    F = F + [tuple(i + 3 * m for i in reversed(f)) for f in F] + [(b, a, a + 3 * m, b + 3 * m) for a, b in edges]
    Vb = V * k + o
    uv = np.zeros((len(V), 2))
    uv[:, 0] = V[:, 0] / 0.05
    uv[:, 1] = V[:, 1] / 0.05
    brim = Piece("Cap_Brim", Vb, F, face_corner_uvs(F, uv), np.full(len(Vb), -1), bones={"Head": np.ones(len(Vb))})
    bv, bf = ellipsoid_mesh(S[-1].mean(0) + v3(0, 0, 0.002), (0.007, 0.007, 0.004), 8, 4)
    button = Piece("Cap_Button", bv * k + o, bf, face_corner_uvs(bf, np.zeros((len(bv), 2)) + 0.5),
                   np.full(len(bv), -1), bones={"Head": np.ones(len(bv))})
    return [crown, brim, button]


def bucket(head):
    spec = HATS["Bucket"]
    cols, rows = 40, 12
    S, N = hat_shell(head, spec, cols, rows, lambda ph, t: 0.003 * t)
    # A flat-topped crown: the upper rows pulled down toward a plane a little below the dome's top.
    ztop = S[-1, :, 2].mean() - 0.012
    for r in range(rows - 6, rows):
        w = (r - (rows - 7)) / 6
        S[r, :, 2] = np.minimum(S[r, :, 2], S[r, :, 2] * (1 - w) + ztop * w)
    crown = shell_piece(head, "Bucket", S, N, spec["ease"] - 0.001, cols, rows, 0.05)
    # Brim: all round, sloping down.
    k, o = head.k, head.origin
    rim = S[0]
    centre = rim.mean(0)
    out_dir = unit((rim - centre) * np.array([1, 1, 0]))
    rings = [rim, rim + out_dir * 0.030 + v3(0, 0, -0.016), rim + out_dir * 0.060 + v3(0, 0, -0.036)]
    top = np.vstack(rings)
    bot = top - v3(0, 0, 0.004)
    V = np.vstack([top, bot])
    F = grid_faces(3, cols)
    Fb = [tuple(i + 3 * cols for i in reversed(f)) for f in F]
    edges = boundary_edges(F)
    F = F + Fb + [(b, a, a + 3 * cols, b + 3 * cols) for a, b in edges]
    Vb = V * k + o
    uv = np.zeros((len(V), 2))
    uv[:, 0] = V[:, 0] / 0.05
    uv[:, 1] = V[:, 1] / 0.05
    brim = Piece("Bucket_Brim", Vb, F, face_corner_uvs(F, uv), np.full(len(Vb), -1), bones={"Head": np.ones(len(Vb))})
    return [crown, brim]


def hair_under_hat(head, hair_field, hat):
    """A hairstyle's field with everything under the hat removed, and what's left tucked under the hat's rim."""
    spec = HATS[hat]
    k, o = head.k, head.origin

    def f(Pb):
        P = (Pb - o) / k
        phi = np.arctan2(P[:, 0], -P[:, 1])
        zr = rim_z(spec, phi)
        above = P[:, 2] - (zr + 0.002)                        # > 0 under the hat
        near = np.clip(1 - (zr - P[:, 2]) / 0.025, 0, 1)        # within 2.5 cm below the rim
        scalp = head.field(Pb) / k
        tuck = scalp - spec["ease"] * 0.80                     # inside the hat's inner surface
        d = hair_field(Pb) / k
        d = np.maximum(d, above)
        d = np.where(near > 0, np.maximum(d, tuck * near + d * (1 - near)), d)
        return d * k
    return f


# ------------------------------------------------------------------ anchors

def anchors(ctx):
    """Where pets sit, as builder-space points with the bone they follow."""
    b, p, L = ctx.b, ctx.b.p, ctx.b.L
    x = p.shoulder_x * 0.86                               # out along the shoulder, clear of the jaw
    top = march_out(b.full, np.array([[x, L.shoulder[1] + 0.005, p.shoulder_z - 0.10]]), np.array([[0, 0, 1.0]]))[0]
    return {
        "ShoulderPet": dict(bone="LeftShoulder", position=top + v3(0, 0, 0.040)),   # clear of the shoulder as it moves
        "HoverPet": dict(bone="UpperChest", position=v3(-(p.shoulder_x + 0.16), L.eye[1] - 0.02, L.eye[2] + 0.03)),
    }


# ------------------------------------------------------------------ the catalogue

SLOTS = {"Hat": ["Beanie", "Cap", "Bucket"], "Scarf": ["ChunkyWrap", "Striped", "Bandana"],
         "Shirt": ["Tee", "Sweater", "ButtonUp"], "Pants": ["Jeans", "Cargo", "Shorts"]}
BUILDERS = {"Tee": tee, "Sweater": sweater, "ButtonUp": button_up, "Jeans": jeans, "Cargo": cargo, "Shorts": shorts,
            "ChunkyWrap": chunky_wrap, "Striped": striped, "Bandana": bandana}
HAT_BUILDERS = {"Beanie": beanie, "Cap": cap, "Bucket": bucket}


def hidden_template_vertices(ctx, piece, depth=1):
    """Template vertices the item covers well (its own source vertices, minus a band at its edges): body faces with
    every corner listed can be left undrawn under it."""
    src = piece.src[piece.src >= 0]
    covered = np.zeros(ctx.n, dtype=bool)
    covered[np.unique(src)] = True
    # Drop the outermost rings: vertices with a neighbour that isn't covered.
    for _ in range(depth):
        edge = np.array([covered[i] and not covered[ctx.nbr[i]].all() for i in range(ctx.n)])
        covered &= ~edge
    return np.where(covered)[0]
