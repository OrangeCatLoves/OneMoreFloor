"""Heads, faces, beards and hair for the player characters (Claude Code, 4 Dec 2026).

Modelled on the four players in the Trivia concept images (art-source/concept/floors/trivia/): stylised,
Pixar-like young adults with big glossy eyes, heavy arched brows, a rounded nose, a wide open smile with rosy
cheeks, and chunky hair clumps with grooves between them.

Coordinates are head-local: the origin is between the eyes at eye level, z up, the face looks towards -y and the
character's left is +x. `place_head` moves everything to the skeleton's eye height.
"""
import math

import numpy as np

import sdf
from sdf import v3, sd_sphere, sd_ellipsoid, sd_capsule, sd_polyline, sd_plane, sd_torus, sd_box, rotation, smin, smax


def mirror_x(fn_of_side):
    """Both sides of a symmetric feature: fn_of_side(s) for s = -1 and +1, unioned."""
    return lambda P: np.minimum(fn_of_side(-1)(P), fn_of_side(1)(P))


class Face:
    """The numbers that make one face. Defaults differ between the man and the woman; each design overrides some
    (see designs.py): skull, jaw and chin, cheeks, nose, eyes, mouth, lips, brows, ears and neck."""

    def __init__(self, female, **overrides):
        self.female = female
        f = female
        self.cranium = (0.078, 0.094, 0.095) if f else (0.082, 0.098, 0.099)
        self.face_w = 0.066 if f else 0.070        # half-width of the lower face
        self.cheeks = 1.0                          # size of the round "apples" of the smile
        self.eye_r = 0.0182 if f else 0.0175
        self.eye_x = 0.034 if f else 0.035
        self.eye_z = 0.006
        self.nose_tip = (v3(0, -0.103, -0.019), 0.0145) if f else (v3(0, -0.108, -0.022), 0.0165)
        self.nose_bridge = 0.008 if f else 0.009
        self.nose_wings = 0.009 if f else 0.010
        self.mouth_w = 0.030 if f else 0.034
        self.lip = 0.0040 if f else 0.0036
        self.smile_lines = 0.0 if f else 0.7
        self.brow = 1.0                            # brow thickness
        self.brow_lift = 0.0                       # raise (+) or lower the brows (m)
        self.ears = 1.0
        self.neck_r = 0.044 if f else 0.053
        self.jaw = ((0, -0.034, -0.070), (0.048, 0.054, 0.032)) if f else ((0, -0.030, -0.076), (0.056, 0.060, 0.036))
        self.jaw_corners = not f
        self.chin = ((0, -0.067, -0.086), (0.020, 0.018, 0.017)) if f else ((0, -0.070, -0.092), (0.025, 0.020, 0.020))
        self.freckles = False
        self.stubble = 0.0                         # a shadow of stubble over the beard area (0 to 1)
        for key, value in overrides.items():
            if not hasattr(self, key):
                raise AttributeError(f"Face has no {key}")
            setattr(self, key, value)

    def eye(self, s):
        return v3(s * self.eye_x, -0.071, self.eye_z)


# The smile is a crescent: the upper lip's edge curves up a little to the corners, the lower lip's edge curves up a
# lot, and they meet at raised corners. Heights (z, head-local metres) at the centre and at the corners.
SMILE_TOP = -0.0495
SMILE_BOTTOM = -0.0650
SMILE_CORNER = -0.0450
UPPER_LID = 0.30   # the upper lid's line above the eye's centre, in eye radii: it covers the top of the iris
LOWER_LID = 0.50   # the top of the lower lid's arc below the eye's centre, in eye radii: the squint of a smile


def smile_top(face, x):
    return SMILE_TOP + (SMILE_CORNER - SMILE_TOP) * (x / face.mouth_w) ** 2


def smile_bottom(face, x):
    return SMILE_BOTTOM + (SMILE_CORNER - SMILE_BOTTOM) * (x / face.mouth_w) ** 2


def mouth_opening(face):
    """The open smile, between the two lip edges."""
    w = face.mouth_w
    def fn(P):
        depth = sd_ellipsoid(P, v3(0, -0.094, -0.055), (w * 1.02, 0.022, 0.013))
        top = P[:, 2] - smile_top(face, P[:, 0])
        bottom = smile_bottom(face, P[:, 0]) - P[:, 2]
        return smax(smax(depth, top, 0.0015), bottom, 0.0015)
    return fn


