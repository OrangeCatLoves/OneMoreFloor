"""The five male body types: their numbers, joint positions and shape fields (Claude Code, 10 Dec 2026).

Stylised realism (the owner's pick, 10 Dec 2026): believable anatomy with simplified, smooth forms, and slightly
bigger heads and hands so the characters read at a distance. Every body is built from the same parts; only the
numbers change. Units are metres, Blender axes: z up, facing -y, the character's left is +x.

`Body(name)` gives:
- landmarks: joint centres and the axes the mesh rings are wrapped around;
- fields per part (torso, neck, head, arms, hands, legs) for placing rings, and `full` for the final surface.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq.sdf import (Field, basis_from, rot, sd_box, sd_capsule, sd_ellipsoid, sd_sphere, smin, unit, v3)

# The athletic body is the reference. The other four start from it and change what makes them different.
ATHLETIC = dict(
    label="Athletic", height=1.82,
    # Legs: joint heights and sideways positions, and girths (radii, metres).
    hip_z=0.935, knee_z=0.505, ankle_z=0.085, hip_x=0.088, knee_x=0.098, ankle_x=0.104,
    thigh_r=0.084, knee_r=0.050, calf_r=0.056, ankle_r=0.034, quad=1.0, calf=1.0, adductor=1.0,
    # Torso: half-widths, half-depths and half-heights of the pelvis, waist, ribcage and shoulder girdle.
    pelvis=(0.150, 0.110, 0.100), waist=(0.134, 0.102, 0.115), rib=(0.150, 0.118, 0.190), girdle=(0.172, 0.108, 0.092),
    pec=1.0, lat=1.0, glute=1.0, belly=0.0, trap=1.0, abs=1.0,
    # Arms (T-pose along +x).
    shoulder_z=1.470, shoulder_x=0.188, upper_arm=0.290, forearm=0.258, arm_r=0.054, forearm_r=0.046,
    wrist=(0.033, 0.023), delt=1.0, bicep=1.0,
    hand=1.08,
    # Neck and head.
    neck_r=0.055, neck_front_z=1.497, neck_back_z=1.548, head_scale=1.0, eye_z=1.700, crown_z=1.820,
)

SPECS = {
    "Athletic": ATHLETIC,
    "Lean": dict(ATHLETIC, label="Lean", height=1.81,
                 hip_z=0.945, knee_z=0.512, hip_x=0.084, knee_x=0.092, ankle_x=0.098,
                 thigh_r=0.071, knee_r=0.044, calf_r=0.046, ankle_r=0.030, quad=0.55, calf=0.65, adductor=0.75,
                 pelvis=(0.136, 0.098, 0.098), waist=(0.116, 0.088, 0.118), rib=(0.130, 0.102, 0.188),
                 girdle=(0.150, 0.094, 0.092), pec=0.4, lat=0.45, glute=0.8, trap=0.6, abs=0.4,
                 shoulder_z=1.462, shoulder_x=0.172, upper_arm=0.294, forearm=0.262, arm_r=0.043,
                 forearm_r=0.037, wrist=(0.029, 0.020), delt=0.65, bicep=0.45, hand=1.06,
                 neck_r=0.047, neck_front_z=1.490, neck_back_z=1.543, eye_z=1.700, crown_z=1.812),
    "Stocky": dict(ATHLETIC, label="Stocky", height=1.745,
                   hip_z=0.880, knee_z=0.478, hip_x=0.094, knee_x=0.106, ankle_x=0.112,
                   thigh_r=0.098, knee_r=0.058, calf_r=0.066, ankle_r=0.039, quad=1.1, calf=1.1, adductor=1.2,
                   pelvis=(0.168, 0.124, 0.104), waist=(0.165, 0.135, 0.125), rib=(0.170, 0.132, 0.180),
                   girdle=(0.188, 0.118, 0.092), pec=0.8, lat=0.9, glute=1.1, belly=1.0, trap=1.4, abs=0.0,
                   shoulder_z=1.405, shoulder_x=0.200, upper_arm=0.272, forearm=0.244, arm_r=0.062,
                   forearm_r=0.054, wrist=(0.038, 0.027), delt=1.15, bicep=0.9, hand=1.12,
                   neck_r=0.065, neck_front_z=1.432, neck_back_z=1.480, head_scale=1.03, eye_z=1.628, crown_z=1.745),
    "Tall": dict(ATHLETIC, label="Tall", height=1.95,
                 hip_z=1.018, knee_z=0.548, ankle_z=0.088, hip_x=0.088, knee_x=0.096, ankle_x=0.102,
                 thigh_r=0.080, knee_r=0.049, calf_r=0.052, ankle_r=0.033, quad=0.85, calf=0.9, adductor=0.9,
                 pelvis=(0.146, 0.106, 0.104), waist=(0.128, 0.096, 0.125), rib=(0.144, 0.110, 0.200),
                 girdle=(0.168, 0.102, 0.092), pec=0.75, lat=0.8, glute=0.9, trap=0.85, abs=0.7,
                 shoulder_z=1.585, shoulder_x=0.186, upper_arm=0.312, forearm=0.278, arm_r=0.050,
                 forearm_r=0.043, wrist=(0.032, 0.022), delt=0.9, bicep=0.8, hand=1.10,
                 neck_r=0.053, neck_front_z=1.612, neck_back_z=1.665, head_scale=1.02, eye_z=1.828, crown_z=1.950),
    "Compact": dict(ATHLETIC, label="Compact", height=1.68,
                    hip_z=0.838, knee_z=0.455, ankle_z=0.082, hip_x=0.090, knee_x=0.100, ankle_x=0.106,
                    thigh_r=0.087, knee_r=0.052, calf_r=0.059, ankle_r=0.035, quad=1.0, calf=1.05, adductor=1.0,
                    pelvis=(0.152, 0.112, 0.098), waist=(0.142, 0.108, 0.108), rib=(0.154, 0.120, 0.172),
                    girdle=(0.176, 0.110, 0.092), pec=0.9, lat=0.95, glute=1.0, belly=0.3, trap=1.15, abs=0.5,
                    shoulder_z=1.345, shoulder_x=0.188, upper_arm=0.268, forearm=0.238, arm_r=0.056,
                    forearm_r=0.048, wrist=(0.034, 0.024), delt=1.0, bicep=0.95, hand=1.08,
                    neck_r=0.058, neck_front_z=1.372, neck_back_z=1.424, head_scale=0.99, eye_z=1.565, crown_z=1.682),
}

ORDER = ["Lean", "Athletic", "Stocky", "Tall", "Compact"]

# Fingers: (name, sideways offset at the knuckles as a fraction of the palm half-width, length, base radius).
FINGERS = [("Index", -0.66, 0.086, 0.0103), ("Middle", -0.20, 0.093, 0.0106),
           ("Ring", 0.26, 0.088, 0.0100), ("Little", 0.70, 0.070, 0.0090)]


def mirror_fn(fn, s):
    """The right side's version of a left-side shape function (x flipped)."""
    if s > 0:
        return fn
    flip = np.array([-1.0, 1.0, 1.0])
    return lambda P: fn(P * flip)


