"""The skin texture, painted in MakeHuman's UV layout (Claude Code, 12 Dec 2026), numpy only.

The texture is a tint: Unity multiplies it by the chosen skin tone, so plain skin is near white and features are
colour shifts: redder lips, cheeks, nose, ears, knuckles, elbows and knees; a dark lash line; the brows' shadow;
a faint beard shadow on the jaw and upper lip; the inside of the mouth dark; soft mottling so the skin isn't flat.
Shading from the shape (creases, nostrils, ears, between fingers) comes from an ambient-occlusion bake the builder
multiplies in.

Masks are evaluated at each texel's point on the body (found by rasterising the UV triangles), so they line up
across UV seams.
"""
import math

import numpy as np

from mq import face, geo, mh

BASE = 0.975                       # plain skin; palms and soles go up to 1


def raster(S, faces, face_uv, VT):
    """For each texel of an S x S texture (row 0 = top, v = 1): the triangle covering it (-1 if none), its corner
    vertex ids and barycentric weights. Quads split along 0-2."""
    tri_v, tri_t, tri_f = [], [], []
    for fi, (f, t) in enumerate(zip(faces, face_uv)):
        for k in range(1, len(f) - 1):
            tri_v.append((f[0], f[k], f[k + 1]))
            tri_t.append((t[0], t[k], t[k + 1]))
            tri_f.append(fi)
    tri_v = np.array(tri_v)
    tri_t = np.array(tri_t)
    tri_f = np.array(tri_f)
    uv = VT[tri_t] * S                                  # (n, 3, 2) in texels, v up
    uv[..., 1] = S - uv[..., 1]                         # rows down
    ids = -np.ones((S, S), dtype=np.int64)
    bary = np.zeros((S, S, 3), dtype=np.float32)
    for i, (a, b, c) in enumerate(uv):
        x0 = max(int(math.floor(min(a[0], b[0], c[0]))), 0)
        x1 = min(int(math.ceil(max(a[0], b[0], c[0]))), S - 1)
        y0 = max(int(math.floor(min(a[1], b[1], c[1]))), 0)
        y1 = min(int(math.ceil(max(a[1], b[1], c[1]))), S - 1)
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
        m = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
        ids[ys[m], xs[m]] = i
        bary[ys[m], xs[m]] = np.stack([l1[m], l2[m], l3[m]], 1)
    return tri_v, tri_f, ids, bary


def uv_islands(face_uv):
    """Each face's UV island (faces joined through shared UV corners), as small integers."""
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for t in face_uv:
        for k in t[1:]:
            ra, rb = find(t[0]), find(k)
            if ra != rb:
                parent[ra] = rb
    roots = [find(t[0]) for t in face_uv]
    ids = {r: i for i, r in enumerate(dict.fromkeys(roots))}
    return np.array([ids[r] for r in roots])