def lip_lines(face):
    """The upper and lower lips' centre lines and radii: thin lips along the smile's edges, meeting at the corners."""
    w, lip = face.mouth_w, face.lip
    up = [v3(k * w, -0.1005 + 0.0135 * k * k, smile_top(face, k * w) + 0.0022 * (1 - k * k) + 0.0008) for k in (-0.95, -0.45, 0, 0.45, 0.95)]
    lo = [v3(k * w, -0.0985 + 0.012 * k * k, smile_bottom(face, k * w) - 0.0030 * (1 - k * k) - 0.0006) for k in (-0.8, -0.4, 0, 0.4, 0.8)]
    return (up, [0.0018, lip * 0.85, lip * 0.9, lip * 0.85, 0.0018]), (lo, [0.0020, lip, lip * 1.05, lip, 0.0020])


def head(face):
    """The head and neck in skin, with eye sockets, lids, nose, ears and an open smile."""
    f = face.female
    p = sdf.Part("Head")
    cr = face.cranium
    p.add(lambda P: sd_ellipsoid(P, v3(0, 0.010, 0.030), cr), bone="Head")
    p.add(lambda P: sd_ellipsoid(P, v3(0, 0.040, 0.000), (cr[0] * 0.86, 0.070, 0.080)), k=0.03, bone="Head")
    # Lower face, cheekbones and the round "apples" of a smile.
    p.add(lambda P: sd_ellipsoid(P, v3(0, -0.030, -0.032), (face.face_w, 0.066, 0.064)), k=0.035, bone="Head")
    p.add(mirror_x(lambda s: lambda P: sd_ellipsoid(P, v3(s * 0.045, -0.054, -0.016), (0.025, 0.023, 0.020))), k=0.03, bone="Head")
    apples = np.asarray((0.018, 0.014, 0.015) if f else (0.020, 0.015, 0.016)) * face.cheeks
    p.add(mirror_x(lambda s: lambda P: sd_ellipsoid(P, v3(s * 0.035, -0.078, -0.035), apples)), k=0.024, bone="Head")
    # Jaw and chin: square and strong for him, softer and pointed for her.
    jc, jr = face.jaw
    p.add(lambda P: sd_ellipsoid(P, v3(*jc), jr), k=0.03, bone="Head")
    if face.jaw_corners:
        p.add(mirror_x(lambda s: lambda P: sd_ellipsoid(P, v3(s * 0.049, -0.012, -0.076), (0.019, 0.029, 0.027))), k=0.035, bone="Head")
    cc, cr2 = face.chin
    p.add(lambda P: sd_ellipsoid(P, v3(*cc), cr2), k=0.028, bone="Head")
    # Brow ridge over each eye.
    p.add(mirror_x(lambda s: lambda P: sd_capsule(P, v3(s * 0.014, -0.083, 0.028), v3(s * 0.056, -0.072, 0.030), 0.011, 0.008)),
          k=0.02, bone="Head")
    # Nose: bridge, a round tip (big and bulbous for him, small and upturned for her) and the wings.
    tip, tr = face.nose_tip
    p.add(lambda P: sd_capsule(P, v3(0, -0.084, 0.020), tip + v3(0, 0.005, 0.006), face.nose_bridge, tr * 0.7), k=0.012, bone="Head")
    p.add(lambda P: sd_sphere(P, tip, tr), k=0.01, bone="Head")
    wing = face.nose_wings
    p.add(mirror_x(lambda s: lambda P: sd_sphere(P, v3(s * wing * 1.5, tip[1] + 0.016, tip[2] - 0.006), wing)), k=0.008, bone="Head")
    # Lips, then the open smile cut between them.
    w = face.mouth_w
    (up, up_r), (lo, lo_r) = lip_lines(face)
    p.add(lambda P: sd_polyline(P, up, up_r), k=0.007, bone="Head")
    p.add(lambda P: sd_polyline(P, lo, lo_r), k=0.008, bone="Head")
    # Ears: a flattened oval with its bowl hollowed out.
    ear = np.asarray((0.012, 0.022 if f else 0.024, 0.031 if f else 0.034)) * face.ears
    p.add(mirror_x(lambda s: lambda P: sd_ellipsoid(P, v3(s * 0.083, 0.012, -0.002), ear, rotation(0, s * 12, 0))), k=0.008, bone="Head")
    # Neck, down into the collar.
    p.add(lambda P: sd_capsule(P, v3(0, 0.014, -0.070), v3(0, 0.022, -0.215), face.neck_r, face.neck_r * 1.06), k=0.035, bone="Neck")
    if not f:
        p.add(lambda P: sd_sphere(P, v3(0, -0.031 + 0.000, -0.138), 0.009), k=0.016, bone="Neck")
    # --- carving
    p.cut(mirror_x(lambda s: lambda P: sd_ellipsoid(P, v3(s * 0.090, 0.010, -0.006), (0.006, 0.013, 0.018))), k=0.004)
    p.cut(mirror_x(lambda s: lambda P: sd_ellipsoid(P, tip + v3(s * 0.0085, 0.010, -0.014), (0.0048, 0.004, 0.0028))), k=0.003)
    # Smile lines from the nose wings to the mouth corners.
    if face.smile_lines > 0:
        depth = 0.0024 * face.smile_lines
        p.cut(mirror_x(lambda s: lambda P: sd_capsule(P, v3(s * 0.021, -0.097, -0.028), v3(s * (w + 0.005), -0.084, -0.046), depth, depth * 0.6)),
              k=0.009)
    p.cut(mouth_opening(face), k=0.0025)
    # Small dimples tuck the corners of the smile into the cheeks.
    p.cut(mirror_x(lambda s: lambda P: sd_sphere(P, v3(s * (w + 0.0015), -0.0868, SMILE_CORNER - 0.0005), 0.0022)), k=0.003)
    # Eye sockets, then the lids on top of each eyeball.
    r = face.eye_r
    p.cut(mirror_x(lambda s: lambda P: sd_sphere(P, face.eye(s), r + 0.0012)), k=0.004)
    p.cut(mirror_x(lambda s: lambda P: sd_ellipsoid(P, face.eye(s) + v3(0, -0.013, 0.0005), (r * 1.12, 0.016, r * 0.78),
                                                     rotation(0, -s * 6, 0))), k=0.0045)
    p.add(mirror_x(lambda s: eyelid(face.eye(s), r, s, upper=True)), k=0.003, bone="Head")
    p.add(mirror_x(lambda s: eyelid(face.eye(s), r, s, upper=False)), k=0.003, bone="Head")
    return p


