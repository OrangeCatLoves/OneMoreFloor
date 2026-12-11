"""Hair and the stocky design's beard on the MakeHuman heads (Claude Code, 12 Dec 2026), numpy only.

The five hairstyles (owner, 10 Dec 2026: each body has its own hairstyle; the colour is swappable):
- Lean: tousled, swept to one side, with a fringe.
- Athletic: a short textured crop with faded sides.
- Stocky: a buzz cut, and a full beard.
- Tall: swept-back waves.
- Compact: short curls with faded sides.

Hair is a surface at some height above the scalp, measured out from a point inside the skull. Its grid follows the
hair's flow: the columns run the way the hair grows, out from a pole (the crown's whorl, or the front for swept-back
hair), so ridges along the columns read as clumps and the texture's streaks follow the flow. The grid is cut at the
style's edge, with the cut moved onto the edge so it is smooth, and the hair thins to nothing there. Faded sides are
painted on the scalp (see `scalp`). The beard is a shell over the body's own faces in the beard area.

Each body gets one hair texture (grey; Unity multiplies it by the hair colour): the hair in the top part, the beard
below it (Stocky only) and a flat patch for the brows. It carries the clumps' shading and the strands, and the
smoothness in its alpha.

Angles: polar angle from straight up and azimuth (0 = forward, 90 = the character's left), in degrees, around the
skull's centre C. Lengths are metres on a head 0.245 m tall, scaled by k for each head.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq import face, geo, mh


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def head_frame(h):
    """(mid, k, C): the point between the eyes, the head's size (1 = 0.245 m tall) and the skull's centre."""
    from mq import human
    e = face.eye_frames(h)
    mid = 0.5 * (e["l"].centre + e["r"].centre)
    k = human.head_height(h.P) / 0.245
    C = mid + np.array([0.0, 0.080, 0.018]) * k
    return mid, k, C


def angles(D):
    th = np.degrees(np.arccos(np.clip(D[..., 2], -1, 1)))
    ph = np.degrees(np.arctan2(D[..., 0], -D[..., 1]))
    return th, ph


def direction(th, ph):
    t, p = np.radians(th), np.radians(ph)
    return np.stack([np.sin(t) * np.sin(p), -np.sin(t) * np.cos(p), np.cos(t)], -1)


def periodic(ph, points):
    """Smooth periodic interpolation over azimuth (degrees) through (azimuth, value) points."""
    pts = sorted(points)
    xs = np.array([p for p, _ in pts], dtype=np.float64)
    ys = np.array([v for _, v in pts], dtype=np.float64)
    xs = np.concatenate([xs - 360, xs, xs + 360])
    ys = np.concatenate([ys, ys, ys])
    ph = (np.asarray(ph, dtype=np.float64) + 180.0) % 360.0 - 180.0
    i = np.clip(np.searchsorted(xs, ph, side="right") - 1, 0, len(xs) - 2)
    t = (ph - xs[i]) / (xs[i + 1] - xs[i])
    t = t * t * (3 - 2 * t)
    return ys[i] + (ys[i + 1] - ys[i]) * t


def clump_var(idx, seed):
    """A repeatable 0..1 value per clump number."""
    x = np.sin(np.asarray(idx, dtype=np.float64) * 12.9898 + seed * 78.233) * 43758.5453
    return x - np.floor(x)


# ------------------------------------------------------------------ styles

# The natural hairline (polar angle by azimuth, left side; mirrored): the forehead, a slight recession at the
# temples, sideburns in front of the ears, round above the ears, down to the nape.
BASE_LINE = [(0, 57), (22, 58), (40, 61), (54, 66), (62, 78), (67, 98), (77, 98), (82, 73), (92, 69), (108, 70),
             (122, 86), (140, 106), (160, 118), (180, 122)]

STYLES = {
    # pole: where the hair grows from (polar, azimuth). line: changes to the natural hairline (mirrored).
    # fringe: hair lying past the hairline (azimuth, polar; not mirrored). cut: where the hair stops on faded sides
    # (mirrored); below it, down to the hairline, the scalp gets stubble. edge: how far in the hair thins out.
    # grid: columns around the pole and degrees between rows.
    "Lean": dict(pole=(30, 150), line=[(0, 56), (22, 57)], cut=None, edge=0.008, grid=(200, 2.0),
                 fringe=[(-52, 60), (-38, 68), (-22, 74), (-8, 72), (6, 66), (20, 60), (34, 58)]),
    "Athletic": dict(pole=(24, 180), line=[(0, 55), (22, 56)], edge=0.006, fringe=None, grid=(200, 2.0),
                     cut=[(0, 90), (56, 66), (90, 63), (130, 74), (180, 92)]),
    "Stocky": dict(pole=(20, 180), line=[(0, 56), (54, 66), (60, 80), (65, 106), (84, 106), (88, 92), (94, 72)], cut=None,
                   edge=0.003, fringe=None, grid=(128, 3.0)),
    "Tall": dict(pole=(58, 0), line=[(0, 54), (22, 55), (40, 59)], cut=None, edge=0.007, fringe=None,
                 grid=(200, 2.0)),
    "Compact": dict(pole=(22, 180), line=[(0, 56), (22, 57)], edge=0.005, fringe=None, grid=(200, 2.0),
                    cut=[(0, 90), (56, 67), (90, 65), (130, 76), (180, 94)]),
}


def _mirrored(points):
    out = dict(points)
    for p, v in points:
        if 0 < p < 180:
            out[-p] = v
    return out


def hairline(name, ph):
    """The natural hairline: where the scalp ends."""
    ch = STYLES[name]["line"]
    lo, hi = min(p for p, _ in ch), max(p for p, _ in ch)
    pts = {p: v for p, v in _mirrored(BASE_LINE).items() if not (lo <= abs(p) <= hi)}
    pts.update(_mirrored(ch))
    return periodic(ph, list(pts.items()))


def _cut(name, ph):
    return periodic(ph, list(_mirrored(STYLES[name]["cut"]).items()))


def hair_edge(name, ph):
    """Where the hair geometry stops: the hairline, a fade's cut above it, or a fringe past it."""
    st = STYLES[name]
    e = hairline(name, ph)
    if st["cut"] is not None:
        e = np.minimum(e, _cut(name, ph))
    if st["fringe"] is not None:
        f = st["fringe"]
        a = (np.asarray(ph, dtype=np.float64) + 180.0) % 360.0 - 180.0
        lo, hi = f[0][0], f[-1][0]
        inside = (a > lo) & (a < hi)
        fr = np.interp(a, [p for p, _ in f], [v for _, v in f])
        e = np.where(inside, np.maximum(e, fr), e)
    return e


