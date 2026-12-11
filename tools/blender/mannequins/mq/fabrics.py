"""Fabric textures for the gear (Claude Code, 11 Dec 2026): seamless tiles as numpy RGBA arrays (sRGB, 0..1).

Each garment's UVs are in "tiles" (see mq/gear.py: one UV unit = the garment's `tile` metres), so a pattern's size on
the body is set by how many repeats the tile holds. MATERIALS says which texture and surface each gear piece uses;
it is written into MannequinData.json for Unity and the web review.
"""
import math

import numpy as np

TAU = 2 * math.pi


def _grid(size):
    y, x = np.mgrid[0:size, 0:size]
    return (x + 0.5) / size, (y + 0.5) / size


def _noise(size, cell, seed, octaves=2):
    """Tileable value noise in 0..1 (cells divide the tile evenly)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        n = max(2, cell * 2 ** o)
        g = rng.random((n, n))
        u, v = _grid(size)
        x, y = u * n, v * n
        x0, y0 = np.floor(x).astype(int) % n, np.floor(y).astype(int) % n
        x1, y1 = (x0 + 1) % n, (y0 + 1) % n
        fx, fy = x - np.floor(x), y - np.floor(y)
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a = g[y0, x0] * (1 - fx) + g[y0, x1] * fx
        b = g[y1, x0] * (1 - fx) + g[y1, x1] * fx
        out += amp * (a * (1 - fy) + b * fy)
        total += amp
        amp *= 0.5
    return out / total


def _rgba(col):
    img = np.ones(col.shape[:2] + (4,))
    img[..., :3] = np.clip(col, 0, 1)
    return img


def _tint(shade, colour):
    return shade[..., None] * np.asarray(colour)[None, None, :]


def heather(colour, size=256, seed=1):
    n = _noise(size, 64, seed, 1)
    return _rgba(_tint(0.90 + 0.16 * n, colour))


def rib_knit(colour, ribs=10, rows=16, size=256, cables=0, seed=2):
    """Knit: columns of V-shaped stitches; with cables, braided columns between purl gaps."""
    u, v = _grid(size)
    cu = (u * ribs) % 1.0
    stitch = np.abs(cu - 0.5) * 2                                # 0 at a column's centre
    chevron = ((v * rows + 0.5 * np.abs(cu - 0.5)) % 1.0)
    shade = 0.70 + 0.22 * np.sin(math.pi * chevron) * (1 - stitch ** 4) + 0.10 * (1 - stitch)
    if cables:
        c = (u * cables) % 1.0
        band = (c > 0.30) & (c < 0.70)
        t = (c - 0.30) / 0.40
        twist = np.sin(TAU * (v * cables * 1.5) + math.pi * t)
        braid = 0.80 + 0.25 * np.sin(math.pi * t) * (0.6 + 0.4 * twist)
        shade = np.where(band, braid, shade)
        gutter = (np.abs(c - 0.28) < 0.02) | (np.abs(c - 0.72) < 0.02)
        shade = np.where(gutter, 0.55, shade)
    shade *= 0.94 + 0.10 * _noise(size, 32, seed, 1)
    return _rgba(_tint(shade, colour))


def chunky(colour, size=256, seed=3):
    return rib_knit(colour, ribs=5, rows=7, size=size, seed=seed)


def plaid(base, lines, size=256, seed=4):
    """A shirting plaid: base colour, crossing bands (colour, centre, width, strength) in both directions."""
    u, v = _grid(size)
    col = np.tile(np.asarray(base, dtype=float), (size, size, 1))
    for c_, centre, width, k in lines:
        for coord in (u, v):
            d = np.abs(((coord - centre + 0.5) % 1.0) - 0.5)
            m = (d < width / 2) * k
            col = col * (1 - m[..., None] * 0.5) + np.asarray(c_)[None, None, :] * (m[..., None] * 0.5)
    twill = 0.96 + 0.05 * np.sin(TAU * (u + v) * 64)
    return _rgba(col * twill[..., None])


def denim(colour, size=256, seed=5):
    u, v = _grid(size)
    twill = 0.5 + 0.5 * np.sin(TAU * (u * 48 + v * 48))
    slub = _noise(size, 16, seed, 2)
    fade = 0.85 + 0.30 * slub
    shade = (0.78 + 0.18 * twill) * fade
    white = (twill > 0.92) * 0.12
    col = _tint(shade, colour) + white[..., None]
    return _rgba(col)


def canvas(colour, size=256, seed=6, weave=40):
    u, v = _grid(size)
    w = 0.5 + 0.25 * (np.sin(TAU * u * weave) + np.sin(TAU * v * weave))
    shade = (0.86 + 0.12 * w) * (0.93 + 0.12 * _noise(size, 24, seed, 2))
    return _rgba(_tint(shade, colour))


def stripes(colours, size=256):
    """Bands across u (the scarf's length), equal widths, repeating."""
    u, v = _grid(size)
    n = len(colours)
    idx = np.floor(u * n).astype(int) % n
    col = np.asarray(colours)[idx]
    knit = 0.90 + 0.10 * np.sin(TAU * v * 12) ** 2
    return _rgba(col * knit[..., None])


def bandana(base, size=256):
    """A bandana print: base colour with white rings and dots."""
    u, v = _grid(size)
    col = np.tile(np.asarray(base, dtype=float), (size, size, 1))
    for cu, cv, r in ((0.25, 0.25, 0.16), (0.75, 0.75, 0.16)):
        d = np.hypot(((u - cu + 0.5) % 1) - 0.5, ((v - cv + 0.5) % 1) - 0.5)
        ring = np.abs(d - r) < 0.018
        dot = d < 0.05
        col[ring | dot] = (0.95, 0.93, 0.88)
    for cu, cv in ((0.75, 0.25), (0.25, 0.75)):
        d = np.hypot(((u - cu + 0.5) % 1) - 0.5, ((v - cv + 0.5) % 1) - 0.5)
        col[d < 0.03] = (0.95, 0.93, 0.88)
    return _rgba(col)


def solid(colour, size=16):
    return _rgba(np.tile(np.asarray(colour, dtype=float), (size, size, 1)))


def textures():
    """All fabric tiles by texture name."""
    return {
        "T_Gear_TeeHeather": heather((0.20, 0.47, 0.50)),
        "T_Gear_SweaterCable": rib_knit((0.56, 0.14, 0.13), ribs=16, rows=22, cables=2),
        "T_Gear_ShirtPlaid": plaid((0.80, 0.86, 0.93), [((0.16, 0.25, 0.48), 0.25, 0.10, 1.0),
                                                       ((0.16, 0.25, 0.48), 0.75, 0.03, 0.9),
                                                       ((1.0, 1.0, 1.0), 0.50, 0.06, 0.8)]),
        "T_Gear_Denim": denim((0.22, 0.34, 0.58)),
        "T_Gear_CargoCanvas": canvas((0.42, 0.44, 0.27)),
        "T_Gear_ChinoNavy": canvas((0.17, 0.21, 0.33), weave=64),
        "T_Gear_BeanieRib": rib_knit((0.85, 0.58, 0.16), ribs=12, rows=16),
        "T_Gear_CapNavy": canvas((0.13, 0.19, 0.36), weave=48),
        "T_Gear_BucketKhaki": canvas((0.77, 0.69, 0.50), weave=40),
        "T_Gear_ChunkyOatmeal": chunky((0.88, 0.82, 0.70)),
        "T_Gear_ScarfStripes": stripes([(0.86, 0.20, 0.16), (0.93, 0.88, 0.76), (0.15, 0.22, 0.42), (0.93, 0.88, 0.76),
                                        (0.90, 0.64, 0.18), (0.93, 0.88, 0.76)]),
        "T_Gear_BandanaRed": bandana((0.74, 0.10, 0.10)),
        "T_Gear_Trim": solid((1.0, 1.0, 1.0)),
    }


# Each piece: texture, base colour multiplier (sRGB), smoothness, metallic.
MATERIALS = {
    "Tee": ("T_Gear_TeeHeather", (1, 1, 1), 0.15, 0.0),
    "Sweater": ("T_Gear_SweaterCable", (1, 1, 1), 0.05, 0.0),
    "ButtonUp": ("T_Gear_ShirtPlaid", (1, 1, 1), 0.20, 0.0),
    "ButtonUp_Collar": ("T_Gear_ShirtPlaid", (1, 1, 1), 0.20, 0.0),
    "ButtonUp_Buttons": ("T_Gear_Trim", (0.93, 0.91, 0.85), 0.70, 0.0),
    "Jeans": ("T_Gear_Denim", (1, 1, 1), 0.15, 0.0),
    "Jeans_Rivets": ("T_Gear_Trim", (0.78, 0.52, 0.30), 0.60, 1.0),
    "Cargo": ("T_Gear_CargoCanvas", (1, 1, 1), 0.10, 0.0),
    "Cargo_Buttons": ("T_Gear_Trim", (0.25, 0.20, 0.15), 0.50, 0.0),
    "Shorts": ("T_Gear_ChinoNavy", (1, 1, 1), 0.15, 0.0),
    "Shorts_Buttons": ("T_Gear_Trim", (0.85, 0.82, 0.75), 0.60, 0.0),
    "ChunkyWrap": ("T_Gear_ChunkyOatmeal", (1, 1, 1), 0.05, 0.0),
    "Striped": ("T_Gear_ScarfStripes", (1, 1, 1), 0.10, 0.0),
    "Striped_Fringe": ("T_Gear_Trim", (0.93, 0.88, 0.76), 0.10, 0.0),
    "Bandana": ("T_Gear_BandanaRed", (1, 1, 1), 0.25, 0.0),
    "Beanie": ("T_Gear_BeanieRib", (1, 1, 1), 0.05, 0.0),
    "Cap": ("T_Gear_CapNavy", (1, 1, 1), 0.20, 0.0),
    "Cap_Brim": ("T_Gear_CapNavy", (1, 1, 1), 0.20, 0.0),
    "Cap_Button": ("T_Gear_CapNavy", (1, 1, 1), 0.20, 0.0),
    "Bucket": ("T_Gear_BucketKhaki", (1, 1, 1), 0.10, 0.0),
    "Bucket_Brim": ("T_Gear_BucketKhaki", (1, 1, 1), 0.10, 0.0),
}
