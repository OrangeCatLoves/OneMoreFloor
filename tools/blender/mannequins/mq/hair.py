"""Hair and beards for the five designs (Claude Code, 10 Dec 2026). Each base has its own style (owner, 10 Dec
2026: "each base has its own hairstyle with a swappable hair colour"):
- Lean: tousled, swept to one side, a fringe over the forehead.
- Athletic: short textured crop, faded sides.
- Stocky: buzz cut, with a full beard.
- Tall: swept-back waves, fuller at the front.
- Compact: short curls on top, faded sides.

Hair is a shell over the scalp: from just inside the skin out to a thickness that varies by style, cut to a
natural hairline (forehead, temples, around the ears, nape), plus style shapes (fringe, clumps, curls) and grooves.
It is meshed (mq.sdf.surface_nets), the inner face hidden in the skull is dropped, and Blender reduces the rest.
Head-local coordinates as in mq.head: origin between the eyes, x left, -y forward, z up.
"""
import math

import numpy as np

from mq.sdf import sd_box, sd_capsule, sd_ellipsoid, sd_plane, sd_sphere, smax, smin, v3


def sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def hairline(P):
    """Negative inside the area hair grows from: above a plane sloping from the forehead (z 0.05) down to the nape,
    minus the face, notches at the temples and room around the ears, plus short sideburns."""
    plane = sd_plane(P, v3(0, -0.060, 0.050), v3(0, -0.78, -1.0))
    face = sd_box(P, v3(0, -0.090, -0.040), (0.120, 0.075, 0.087), rounding=0.010)
    d = smax(plane, -face, 0.008)
    temples = np.minimum(sd_box(P, v3(0.064, -0.062, 0.034), (0.020, 0.045, 0.024), rounding=0.008),
                         sd_box(P, v3(-0.064, -0.062, 0.034), (0.020, 0.045, 0.024), rounding=0.008))
    d = smax(d, -temples, 0.006)
    ear = np.minimum(sd_ellipsoid(P, v3(0.076, 0.016, -0.012), (0.030, 0.026, 0.034)),
                     sd_ellipsoid(P, v3(-0.076, 0.016, -0.012), (0.030, 0.026, 0.034)))
    d = smax(d, -ear, 0.006)
    burn = np.minimum(sd_box(P, v3(0.070, -0.012, -0.006), (0.014, 0.010, 0.026), rounding=0.004),
                      sd_box(P, v3(-0.070, -0.012, -0.006), (0.014, 0.010, 0.026), rounding=0.004))
    return smin(d, burn, 0.006)


def _top(P, a, b):
    return sstep(P[:, 2], a, b)


STYLES = {}


def style(name):
    def deco(fn):
        STYLES[name] = fn
        return fn
    return deco


@style("Lean")
def lean(P):
    """Tousled, swept to the character's left, with a fringe falling over the right of the forehead."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    t = 0.007 + 0.015 * _top(P, 0.02, 0.09)
    grooves = 0.0020 * np.cos((x * math.cos(0.5) - y * math.sin(0.5)) * 2 * math.pi / 0.016 + 0.6 * np.sin(z * 60)) ** 6
    extra = []
    for a_, b_, r in (((-0.040, -0.050, 0.100), (0.030, 0.020, 0.112), 0.014),
                      ((-0.046, -0.070, 0.086), (0.016, -0.012, 0.110), 0.012),
                      ((-0.040, -0.086, 0.066), (-0.006, -0.062, 0.098), 0.009)):
        extra.append(lambda P, a=a_, b=b_, r=r: sd_ellipsoid(P, 0.5 * (v3(*a) + v3(*b)),
                                                             (0.5 * np.linalg.norm(v3(*b) - v3(*a)) + r, r * 1.2, r * 0.55),
                                                             _align(v3(*b) - v3(*a))))
    return t, grooves, extra


def _align(d):
    """A rotation whose local x axis runs along d (for elongated ellipsoids)."""
    from mq.sdf import basis_from
    return basis_from(d)


@style("Athletic")
def athletic(P):
    """A short textured crop: faded sides, a little more on top, lifted at the front."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    t = 0.003 + 0.010 * _top(P, 0.03, 0.08) + 0.006 * _top(P, 0.06, 0.09) * sstep(-y, 0.02, 0.08)
    grooves = 0.0011 * np.cos((x + 0.004 * np.sin(y * 90)) * 2 * math.pi / 0.011) ** 6 * _top(P, 0.04, 0.07)
    return t, grooves, []