def stubble_mask(name, h, Pt):
    """How much of the hair colour shows on the scalp at skin points Pt (0..1): under the hair, a fade's stubble from
    the cut down to the hairline, and a soft band just past the hairline so the hair's edge blends into the skin."""
    st = STYLES[name]
    mid, k, C = head_frame(h)
    rel = Pt - C
    th, ph = angles(unit(rel))
    line = hairline(name, ph)
    s = 0.40 * (1 - geo.sstep(th, line - 1.0, line + 4.5))
    if st["cut"] is not None:
        cut = np.minimum(_cut(name, ph), line)
        fade = 1 - geo.sstep(th, cut, line + 0.5)
        s = np.where(th < line + 0.5, np.maximum(s, 0.30 + 0.62 * fade ** 0.8), s)
        s = np.where(th < cut, 0.92, s)
    else:
        s = np.where(th < line - 1.0, 0.92, s)
    near = (np.linalg.norm(rel, axis=1) < 0.16 * k) & (rel[:, 2] > -0.13 * k)
    return np.where(near, np.clip(s, 0, 1), 0.0)


# ------------------------------------------------------------------ casting onto the skin

def head_triangles(P, mid, k):
    b = mh.base()
    F = [f for f, g in zip(b.faces, b.face_group) if g == "body"]
    T, _ = geo.triangles(F)
    T = T[T.max(1) < mh.NB]
    c = P[T].mean(1)
    return T[c[:, 2] > mid[2] - 0.20 * k]


def cast_out(P, T, origin, D):
    """Distance from `origin` (inside the head) along each direction to the skin (inf if it misses). Uses Blender's
    BVH tree when running inside Blender."""
    try:
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
    except ImportError:
        O = np.repeat(origin[None], len(D), 0)
        return geo.raycast(O, D, P, T, chunk=max(1, int(1.5e6 / len(T))))[2]
    tree = BVHTree.FromPolygons([tuple(p) for p in P], [tuple(int(i) for i in t) for t in T], all_triangles=True)
    o = Vector(tuple(origin))
    out = np.full(len(D), np.inf)
    for i, d in enumerate(D):
        hit = tree.ray_cast(o, Vector(tuple(d)))
        if hit[0] is not None:
            out[i] = hit[3]
    return out


