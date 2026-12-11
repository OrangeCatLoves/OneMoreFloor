"""What every body wears under its gear: trunks and sneakers, fitted to each MakeHuman body (Claude Code, 12 Dec 2026).

- Trunks: a shell over the body's own faces around the hips, cut cleanly at the waist and at a third of the way down
  each thigh, lifted a few millimetres off the skin (more for the waistband), with a hem folded back to the skin so
  the edges have thickness. Each vertex takes its skin weights from the body points it sits over, so the trunks
  bend exactly like the skin under them.
- Sneakers (the owner, 10 Dec 2026: the same sneakers on every body): a field per foot (sole, toe box, instep, heel
  counter, the opening, laces) sized from that body's foot, meshed in Blender. The foot faces inside are dropped
  from the body, since the shoes are always on.

Coordinates: metres, z up, the character faces -y, its left is +x. Rest = the T-pose the bodies are exported in.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq import geo, mh
from mq.groom import clip_faces, unit
from mq.sdf import sd_box, sd_capsule, sd_ellipsoid, smax, smin, v3


def bone_map(bones):
    return {b.name: b for b in bones}


# ------------------------------------------------------------------ trunks

# lift: the shell's height over the skin (band: at the waistband); hem: where the open edges fold back to the skin;
# hug: how much further than its lift the smoothed shell may stand off the skin (so it can't bridge creases);
# hide: how far inside its edges the skin under the trunks isn't drawn while they're worn.
TRUNKS = dict(lift=0.0028, band=0.0048, band_height=0.024, top=0.082, back_rise=0.010, leg_cut=0.30, hem=0.0009,
              hug=0.0015, hide=0.012)


def trunks_fields(P, bones, spec=TRUNKS):
    """Per body vertex: the trunks' edges as fields (metres, > 0 inside): the waist, and each leg's opening."""
    B = bone_map(bones)
    hips = 0.5 * (B["LeftUpperLeg"].head + B["RightUpperLeg"].head)
    rel = P - hips
    az = np.arctan2(rel[:, 0], -rel[:, 1])
    top = spec["top"] + spec["back_rise"] * (1 - np.cos(az)) / 2
    waist = top - rel[:, 2]
    leg = np.full(len(P), 1.0)
    for side, nm in ((1, "Left"), (-1, "Right")):
        a, b = B[f"{nm}UpperLeg"].head, B[f"{nm}LowerLeg"].head
        axis = b - a
        L = np.linalg.norm(axis)
        t = (P - a) @ axis / (L * L)
        mine = P[:, 0] * side > 0
        leg = np.where(mine, (spec["leg_cut"] - t) * L, leg)
    return dict(waist=waist, leg=leg)


def build_trunks(h, faces, W, bones, spec=TRUNKS):
    """The trunks: verts, faces, skin weights (n x bones), each vertex's source on the body (a, b, t), and the body
    vertices they hide."""
    P = h.P[:mh.NB]
    fields = trunks_fields(P, bones, spec)
    g = np.minimum(fields["waist"], fields["leg"])
    body = [f for f in faces if max(f) < mh.NB]
    near = [f for f in body if (g[list(f)] > -0.01).any()]
    src, nf = clip_faces(near, g)
    a = np.array([s[0] for s in src])
    b = np.array([s[1] for s in src])
    w = np.array([s[2] for s in src])[:, None]
    T, _ = geo.triangles(body)
    N = geo.vertex_normals(P, T)
    pos = P[a] * (1 - w) + P[b] * w
    nrm = unit(N[a] * (1 - w) + N[b] * w)
    wf = fields["waist"][a] * (1 - w[:, 0]) + fields["waist"][b] * w[:, 0]
    band = 1 - geo.sstep(wf, spec["band_height"] - 0.003, spec["band_height"] + 0.003)
    lift = spec["lift"] + (spec["band"] - spec["lift"]) * band
    out = pos + nrm * lift[:, None]
    # Smooth the shell a little (it shouldn't show every bump of the skin), keeping it off the skin.
    nb = geo.adjacency(len(out), nf)
    edge = _boundary_vertices(nf, len(out))
    cap = lift + spec["hug"]
    for _ in range(4):
        avg = np.array([out[n].mean(0) if len(n) else out[i] for i, n in enumerate(nb)])
        out = np.where(edge[:, None], out, out + 0.5 * (avg - out))
        under = ((out - pos) * nrm).sum(1)
        out = out + nrm * np.maximum(lift * 0.8 - under, 0)[:, None]
        # Stay close to the skin: smoothing across a crease (the groin) would leave a bridge that stretches into a
        # flap when the legs split.
        d = out - pos
        n_ = np.linalg.norm(d, axis=1)
        out = pos + d * np.minimum(1.0, cap / np.maximum(n_, 1e-9))[:, None]
    weights = W[a] * (1 - w) + W[b] * w
    # The hem: each open edge folds back to the skin, so the edge has thickness.
    verts = list(out)
    srcs = list(src)
    wts = list(weights)
    hem = {}
    faces_out = list(nf)
    for e0, e1 in _boundary_edges(nf):
        for v in (e0, e1):
            if v not in hem:
                hem[v] = len(verts)
                verts.append(pos[v] + nrm[v] * spec["hem"])
                srcs.append(src[v])
                wts.append(weights[v])
        faces_out.append((e1, e0, hem[e0], hem[e1]))
    # Skin well inside the trunks isn't drawn while they're worn (it would poke through as the hips bend).
    hidden = np.nonzero(g > spec["hide"])[0]
    return SimpleNamespace(verts=np.array(verts), faces=faces_out, weights=np.array(wts), src=srcs, band=band,
                           hidden=hidden)


def _boundary_edges(faces):
    count = {}
    for f in faces:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, 0) + 1
    out = []
    for f in faces:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            if count[(min(a, b), max(a, b))] == 1:
                out.append((a, b))
    return out


def _boundary_vertices(faces, n):
    m = np.zeros(n, dtype=bool)
    for a, b in _boundary_edges(faces):
        m[a] = m[b] = True
    return m


# ------------------------------------------------------------------ sneakers

def foot_measures(P, W, bones, side):
    """One foot's size and place, from the body at rest."""
    B = bone_map(bones)
    nm = "Left" if side > 0 else "Right"
    names = [b.name for b in bones]
    foot = W[:mh.NB, names.index(f"{nm}Foot")] + W[:mh.NB, names.index(f"{nm}Toes")]
    F = P[:mh.NB][foot > 0.5]
    low = F[F[:, 2] < 0.03]
    ank = B[f"{nm}Foot"].head
    ball = B[f"{nm}Toes"].head
    ring = (np.abs(P[:mh.NB, 2] - (ank[2] + 0.03)) < 0.006) & (P[:mh.NB, 0] * side > 0.02) & \
           (np.linalg.norm(P[:mh.NB, :2] - ank[:2], axis=1) < 0.08)
    R = P[:mh.NB][ring]
    ankle_r = np.linalg.norm(R[:, :2] - R[:, :2].mean(0), axis=1).mean()
    near_ball = low[np.abs(low[:, 1] - ball[1]) < 0.02]
    return SimpleNamespace(side=side, ank=ank, ball=ball, heel_y=low[:, 1].max(), toe_y=F[:, 1].min(),
                           x_in=near_ball[:, 0].min() if side > 0 else near_ball[:, 0].max(),
                           x_out=near_ball[:, 0].max() if side > 0 else near_ball[:, 0].min(),
                           top=F[:, 2].max(), ankle_r=ankle_r)