def dilate(img, covered, steps=10):
    """Grow the painted texels outward into the empty space around each UV island (so mipmaps don't bleed in black)."""
    img = img.copy()
    cov = covered.copy()
    for _ in range(steps):
        acc = np.zeros_like(img)
        cnt = np.zeros(cov.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            sh = np.roll(np.roll(cov, dy, 0), dx, 1)
            acc += np.roll(np.roll(img, dy, 0), dx, 1) * sh[..., None]
            cnt += sh
        grow = (~cov) & (cnt > 0)
        img[grow] = acc[grow] / cnt[grow][:, None]
        cov = cov | grow
    return img


def value_noise(P, scale, seed):
    """Smooth 3D value noise in about -1..1 at points P (n x 3), features about `scale` metres across."""
    rng = np.random.default_rng(seed)
    table = rng.uniform(-1, 1, 4096)
    perm = rng.permutation(4096)
    q = P / scale
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(ix, iy, iz):
        return table[perm[(perm[(perm[ix % 4096] + iy) % 4096] + iz) % 4096]]
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * h(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return out


def target_mask(name, lo=0.15, hi=0.5):
    """0..1 per body vertex: how much a MakeHuman target moves it (relative to its largest move)."""
    m = np.zeros(mh.NB)
    for nm in ([name] if isinstance(name, str) else name):
        idx, d = mh.target(nm)
        mag = np.linalg.norm(d, axis=1)
        keep = idx < mh.NB
        m[idx[keep]] = np.maximum(m[idx[keep]], mag[keep] / mag.max())
    return geo.sstep(m, lo, hi)


def paint(h, P, W, bones, S=2048, ao=None, beard=0.0, seed=3, stubble=None, v2=False):
    """The skin tint texture (S x S RGBA, row 0 = top) for body h with rest positions P (all vertices), weights W.
    ao: an optional S x S ambient-occlusion bake (1 = open) multiplied in. beard: 0..1, how strong the beard shadow
    is (the stocky design's beard is geometry; this is the shadow under and around it). stubble: a function giving how
    much hair colour shows on the scalp (0..1) at texel positions (under the hair, faded sides, the hairline).
    Returns the tint texture and the stubble mask (S x S RGBA, all channels the mask): where the skin takes on the
    hair colour (scalp, beard shadow, under the brows). Unity uses it as the Lit shader's detail mask.
    v2 (the new designs, 18 Dec 2026): a thin line where the closed lips meet instead of a dark slit, softer lip
    edges, the ears' tint on the ears only, the face's colour zones (a warmer, yellower forehead, a ruddier middle,
    a cooler jaw) and a fine pore grain."""
    b = mh.base()
    body_faces = [(f, t) for f, t, g in zip(b.faces, b.face_uv, b.face_group) if g == "body"]
    tri_v, tri_f, ids, bary = raster(S, [f for f, _ in body_faces], [t for _, t in body_faces], b.VT)
    covered = ids >= 0
    ti = ids[covered]
    bw = bary[covered].astype(np.float64)
    corners = tri_v[ti]                                       # (n, 3) vertex ids
    island = uv_islands([t for _, t in body_faces])[tri_f[ti]]

    def interp(per_vertex):
        x = np.asarray(per_vertex)
        if x.ndim == 1:
            return (x[corners] * bw).sum(1)
        return (x[corners] * bw[..., None]).sum(1)
    Pt = interp(P[:mh.NB])
    eyes = face.eye_frames(h)
    mid = 0.5 * (eyes["l"].centre + eyes["r"].centre)
    R = eyes["l"].radius
    col = np.full((len(Pt), 3), BASE)
    gloss = np.full(len(Pt), 0.55)                 # smoothness, in the alpha channel (Unity: Smoothness source = albedo alpha)

    def glossy(mask, value):
        nonlocal gloss
        m = np.clip(mask, 0, 1)
        gloss = gloss * (1 - m) + value * m

    def tint(mask, rgb, strength=1.0):
        nonlocal col
        m = np.clip(mask * strength, 0, 1)[:, None]
        col = col * (1 - m) + col * np.asarray(rgb)[None] * m

    # Per-vertex regions from MakeHuman's targets (they mark exactly the parts they reshape).
    cheeks_v = np.maximum(target_mask("cheek/l-cheek-volume-incr", 0.05, 0.6), target_mask("cheek/r-cheek-volume-incr", 0.05, 0.6))
    nose_v = target_mask("nose/nose-point-width-incr", 0.05, 0.6)
    if v2:
        # The outer ears only (the ear-scale target also moves the temple and neck around the ear).
        ears_v = target_mask([f"ears/{s_}-ear-{p_}" for s_ in "lr" for p_ in ("wing-incr", "flap-incr", "lobe-incr")],
                             0.02, 0.3)
    else:
        ears_v = np.maximum(target_mask("ears/l-ear-scale-incr", 0.02, 0.4), target_mask("ears/r-ear-scale-incr", 0.02, 0.4))
    lids_v = np.maximum(target_mask("eyes/l-eye-height2-incr", 0.05, 0.6), target_mask("eyes/r-eye-height2-incr", 0.05, 0.6))
    # Head-local coordinates (metres from between the eyes; x out to the character's left, y back, z up).
    L = Pt - mid
    lip, slit_v, inside_v = lip_masks(P, mid, L, v2=v2)
    inside = np.clip(interp(inside_v), 0, 1)
    slit = np.clip(interp(slit_v), 0, 1)
    # The mouth's inside and the sockets behind the eyes have their own UV islands: find them by where they sit.
    cavity = np.zeros(len(Pt))
    sockets = np.zeros(len(Pt))
    for k in np.unique(island):
        sel = island == k
        c = Pt[sel].mean(0) - mid
        if sel.sum() < 0.05 * len(Pt) and abs(c[0]) < 0.01 and -0.09 < c[2] < -0.04:
            cavity[sel] = 1.0
        elif sel.sum() < 0.05 * len(Pt) and 0.02 < abs(c[0]) < 0.045 and abs(c[2]) < 0.02:
            sockets[sel] = 1.0
    inside = np.maximum(inside, cavity)
    if v2:
        tint(lip, (0.90, 0.72, 0.70))
        tint(slit, (0.62, 0.44, 0.43))
        tint(inside, (0.48, 0.30, 0.29))
    else:
        tint(lip, (0.86, 0.66, 0.66))
        tint(slit, (0.50, 0.33, 0.32))
        tint(inside, (0.42, 0.26, 0.25))
    glossy(lip, 0.66 if v2 else 0.78)
    glossy(np.maximum(slit, inside), 0.0)
    tint(geo.sstep(interp(cheeks_v), 0.2, 1.0), (1.0, 0.90, 0.88), 0.55)
    tint(geo.sstep(interp(nose_v), 0.2, 1.0), (1.0, 0.91, 0.89), 0.5)
    glossy(geo.sstep(interp(nose_v), 0.2, 1.0), 0.68)
    forehead = geo.sstep(L[:, 2], 0.035, 0.060) * (1 - geo.sstep(L[:, 2], 0.11, 0.14)) * (1 - geo.sstep(np.abs(L[:, 0]), 0.03, 0.06))
    glossy(forehead * geo.sstep(-(L[:, 1]), -0.01, 0.01), 0.65)
    tint(geo.sstep(interp(ears_v), 0.2, 0.9), (1.0, 0.86, 0.84), 0.55)
    tint(geo.sstep(interp(lids_v), 0.2, 1.0), (0.94, 0.88, 0.90), 0.7)
    tint(sockets, (0.78, 0.58, 0.58))
    glossy(sockets, 0.8)
    # Lash lines: dark along the upper lid's edge, faint along the lower.
    for s in ("l", "r"):
        for grp, dark, width in ((f"helper-{s}-eyelashes-2", (0.30, 0.25, 0.25), 0.0011),
                                 (f"helper-{s}-eyelashes-1", (0.70, 0.62, 0.62), 0.0007)):
            G = face.lash_root_rows(h, grp)[0]
            d = _dist_polyline(Pt, G)
            tint(1 - geo.sstep(d, width * 0.5, width * 1.6), dark)
    # Where the hair colour shows through the skin: under the brows (the strands are geometry on top), the beard's
    # shadow and the scalp.
    hairy = np.zeros(len(Pt))
    for s in ("l", "r"):
        e = eyes[s]
        x = (Pt[:, 0] - e.centre[0]) * e.sx / R
        z = (Pt[:, 2] - e.centre[2]) / R
        front = geo.sstep(-(Pt[:, 1] - e.centre[1]), -0.6 * R, 0.4 * R)
        m = face.brow_mask(face.BROWS[h.name], x, z, soft=0.10) * front
        hairy = np.maximum(hairy, 0.45 * m)
    # Beard shadow: the jaw, chin and upper lip, below the cheekbones and in front of the ears, fading down the neck.
    menton = P[_menton()] - mid
    region = geo.sstep(-(L[:, 2] - (-0.040 - 0.45 * np.abs(L[:, 0]))), -0.004, 0.016)       # below the cheek line
    region *= 1 - geo.sstep(L[:, 1], 0.025, 0.045)                                          # in front of the ears
    region *= geo.sstep(L[:, 2] - (menton[2] - 0.035 + 0.25 * (L[:, 1] - menton[1])), 0.0, 0.020)  # down the neck
    region *= 1 - lip
    region *= 1 - inside
    hairy = np.maximum(hairy, region * (0.10 + 0.62 * beard))
    if stubble is not None:
        hairy = np.maximum(hairy, stubble(Pt))
    glossy(hairy, 0.30)
    if v2:
        # The face's colour zones: the forehead a little yellower, the middle third (cheeks, nose, ears) ruddier,
        # the jaw and upper lip cooler where a shaved beard sits under the skin.
        face_front = geo.sstep(-(L[:, 1]), -0.07, -0.03) * (1 - geo.sstep(np.abs(L[:, 0]), 0.07, 0.09))
        upper = geo.sstep(L[:, 2], 0.02, 0.05) * (1 - geo.sstep(L[:, 2], 0.10, 0.13))
        middle = geo.sstep(L[:, 2], -0.06, -0.035) * (1 - geo.sstep(L[:, 2], 0.0, 0.02))
        tint(upper * face_front, (1.0, 0.985, 0.94), 0.8)
        tint(middle * face_front * (1 - lip), (1.0, 0.95, 0.93), 0.8)
        tint(region, (0.97, 0.975, 1.0), 0.9)
        # Pores: a fine grain on the face, a little stronger on the nose and cheeks.
        g = value_noise(Pt, 0.0016, seed + 7)
        near_face = geo.sstep(-(L[:, 1]), -0.06, -0.02) * geo.sstep(L[:, 2], -0.13, -0.10)
        pores = near_face * (0.012 + 0.012 * geo.sstep(interp(nose_v) + interp(cheeks_v), 0.2, 0.8))
        col *= (1 - pores * np.clip(g, 0, None))[:, None]
    # Body: nipples, knuckles, elbows, knees warmer; palms and soles lighter.
    by = {bn.name: j for j, bn in enumerate(bones)}

    def mix(a, b_):
        return 4 * W[:mh.NB, by[a]] * W[:mh.NB, by[b_]]
    joints_v = np.zeros(mh.NB)
    for side in ("Left", "Right"):
        joints_v = np.maximum(joints_v, mix(f"{side}UpperArm", f"{side}LowerArm"))
        joints_v = np.maximum(joints_v, mix(f"{side}UpperLeg", f"{side}LowerLeg"))
        for f in ("Index", "Middle", "Ring", "Little"):
            joints_v = np.maximum(joints_v, mix(f"{side}Hand", f"{side}{f}Proximal"))
            joints_v = np.maximum(joints_v, mix(f"{side}{f}Proximal", f"{side}{f}Intermediate"))
    tint(np.clip(interp(joints_v), 0, 1), (1.0, 0.92, 0.90), 0.45)
    nip = _nipple_mask(P, Pt)
    tint(nip, (0.88, 0.72, 0.68))
    hands = np.zeros(mh.NB)
    for side in ("Left", "Right"):
        hands += W[:mh.NB, by[f"{side}Hand"]] + sum(W[:mh.NB, by[f"{side}{f}{p}"]] for f in ("Index", "Middle", "Ring", "Little", "Thumb")
                                                   for p in ("Proximal", "Intermediate", "Distal"))
    Nt = interp(geo.vertex_normals(P[:mh.NB], geo.triangles([f for f, _ in body_faces])[0]))
    palm = np.clip(interp(np.clip(hands, 0, 1)), 0, 1) * geo.sstep(-Nt[:, 2], 0.2, 0.7)
    sole = geo.sstep(-Nt[:, 2], 0.5, 0.9) * (1 - geo.sstep(Pt[:, 2] - P[:mh.NB, 2].min(), 0.02, 0.05))
    lift = np.clip(palm + sole, 0, 1)
    col = col + (1.0 - col) * lift[:, None] * 0.8
    glossy(lift, 0.35)
    # Soft mottling and a fine grain, so the skin isn't a flat colour.
    n1 = value_noise(Pt, 0.035, seed)
    n2 = value_noise(Pt, 0.009, seed + 1)
    n3 = value_noise(Pt, 0.060, seed + 2)
    col *= (1 + 0.025 * n1 + 0.010 * n2)[:, None]
    col *= (1 + 0.020 * np.stack([n3, -0.3 * n3, -0.6 * n3], 1))
    img = np.zeros((S, S, 4))
    img[..., 3] = 1.0
    img[covered, :3] = np.clip(col, 0, 1)
    img[covered, 3] = np.clip(gloss, 0, 1)
    if ao is not None:
        img[..., :3] *= ao[..., None]
        img[..., 3] *= 0.4 + 0.6 * ao                # creases are less shiny too
    img = dilate(img, covered, steps=12)
    mask = np.zeros((S, S, 4))
    mask[covered] = np.clip(hairy, 0, 1)[:, None]
    mask = dilate(mask, covered, steps=12)
    return img, mask


def lip_curves(P, mid, smooth=False):
    """The lips seen from the front, from MakeHuman's lip targets (they move exactly the lips): per x (metres from the
    midline), the upper lip's top edge, the line where the lips meet and the lower lip's bottom edge (z, relative to
    `mid`), and the mouth's half width. Also the lips' front (y)."""
    lu = target_mask("mouth/mouth-upperlip-volume-incr", 0.0, 1.0)
    ll = target_mask("mouth/mouth-lowerlip-volume-incr", 0.0, 1.0)
    B = P[:mh.NB] - mid
    is_lip = (lu > 0.5) | (ll > 0.5)
    front = B[is_lip, 1].min()
    xs = np.linspace(0, 0.030, 31)
    top, line, bot = [], [], []
    for x in xs:
        band = np.abs(np.abs(B[:, 0]) - x) < 0.0016
        lips_here = band & is_lip
        if lips_here.sum() < 4:
            top.append(np.nan); line.append(np.nan); bot.append(np.nan)
            continue
        near = band & (B[:, 1] < B[lips_here, 1].min() + 0.005)       # the front of the lips at this x
        up = near & (lu > 0.5)
        lo = near & (ll > 0.5)
        if smooth:
            # Closed lips (the new designs): the lower lip sits a few mm behind the upper, so take each lip's own front.
            for which, m in (("up", lu), ("lo", ll)):
                own = band & (m > 0.5)
                if own.sum() >= 2:
                    sel = own & (B[:, 1] < B[own, 1].min() + 0.005)
                    if which == "up":
                        up = sel
                    else:
                        lo = sel
        if up.sum() < 2 or lo.sum() < 2:
            top.append(np.nan); line.append(np.nan); bot.append(np.nan)
            continue
        top.append(B[up, 2].max())
        bot.append(B[lo, 2].min())
        # Where the lips meet: midway between the upper lip's lowest front point and the lower lip's highest.
        deep = band & (B[:, 1] < B[lips_here, 1].min() + 0.009)       # the lips' edges curl in behind the front
        ue = deep & (lu > 0.3)
        le = deep & (ll > 0.2)
        line.append(0.5 * (B[ue, 2].min() + B[le, 2].max()))
    top, line, bot = (np.array(a) for a in (top, line, bot))
    ok = ~np.isnan(top)
    # The mouth's corners: where the targets still move the lips a little (the 0.5 contours stop short of them).
    wide = ((lu > 0.12) | (ll > 0.12)) & (B[:, 1] < front + 0.016)
    half = np.abs(B[wide, 0]).max() * 0.97
    for a in (top, line, bot):
        a[~ok] = np.interp(xs[~ok], xs[ok], a[ok])
        a[:] = np.convolve(np.pad(a, 3, mode="edge"), np.ones(7) / 7, mode="valid")
    # The lower lip's lower edge is a smooth arc: fit a parabola (in x) to the measured edge.
    fit = ok & (xs < half * 0.85) if (ok & (xs < half * 0.85)).sum() >= 3 else ok
    c = np.polyfit(xs[fit], bot[fit], 2)
    bot[:] = np.polyval(c, xs)
    if smooth:
        # The upper lip's edge (the cupid's bow) and the meeting line as smooth even curves in x: the measured
        # edges step with the mesh's vertices, and the lips are only ~50 texels across in MakeHuman's UV layout.
        for a in (top, line):
            k = ok & (xs < half * 0.95)
            A = np.stack([xs[k] ** 0, xs[k] ** 2, xs[k] ** 4, xs[k] ** 6], 1) / np.array([1, 1e-4, 1e-8, 1e-12])
            sol, *_ = np.linalg.lstsq(A, a[k], rcond=None)
            a[:] = (np.stack([xs ** 0, xs ** 2, xs ** 4, xs ** 6], 1) / np.array([1, 1e-4, 1e-8, 1e-12])) @ sol
    fr = []
    for x in xs:
        band = (np.abs(np.abs(B[:, 0]) - x) < 0.0016) & is_lip
        fr.append(B[band, 1].min() if band.any() else np.nan)
    fr = np.array(fr)
    okf = ~np.isnan(fr)
    fr[~okf] = np.interp(xs[~okf], xs[okf], fr[okf])
    return xs, top, line, bot, half, fr


def lip_masks(P, mid, Q, v2=False):
    """The lips at points Q (texels, relative to `mid`): crisp-edged, tapering into the corners. And per body vertex
    (blended across triangles when painted): the dark line where the lips meet and the inside of the mouth."""
    xs, top, line, bot, half, front = lip_curves(P, mid, smooth=v2)

    def curves(X):
        ax = np.abs(X[:, 0])
        zt, zl, zb = (np.interp(ax, xs, a) for a in (top, line, bot))
        taper = geo.sstep(ax, half * 0.55, half * 1.0) ** 1.3
        return ax, zt + (zl - zt) * taper, zl, zb + (zl - zb) * taper, X[:, 1] - np.interp(ax, xs, front)
    ax, zt, zl, zb, behind = curves(Q)
    soft = 0.0012 if v2 else 0.0005
    lip = geo.sstep(Q[:, 2], zb - soft, zb + soft) * (1 - geo.sstep(Q[:, 2], zt - soft, zt + soft))
    lip *= (1 - geo.sstep(ax, half * 0.96, half * 1.06)) * (1 - geo.sstep(behind, 0.008, 0.012))
    L = P[:mh.NB] - mid
    ax, zt, zl, zb, behind = curves(L)
    across = 1 - geo.sstep(ax, half * 0.96, half * 1.06)
    d = np.abs(L[:, 2] - zl)
    # Between the lips: the edges curl in and the inner lips are visible through a ~1 mm gap; all of it dark.
    if v2:
        # Closed lips: a thin, soft line where they meet.
        slit = (1 - geo.sstep(d, 0.0003, 0.0009)) * geo.sstep(behind, 0.0005, 0.002) * across * (behind < 0.030)
    else:
        slit = (1 - geo.sstep(d, 0.0012, 0.0024)) * geo.sstep(behind, 0.0015, 0.004) * across * (behind < 0.030)
    inside = geo.sstep(behind, 0.004, 0.008) * (1 - geo.sstep(d, 0.004, 0.008)) * \
        (1 - geo.sstep(ax, half * 0.85, half * 1.0)) * (behind < 0.045)
    return lip, slit, inside


def _dist_polyline(Q, G):
    """Distance from points Q to the polyline G (k x 3)."""
    best = np.full(len(Q), np.inf)
    for a, b in zip(G[:-1], G[1:]):
        ab = b - a
        t = np.clip(((Q - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        d = np.linalg.norm(Q - (a + t[:, None] * ab), axis=1)
        best = np.minimum(best, d)
    return best


def _menton():
    from mq import human
    return human.landmarks().menton


def _nipple_mask(P, Pt):
    """Small discs on the chest: the most forward point of each pectoral, found on this body."""
    body = P[:mh.NB]
    out = np.zeros(len(Pt))
    zl = body[:, 2]
    top = zl.max()
    for sx in (1, -1):
        sel = (body[:, 0] * sx > 0.06) & (body[:, 0] * sx < 0.16) & (zl > top * 0.70) & (zl < top * 0.76)
        if not sel.any():
            continue
        cand = np.nonzero(sel)[0]
        c = body[cand[np.argmin(body[cand, 1])]]
        d = np.linalg.norm(Pt - c, axis=1)
        out = np.maximum(out, 1 - geo.sstep(d, 0.007, 0.012))
    return out