def flow_grid(pole, nu, vs):
    """Directions on a grid around `pole`: rows at angles vs (degrees) from the pole, nu columns around it.
    Returns D (rows x cols x 3), U (radians around) and V (radians from the pole)."""
    z = unit(pole)
    ref = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.9 else np.array([0.0, -1.0, 0.0])
    x = unit(np.cross(ref, z))
    y = np.cross(z, x)
    U = np.linspace(0, 2 * math.pi, nu, endpoint=False)
    V = np.radians(np.asarray(vs, dtype=np.float64))
    D = (np.cos(V)[:, None, None] * z[None, None] +
         np.sin(V)[:, None, None] * (np.cos(U)[None, :, None] * x[None, None] + np.sin(U)[None, :, None] * y[None, None]))
    return D, U, V


# ------------------------------------------------------------------ the surface

def surface(pos, g, origin):
    """The grid of points `pos` (rows x cols x 3) kept where g > 0, the outside nodes next to it moved onto g = 0.
    Columns wrap. Returns verts, faces (quads, and triangles at the edge) facing away from `origin`, per-face corner
    (u, v) in grid units 0..1, and each vertex's (row, col)."""
    rows, cols = g.shape
    inside = g > 0
    acc = np.zeros_like(pos)
    cnt = np.zeros(g.shape)
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if di:
            a = slice(0, rows - 1) if di > 0 else slice(1, rows)
            b = slice(1, rows) if di > 0 else slice(0, rows - 1)
            go, gn, po, pn = g[a], g[b], pos[a], pos[b]
        else:
            a = slice(None)
            go, po = g, pos
            gn, pn = np.roll(g, -dj, axis=1), np.roll(pos, -dj, axis=1)
        m = (go <= 0) & (gn > 0)
        t = np.clip(go / np.where(m, go - gn, -1.0), 0, 1)
        acc[a] += np.where(m[..., None], po + (pn - po) * t[..., None], 0)
        cnt[a] += m
    edge = (~inside) & (cnt > 0)
    pos = np.where(edge[..., None], acc / np.maximum(cnt, 1)[..., None], pos)
    used = inside | edge
    idx = -np.ones(g.shape, dtype=np.int64)
    idx[used] = np.arange(used.sum())
    verts = pos[used]
    rc = np.argwhere(used)
    faces, cuv = [], []
    for i in range(rows - 1):
        for j in range(cols):
            j2 = (j + 1) % cols
            corners = ((i, j), (i, j2), (i + 1, j2), (i + 1, j))
            if not any(inside[c] for c in corners):
                continue
            keep = [c for c in corners if idx[c] >= 0]
            if len(keep) < 3:
                continue
            q = [int(idx[c]) for c in keep]
            uv = [((j if c[1] == j else j + 1) / cols, c[0] / (rows - 1)) for c in keep]
            p = verts[q]
            n = np.cross(p[1] - p[0], p[-1] - p[0])
            if np.dot(n, p.mean(0) - origin) < 0:
                q, uv = q[::-1], uv[::-1]
            faces.append(tuple(q))
            cuv.append(uv)
    return verts, faces, cuv, rc