class Body:
    def __init__(self, name):
        self.name = name
        self.p = SimpleNamespace(**SPECS[name])
        self._landmarks()
        self._fields()

    # ------------------------------------------------------------------ landmarks

    def _landmarks(self):
        p = self.p
        L = SimpleNamespace()
        L.hip = v3(p.hip_x, 0.000, p.hip_z)
        L.knee = v3(p.knee_x, -0.006, p.knee_z)
        L.ankle = v3(p.ankle_x, 0.012, p.ankle_z)
        L.toe = v3(p.ankle_x + 0.008, -0.150, 0.030)
        L.pelvis = v3(0, 0.012, p.hip_z + 0.035)
        span = p.shoulder_z - p.hip_z
        L.spine = v3(0, 0.020, p.hip_z + 0.20 * span)
        L.chest = v3(0, 0.022, p.hip_z + 0.43 * span)
        L.upper_chest = v3(0, 0.022, p.hip_z + 0.66 * span)
        L.shoulder = v3(p.shoulder_x, 0.016, p.shoulder_z)
        L.clavicle = v3(0.024, -0.010, p.shoulder_z + 0.004)
        L.elbow = L.shoulder + v3(p.upper_arm, 0, 0)
        L.wrist = L.elbow + v3(p.forearm, 0, 0)
        L.neck_base = v3(0, 0.024, 0.5 * (p.neck_front_z + p.neck_back_z))
        L.head_base = v3(0, 0.012, p.eye_z - 0.090)
        L.eye = v3(0, 0.0, p.eye_z)
        L.crown = v3(0, 0.010, p.crown_z)
        # Hand: the palm is a flat box from the wrist to the knuckles; fingers fan out slightly.
        h = p.hand
        L.palm_len = 0.098 * h
        L.palm_half_w = 0.044 * h
        L.palm_half_t = 0.0155 * h
        L.knuckles_x = L.wrist[0] + L.palm_len
        L.fingers = []
        for name, off, length, r in FINGERS:
            base = v3(L.knuckles_x, L.wrist[1] - 0.006 + off * L.palm_half_w, L.wrist[2] - 0.002)
            spread = math.radians(off * 9.0)
            d = unit(v3(math.cos(spread), math.sin(spread), -0.06))
            n = length * h
            # Three bones: 45%, 30% and 25% of the finger, each bending down 5 degrees from the last.
            pts = [base]
            seg = [0.45, 0.30, 0.25]
            for i, f in enumerate(seg):
                bend = math.radians(5.0 * (i + 1))
                di = unit(v3(d[0] * math.cos(bend), d[1] * math.cos(bend), d[2] - math.sin(bend)))
                pts.append(pts[-1] + di * n * f)
            L.fingers.append(SimpleNamespace(name=name, points=pts, r=r * h))
        tb = v3(L.wrist[0] + 0.026 * h, L.wrist[1] - 0.030 * h, L.wrist[2] - 0.012 * h)
        td = unit(v3(0.62, -0.68, -0.32))
        L.thumb = SimpleNamespace(name="Thumb", r=0.0118 * h,
                                  points=[tb, tb + td * 0.034 * h, tb + td * 0.068 * h,
                                          tb + unit(td + v3(0.18, 0.06, -0.05)) * 0.096 * h])
        self.L = L

    # ------------------------------------------------------------------ fields

    def _fields(self):
        p, L = self.p, self.L
        self.torso = self._torso()
        self.neck = Field("neck").add(lambda P: sd_capsule(P, L.neck_base - v3(0, 0, 0.03), L.head_base + v3(0, -0.006, 0.02),
                                                           p.neck_r * 1.04, p.neck_r * 0.94))
        from mq.head import Head
        self.headinfo = Head(self)
        self.head = self.headinfo.field
        self.arm = {s: self._arm(s) for s in (1, -1)}
        self.hand = {s: self._hand(s) for s in (1, -1)}
        self.leg = {s: self._leg(s) for s in (1, -1)}
        full = Field("full")
        full.add(self.torso)
        full.add(self.neck, 0.045)
        full.add(self.head, 0.030)
        for s in (1, -1):
            full.add(self.leg[s], 0.040)
            full.add(self.arm[s], 0.035)
            full.add(self.hand[s], 0.012)
        self.full = full

    def _torso(self):
        p, L = self.p, self.L
        f = Field("torso")
        hz, sz = p.hip_z, p.shoulder_z
        span = sz - hz
        pel, wai, rib, gir = (np.asarray(t) for t in (p.pelvis, p.waist, p.rib, p.girdle))
        # The core: pelvis, waist, ribcage and the shoulder girdle, widest under the arms (a V from the back).
        f.add(lambda P: sd_ellipsoid(P, v3(0, 0.012, hz + 0.040), pel))
        f.add(lambda P: sd_ellipsoid(P, v3(0, 0.000, hz + 0.28 * span), wai), 0.05)
        f.add(lambda P: sd_ellipsoid(P, v3(0, 0.015, hz + 0.63 * span), rib), 0.05)
        # The shoulder girdle is centred at shoulder height, so the torso keeps its width up to the shoulder tops
        # and domes up toward the neck (the trapezius).
        f.add(lambda P: sd_ellipsoid(P, v3(0, 0.020, sz), gir), 0.05)
        # The front of the abdomen, from under the chest to the navel: fills the hollow under the ribcage so the chest
        # ends in a shallow shelf (a hollow there reads as a bust).
        f.add(lambda P: sd_ellipsoid(P, v3(0, 0.008, hz + 0.45 * span), (0.108, rib[1] * 0.90, 0.150)), 0.040)
        if p.belly > 0:
            b = p.belly
            f.add(lambda P: sd_ellipsoid(P, v3(0, -0.026, hz + 0.24 * span), (0.128 + 0.02 * b, 0.100 + 0.032 * b, 0.118)), 0.06)
        for s in (1, -1):
            # Lats: a wedge from under the arm down to the waist, widest just below the armpit (the V).
            k = p.lat
            f.add(mirror_fn(lambda P, k=k: sd_capsule(P, v3(gir[0] - 0.030, 0.046, sz - 0.130),
                                                      v3(wai[0] - 0.036, 0.032, hz + 0.36 * span), 0.040 + 0.012 * k, 0.026), s), 0.045)
            # Chest muscles: broad thin plates, the top sunk into the ribcage and the lower edge rising toward the
            # armpit, so the chest reads as a shelf rather than a mound.
            if p.pec > 0:
                k = p.pec
                f.add(mirror_fn(lambda P, k=k: sd_box(P, v3(0.074, 0.034 - rib[1] - 0.003 * k, sz - 0.118),
                                                      (0.068, 0.007 + 0.004 * k, 0.050), rot(-10, -14, 12), rounding=0.005), s), 0.030)
            # Lower back: two columns either side of the spine, so the back curves in above the hips.
            f.add(mirror_fn(lambda P: sd_ellipsoid(P, v3(0.034, wai[1] * 0.86, hz + 0.36 * span), (0.030, 0.022, 0.13)), s), 0.035)
            k = p.glute
            f.add(mirror_fn(lambda P, k=k: sd_ellipsoid(P, v3(0.070, pel[1] * 0.50, hz - 0.025),
                                                        (0.076 * k, 0.068 * k, 0.088 * k)), s), 0.040)
            # Trapezius: from the back of the neck's base down to the shoulder, a gentle slope.
            k = p.trap
            f.add(mirror_fn(lambda P, k=k: sd_capsule(P, v3(0.020, 0.045, p.neck_back_z - 0.012),
                                                      v3(p.shoulder_x - 0.022, 0.024, sz + 0.028), 0.024 + 0.006 * k, 0.022), s), 0.040)
            f.add(mirror_fn(lambda P: sd_capsule(P, v3(0.020, -0.062, p.neck_front_z - 0.010),
                                                 v3(p.shoulder_x - 0.030, -0.028, sz + 0.014), 0.010, 0.010), s), 0.018)
        if p.abs > 0:
            # A gentle six-pack: two soft columns either side of the midline.
            a = p.abs
            for s in (1, -1):
                f.add(mirror_fn(lambda P, a=a: sd_ellipsoid(P, v3(0.030, -wai[1] * 0.90 - 0.002 * a, hz + 0.33 * span),
                                                            (0.033, 0.016 + 0.004 * a, 0.105)), s), 0.03)
        return f

    def _head(self):
        """A plain stand-in head for the body pass; each design's own face replaces it (mq/head.py)."""
        p, L = self.p, self.L
        k = p.head_scale
        e = L.eye
        f = Field("head")
        f.add(lambda P: sd_ellipsoid(P, e + v3(0, 0.012, 0.022) * k, v3(0.080, 0.097, 0.100) * k))
        f.add(lambda P: sd_ellipsoid(P, e + v3(0, -0.026, -0.052) * k, v3(0.066, 0.072, 0.070) * k), 0.03)
        f.add(lambda P: sd_sphere(P, e + v3(0, -0.068, -0.100) * k, 0.024 * k), 0.03)
        f.add(lambda P: sd_capsule(P, e + v3(0, -0.090, -0.004) * k, e + v3(0, -0.108, -0.040) * k, 0.010 * k, 0.015 * k), 0.012)
        return f

    def _arm(self, s):
        p, L = self.p, self.L
        sh, el, wr = L.shoulder, L.elbow, L.wrist
        f = Field(f"arm{s}")
        ar = p.arm_r
        f.add(lambda P: sd_capsule(P, sh, el, ar, ar * 0.80))
        d = p.delt
        f.add(lambda P: sd_ellipsoid(P, sh + v3(-0.004, -0.002, -0.004), v3(1.30, 1.28, 1.18) * ar * (0.80 + 0.20 * d)), 0.035)
        b = p.bicep
        f.add(lambda P: sd_ellipsoid(P, sh + v3(0.150, -0.012, -0.012), (0.085, ar * (0.60 + 0.16 * b), ar * (0.60 + 0.16 * b))), 0.03)
        f.add(lambda P: sd_ellipsoid(P, sh + v3(0.115, 0.026, 0.004), (0.100, ar * (0.64 + 0.08 * b), ar * (0.64 + 0.08 * b))), 0.03)
        f.add(lambda P: sd_sphere(P, el + v3(0.0, 0.012, 0.0), p.forearm_r * 0.86), 0.02)
        f.add(lambda P: sd_capsule(P, el, wr, p.forearm_r, p.wrist[0] * 0.95), 0.02)
        f.add(lambda P: sd_ellipsoid(P, el + v3(0.075, -0.004, 0.004), (0.090, p.forearm_r * 1.02, p.forearm_r * 0.94)), 0.03)
        f.add(lambda P: sd_ellipsoid(P, wr, (0.022, p.wrist[0], p.wrist[1])), 0.015)
        return mirror_field(f, s)

    def _hand(self, s):
        p, L = self.p, self.L
        h = p.hand
        f = Field(f"hand{s}")
        c = v3(L.wrist[0] + L.palm_len * 0.52, L.wrist[1] - 0.004, L.wrist[2] - 0.001)
        f.add(lambda P: sd_box(P, c, (L.palm_len * 0.52, L.palm_half_w, L.palm_half_t), rounding=0.0125 * h))
        f.add(lambda P: sd_ellipsoid(P, L.wrist + v3(0.006, 0, 0), (0.018, p.wrist[0] * 0.98, p.wrist[1] * 0.98)), 0.014)
        # The thumb's muscle at the heel of the palm.
        f.add(lambda P: sd_ellipsoid(P, L.wrist + v3(0.032 * h, -0.026 * h, -0.012 * h), v3(0.030, 0.018, 0.014) * h), 0.012)
        for fing in L.fingers + [L.thumb]:
            pts, r = fing.points, fing.r
            for i in range(len(pts) - 1):
                ra = r * (1.0 - 0.07 * i)
                rb = r * (1.0 - 0.07 * (i + 1)) * (0.92 if i == len(pts) - 2 else 1.0)
                f.add(lambda P, a=pts[i], b=pts[i + 1], ra=ra, rb=rb: sd_capsule(P, a, b, ra, rb), 0.0025 if fing is not L.thumb or i else 0.008)
        return mirror_field(f, s)

    def _leg(self, s):
        p, L = self.p, self.L
        hip, kn, an = L.hip, L.knee, L.ankle
        f = Field(f"leg{s}")
        tr = p.thigh_r
        tl = float(np.linalg.norm(hip - kn))
        f.add(lambda P: sd_capsule(P, hip + v3(0.004, 0, 0.0), kn, tr, p.knee_r * 1.06))
        q = p.quad
        f.add(lambda P: sd_ellipsoid(P, 0.55 * hip + 0.45 * kn + v3(0.008, -0.032, 0.0),
                                     (0.70 * tr + 0.006 * q, 0.65 * tr + 0.006 * q, 0.38 * tl)), 0.04)
        f.add(lambda P: sd_ellipsoid(P, 0.25 * hip + 0.75 * kn + v3(-0.020, -0.028, 0.0), (0.43 * tr, 0.40 * tr, 0.14 * tl)), 0.03)
        f.add(lambda P: sd_ellipsoid(P, 0.6 * hip + 0.4 * kn + v3(0.0, 0.040, 0.0), (0.68 * tr, 0.58 * tr, 0.35 * tl)), 0.04)
        a = p.adductor
        f.add(lambda P: sd_ellipsoid(P, 0.78 * hip + 0.22 * kn + v3(-0.038, 0.0, 0.0), (0.55 * tr * a, 0.68 * tr, 0.25 * tl)), 0.04)
        f.add(lambda P: sd_ellipsoid(P, kn + v3(0, -0.006, 0), (p.knee_r * 0.98, p.knee_r * 1.02, p.knee_r * 1.15)), 0.025)
        f.add(lambda P: sd_capsule(P, kn, an, p.knee_r * 1.02, p.ankle_r), 0.02)
        c = p.calf
        sl = float(np.linalg.norm(kn - an))
        f.add(lambda P: sd_ellipsoid(P, 0.62 * kn + 0.38 * an + v3(0.0, 0.50 * p.calf_r, 0.0),
                                     (p.calf_r * (0.92 + 0.08 * c), p.calf_r * (0.95 + 0.10 * c), 0.27 * sl)), 0.035)
        f.add(lambda P: sd_sphere(P, an, p.ankle_r * 1.05), 0.015)
        return mirror_field(f, s)


def mirror_field(f, s):
    if s > 0:
        return f
    m = Field(f.name + "R")
    flip = np.array([-1.0, 1.0, 1.0])
    m.add(lambda P: f(P * flip))
    return m


def mirror_point(p, s):
    return v3(p[0] * s, p[1], p[2])
