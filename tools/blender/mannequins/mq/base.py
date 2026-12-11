"""What every base wears and is painted with (Claude Code, 10 Dec 2026): skin UVs and texture, plain trunks, and the
plain sneakers all five share (owner, 10 Dec 2026: "all five wear the same plain sneakers").

- Skin: the head is mapped around its vertical axis into the top half of the texture; the rest of the body samples a
  plain area. The texture is a near-white multiplier (lips, the mouth's line, a little warmth on the cheeks), so the
  chosen skin tone (the material's colour) sets the colour.
- Trunks: cut from the shared body grid (the hip rings and the top of each leg), lifted off the skin, so they fit
  every body and bend with the same weights.
- Sneakers: a field per foot (sole, toe box, heel counter, tongue, laces), meshed in Blender.
"""
import math

import numpy as np

from mq.sdf import sd_box, sd_capsule, sd_ellipsoid, smax, smin, unit, v3

PLAIN_UV = (0.25, 0.25)                     # the plain-skin area of the skin texture
HEAD_Z = (-0.140, 0.130)                    # head-local heights mapped onto the texture's top half


def skin_uvs(mesh, head):
    """Per-vertex UVs for the body template: head and face around the head's axis, everything else plain."""
    P = mesh.positions()
    part = np.array(mesh.part)
    uv = np.tile(np.array(PLAIN_UV), (len(P), 1))
    sel = part == "head"
    L = (P[sel] - head.origin) / head.k
    ang = np.arctan2(L[:, 0], -L[:, 1])                      # 0 at the front, +/- pi at the back
    uv[sel, 0] = 0.5 + ang / (2 * math.pi)
    uv[sel, 1] = 0.5 + 0.5 * np.clip((L[:, 2] - HEAD_Z[0]) / (HEAD_Z[1] - HEAD_Z[0]), 0, 1)
    return uv


def skin_texture(head, size=1024):
    """The skin multiplier: white, with the lips, the mouth's line, nostrils and warm cheeks painted where they sit."""
    q = head.q
    img = np.ones((size, size, 4))
    y, x = np.mgrid[0:size, 0:size]
    u = (x + 0.5) / size
    v = 1.0 - (y + 0.5) / size                                   # row 0 is the top of the image
    # Back to head-local: angle and height (only the top half is the head).
    ang = (u - 0.5) * 2 * math.pi
    z = HEAD_Z[0] + (v - 0.5) * 2 * (HEAD_Z[1] - HEAD_Z[0])
    head_half = v >= 0.5
    r = 0.098                                                    # a typical face radius, for arc lengths
    s = ang * r                                                  # sideways distance from the face's centre line
    mw = q.mouth_w
    def ell(cs, cz, rs, rz):
        return ((s - cs) / rs) ** 2 + ((z - cz) / rz) ** 2
    col = np.ones((size, size, 3))
    def paint(mask, rgb):
        nonlocal col
        m = np.clip(mask, 0, 1)[..., None] * head_half[..., None]
        col = col * (1 - m) + np.asarray(rgb)[None, None, :] * m
    soft = lambda e, w=0.25: np.clip((1.0 - e) / w, 0, 1)
    paint(soft(ell(0, -0.0560, 0.0205 * mw, 0.0058), 0.9) * 0.75, (0.88, 0.70, 0.67))     # upper lip
    paint(soft(ell(0, -0.0672, 0.0180 * mw, 0.0068), 0.9) * 0.75, (0.90, 0.72, 0.69))     # lower lip
    paint(soft(ell(0, -0.0613, 0.0215 * mw, 0.0012), 0.8) * 0.85, (0.52, 0.38, 0.36))    # the mouth's line
    for side in (1, -1):
        paint(soft(ell(side * 0.040, -0.020, 0.022, 0.016), 1.0) * 0.45, (0.96, 0.84, 0.82))  # cheeks
        paint(soft(ell(side * 0.0074, -0.0435, 0.0042, 0.0028), 0.6) * 0.7, (0.55, 0.40, 0.38))  # nostrils
    img[..., :3] = col
    return img


def trunks(mesh, normals, faces, lift=0.0030, band=0.0050):
    """Plain trunks from the body grid: faces whose corners are all on the hips (bottom three torso rings), the crotch
    or the top four rings of each leg; pushed out along the skin's normals, a little more at the waistband. `faces`
    are the body's faces after they were turned outward (the template's own winding is not consistent).
    Returns (verts, faces, source vertex of each new vertex)."""
    part = np.array(mesh.part)
    u = np.array(mesh.u)
    keep_v = (((part == "torso") & (u <= 0.14 + 1e-9)) | (part == "crotch") | ((part == "leg") & (u <= 0.48 + 1e-9)))
    faces = [f for f in faces if all(keep_v[i] for i in f)]
    used = sorted({i for f in faces for i in f})
    remap = {old: new for new, old in enumerate(used)}
    P = mesh.positions()[used]
    N = normals[used]
    top = (part[used] == "torso") & (np.abs(u[used] - 0.14) < 1e-6)
    out = P + N * np.where(top, band, lift)[:, None]
    return out, [tuple(remap[i] for i in f) for f in faces], np.array(used)