def shoe_field(m):
    """A plain sneaker for one foot (a signed distance: < 0 inside)."""
    s = m.side
    heel_y = m.heel_y + 0.011
    toe_y = m.toe_y - 0.016
    L = heel_y - toe_y
    mid = 0.5 * (heel_y + toe_y)
    cx = 0.5 * (m.x_in + m.x_out)
    w = 0.5 * abs(m.x_out - m.x_in) + 0.011
    ank = m.ank
    k = L / 0.29                                             # proportions of a 29 cm shoe

    def f(P):
        sole = sd_box(P, v3(cx, mid, 0.015), (w * 0.98, L * 0.5, 0.015), rounding=0.011)
        sole = smin(sole, sd_ellipsoid(P, v3(cx + s * 0.003, toe_y + 0.075 * k, 0.019), (w * 1.08, 0.078 * k, 0.018)), 0.02)
        up = sd_ellipsoid(P, v3(cx + s * 0.002, toe_y + 0.066 * k, 0.040), (w * 0.97, 0.072 * k, 0.034))
        up = smin(up, sd_capsule(P, v3(cx + s * 0.003, toe_y + 0.105 * k, 0.046), v3(ank[0] + s * 0.004, heel_y - 0.078 * k, 0.074), 0.044, 0.051), 0.03)
        up = smin(up, sd_ellipsoid(P, v3(ank[0], heel_y - 0.047 * k, 0.068), (w * 0.90, 0.052 * k, 0.062)), 0.03)
        # The opening the ankle goes into, and the collar's height.
        up = smax(up, -sd_capsule(P, ank + v3(0, 0.003, 0.016), ank + v3(0, 0.012, 0.25), m.ankle_r * 1.16), 0.006)
        up = smax(up, P[:, 2] - (ank[2] + 0.040), 0.008)
        d = smin(sole, up, 0.010)
        lace = sd_capsule(P, v3(cx, toe_y + 0.118 * k, 0.080), v3(ank[0], heel_y - 0.098 * k, 0.106), 0.006)
        return smin(d, lace, 0.004)
    lo = v3(cx - w - 0.03, toe_y - 0.02, -0.004)
    hi = v3(cx + w + 0.03, heel_y + 0.02, ank[2] + 0.07)
    return f, (lo, hi), dict(cx=cx, toe_y=toe_y, heel_y=heel_y, k=k)