def ridges(U, V, n, sway=0.0, freq=3.0, seed=0, warp=0.5):
    """Clumps along the flow: n ridges around the pole (0..1, 1 = a ridge's crest) of uneven widths, swaying
    sideways along the flow by `sway` ridge widths; also each node's clump number."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 2 * math.pi, 5)
    s = sway * (2 * math.pi / n) * (np.sin(V * freq + ph[0]) + 0.45 * np.sin(V * freq * 2.3 + ph[1]))
    a = (U[None, :] + s[:, None]) * n / (2 * math.pi) + ph[2] / (2 * math.pi)
    # Uneven widths: warp with waves that fit around the pole a whole number of times (so it stays seamless).
    a = a + warp * 0.50 * n / (2 * math.pi * 3) * np.sin(2 * math.pi * a * 3 / n + ph[3]) \
          + warp * 0.35 * n / (2 * math.pi * 7) * np.sin(2 * math.pi * a * 7 / n + ph[4])
    crest = 0.5 + 0.5 * np.cos(2 * math.pi * a)
    return crest, np.floor(a + 0.5)


def blobs(D, pole, k, spacing, size_along, size_across, height, lean=0.0, seed=0, limit=None):
    """Bumps over the grid (curls, tufts): about `spacing` apart, each an ellipse (along the flow x across),
    about `height` high; lean > 0 makes them rise towards their tip (along the flow). Combined with max. Returns the
    height field and each node's closeness to a bump's centre (0..1)."""
    rng = np.random.default_rng(seed)
    R = 0.1 * k
    flat = D.reshape(-1, 3)
    pz = unit(pole)
    target = 4 * math.pi / (spacing / R) ** 2
    cand = unit(rng.normal(size=(int(8 * target), 3)))
    if limit is not None:
        cand = cand[np.degrees(np.arccos(np.clip(cand @ pz, -1, 1))) < limit]
    min_cos = math.cos(spacing / R)
    acc = np.zeros((len(cand), 3))
    n = 0
    for c in cand:
        if n and (acc[:n] @ c).max() > min_cos:
            continue
        acc[n] = c
        n += 1
    acc = acc[:n]
    field = np.zeros(len(flat))
    crest = np.zeros(len(flat))
    reach = math.cos(max(size_along, size_across) * 1.05 / R)
    for c in acc:
        near = np.nonzero(flat @ c > reach)[0]
        if not len(near):
            continue
        e_v = c * (pz @ c) - pz
        e_v = unit(e_v) if np.linalg.norm(e_v) > 1e-6 else unit(np.cross(pz, [1.0, 0.0, 0.0]))
        e_u = np.cross(c, e_v)
        d = (flat[near] - c) * R
        al = d @ e_v / size_along
        ac = d @ e_u / size_across
        rho = np.sqrt(al ** 2 + ac ** 2)
        inside = rho < 1
        hgt = height * rng.uniform(0.75, 1.15)
        prof = np.clip(1 - rho ** 2, 0, 1) ** 1.2 * (1 + lean * np.clip(al, -1, 1)) / (1 + lean)
        field[near] = np.maximum(field[near], hgt * prof)
        crest[near] = np.maximum(crest[near], np.where(inside, 1 - rho, 0))
    return field.reshape(D.shape[:2]), crest.reshape(D.shape[:2])


def thickness(name, D, pole, th, ph, U, V, g, k):
    """The hair's height above the scalp (metres) per grid node, its shading (1 = plain) and smoothness, and the
    edge field g (pointed tips move it)."""
    fwd = np.cos(np.radians(ph))
    top = 1 - geo.sstep(th, 30, 100)
    over = th - hairline(name, ph)                        # > 0: past the natural hairline (a fringe)
    fringe = geo.sstep(hair_edge(name, ph) - hairline(name, ph), 1.0, 5.0)
    nape = geo.sstep(-fwd, 0.4, 0.8)
    if name == "Lean":
        lk, sh = locks(D, pole, k, 0.0085, 0.030, 0.0080, 0.0055, jitter=22, seed=1, limit=150)
        crest, cid = ridges(U, V, 26, sway=0.4, freq=3.0, seed=2)
        base = 0.004 + 0.013 * top + 0.005 * top * geo.sstep(fwd, -0.2, 0.9)
        t = base + lk / k
        g = g + (0.0055 * fringe + 0.004 * nape + 0.0008) * k * (crest ** 2 - 0.35) * (0.4 + 0.6 * clump_var(cid, 1))
        shade = 0.70 + 0.30 * sh
        gloss = 0.22 + 0.25 * sh ** 2
    elif name == "Athletic":
        lk, sh = locks(D, pole, k, 0.0060, 0.012, 0.0055, 0.0030, jitter=30, seed=3, limit=130)
        base = 0.0030 + 0.0068 * geo.sstep(-(th - 60), -4, 14) + 0.002 * top * geo.sstep(fwd, 0, 1)
        t = base + lk / k * geo.sstep(-(th - 64), -2, 8)
        shade = 0.72 + 0.28 * sh
        gloss = 0.20 + 0.22 * sh ** 2
    elif name == "Stocky":
        fine, _ = ridges(U, V, 160, sway=2.0, freq=9.0, seed=4)
        t = np.full(th.shape, 0.0016) + 0.0002 * fine
        shade = 0.88 + 0.12 * fine
        gloss = np.full(th.shape, 0.18)
    elif name == "Tall":
        lk, sh = locks(D, pole, k, 0.0090, 0.034, 0.0085, 0.0045, jitter=10, seed=5, limit=178)
        crest, cid = ridges(U, V, 26, sway=0.5, freq=3.0, seed=6)
        lift = geo.sstep(fwd, 0.1, 0.95) * geo.sstep(-(th - 60), -6, 16)
        # Waves: crests across the flow, about 4 cm apart, bending slowly around the head.
        phase = 0.9 * np.sin(U * 2 + 0.4)[None, :] + 0.5 * np.sin(U * 5 + 1.1)[None, :]
        wave = np.sin(V[:, None] * 0.1 / 0.040 * 2 * math.pi + phase)
        base = 0.004 + 0.011 * top + 0.012 * lift
        t = base + lk / k + 0.0022 * wave * geo.sstep(V, 0.15, 0.4)[:, None]
        g = g + 0.005 * nape * k * (crest ** 1.5 - 0.4) * (0.5 + 0.5 * clump_var(cid, 5))
        shade = (0.72 + 0.28 * sh) * (0.90 + 0.10 * wave)
        gloss = (0.25 + 0.25 * sh ** 2) * (0.8 + 0.2 * wave)
    elif name == "Compact":
        bump, crest = blobs(D, pole, k, 0.0070 * k, 0.0056 * k, 0.0056 * k, 0.0045 * k, seed=7, limit=120)
        base = 0.0030 + 0.0065 * geo.sstep(-(th - 62), -4, 12)
        t = base + bump / k * geo.sstep(-(th - 66), -2, 8)
        b = np.clip(crest * 1.5, 0, 1)
        shade = 0.72 + 0.28 * b
        gloss = 0.18 + 0.20 * b
    t = t * (1 - 0.55 * geo.sstep(over, 0, 6))           # a fringe lies flatter
    return t * k, shade, gloss, g


def build_hair(h, name, detail=4):
    """The style's hair: verts, faces, corner uv (grid units 0..1); and its shading and smoothness on a grid
    `detail` times finer, for the texture."""
    st = STYLES[name]
    nu, step = st["grid"]
    P = h.P[:mh.NB]
    mid, k, C = head_frame(h)
    T = head_triangles(P, mid, k)
    pole = direction(*st["pole"])
    ring = np.arange(-180, 180, 1.0)
    edge_dirs = direction(hair_edge(name, ring), ring)
    vmax = min(179.0, float(np.degrees(np.arccos(np.clip(edge_dirs @ pole, -1, 1))).max()) + 10.0)
    rows = int(math.ceil(vmax / step)) + 1

    def grid(nr, nc):
        vs = np.linspace(0.5, vmax, nr)
        D, U, V = flow_grid(pole, nc, vs)
        th, ph = angles(D)
        g = np.radians(hair_edge(name, ph) - th) * 0.1 * k
        t, shade, gloss, g = thickness(name, D, pole, th, ph, U, V, g, k)
        return D, t, shade, gloss, g
    D, t, _, _, g = grid(rows, nu)
    r = cast_out(P, T, C, D.reshape(-1, 3)).reshape(rows, nu)
    g = np.where(np.isfinite(r), g, -1.0)
    r = np.where(np.isfinite(r), r, 0.1 * k)
    t_min = 0.0004 * k
    t = t_min + (t - t_min) * geo.sstep(g, 0.0, st["edge"] * k)
    verts, faces, cuv, rc = surface(C + D * (r + t)[..., None], g, C)
    _, _, shade, gloss, gd = grid((rows - 1) * detail + 1, nu * detail)
    shade = shade * (0.70 + 0.30 * geo.sstep(gd, 0.0, st["edge"] * k))      # darker roots where the hair thins
    return SimpleNamespace(verts=verts, faces=faces, cuv=cuv, shade=shade, gloss=gloss, rows=shade.shape[0],
                           cols=shade.shape[1])


# ------------------------------------------------------------------ beard

def clip_faces(faces, g):
    """Cut a mesh's faces to where g > 0, along g = 0: each new vertex is (a, b, t), the point t of the way from
    vertex a to vertex b (a == b for kept vertices); cut edges share their new vertex between faces. Faces with
    more than four corners are split into triangles."""
    src, keep_id, edge_id, out = [], {}, {}, []
    for f in faces:
        poly = []
        n = len(f)
        for i in range(n):
            a, b = f[i], f[(i + 1) % n]
            if g[a] > 0:
                if a not in keep_id:
                    keep_id[a] = len(src)
                    src.append((a, a, 0.0))
                poly.append(keep_id[a])
            if (g[a] > 0) != (g[b] > 0):
                key = (min(a, b), max(a, b))
                if key not in edge_id:
                    p, q = key
                    edge_id[key] = len(src)
                    src.append((p, q, float(g[p] / (g[p] - g[q]))))
                poly.append(edge_id[key])
        if len(poly) in (3, 4):
            out.append(tuple(poly))
        elif len(poly) > 4:
            out.extend((poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1))
    return src, out


BEARD_EDGES = dict(upper=0.004, back=0.008, lower=0.016, mouth=0.0025, nose=0.003)


def beard_region(h):
    """Per body vertex: the beard's edges as fields (metres, > 0 inside): upper (cheeks, under the nose), back
    (in front of the ears), lower (the neck), mouth, nose; and the beard's thickness before thinning at its edges."""
    from mq import human, skin
    P = h.P[:mh.NB]
    mid, k, C = head_frame(h)
    L = (P - mid) / k
    x, y, z = L[:, 0], L[:, 1], L[:, 2]
    ax = np.abs(x)
    az = np.degrees(np.arctan2(ax, -(y - 0.060)))           # 0 = the front, about 90 = just in front of the ear
    xs, top, line, bot, half, front = skin.lip_curves(h.P, mid)
    top_c = np.interp(0.0, xs, top) / k
    bot_c = np.interp(0.0, xs, bot) / k
    half = half / k
    menton = (P[human.landmarks().menton] - mid)[2] / k
    # Up the cheeks to meet the hair's sideburns (which end about level with the eyes, just in front of the ears).
    upper = np.interp(az, [0, 10, 17, 24, 38, 58, 72, 82, 90, 100],
                      [top_c + 0.013, top_c + 0.012, top_c + 0.003, top_c + 0.004, -0.040, -0.024, -0.004,
                       0.018, 0.028, 0.030])
    lower = np.interp(az, [0, 30, 55, 75, 95], [menton - 0.026, menton - 0.024, menton - 0.016, -0.088, -0.040])
    mouth = np.hypot(x / (half * 1.08), (z - 0.5 * (top_c + bot_c)) / (0.5 * (top_c - bot_c) + 0.0025)) - 1.0
    mouth = np.where(z > top_c - 0.001, mouth + 0.8, mouth)
    nose = skin.target_mask("nose/nose-scale-horiz-incr", 0.02, 0.4)[:mh.NB]
    fields = dict(upper=(upper - z) * k, back=(99 - az) * 0.0011 * k, lower=(z - lower) * k,
                  mouth=mouth * 0.010 * k, nose=(0.5 - nose) * 0.012 * k)
    chin = geo.sstep(-(z - menton), -0.050, -0.015) * (1 - geo.sstep(ax, 0.030, 0.070))
    under = geo.sstep(-(z - menton), 0.0, 0.025)
    t = (0.0045 + 0.0045 * chin + 0.0008 * geo.sstep(az, 40, 80) - 0.0025 * geo.sstep(az, 80, 95)
         + 0.0030 * under * (0.5 + 0.5 * geo.sstep(ax, 0.02, 0.06))) * k
    mous = (z > top_c - 0.002) & (ax < half * 1.4)
    t = np.where(mous, 0.0036 * k, t)
    return fields, t