def shoe_field(body, side):
    """A plain sneaker for one foot (side +1 = left). Body space, the builder's axes (facing -y)."""
    L, p = body.L, body.p
    s = side
    ank = v3(L.ankle[0] * s, L.ankle[1], L.ankle[2])
    length = 0.155 * p.height
    heel_y = ank[1] + 0.050
    toe_y = heel_y - length
    width = 0.046 + 0.010 * (p.ankle_r / 0.034 - 1)
    cx = ank[0] + s * 0.004
    f = lambda P: _shoe(P, cx, heel_y, toe_y, width, ank, p.ankle_r, s)
    return f


def _shoe(P, cx, heel_y, toe_y, w, ank, ankle_r, s):
    mid = 0.5 * (heel_y + toe_y)
    L = heel_y - toe_y
    # Sole: a rounded slab, wider at the ball, a little toe spring.
    sole = sd_box(P, v3(cx, mid, 0.016), (w * 1.02, L * 0.5, 0.016), rounding=0.012)
    sole = smin(sole, sd_ellipsoid(P, v3(cx + s * 0.004, toe_y + 0.07, 0.020), (w * 1.12, 0.075, 0.019)), 0.02)
    # Upper: toe box, vamp over the instep, heel counter around the back, collar at the ankle.
    up = sd_ellipsoid(P, v3(cx + s * 0.003, toe_y + 0.062, 0.040), (w * 0.98, 0.068, 0.032))
    up = smin(up, sd_capsule(P, v3(cx, toe_y + 0.10, 0.045), v3(cx, heel_y - 0.075, 0.075), 0.040, 0.046), 0.03)
    up = smin(up, sd_ellipsoid(P, v3(cx, heel_y - 0.045, 0.070), (w * 0.92, 0.050, 0.060)), 0.03)
    # The opening the ankle goes into, and the tongue's top edge.
    up = smax(up, -sd_capsule(P, ank + v3(0, 0.002, 0.012), ank + v3(0, 0.010, 0.25), ankle_r * 1.18), 0.006)
    up = smax(up, P[:, 2] - (0.112 + 0.10 * np.clip((P[:, 1] - heel_y + 0.06) / 0.10, 0, 1) * 0), 0.008)
    d = smin(sole, up, 0.010)
    # Laces: a raised band down the instep.
    lace = sd_capsule(P, v3(cx, toe_y + 0.115, 0.080), v3(cx, heel_y - 0.095, 0.104), 0.006)
    return smin(d, lace, 0.004)


def shoe_box(body, side):
    L, p = body.L, body.p
    x = L.ankle[0] * side
    length = 0.155 * p.height
    heel_y = L.ankle[1] + 0.050
    return v3(x - 0.075, heel_y - length - 0.02, -0.005), v3(x + 0.075, heel_y + 0.02, 0.14)


def shoe_region(P, body, side):
    """0 = upper, 1 = sole, 2 = laces (for material slots), from a face's centre."""
    L, p = body.L, body.p
    length = 0.155 * p.height
    heel_y = L.ankle[1] + 0.050
    toe_y = heel_y - length
    out = np.zeros(len(P), dtype=int)
    out[P[:, 2] < 0.030] = 1
    cx = L.ankle[0] * side + side * 0.004
    lace = sd_capsule(P, v3(cx, toe_y + 0.115, 0.080), v3(cx, heel_y - 0.095, 0.104), 0.0072)
    out[(lace < 0.0012) & (P[:, 2] >= 0.030)] = 2
    return out


def shoe_weights(P, body, side):
    """Foot and toe weights for shoe vertices: the front third bends with the toes, blended across the ball."""
    L, p = body.L, body.p
    ball_y = -0.095
    t = np.clip((ball_y - P[:, 1] + 0.020) / 0.040, 0, 1)
    t = t * t * (3 - 2 * t)
    return 1 - t, t


SHOE_SWATCHES = [(0.93, 0.93, 0.91), (0.96, 0.94, 0.88), (0.84, 0.84, 0.84)]   # upper, sole, laces (sRGB)


def shoe_swatch_uv(region):
    return ((region + 0.5) / len(SHOE_SWATCHES), 0.5)


def shoe_texture(size=48):
    """Three flat colour swatches side by side; each shoe face points its UVs at the middle of one."""
    img = np.ones((16, size, 4))
    w = size // len(SHOE_SWATCHES)
    for i, c in enumerate(SHOE_SWATCHES):
        img[:, i * w:(i + 1) * w, :3] = c
    return img