def upper_lid_normal(side):
    """The upper lid's cutting plane faces up and a little back; it droops a little towards the outer corner."""
    n = rotation(0, -side * 8, 0) @ v3(0, 0.30, 1.0)
    return n / np.linalg.norm(n)


def eyelid(centre, r, side, upper):
    """A lid: a thin shell around the eyeball. The upper lid is kept above a plane, so it covers the top of the iris
    and its edge rises towards the front; the lower lid is kept below an arc, highest under the pupil (a smile)."""
    def fn(P):
        shell = np.abs(sd_sphere(P, centre, r + 0.0022)) - 0.0018
        if upper:
            line = sd_plane(P, centre + v3(0, 0, r * UPPER_LID), -upper_lid_normal(side))
        else:
            # Inside a cylinder along the view direction whose top is LOWER_LID eye radii below the centre.
            R = 1.6 * r
            cz = centre[2] - LOWER_LID * r - R
            line = np.sqrt((P[:, 0] - centre[0]) ** 2 + (P[:, 2] - cz) ** 2) - R
        front = sd_plane(P, centre + v3(0, 0.004, 0), v3(0, 1, 0))   # only the front half of the eyeball
        return smax(smax(shell, line, 0.002), front, 0.003)
    return fn


def upper_lid_edge(face, side, lift=0.0026, count=9):
    """Points along an upper lid's edge, inner corner to outer corner, lift metres out from the eyeball."""
    c, r = face.eye(side), face.eye_r
    n = upper_lid_normal(side)
    d = float(v3(0, 0, r * UPPER_LID) @ n)
    rho = r + lift
    middle = c + d * n
    rad = math.sqrt(max(rho * rho - d * d, 1e-12))
    u = np.cross(n, v3(0, 1, 0))
    u /= np.linalg.norm(u)                       # across the eye (towards -x)
    w = np.cross(n, u)
    w /= np.linalg.norm(w)                       # towards the front
    angles = np.radians(np.linspace(30, 150, count))
    if side < 0:
        angles = angles[::-1]
    pts = [middle + rad * (math.cos(a) * u + math.sin(a) * w) - 0.0004 * n for a in angles]
    # Inner corner first: the one nearer the nose (smaller |x|).
    return pts if abs(pts[0][0]) < abs(pts[-1][0]) else pts[::-1]