def beard_uv(L):
    """Per point (relative to the eyes, in head units): (u, v) over the beard's own texture area (a cylinder
    around an axis behind the jaw)."""
    az = np.degrees(np.arctan2(L[:, 0], 0.12 - L[:, 1]))
    return np.stack([np.clip((az + 62) / 124.0, 0, 1), np.clip((L[:, 2] + 0.20) / 0.22, 0, 1)], 1)


def beard_clumps(u, v):
    """Clumps running down the beard (0..1 crest, uneven widths, no regular pattern) and a value per clump."""
    n = 56.0
    a = (u + 0.0025 * np.sin(v * 23 + 1.3) + 0.0015 * np.sin(v * 61 + 0.4)) * n
    a = a + 0.30 * np.sin(2 * math.pi * a / 5.3 + 0.7) + 0.18 * np.sin(2 * math.pi * a / 2.3 + 2.1)
    var = clump_var(np.floor(a + 0.5), 3)
    # Each clump is broken into shorter lengths at its own spacing, so no line runs the whole beard.
    seg = (v * (14 + 10 * var) + var * 7.0) % 1.0
    brk = 0.75 + 0.25 * geo.sstep(np.minimum(seg, 1 - seg), 0.0, 0.18)
    return (0.5 + 0.5 * np.cos(2 * math.pi * a)) * brk, var