SHOE_SWATCHES = [(0.93, 0.93, 0.91), (0.96, 0.94, 0.88), (0.84, 0.84, 0.84)]   # upper, sole, laces (sRGB)


def shoe_region(C, m, info):
    """0 = upper, 1 = sole, 2 = laces, from face centres."""
    out = np.zeros(len(C), dtype=int)
    out[C[:, 2] < 0.029] = 1
    k = info["k"]
    lace = sd_capsule(C, v3(info["cx"], info["toe_y"] + 0.118 * k, 0.080),
                      v3(m.ank[0], info["heel_y"] - 0.098 * k, 0.106), 0.0072)
    out[(lace < 0.0012) & (C[:, 2] >= 0.029)] = 2
    return out


def shoe_weights(V, m):
    """(foot, toes) weights: the front bends with the toes, blended across the ball."""
    t = geo.sstep(m.ball[1] + 0.015 - V[:, 1], 0.0, 0.040)
    return 1 - t, t


def shoe_swatch_uv(region):
    return ((region + 0.5) / len(SHOE_SWATCHES), 0.5)


def shoe_texture(size=48):
    img = np.ones((16, size, 4))
    w = size // len(SHOE_SWATCHES)
    for i, c in enumerate(SHOE_SWATCHES):
        img[:, i * w:(i + 1) * w, :3] = c
    return img


def covered_by_shoes(P, shoes, reach=0.003):
    """Body vertices the shoes hide: inside a shoe or just under its wall (within `reach`), below the collar, and
    not in the opening (the ankle is seen there)."""
    out = np.zeros(len(P), dtype=bool)
    for f, m in shoes:
        cap = sd_capsule(P, m.ank + v3(0, 0.003, 0.016), m.ank + v3(0, 0.012, 0.25), m.ankle_r * 1.16)
        out |= (f(P) < reach) & (cap > 0) & (P[:, 2] < m.ank[2] + 0.035)
    return out