def head_colour(face):
    """Skin colour detail as a multiplier of the skin tone: rosy cheeks and nose, lips, a dark open mouth."""
    tip, _ = face.nose_tip
    (up, up_r), (lo, lo_r) = lip_lines(face)

    def fn(P):
        col = np.ones((len(P), 3))
        def blend(target, amount):
            nonlocal col
            col = col * (1 - amount[:, None]) + np.asarray(target)[None, :] * amount[:, None]
        cheeks = np.minimum(norm_to(P, v3(-0.040, -0.083, -0.028)), norm_to(P, v3(0.040, -0.083, -0.028)))
        blend((1.0, 0.72, 0.70), 0.55 * smoothstep(0.032, 0.0, cheeks))
        blend((1.0, 0.78, 0.74), 0.35 * smoothstep(0.024, 0.0, norm_to(P, tip)))
        lips = np.minimum(sd_polyline(P, up, [r + 0.0012 for r in up_r]), sd_polyline(P, lo, [r + 0.0012 for r in lo_r]))
        blend((0.86, 0.50, 0.48) if face.female else (0.90, 0.60, 0.56), smoothstep(0.0025, 0.0, lips))
        inside = mouth_opening(face)(P)
        blend((0.22, 0.06, 0.06), smoothstep(0.002, -0.003, inside))
        if face.stubble > 0:
            blend((0.62, 0.52, 0.50), face.stubble * 0.55 * beard_mask(face)(P))
        if face.freckles:
            band = smoothstep(0.050, 0.020, np.abs(P[:, 2] + 0.012)) * smoothstep(-0.07, -0.085, P[:, 1]) * smoothstep(0.065, 0.045, np.abs(P[:, 0]))
            spots = (np.sin(P[:, 0] * 900) * np.sin(P[:, 2] * 1100 + P[:, 0] * 300) * np.sin(P[:, 1] * 700)) > 0.55
            blend((0.62, 0.38, 0.28), 0.55 * band * spots)
        return col
    return fn


def norm_to(P, c):
    return np.sqrt(np.sum((P - c) ** 2, axis=1))


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def teeth(face):
    """The upper teeth, showing under the upper lip in the smile."""
    w = face.mouth_w * 0.80
    xs = [-w, -w * 0.5, 0, w * 0.5, w]
    line = [v3(x, -0.0905 + 0.010 * (x / w) ** 2, smile_top(face, x) - 0.0035) for x in xs]
    p = sdf.Part("Teeth").add(lambda P: sd_polyline(P, line, [0.0035, 0.0048, 0.0050, 0.0048, 0.0035]), bone="Head")
    # Keep only what shows below the upper lip's edge.
    p.keep(lambda P: P[:, 2] - (smile_top(face, P[:, 0]) - 0.0004), k=0.0008)
    return p


def brows(face):
    """Thick, softly arched brows for him; finer ones for her. The inner ends sit high: a happy, open look."""
    z = face.brow_lift + (face.eye_z - 0.006)
    pts = lambda s: [v3(s * 0.011, -0.0915, 0.0345 + z), v3(s * 0.029, -0.0905, 0.0415 + z), v3(s * 0.047, -0.0835, 0.0420 + z), v3(s * 0.060, -0.0705, 0.0335 + z)]
    r = np.asarray([0.0040, 0.0044, 0.0036, 0.0020] if face.female else [0.0052, 0.0058, 0.0050, 0.0028]) * face.brow
    p = sdf.Part("Brows")
    p.add(mirror_x(lambda s: lambda P: sd_polyline(P, pts(s), r)), bone="Head")
    return p