def build_beard(h, faces):
    """The full beard: a shell over the body's faces in the beard area, cut cleanly along its edges. Returns verts,
    faces, per-vertex uv (0..1 over the beard's area), each vertex's source (a, b, t) on the body, and its taper."""
    P = h.P[:mh.NB]
    mid, k, C = head_frame(h)
    fields, t = beard_region(h)
    g = np.minimum.reduce(list(fields.values()))
    body = [f for f in faces if max(f) < mh.NB]
    near = [f for f in body if (g[list(f)] > -0.01 * k).any()]
    src, nf = clip_faces(near, g)
    a = np.array([s[0] for s in src])
    b = np.array([s[1] for s in src])
    w = np.array([s[2] for s in src])[:, None]
    T, _ = geo.triangles(body)
    N = geo.vertex_normals(P, T)
    pos = P[a] * (1 - w) + P[b] * w
    nrm = unit(N[a] * (1 - w) + N[b] * w)
    taper = np.ones(len(src))
    for key, length in BEARD_EDGES.items():
        f = fields[key][a] * (1 - w[:, 0]) + fields[key][b] * w[:, 0]
        taper *= geo.sstep(f, 0.0, length * k)
    L = (pos - mid) / k
    uv = beard_uv(L)
    crest, var = beard_clumps(uv[:, 0], uv[:, 1])
    tt = (t[a] * (1 - w[:, 0]) + t[b] * w[:, 0]) * (0.90 + 0.10 * crest) * (0.94 + 0.12 * var)
    tt = 0.0003 * k + (tt - 0.0003 * k) * taper
    verts = pos + nrm * tt[:, None]
    return SimpleNamespace(verts=verts, faces=nf, uv=uv, src=src, taper=taper)