@style("Stocky")
def stocky(P):
    """A buzz cut (the beard is separate)."""
    return np.full(len(P), 0.0035), np.zeros(len(P)), []


@style("Tall")
def tall(P):
    """Swept-back waves: full at the front top, thinning toward the crown, short at the sides."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    front = sstep(-y, -0.05, 0.06)
    t = 0.006 + (0.010 + 0.018 * front) * _top(P, 0.03, 0.09)
    wave = np.sin(y * 70 + np.sin(x * 60) * 0.8)
    grooves = 0.0024 * np.cos((x + 0.006 * wave) * 2 * math.pi / 0.014) ** 8 * _top(P, 0.03, 0.06)
    extra = [lambda P: sd_ellipsoid(P, v3(0.0, -0.040, 0.100), (0.056, 0.050, 0.030))]
    return t, grooves, extra


@style("Compact")
def compact(P):
    """Short curls on top and faded sides: soft round bumps."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    top = _top(P, 0.03, 0.08)
    t = 0.004 + 0.015 * top
    w = 2 * math.pi / 0.013
    bump = 0.5 + 0.5 * np.cos(x * w) * np.cos(y * w + 1.1) * np.cos(z * w + 0.6)
    curls = 0.0042 * top * np.clip(bump, 0, 1) ** 0.6
    return t, -curls, []


def hair_field(head, name):
    """The hair's field in body space (negative inside the hair shell)."""
    k, o = head.k, head.origin
    thick_fn = STYLES[name]

    def f(Pb):
        P = (Pb - o) / k
        hd = head.field(Pb) / k
        t, grooves, extra = thick_fn(P)
        line = hairline(P)
        taper = sstep(-line, 0.0, 0.012)
        outer = hd - (0.0012 + (t - 0.0012) * taper) + grooves * taper
        shell = smax(outer, -(hd + 0.0015), 0.0)
        d = smax(shell, hairline(P), 0.003)
        for e in extra:
            d = smin(d, smax(e(P), -(hd + 0.0015), 0.0), 0.006)
        return d * k
    return f


def beard_field(head):
    """A full beard for the stocky design: the jaw, chin, cheeks below the cheekbones and the upper lip. Thick on the
    chin, thinner on the cheeks, thinning to nothing at its edges and around the lips."""
    k, o = head.k, head.origin

    def f(Pb):
        P = (Pb - o) / k
        hd = head.field(Pb) / k
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        region = sd_plane(P, v3(0, -0.060, -0.026), v3(0, -0.35, 1.0))              # below the cheek line
        region = smax(region, -(0.036 - y), 0.006)                                     # in front of the ears
        region = smax(region, sd_plane(P, v3(0, -0.030, -0.132), v3(0, 0.35, -1.0)), 0.008)
        lips = sd_ellipsoid(P, v3(0, -0.098, -0.0615), (0.0215, 0.020, 0.0090))
        edge = sstep(-region, 0.0, 0.010) * sstep(lips, 0.0, 0.006)
        t = (0.0030 + 0.0045 * sstep(-z, 0.045, 0.100)) * (0.55 + 0.45 * edge)
        d = smax(hd - t, -(hd + 0.0015), 0.0)
        d = smax(d, region, 0.004)
        d = smax(d, -lips, 0.002)
        # Moustache over the upper lip, joining the beard at the mouth's corners.
        mo = smax(sd_ellipsoid(P, v3(0, -0.094, -0.0505), (0.026, 0.014, 0.0055)), -(hd + 0.0010), 0.0)
        mo = smax(mo, -lips, 0.002)
        return smin(d, mo, 0.004) * k
    return f


def head_box(head):
    """The region hair and beards can occupy, in body space."""
    k, o = head.k, head.origin
    return o + v3(-0.115, -0.140, -0.135) * k, o + v3(0.115, 0.135, 0.150) * k