def lashes(face):
    """A dark lash line along each upper lid's edge: fine for him; thicker for her, flicking out at the outer corner."""
    def lash(s):
        pts = upper_lid_edge(face, s)
        if face.female:
            radii = list(np.linspace(0.0007, 0.0014, len(pts)))
            out = pts[-1] - pts[-2]
            out /= np.linalg.norm(out)
            flick = pts[-1] + 0.0045 * out + v3(0, 0, 0.0022)
            pts, radii = pts + [flick], radii + [0.0004]
        else:
            radii = list(np.linspace(0.0005, 0.0008, len(pts)))
        return lambda P: sd_polyline(P, pts, radii)
    return sdf.Part("Lashes").add(mirror_x(lash), bone="Head")


def beard_mask(face):
    """1 inside the beard area: below the line from the sideburn to the mouth corner, in front of the ears, above the
    neck crease, away from the lips. It falls to 0 over about a centimetre at every edge."""
    n = np.array([0, -0.052, 0.080])
    n = n / np.linalg.norm(n)
    def mask(P):
        cheek = smoothstep(0.004, -0.008, (P - v3(0, -0.086, -0.050)) @ n)
        ears = smoothstep(0.035, 0.015, P[:, 1])
        neck = smoothstep(-0.135, -0.118, P[:, 2] + 0.35 * P[:, 1])
        lips = smoothstep(-0.001, 0.004, sd_ellipsoid(P, v3(0, -0.098, -0.0565), (face.mouth_w + 0.0015, 0.034, 0.0135)))
        return cheek * ears * neck * lips
    return mask


def beard(face, head_part, thickness=0.0058, moustache=True):
    """His short boxed beard and moustache: a thick layer over the jaw, cheeks and upper lip, clear of the lips."""
    p = sdf.Part("Beard")
    mask = beard_mask(face)

    p.add(lambda P: smax(head_part(P) - thickness * mask(P) * (1 + 0.10 * np.sin(P[:, 0] * 260.0 + P[:, 2] * 45.0)),
                         (0.12 - mask(P)) * 0.03, 0.0), bone="Head")
    if moustache:
        w = face.mouth_w
        # Over the upper lip and down past the corners of the smile into the beard.
        m = [v3(-(w + 0.006), -0.083, -0.054), v3(-w * 1.02, -0.088, -0.0455), v3(-w * 0.5, -0.1015, -0.0408), v3(0, -0.105, -0.0397),
             v3(w * 0.5, -0.1015, -0.0408), v3(w * 1.02, -0.088, -0.0455), v3(w + 0.006, -0.083, -0.054)]
        r = 0.0062 * thickness / 0.0058
        p.add(lambda P: sd_polyline(P, m, [r * 0.6, r * 0.75, r, r * 0.92, r, r * 0.75, r * 0.6]), k=0.005, bone="Head")
    return p


# ------------------------------------------------------------------ hair styles

def hair_cap(face, head_part, top=0.012, side=0.006, front_z=0.072, ripple=0.0):
    """The hair hugging the skull, thicker on top, with a rounded hairline around the face and ears.
    ripple adds short strands' texture to the surface."""
    p = sdf.Part("HairCap")
    def shell(P):
        t = smoothstep(-0.02, 0.09, P[:, 2])
        texture = ripple * np.sin(P[:, 0] * 190.0 + P[:, 1] * 70.0) * np.sin(P[:, 1] * 150.0 - P[:, 2] * 90.0)
        return head_part(P) - (side + (top - side) * t + texture)
    p.add(shell, bone="Head")
    p.cut(lambda P: sd_ellipsoid(P, v3(0, -0.105, -0.025), (0.094, 0.090, 0.103 + front_z - 0.074)), k=0.010)
    p.cut(lambda P: sd_box(P, v3(0, -0.100, -0.150), (0.200, 0.115, 0.145)), k=0.012)
    p.cut(mirror_x(lambda s: lambda P: sd_sphere(P, v3(s * 0.088, 0.008, -0.010), 0.030)), k=0.010)
    p.cut(lambda P: sd_plane(P, v3(0, 0.05, -0.072), v3(0, -0.6, 1)), k=0.012)
    return p