# ------------------------------------------------------------------ texture

BROW_UV = (0.985, 0.015)     # a flat patch for the brows


def layout(has_beard):
    """(hair v range, beard v range or None) in the texture."""
    return ((0.30, 1.0), (0.0, 0.28)) if has_beard else ((0.0, 1.0), None)


def strands(w, hgt, cycles, seed=5):
    """Streaks along v (0..1), periodic across u: (cycles across the width, weight) pairs."""
    rng = np.random.default_rng(seed)
    X, Y = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(hgt) + 0.5) / hgt)
    val = np.zeros((hgt, w))
    total = 0.0
    for f, a in cycles:
        for _ in range(2):
            ph = rng.uniform(0, 2 * math.pi)
            wob = int(rng.integers(2, 6))
            val += a * np.sin(2 * math.pi * f * (X + 0.003 * np.sin(2 * math.pi * wob * Y + ph)) + ph)
            total += a
    return 0.5 + 0.5 * val / total


def _raster(rows, cols, faces, VT):
    """For a rows x cols image (row 0 = v 1): the triangle over each texel (-1 if none), triangles' corners and the
    barycentric weights."""
    tri_v = []
    for f in faces:
        for i in range(1, len(f) - 1):
            tri_v.append((f[0], f[i], f[i + 1]))
    tri_v = np.array(tri_v)
    uv = VT[tri_v] * np.array([cols, rows])
    uv[..., 1] = rows - uv[..., 1]
    ids = -np.ones((rows, cols), dtype=np.int64)
    bary = np.zeros((rows, cols, 3))
    for i, (a, b, c) in enumerate(uv):
        x0, x1 = max(int(math.floor(min(a[0], b[0], c[0]))), 0), min(int(math.ceil(max(a[0], b[0], c[0]))), cols - 1)
        y0, y1 = max(int(math.floor(min(a[1], b[1], c[1]))), 0), min(int(math.ceil(max(a[1], b[1], c[1]))), rows - 1)
        if x1 < x0 or y1 < y0:
            continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        px, py = xs + 0.5, ys + 0.5
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d
        l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d
        l3 = 1 - l1 - l2
        m = (l1 >= -1e-3) & (l2 >= -1e-3) & (l3 >= -1e-3)
        ids[ys[m], xs[m]] = i
        bary[ys[m], xs[m]] = np.stack([l1[m], l2[m], l3[m]], 1)
    return tri_v, ids, bary


def hair_texture(hair, beard=None, S=2048):
    """The body's hair texture (S x S RGBA, row 0 = top): grey (x the hair colour in Unity), smoothness in alpha."""
    img = np.zeros((S, S, 4))
    img[..., :3] = 0.85
    img[..., 3] = 0.40
    hv, bv = layout(beard is not None)
    r0, r1 = int(round((1 - hv[1]) * S)), int(round((1 - hv[0]) * S))
    hh = r1 - r0
    rows, cols = hair.rows, hair.cols
    yy = np.linspace(0, rows - 1, hh)[::-1]                  # the image's top row = v 1 = the grid's last row
    i0 = np.clip(np.floor(yy).astype(int), 0, rows - 2)
    fy = yy - i0
    gc = (np.arange(S) + 0.5) / S * cols
    j0 = np.floor(gc).astype(int) % cols
    j1 = (j0 + 1) % cols
    fx = gc - np.floor(gc)

    def sample(a):
        top = a[i0][:, j0] * (1 - fx) + a[i0][:, j1] * fx
        bot = a[i0 + 1][:, j0] * (1 - fx) + a[i0 + 1][:, j1] * fx
        return top * (1 - fy)[:, None] + bot * fy[:, None]
    sh = sample(hair.shade)
    gl = sample(hair.gloss)
    st = strands(S, hh, [(150, 0.35), (320, 0.3), (520, 0.25)], seed=11)
    img[r0:r1, :, :3] = (sh * (0.80 + 0.30 * st))[..., None]
    img[r0:r1, :, 3] = gl * (0.75 + 0.35 * st)
    if beard is not None:
        b0, b1 = int(round((1 - bv[1]) * S)), int(round((1 - bv[0]) * S))
        sub = b1 - b0
        # Clumps per texel, from the texel's own beard uv; the root darkening from the mesh.
        u = (np.arange(S) + 0.5) / S
        v = 1 - (np.arange(sub) + 0.5) / sub
        Uu, Vv = np.meshgrid(u, v)
        crest, var = beard_clumps(Uu, Vv)
        tri_v, ids, bary = _raster(sub, S, beard.faces, beard.uv)
        taper = np.ones((sub, S))
        cov = ids >= 0
        taper[cov] = (beard.taper[tri_v[ids[cov]]] * bary[cov]).sum(1)
        stb = strands(S, sub, [(380, 0.35), (760, 0.3), (1100, 0.25)], seed=13)
        shade = (0.86 + 0.14 * crest ** 0.5) * (0.93 + 0.07 * var) * (0.70 + 0.30 * taper)
        img[b0:b1, :, :3] = (shade * (0.78 + 0.32 * stb))[..., None]
        img[b0:b1, :, 3] = (0.30 + 0.15 * crest) * (0.75 + 0.35 * stb)
    px, py = int(BROW_UV[0] * S), int((1 - BROW_UV[1]) * S)
    img[py - 24:py + 24, px - 24:px + 24, :3] = 0.80
    img[py - 24:py + 24, px - 24:px + 24, 3] = 0.35
    return np.clip(img, 0, 1)


