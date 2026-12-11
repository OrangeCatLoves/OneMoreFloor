"""The two pets (Claude Code, 11 Dec 2026; owner's list: "a cat that rides on the shoulder, and a small hovering robot
beside the head").

Both are built in their anchor's space (metres, the builder's axes: z up, facing -y, +x = the character's left), with
the anchor at the origin:
- Cat: a ginger tabby draped over the left shoulder from front to back: head up and forward, front paws over the
  front of the shoulder, tail hanging down the back. Bones: Root, Spine, Head, Tail1-4 (Unity moves the head and
  tail procedurally).
- Robot: a round drone with a dark visor, two glowing eyes, ear discs, an antenna and a glowing thruster ring.
  Bones: Root, Antenna, Eyes, Thruster (Unity bobs it, wobbles the antenna and blinks the eyes).
Each part is a field meshed by the builder; parts are rigid on one bone except the cat's body, weighted by distance.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq.sdf import sd_capsule, sd_ellipsoid, sd_sphere, smax, smin, unit, v3

TAU = 2 * math.pi


def _bone(name, head, tail, parent=None, up=(0, -1, 0)):
    return SimpleNamespace(name=name, head=np.asarray(head, float), tail=np.asarray(tail, float),
                           up=np.asarray(up, float), parent=parent)


# ------------------------------------------------------------------ cat

TAIL = [v3(0, 0.108, 0.032), v3(0.008, 0.138, 0.004), v3(0.018, 0.155, -0.040), v3(0.027, 0.160, -0.086),
        v3(0.032, 0.154, -0.128)]
CAT_BONES = [
    _bone("Root", (0, 0.010, 0.020), (0, 0.010, 0.060), up=(0, -1, 0)),
    _bone("Spine", (0, 0.060, 0.042), (0, -0.040, 0.046), "Root", up=(0, 0, 1)),
    _bone("Head", (0, -0.084, 0.072), (0, -0.096, 0.126), "Spine", up=(0, -1, 0)),
] + [_bone(f"Tail{i + 1}", TAIL[i], TAIL[i + 1], "Root" if i == 0 else f"Tail{i}", up=(0, 0, 1)) for i in range(4)]


def cat_body(P):
    d = sd_capsule(P, v3(0, -0.050, 0.036), v3(0, 0.010, 0.048), 0.040, 0.042)
    d = smin(d, sd_capsule(P, v3(0, 0.010, 0.048), v3(0, 0.075, 0.032), 0.042, 0.044), 0.03)
    d = smin(d, sd_capsule(P, v3(0, -0.060, 0.050), v3(0, -0.088, 0.075), 0.028), 0.025)
    d = smin(d, sd_ellipsoid(P, v3(0, -0.095, 0.085), (0.038, 0.034, 0.033)), 0.02)
    d = smin(d, sd_ellipsoid(P, v3(0, -0.111, 0.076), (0.036, 0.020, 0.022)), 0.012)
    d = smin(d, sd_ellipsoid(P, v3(0, -0.126, 0.073), (0.016, 0.011, 0.010)), 0.008)
    for s in (1, -1):
        d = smin(d, sd_capsule(P, v3(s * 0.021, -0.090, 0.108), v3(s * 0.031, -0.088, 0.140), 0.012, 0.002), 0.008)
        d = smin(d, sd_capsule(P, v3(s * 0.020, -0.080, 0.022), v3(s * 0.022, -0.104, -0.020), 0.013, 0.012), 0.015)
        d = smin(d, sd_sphere(P, v3(s * 0.022, -0.108, -0.026), 0.015), 0.01)
        d = smin(d, sd_sphere(P, v3(s * 0.028, 0.066, 0.016), 0.030), 0.02)        # haunches
    for a, b in zip(TAIL, TAIL[1:]):
        d = smin(d, sd_capsule(P, a, b, 0.0135, 0.0125), 0.012)
    d = smax(d, -sd_ellipsoid(P, v3(0, -0.122, 0.094), (0.030, 0.010, 0.008)), 0.004)   # eye line
    return d


def cat_eyes(P):
    return np.minimum(sd_sphere(P, v3(0.0155, -0.121, 0.094), 0.0088), sd_sphere(P, v3(-0.0155, -0.121, 0.094), 0.0088))


def cat_nose(P):
    return sd_ellipsoid(P, v3(0, -0.137, 0.080), (0.0062, 0.0040, 0.0045))


def _seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def cat_weights(P):
    """Bone weights by distance to each bone, sharpened, top three kept."""
    D = np.stack([_seg_dist(P, b.head, b.tail) for b in CAT_BONES], 1)
    W = 1.0 / (D ** 4 + 1e-9)
    # The body's broad middle stays on Root/Spine; only the tail tip and head swing.
    keep = np.argsort(-W, 1)[:, :3]
    M = np.zeros_like(W)
    np.put_along_axis(M, keep, np.take_along_axis(W, keep, 1), 1)
    return M / M.sum(1, keepdims=True)


def cat_uv(P):
    """u along the cat (head 0 -> tail 1, the tail continuing), v up its side (belly 0 -> back 1)."""
    u = np.clip((P[:, 1] + 0.14) / 0.30, 0, 1)
    v = np.clip((P[:, 2] + 0.01) / 0.10, 0, 1)
    tail = (P[:, 1] > 0.10) & (P[:, 2] < 0.035)
    u = np.where(tail, 0.75 + 0.25 * np.clip((0.035 - P[:, 2]) / 0.17, 0, 1), u)
    v = np.where(tail, 0.85, v)
    return np.stack([u, v], 1)


def cat_texture(size=256):
    y, x = np.mgrid[0:size, 0:size]
    u = (x + 0.5) / size
    v = 1.0 - (y + 0.5) / size
    ginger = np.array([0.86, 0.46, 0.16])
    cream = np.array([0.97, 0.90, 0.78])
    k = np.clip((v - 0.30) / 0.22, 0, 1)
    col = cream[None, None] * (1 - k[..., None]) + ginger[None, None] * k[..., None]
    stripe = (np.sin(TAU * u * 9 + 1.5 * np.sin(TAU * v * 2)) > 0.45) & (v > 0.45)
    col[stripe] *= 0.68
    img = np.ones((size, size, 4))
    img[..., :3] = col
    return img


def cat_parts():
    """(name, field, box lo, box hi, step, target faces, weights fn, uv fn)."""
    lo, hi = v3(-0.070, -0.160, -0.060), v3(0.075, 0.190, 0.160)
    rigid = lambda bone: (lambda P: np.eye(len(CAT_BONES))[[i for i, b in enumerate(CAT_BONES) if b.name == bone] * len(P)])
    return [
        ("Cat", cat_body, lo, hi, 0.0022, 3400, cat_weights, cat_uv),
        ("Cat_Eyes", cat_eyes, v3(-0.03, -0.135, 0.08), v3(0.03, -0.110, 0.108), 0.0008, 300, rigid("Head"), cat_eye_uv),
        ("Cat_Nose", cat_nose, v3(-0.01, -0.145, 0.072), v3(0.01, -0.130, 0.088), 0.0006, 80, rigid("Head"), None),
    ]


def cat_eye_uv(P):
    """Front-on UVs per eye, so the slit pupil sits on the front."""
    cx = np.sign(P[:, 0]) * 0.0155
    return np.stack([(P[:, 0] - cx) / 0.0176 + 0.5, (P[:, 2] - 0.094) / 0.0176 + 0.5], 1)


def cat_eye_texture(size=128):
    y, x = np.mgrid[0:size, 0:size]
    u = (x + 0.5) / size - 0.5
    v = (y + 0.5) / size - 0.5
    img = np.ones((size, size, 4))
    img[..., :3] = np.array([0.55, 0.78, 0.25])
    slit = (np.abs(u) < 0.06 * np.sqrt(np.clip(1 - (v / 0.42) ** 2, 0, 1))) & (np.abs(v) < 0.42)
    img[slit, :3] = 0.02
    return img


# ------------------------------------------------------------------ robot

ROBOT_BONES = [
    _bone("Root", (0, 0, -0.030), (0, 0, 0.040), up=(0, -1, 0)),
    _bone("Antenna", (0.004, 0.004, 0.064), (0.012, 0.010, 0.110), "Root", up=(0, -1, 0)),
    _bone("Eyes", (0, -0.070, -0.010), (0, -0.070, 0.020), "Root", up=(0, -1, 0)),
    _bone("Thruster", (0, 0, -0.068), (0, 0, -0.090), "Root", up=(0, -1, 0)),
]


def robot_shell(P):
    d = sd_ellipsoid(P, v3(0, 0, 0), (0.074, 0.068, 0.068))
    d = smax(d, -sd_ellipsoid(P, v3(0, -0.066, 0.002), (0.056, 0.016, 0.036)), 0.004)    # visor recess
    for s in (1, -1):
        d = smin(d, sd_ellipsoid(P, v3(s * 0.070, 0, 0), (0.012, 0.028, 0.028)), 0.006)
    return d


def robot_visor(P):
    return smax(sd_ellipsoid(P, v3(0, -0.062, 0.002), (0.054, 0.014, 0.034)), P[:, 1] + 0.040, 0.0)


def robot_eyes(P):
    d = 1e3
    for s in (1, -1):
        d = np.minimum(d, sd_ellipsoid(P, v3(s * 0.020, -0.0735, 0.004), (0.0085, 0.0035, 0.0130)))
    return d


def robot_antenna(P):
    d = sd_capsule(P, v3(0.004, 0.004, 0.060), v3(0.012, 0.010, 0.104), 0.0030)
    return smin(d, sd_sphere(P, v3(0.012, 0.010, 0.110), 0.0090), 0.004)


def robot_thruster(P):
    q = P - v3(0, 0, -0.070)
    r = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
    return np.sqrt((r - 0.030) ** 2 + q[:, 2] ** 2) - 0.0075


def robot_parts():
    rigid = lambda bone: (lambda P: np.eye(len(ROBOT_BONES))[[i for i, b in enumerate(ROBOT_BONES) if b.name == bone] * len(P)])
    box = (v3(-0.095, -0.090, -0.090), v3(0.095, 0.085, 0.085))
    return [
        ("Robot_Shell", robot_shell, *box, 0.0020, 2400, rigid("Root"), None),
        ("Robot_Visor", robot_visor, v3(-0.06, -0.080, -0.04), v3(0.06, -0.035, 0.045), 0.0012, 500, rigid("Root"), None),
        ("Robot_Eyes", robot_eyes, v3(-0.035, -0.080, -0.015), v3(0.035, -0.066, 0.022), 0.0006, 200, rigid("Eyes"), None),
        ("Robot_Antenna", robot_antenna, v3(-0.01, -0.01, 0.055), v3(0.025, 0.025, 0.125), 0.0009, 300, rigid("Antenna"), None),
        ("Robot_Thruster", robot_thruster, v3(-0.045, -0.045, -0.085), v3(0.045, 0.045, -0.055), 0.0012, 500,
         rigid("Thruster"), None),
    ]


PETS = {"Cat": (CAT_BONES, cat_parts), "Robot": (ROBOT_BONES, robot_parts)}

# Each part: texture, colour multiplier (sRGB), smoothness, metallic, emission (sRGB, or None).
PET_MATERIALS = {
    "Cat": ("T_Pet_CatFur", (1, 1, 1), 0.10, 0.0, None),
    "Cat_Eyes": ("T_Pet_CatEye", (1, 1, 1), 0.85, 0.0, None),
    "Cat_Nose": ("T_Gear_Trim", (0.86, 0.52, 0.52), 0.40, 0.0, None),
    "Robot_Shell": ("T_Gear_Trim", (0.93, 0.94, 0.96), 0.75, 0.0, None),
    "Robot_Visor": ("T_Gear_Trim", (0.05, 0.06, 0.09), 0.92, 0.0, None),
    "Robot_Eyes": ("T_Gear_Trim", (0.55, 0.95, 1.00), 0.80, 0.0, (0.35, 0.90, 1.00)),
    "Robot_Antenna": ("T_Gear_Trim", (0.98, 0.55, 0.16), 0.60, 0.0, None),
    "Robot_Thruster": ("T_Gear_Trim", (0.45, 0.85, 1.00), 0.60, 0.0, (0.30, 0.80, 1.00)),
}