def grooved(part, spacing, depth, sway=0.0, top=0.02):
    """Narrow channels carved along the hair's sweep (front to back), splitting it into clumps.
    Only above `top` (head-local z), so sideburns and the nape stay smooth."""
    k = 2 * math.pi / spacing
    def fn(P):
        # A slow wobble keeps the channels from looking ruled.
        wobble = 0.004 * np.sin(P[:, 1] * 70.0 + P[:, 0] * 25.0) + 0.002 * np.sin(P[:, 2] * 110.0)
        stripe = np.cos(k * (P[:, 0] + sway * P[:, 1] + wobble)) ** 2
        return part(P) + depth * stripe ** 6 * smoothstep(top - 0.02, top + 0.02, P[:, 2])
    return Wrapped(part.name, fn, part)


class Wrapped:
    """A part whose distance is post-processed (grooves, ripples); keeps the original's shapes for skinning."""

    def __init__(self, name, fn, inner):
        self.name, self.fn, self.shapes = name, fn, inner.shapes

    def __call__(self, P):
        return self.fn(P)


def clump(path, radii):
    return lambda P: sd_polyline(P, path, radii)


def hair_quiff(face, head_part):
    """His swept-up brown quiff (the teal-hoodie player): volume on top swept back, short sides, grooves."""
    p = hair_cap(face, head_part, top=0.012, side=0.0045)
    R = rotation(-18, 0, -6)
    p.add(lambda P: sd_ellipsoid(P, v3(0.004, -0.040, 0.112), (0.060, 0.062, 0.030), R), k=0.020, bone="Head")
    p.add(lambda P: sd_ellipsoid(P, v3(0.010, -0.066, 0.104), (0.046, 0.026, 0.024), R), k=0.016, bone="Head")
    return grooved(p, spacing=0.023, depth=0.0026, sway=0.25)


def hair_curly(face, head_part, seed=7):
    """Tight curls piled on top (the red-hoodie player), short at the sides."""
    p = hair_cap(face, head_part, top=0.012, side=0.006)
    rng = np.random.default_rng(seed)
    for _ in range(70):
        a = rng.uniform(0, 2 * math.pi)
        b = rng.uniform(0.15, 1.25)
        d = v3(math.cos(a) * math.sin(b), math.sin(a) * math.sin(b) * 1.08, math.cos(b))
        if d[1] < -0.55 and d[2] < 0.55:
            continue
        c = v3(0, 0.012, 0.030) + d * v3(0.090, 0.104, 0.104)
        p.add(lambda P, c=c, r=rng.uniform(0.012, 0.017): sd_sphere(P, c, r), k=0.006, bone="Head")
    return p


def hair_crop(face, head_part):
    """A short textured crop: even length all over."""
    p = hair_cap(face, head_part, top=0.012, side=0.0055, front_z=0.075)
    rng = np.random.default_rng(5)
    for _ in range(140):
        a = rng.uniform(0, 2 * math.pi)
        b = rng.uniform(0.05, 1.15)
        d = v3(math.cos(a) * math.sin(b), math.sin(a) * math.sin(b) * 1.08, math.cos(b))
        if d[1] < -0.62 and d[2] < 0.45:
            continue
        c = v3(0, 0.012, 0.030) + d * v3(0.088, 0.104, 0.104)
        p.add(lambda P, c=c, r=rng.uniform(0.0075, 0.0100): sd_sphere(P, c, r), k=0.004, bone="Head")
    return p


def hair_bun(face, head_part, seed=3):
    """Her messy high bun (the mustard-hoodie player) with loose strands framing the face."""
    p = hair_cap(face, head_part, top=0.009, side=0.006, front_z=0.074)
    rng = np.random.default_rng(seed)
    centre = v3(0.004, 0.030, 0.150)
    for i in range(9):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        c = centre + d * v3(0.022, 0.022, 0.016)
        p.add(lambda P, c=c, r=rng.uniform(0.020, 0.028): sd_sphere(P, c, r), k=0.010, bone="Head")
    # Hair gathered from the crown up into the bun.
    p.add(clump([v3(0, -0.06, 0.112), v3(0, -0.015, 0.140), centre], [0.022, 0.024, 0.020]), k=0.02, bone="Head")
    # Loops over the bun.
    for i in range(3):
        R = rotation(rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(0, 180))
        p.add(lambda P, R=R: sd_torus(P, centre + v3(0, 0, 0.008), 0.026, 0.0055, R), k=0.006, bone="Head")
    # Loose strands in front of the ears, waving down past the cheeks.
    for s in (-1, 1):
        pts = [v3(s * 0.066, -0.040, 0.066), v3(s * 0.080, -0.050, 0.030), v3(s * 0.076, -0.054, -0.008), v3(s * 0.084, -0.048, -0.044),
               v3(s * 0.080, -0.040, -0.070)]
        p.add(clump(pts, [0.0065, 0.0060, 0.0052, 0.0040, 0.0015]), k=0.006, bone="Head")
        pts = [v3(s * 0.074, -0.022, 0.060), v3(s * 0.088, -0.028, 0.020), v3(s * 0.086, -0.030, -0.020)]
        p.add(clump(pts, [0.006, 0.005, 0.002]), k=0.006, bone="Head")
    return p