def mesh_uv(hair, beard=None):
    """The texture's corner UVs for the hair's faces, and per-vertex UVs for the beard."""
    hv, bv = layout(beard is not None)
    cuv = [[(u, hv[0] + v * (hv[1] - hv[0])) for u, v in f] for f in hair.cuv]
    buv = None
    if beard is not None:
        buv = np.stack([beard.uv[:, 0], bv[0] + beard.uv[:, 1] * (bv[1] - bv[0])], 1)
    return cuv, buv


def locks(D, pole, k, spacing, half_len, half_wid, height, jitter=0.0, tip=0.6, seed=0, limit=None, count=None):
    """Locks of hair lying along the flow (away from the pole), overlapping like roof tiles: each a rounded strip
    `half_len` x `half_wid` (metres, head units) that rises from its root, narrows towards its tip and ends in a
    small step onto the lock below; turned off the flow by up to `jitter` degrees. Combined with max. Returns the
    height field (metres) and the shading of the locks (1 on a lock's crown, 0 in the grooves between them)."""
    rng = np.random.default_rng(seed)
    R = 0.1 * k
    flat = D.reshape(-1, 3)
    pz = unit(pole)
    target = 4 * math.pi / (spacing * k / R) ** 2
    cand = unit(rng.normal(size=(int(6 * target), 3)))
    if limit is not None:
        cand = cand[np.degrees(np.arccos(np.clip(cand @ pz, -1, 1))) < limit]
    min_cos = math.cos(spacing * k / R)
    acc = np.zeros((len(cand), 3))
    n = 0
    for c in cand:
        if n and (acc[:n] @ c).max() > min_cos:
            continue
        acc[n] = c
        n += 1
    acc = acc[:n]
    field = np.zeros(len(flat))
    shade = np.zeros(len(flat))
    reach = math.cos(max(half_len, half_wid) * k * 1.05 / R)
    for c in acc:
        near = np.nonzero(flat @ c > reach)[0]
        e_v = c * (pz @ c) - pz
        if not len(near) or np.linalg.norm(e_v) < 1e-6:
            continue
        e_v = unit(e_v)
        e_u = np.cross(c, e_v)
        a = math.radians(rng.uniform(-jitter, jitter))
        e_v, e_u = e_v * math.cos(a) + e_u * math.sin(a), e_u * math.cos(a) - e_v * math.sin(a)
        d = (flat[near] - c) * R / k
        L = rng.uniform(0.75, 1.2) * half_len
        al = d @ e_v / L                                       # -1 at the root, 1 at the tip
        wid = half_wid * rng.uniform(0.8, 1.2) * (1 - 0.55 * geo.sstep(al, -0.2, 1.0))
        ac = d @ e_u / wid
        across = np.clip(1 - ac ** 2, 0, 1)
        along = geo.sstep(al, -1.0, -0.3) * (1 - 0.8 * geo.sstep(al, 0.35, 1.0)) * (np.abs(al) < 1)
        hgt = height * k * rng.uniform(0.7, 1.15)
        val = hgt * np.sqrt(across) * along
        better = val > field[near]
        field[near] = np.where(better, val, field[near])
        shade[near] = np.where(better, across ** 0.35 * (0.55 + 0.45 * along), shade[near])
    return field.reshape(D.shape[:2]), shade.reshape(D.shape[:2])