def hair_ponytail(face, head_part):
    """Her high ponytail (the lavender-hoodie player) with a side-swept fringe."""
    p = hair_cap(face, head_part, top=0.010, side=0.006, front_z=0.074)
    tie = v3(0, 0.060, 0.124)
    p.add(clump([v3(0, -0.052, 0.112), v3(0, -0.006, 0.138), tie], [0.014, 0.019, 0.017]), k=0.02, bone="Head")
    tail = [tie, v3(0, 0.098, 0.130), v3(0.004, 0.132, 0.085), v3(-0.004, 0.130, 0.010), v3(0.010, 0.112, -0.070), v3(0.002, 0.098, -0.135)]
    p.add(clump(tail, [0.017, 0.030, 0.032, 0.026, 0.017, 0.006]), k=0.012, bone="Head")
    for dx in (-0.012, 0.012):
        p.cut(clump([t + v3(dx, -0.006, 0) for t in tail[1:5]], [0.0035, 0.004, 0.004, 0.003]), k=0.003)
    # Two loose strands framing her face, from the temples down past the cheeks.
    for s in (-1, 1):
        p.add(clump([v3(s * 0.056, -0.066, 0.062), v3(s * 0.066, -0.072, 0.024), v3(s * 0.068, -0.068, -0.012), v3(s * 0.064, -0.060, -0.036)],
                    [0.0055, 0.0050, 0.0038, 0.0015]), k=0.004, bone="Head")
    # Strands pulled back from the hairline into the tie.
    return grooved(p, spacing=0.017, depth=0.0016, sway=0.0, top=0.03), tie


def hair_tie(tie):
    return sdf.Part("HairTie").add(lambda P: sd_torus(P, tie + v3(0, 0.006, 0.002), 0.017, 0.0048, rotation(-62, 0, 0)), bone="Head")


def hair_long(face, head_part):
    """Long, loose waves past her shoulders, parted in the middle."""
    p = hair_cap(face, head_part, top=0.011, side=0.008, front_z=0.074)
    for s in (-1, 1):
        for i, y in enumerate([-0.040, -0.010, 0.025, 0.060, 0.090]):
            x0 = s * (0.070 + 0.010 * (i in (1, 2, 3)))
            pts = [v3(x0 * 0.9, y, 0.050), v3(x0 * 1.10, y + 0.010, -0.020), v3(x0 * 1.06, y + 0.020, -0.090),
                   v3(x0 * 1.18, y + 0.030, -0.160), v3(x0 * 1.10, y + 0.036, -0.215)]
            p.add(clump(pts, [0.020, 0.022, 0.021, 0.018, 0.010]), k=0.012, bone="Head")
    p.add(clump([v3(0, 0.080, 0.050), v3(0, 0.105, -0.060), v3(0, 0.100, -0.200)], [0.050, 0.046, 0.030]), k=0.02, bone="Head")
    return p


def hair_shaggy(face, head_part):
    """Shaggy middle-parted waves over the ears and the nape: curtains falling to each side."""
    p = hair_cap(face, head_part, top=0.013, side=0.010, front_z=0.076)
    for side in (-1, 1):
        for i, (y, drop) in enumerate([(-0.070, 0.0), (-0.040, 0.012), (-0.005, 0.022), (0.035, 0.026)]):
            wave = 0.006 * (1 if i % 2 else -1)
            pts = [v3(side * 0.010, y + 0.005, 0.128), v3(side * 0.055, y - 0.004 + wave, 0.110 - drop * 0.3),
                   v3(side * 0.085, y + wave, 0.060 - drop), v3(side * 0.092, y + 0.006 - wave, 0.012 - drop), v3(side * 0.088, y + 0.012, -0.020 - drop)]
            p.add(clump(pts, [0.012, 0.016, 0.015, 0.012, 0.006]), k=0.012, bone="Head")
    p.add(clump([v3(0, 0.070, 0.080), v3(0, 0.098, 0.010), v3(0, 0.092, -0.060)], [0.050, 0.044, 0.026]), k=0.02, bone="Head")
    p.cut(lambda P: sd_capsule(P, v3(0, -0.095, 0.128), v3(0, 0.020, 0.150), 0.0035, 0.0025), k=0.004)   # the parting
    return grooved(p, spacing=0.026, depth=0.0013, sway=0.0, top=-0.02)


def hair_twoblock(face, head_part):
    """A two-block cut: short sides, a longer top falling forward into a soft fringe."""
    p = hair_cap(face, head_part, top=0.012, side=0.0035, front_z=0.074)
    p.add(lambda P: sd_ellipsoid(P, v3(0, -0.012, 0.118), (0.078, 0.090, 0.040), rotation(10, 0, 0)), k=0.018, bone="Head")
    for x in (-0.045, -0.022, 0.0, 0.022, 0.045):
        pts = [v3(x * 0.8, 0.010, 0.140), v3(x, -0.060, 0.122), v3(x * 1.08, -0.094, 0.082), v3(x * 1.1, -0.098, 0.064)]
        p.add(clump(pts, [0.016, 0.016, 0.011, 0.005]), k=0.010, bone="Head")
    return grooved(p, spacing=0.016, depth=0.0020, sway=0.05, top=0.04)


def hair_afro_puff(face, head_part, seed=11):
    """A big puff of curls gathered high at the back of the head, behind a headband."""
    p = hair_cap(face, head_part, top=0.010, side=0.007, front_z=0.076, ripple=0.0012)
    rng = np.random.default_rng(seed)
    centre = v3(0, 0.045, 0.158)
    for _ in range(64):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        c = centre + d * v3(0.072, 0.068, 0.056) * rng.uniform(0.55, 1.0)
        p.add(lambda P, c=c, r=rng.uniform(0.016, 0.022): sd_sphere(P, c, r), k=0.006, bone="Head")
    return p


def headband(face):
    """A wide band over the hair, from the hairline at the front to behind the ears."""
    angles = np.radians(np.linspace(-92, 92, 15))
    pts = [v3(0.091 * math.sin(a), 0.022 - 0.106 * math.cos(a), 0.098 * math.cos(a)) for a in angles]
    radii = [0.0080 + 0.0015 * math.cos(a) for a in angles]
    return sdf.Part("Headband").add(lambda P: sd_polyline(P, pts, radii), bone="Head")


def hair_bob(face, head_part):
    """A chin-length bob with blunt bangs: rounded, cut straight at the jaw and across the brows."""
    p = hair_cap(face, head_part, top=0.012, side=0.011, front_z=0.080)
    p.add(lambda P: sd_ellipsoid(P, v3(0, 0.012, 0.010), (0.100, 0.112, 0.118)), k=0.02, bone="Head")
    # The face opening: straight sides, so the hair ends in clean vertical edges beside the cheeks (an opening
    # shaped like the face would cross the skin at a glancing angle and leave ragged patches).
    p.cut(lambda P: sd_box(P, v3(0, -0.150, -0.075), (0.060, 0.150, 0.125)), k=0.006)
    p.cut(lambda P: sd_plane(P, v3(0, 0, -0.072), v3(0, 0.25, 1.0)), k=0.006)                     # blunt ends at the jaw
    # Bangs across the forehead, cut straight just above the brows.
    p.add(lambda P: smax(sd_ellipsoid(P, v3(0, -0.068, 0.090), (0.090, 0.054, 0.052)), -(P[:, 2] - 0.050), 0.004), k=0.010, bone="Head")
    # Grooves only on the crown and bangs: lower down the bob is a thin layer they would break through.
    return grooved(p, spacing=0.021, depth=0.0019, sway=0.0, top=0.065)
