"""Bodies, clothes, shoes and accessories for the player characters (Claude Code, 4 Dec 2026).

In the style of the Trivia concept players: soft, chunky clothes over young adults. A zip hoodie with its hood
bunched round the neck, a brass zip, drawstrings, a flap pocket with a brass tag and a round sleeve patch; charcoal
cargo trousers with big flap pockets; chunky lace-up boots; a leather backpack with buckled straps. Plus other tops,
bottoms, shoes and accessories to choose from.

World coordinates in metres: z up, the character faces -y, its left is +x. The pose is relaxed: arms hanging about
18 degrees out from the body, hands by the thighs (it maps to a T-pose when rigged). Every piece is a list of
(part name, role, signed-distance part, bounds, grid step); the role picks its material and colour.
"""
import math

import numpy as np

import sdf
from sdf import v3, sd_sphere, sd_ellipsoid, sd_capsule, sd_polyline, sd_plane, sd_torus, sd_box, rotation, smin, smax

SIDES = (-1, 1)


class Body:
    """The skeleton's landmarks for one body. The woman's is 0.955 of the man's, with narrower shoulders."""

    def __init__(self, female):
        self.female = female
        k = 0.955 if female else 1.0
        self.k = k
        self.eye_height = 1.635 * k
        sh = 0.178 if female else 0.198
        self.hip_c = v3(0, 0.010, 0.92 * k)
        self.hip = lambda s: v3(s * (0.096 if female else 0.094), 0.010, 0.89 * k)
        self.knee = lambda s: v3(s * 0.100, -0.005, 0.485 * k)
        self.ankle = lambda s: v3(s * 0.104, 0.020, 0.090 * k)
        self.waist_z = 1.10 * k
        self.chest_z = 1.27 * k
        self.neck_base = v3(0, 0.020, 1.445 * k)
        self.shoulder = lambda s: v3(s * sh, 0.015, 1.415 * k)
        self.elbow = lambda s: v3(s * (sh + 0.075), 0.035, 1.150 * k)
        self.wrist = lambda s: v3(s * (sh + 0.130), -0.005, 0.905 * k)

    def arm_dir(self, s):
        d = self.wrist(s) - self.elbow(s)
        return d / np.linalg.norm(d)


def piece(name, role, part, lo, hi, step):
    return dict(name=name, role=role, part=part, lo=lo, hi=hi, step=step)


def box_around(*points, pad=0.06):
    P = np.array(points)
    return tuple(P.min(0) - pad), tuple(P.max(0) + pad)


def ribbing(amount, freq):
    """Fine vertical ribs: a small inward wave around a cuff or waistband."""
    return lambda P: amount * np.cos(np.arctan2(P[:, 1], P[:, 0]) * freq) ** 2


# ------------------------------------------------------------------ surface helpers

def surface_point(part, start, direction, max_dist=0.4, steps=200):
    """Marches from start along direction until it meets the part's surface; returns that point."""
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    ts = np.linspace(0, max_dist, steps)
    P = np.asarray(start, float)[None, :] + ts[:, None] * d[None, :]
    vals = part(P)
    inside = np.where(vals < 0)[0]
    if len(inside) == 0:
        return np.asarray(start, float) + d * max_dist
    i = inside[0]
    if i == 0:
        return P[0]
    a, b = vals[i - 1], vals[i]
    t = ts[i - 1] + (ts[i] - ts[i - 1]) * a / (a - b)
    return np.asarray(start, float) + d * t


def along_surface(part, points, offset):
    """Points pushed onto the part's surface (towards it from outside), then lifted off it by offset."""
    out = []
    for p in points:
        p = np.asarray(p, float)
        g = sdf.gradient(part, p[None, :])[0]
        g /= max(np.linalg.norm(g), 1e-9)
        d = part(p[None, :])[0]
        out.append(p - g * d + g * offset)
    return out


# ------------------------------------------------------------------ hands

def hand(body, s):
    """A chunky stylised hand hanging relaxed, palm towards the thigh, fingers a little curled."""
    k = 0.98 if body.female else 1.10
    w = body.wrist(s)
    down = body.arm_dir(s)
    inward = v3(-s, 0, 0)
    inward = inward - down * (inward @ down)
    inward /= np.linalg.norm(inward)
    fwd = np.cross(down, inward) * s
    fwd /= np.linalg.norm(fwd)
    R = np.stack([inward, fwd, -down], 1)              # columns: local x (palm side), y (front), z (up the arm)

    def L(x, y, z):
        return w + R @ (v3(x, y, z) * k)
    p = sdf.Part(f"Hand{s}")
    bone = ("Left" if s > 0 else "Right") + "Hand"
    p.add(lambda P: sd_box(P, L(0.0, 0.0, -0.050), np.array([0.012, 0.040, 0.044]) * k, R, 0.012 * k), bone=bone)
    p.add(lambda P: sd_capsule(P, L(0, 0, 0.012), L(0, 0, -0.020), 0.030 * k, 0.034 * k), k=0.012, bone=bone)
    for i, y in enumerate((-0.027, -0.009, 0.009, 0.026)):
        length = (0.060, 0.070, 0.066, 0.052)[i]
        pts = [L(0.0, y, -0.088), L(-0.006, y, -0.088 - length * 0.45), L(-0.014, y, -0.088 - length * 0.85), L(-0.020, y, -0.088 - length)]
        p.add(lambda P, pts=pts: sd_polyline(P, pts, [0.0105 * k, 0.0098 * k, 0.0090 * k, 0.0082 * k]), k=0.006, bone=bone)
    thumb = [L(-0.004, -0.032, -0.030), L(-0.014, -0.054, -0.062), L(-0.020, -0.060, -0.090)]
    p.add(lambda P: sd_polyline(P, thumb, [0.013 * k, 0.0105 * k, 0.0090 * k]), k=0.010, bone=bone)
    lo, hi = box_around(w, w + down * 0.22, pad=0.07)
    return piece(f"Hand_{'L' if s > 0 else 'R'}", "skin", p, lo, hi, 0.0022)


# ------------------------------------------------------------------ tops

def torso(body, p, female, baggy=1.0):
    """Chest, waist, hem and shoulders of a top."""
    k = body.k
    cz, wz = body.chest_z, body.waist_z
    if female:
        p.add(lambda P: sd_ellipsoid(P, v3(0, 0.012, cz + 0.010), np.array((0.158, 0.116, 0.148)) * baggy), bone="Chest")
        p.add(lambda P: np.minimum(sd_ellipsoid(P, v3(-0.050, -0.045, cz - 0.020), (0.056, 0.050, 0.054)),
                                   sd_ellipsoid(P, v3(0.050, -0.045, cz - 0.020), (0.056, 0.050, 0.054))), k=0.045, bone="Chest")
        p.add(lambda P: sd_ellipsoid(P, v3(0, 0.016, wz), np.array((0.142, 0.108, 0.140)) * baggy), k=0.07, bone="Spine")
        p.add(lambda P: sd_ellipsoid(P, v3(0, 0.018, 0.920 * k), np.array((0.166, 0.120, 0.112)) * baggy), k=0.06, bone="Hips")
        p.add(lambda P: sd_capsule(P, v3(-0.156, 0.015, 1.395 * k), v3(0.156, 0.015, 1.395 * k), 0.066), k=0.05, bone="UpperChest")
    else:
        p.add(lambda P: sd_ellipsoid(P, v3(0, 0.010, cz + 0.015), np.array((0.180, 0.126, 0.162)) * baggy), bone="Chest")
        p.add(lambda P: sd_ellipsoid(P, v3(0, 0.014, wz), np.array((0.168, 0.120, 0.155)) * baggy), k=0.06, bone="Spine")
        p.add(lambda P: sd_ellipsoid(P, v3(0, 0.016, 0.920), np.array((0.172, 0.124, 0.115)) * baggy), k=0.05, bone="Hips")
        p.add(lambda P: sd_capsule(P, v3(-0.178, 0.015, 1.395), v3(0.178, 0.015, 1.395), 0.076), k=0.05, bone="UpperChest")


def sleeves(body, p, scale=1.0, cuff=True):
    f = body.female
    r = (0.066, 0.058, 0.056, 0.050) if f else (0.074, 0.065, 0.063, 0.055)
    for s in SIDES:
        side = "Left" if s > 0 else "Right"
        sh, el, wr = body.shoulder(s), body.elbow(s), body.wrist(s)
        p.add(lambda P, a=sh, b=el: sd_capsule(P, a, b, r[0] * scale, r[1] * scale), k=0.04, bone=side + "UpperArm")
        p.add(lambda P, a=el, b=wr - body.arm_dir(s) * 0.015: sd_capsule(P, a, b, r[2] * scale, r[3] * scale), k=0.02, bone=side + "LowerArm")
        # Fabric bunching at the elbow.
        p.add(lambda P, c=el + v3(0, 0.012, 0): sd_sphere(P, c, r[1] * scale * 1.03), k=0.03, bone=side + "LowerArm")


def cuffs(body, ribs=True):
    p = sdf.Part("Cuffs")
    f = body.female
    for s in SIDES:
        side = "Left" if s > 0 else "Right"
        w, d = body.wrist(s), body.arm_dir(s)
        rr = 0.046 if f else 0.051
        rib = ribbing(0.0012, 18) if ribs else (lambda P: 0.0)
        p.add(lambda P, a=w - d * 0.045, b=w - d * 0.005: sd_capsule(P, a, b, rr, rr * 0.97) + rib(P - a), bone=side + "LowerArm")
    return p


def neck_hole(body, radius):
    return lambda P: sd_capsule(P, body.neck_base + v3(0, 0, -0.05), body.neck_base + v3(0, 0, 0.30), radius)


def hood(body):
    """The hood down: bunched round the back and sides of the neck, lying on the upper back."""
    k = body.k
    p = sdf.Part("Hood")
    nb = body.neck_base
    ring = 0.082 if body.female else 0.090
    p.add(lambda P: sd_torus(P, nb + v3(0, 0.032, 0.040), ring, 0.038, rotation(-26, 0, 0)), bone="UpperChest")
    p.add(lambda P: sd_ellipsoid(P, nb + v3(0, 0.095, -0.075), (0.112 * k, 0.040, 0.110 * k), rotation(14, 0, 0)), k=0.03, bone="UpperChest")
    p.cut(neck_hole(body, 0.053 if not body.female else 0.046), k=0.01)
    # A soft fold along the hood's back.
    p.cut(lambda P: sd_capsule(P, nb + v3(0, 0.125, -0.020), nb + v3(0, 0.128, -0.150), 0.006), k=0.006)
    lo, hi = box_around(nb + v3(-0.16, -0.10, -0.25), nb + v3(0.16, 0.20, 0.10), pad=0.02)
    return p, lo, hi


def front_line(part, body, z_top, z_bottom, n=24, x=0.0, offset=0.004):
    """Points running down the front of a top (for zips and snap buttons)."""
    pts = []
    for z in np.linspace(z_top, z_bottom, n):
        pts.append(surface_point(part, v3(x, -0.30, z), v3(0, 1, 0)) + v3(0, -offset, 0))
    return pts


def top_base(body, kind):
    """The top's main shell: torso, sleeves, the neck opening and the hem, plus kind-specific seams."""
    f = body.female
    p = sdf.Part("Top")
    torso(body, p, f, baggy=1.04 if kind in ("ZipHoodie", "Pullover") else 1.0)
    if kind != "Varsity":
        sleeves(body, p)
    p.cut(neck_hole(body, 0.054 if not f else 0.047), k=0.012)
    hem = (0.875 if kind != "Varsity" else 0.925) * body.k
    p.cut(lambda P: sd_plane(P, v3(0, 0, hem), v3(0, 0, 1)), k=0.008)      # everything below the hem
    return p, hem


def top_pieces(body, kind):
    """Every piece of a top: kind is ZipHoodie (the concept), Pullover, Crewneck or Varsity."""
    f, k = body.female, body.k
    p, hem = top_base(body, kind)
    out = []
    shell = p
    if kind == "ZipHoodie":
        shell = sdf.Part("Top")
        shell.shapes = list(p.shapes)
        shell.cut(lambda P: sd_box(P, v3(0, -0.15, 1.18 * k), (0.0035, 0.06, 0.30)), k=0.002)    # the zip's seam
    out.append(piece("Top", "top", shell, (-0.36, -0.20, 0.86 * k), (0.36, 0.22, 1.56 * k), 0.0035))
    # Waistband: a ribbed band at the hem.
    band = sdf.Part("Waistband")
    band.add(lambda P: smax(shell(P) - 0.004 + ribbing(0.0010, 40)(P - v3(0, 0.016, 0)), np.abs(P[:, 2] - (hem + 0.024)) - 0.022, 0.003),
             bone="Hips")
    out.append(piece("Waistband", "top_trim", band, (-0.22, -0.16, hem - 0.01), (0.22, 0.18, hem + 0.06), 0.003))
    if kind != "Varsity":
        out.append(piece("Cuffs", "top_trim", cuffs(body), *box_around(body.wrist(-1), body.wrist(1), body.elbow(-1), body.elbow(1), pad=0.07), 0.0025))

    if kind in ("ZipHoodie", "Pullover"):
        hp, lo, hi = hood(body)
        out.append(piece("Hood", "top", hp, lo, hi, 0.003))
        # Drawstrings with metal tips.
        strings = sdf.Part("Strings")
        tips = sdf.Part("Aglets")
        for s in SIDES:
            top = body.neck_base + v3(s * 0.030, -0.070, 0.005)
            pts = [top, top + v3(s * 0.004, -0.030, -0.050), top + v3(s * 0.008, -0.040, -0.120)]
            pts = along_surface(shell, pts[1:], 0.006)
            pts = [top] + pts
            strings.add(lambda P, pts=pts: sd_polyline(P, pts, [0.0035, 0.0035, 0.0035]), bone="Chest")
            end = pts[-1]
            tips.add(lambda P, e=end: sd_capsule(P, e, e + v3(0, -0.002, -0.018), 0.0042), bone="Chest")
        out.append(piece("Strings", "string", strings, *box_around(body.neck_base, body.neck_base + v3(0, -0.15, -0.20), pad=0.06), 0.0012))
        out.append(piece("Aglets", "metal", tips, *box_around(body.neck_base, body.neck_base + v3(0, -0.15, -0.20), pad=0.06), 0.0010))

    if kind == "ZipHoodie":
        line = front_line(shell, body, 1.425 * k, hem + 0.008, n=28)
        zip_ = sdf.Part("Zip").add(lambda P: sd_polyline(P, line, [0.0045] * len(line)), bone="Chest")
        pull = line[1] + v3(0.006, -0.004, -0.012)
        zip_.add(lambda P: sd_box(P, pull, (0.0055, 0.002, 0.012), None, 0.0018), k=0.001, bone="Chest")
        out.append(piece("Zip", "metal", zip_, (-0.05, -0.25, hem - 0.02), (0.05, 0.0, 1.46 * k), 0.0012))
        # Chest pocket with a flap and a brass tag, on her or his left.
        c = surface_point(shell, v3(0.072, -0.30, 1.275 * k), v3(0, 1, 0))
        pocket = sdf.Part("Pocket").add(lambda P: sd_box(P, c + v3(0, 0.002, -0.010), (0.040, 0.007, 0.042), rotation(-6, 0, 0), 0.006), bone="Chest")
        pocket.add(lambda P: sd_box(P, c + v3(0, -0.003, 0.030), (0.043, 0.008, 0.012), rotation(-6, 0, 0), 0.005), k=0.002, bone="Chest")
        out.append(piece("Pocket", "top", pocket, *box_around(c, pad=0.07), 0.0018))
        tag = sdf.Part("Tag").add(lambda P: sd_box(P, c + v3(0, -0.012, 0.030), (0.011, 0.002, 0.006), rotation(-6, 0, 0), 0.0015), bone="Chest")
        out.append(piece("Tag", "metal", tag, *box_around(c, pad=0.05), 0.0009))
        out.append(sleeve_patch(body, shell))
    if kind == "Pullover":
        # The big front pocket.
        c = surface_point(shell, v3(0, -0.30, 1.040 * k), v3(0, 1, 0))
        pouch = sdf.Part("Pouch").add(lambda P: sd_box(P, c + v3(0, 0.002, 0), (0.105, 0.008, 0.068), rotation(-4, 0, 0), 0.012), bone="Spine")
        out.append(piece("Pouch", "top", pouch, *box_around(c, pad=0.14), 0.0022))
        out.append(sleeve_patch(body, shell))
    if kind == "Crewneck":
        collar = sdf.Part("Collar").add(lambda P: sd_torus(P, body.neck_base + v3(0, -0.002, 0.004), 0.062 if not f else 0.055, 0.0115,
                                                           rotation(-10, 0, 0)) + ribbing(0.0008, 46)(P - body.neck_base), bone="UpperChest")
        out.append(piece("Collar", "top_trim", collar, *box_around(body.neck_base, pad=0.10), 0.002))
        # A star on the chest, the show's emblem.
        c = surface_point(shell, v3(0, -0.30, 1.29 * k), v3(0, 1, 0))
        out.append(piece("Emblem", "accent", star_patch(c, 0.040, v3(0, -1, 0.1)), *box_around(c, pad=0.06), 0.0012))
    if kind == "Varsity":
        out += varsity_extras(body, shell, hem)
    if kind in ("ZipHoodie", "Pullover", "Crewneck"):
        # The t-shirt showing at the neck.
        tee = sdf.Part("Tee").add(lambda P: sd_torus(P, body.neck_base + v3(0, -0.004, 0.012), 0.050 if not f else 0.044, 0.0065,
                                                     rotation(-12, 0, 0)), bone="UpperChest")
        out.append(piece("Tee", "tee", tee, *box_around(body.neck_base, pad=0.09), 0.0016))
    return out


def sleeve_patch(body, shell):
    """The round patch on the left upper arm, as on the concept hoodies."""
    s = 1
    a, b = body.shoulder(s), body.elbow(s)
    centre_axis = a + (b - a) * 0.38
    outward = np.cross(b - a, v3(0, 1, 0))
    outward /= np.linalg.norm(outward)
    outward = outward * np.sign(outward[0]) + v3(0, -0.35, 0)
    outward /= np.linalg.norm(outward)
    c = surface_point(shell, centre_axis + outward * 0.15, -outward)
    return piece("Patch", "accent", sdf.Part("Patch").add(disc(c + outward * 0.0015, 0.030, 0.0024, outward), bone="LeftUpperArm"),
                 *box_around(c, pad=0.05), 0.0010)


def disc(c, r, half_thickness, normal):
    """A flat round disc facing along normal."""
    R = basis_facing(normal)
    def fn(P):
        q = (P - c) @ R
        return np.maximum(np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - r, np.abs(q[:, 2]) - half_thickness)
    return fn


def basis_facing(n):
    """A rotation whose local z is n."""
    n = n / np.linalg.norm(n)
    up = v3(0, 0, 1) if abs(n[2]) < 0.9 else v3(1, 0, 0)
    x = np.cross(up, n)
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    return np.stack([x, y, n], 1)


def star_patch(c, r, normal):
    """A flat five-pointed star facing along normal."""
    R = basis_facing(normal)
    def fn(P):
        q = (P - c) @ R
        ang = np.arctan2(q[:, 1], q[:, 0]) + math.pi / 2
        k5 = np.abs(((ang % (2 * math.pi / 5)) - math.pi / 5)) / (math.pi / 5)
        rad = r * (0.45 + 0.55 * k5)
        flat = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - rad
        return np.maximum(flat * 0.6, np.abs(q[:, 2]) - 0.002)
    return sdf.Part("Star").add(fn, bone="Chest")


def varsity_extras(body, shell, hem):
    """The varsity jacket: contrasting sleeves, ribbed striped collar, cuffs and hem, and snap buttons."""
    f, k = body.female, body.k
    out = []
    sl = sdf.Part("Sleeves")
    sleeves(body, sl, scale=1.02)
    out.append(piece("Sleeves", "top_secondary", sl, (-0.40, -0.16, 0.86 * k), (0.40, 0.16, 1.50 * k), 0.0035))
    out.append(piece("Cuffs", "top_trim", cuffs(body), *box_around(body.wrist(-1), body.wrist(1), body.elbow(-1), body.elbow(1), pad=0.07), 0.0025))
    collar = sdf.Part("Collar").add(lambda P: sd_torus(P, body.neck_base + v3(0, 0.004, 0.006), 0.066 if not f else 0.058, 0.014,
                                                       rotation(-14, 0, 0)) + ribbing(0.0008, 46)(P - body.neck_base), bone="UpperChest")
    collar.cut(lambda P: sd_box(P, body.neck_base + v3(0, -0.09, 0), (0.012, 0.03, 0.05)), k=0.004)   # open at the front
    out.append(piece("Collar", "top_trim", collar, *box_around(body.neck_base, pad=0.10), 0.002))
    line = front_line(shell, body, 1.36 * k, hem + 0.05, n=5, x=0.0, offset=0.003)
    snaps = sdf.Part("Snaps")
    for pnt in line:
        snaps.add(lambda P, c=pnt: sd_ellipsoid(P, c, (0.0065, 0.0028, 0.0065)), bone="Chest")
    out.append(piece("Snaps", "metal", snaps, (-0.05, -0.25, hem), (0.05, 0.0, 1.42 * k), 0.0010))
    c = surface_point(shell, v3(0.075, -0.30, 1.28 * k), v3(0, 1, 0))
    out.append(piece("Emblem", "accent", star_patch(c + v3(0, -0.002, 0), 0.036, v3(0.25, -1, 0.1)), *box_around(c, pad=0.06), 0.0012))
    return out


# ------------------------------------------------------------------ bottoms

def bottom_pieces(body, kind):
    """Cargo (the concept), Jeans or Joggers."""
    f, k = body.female, body.k
    out = []
    p = sdf.Part("Bottom")
    hips = (0.150, 0.112, 0.085) if f else (0.150, 0.112, 0.085)     # narrower than the tops, so they never poke through
    p.add(lambda P: sd_ellipsoid(P, v3(0, 0.014, 0.945 * k), hips), bone="Hips")
    if kind == "Cargo":
        r = (0.094, 0.079, 0.075, 0.069)
    elif kind == "Jeans":
        r = (0.084, 0.068, 0.064, 0.057)
    else:
        r = (0.088, 0.070, 0.066, 0.054)
    if f:
        r = tuple(x * 0.96 for x in r)
    for s in SIDES:
        side = "Left" if s > 0 else "Right"
        h, kn, an = body.hip(s), body.knee(s), body.ankle(s)
        p.add(lambda P, a=h + v3(0, 0, 0.03), b=kn: sd_capsule(P, a, b, r[0], r[1]), k=0.035, bone=side + "UpperLeg")
        hem_low = an + v3(0, 0, 0.055 if kind != "Joggers" else 0.07)
        p.add(lambda P, a=kn, b=hem_low: sd_capsule(P, a, b, r[2], r[3]), k=0.02, bone=side + "LowerLeg")
        if kind == "Cargo":
            # Fabric bunching over the boots.
            for i, dz in enumerate((0.015, 0.045)):
                p.add(lambda P, c=hem_low + v3(0, 0, dz), i=i: sd_torus(P, c, r[3] * 0.78, 0.012 + 0.002 * i, rotation(5 * (-1) ** i, 0, 0)), k=0.012,
                      bone=side + "LowerLeg")
    p.cut(lambda P: sd_plane(P, v3(0, 0, 1.02 * k), v3(0, 0, -1)), k=0.006)
    # Knee seams.
    if kind in ("Cargo", "Jeans"):
        for s in SIDES:
            kn = body.knee(s)
            p.cut(lambda P, c=kn + v3(0, -0.006, 0.040): sd_torus(P, c, r[1] + 0.001, 0.0016, rotation(0, 0, 0)), k=0.002)
    out.append(piece("Bottom", "bottom", p, (-0.28, -0.20, 0.04), (0.28, 0.20, 1.05 * k), 0.0035))
    # Waistband with belt loops.
    wb = sdf.Part("Belt").add(lambda P: smax(p(P) - 0.003, np.abs(P[:, 2] - 0.995 * k) - 0.020, 0.003), bone="Hips")
    out.append(piece("Belt", "bottom_trim", wb, (-0.24, -0.17, 0.95 * k), (0.24, 0.19, 1.04 * k), 0.003))
    if kind == "Cargo":
        pk = sdf.Part("CargoPockets")
        for s in SIDES:
            h, kn = body.hip(s), body.knee(s)
            mid = h + (kn - h) * 0.46
            out_dir = v3(s, -0.10, 0)
            out_dir /= np.linalg.norm(out_dir)
            c = surface_point(p, mid + out_dir * 0.2, -out_dir)
            R = basis_facing(out_dir)
            pk.add(lambda P, c=c, R=R, o=out_dir: sd_box(P, c + o * 0.004, (0.048, 0.060, 0.009), R, 0.008), bone=("Left" if s > 0 else "Right") + "UpperLeg")
            pk.add(lambda P, c=c, R=R, o=out_dir: sd_box(P, c + o * 0.008 + v3(0, 0, 0.055), (0.052, 0.016, 0.009), R, 0.006), k=0.002,
                   bone=("Left" if s > 0 else "Right") + "UpperLeg")
        out.append(piece("CargoPockets", "bottom", pk, (-0.30, -0.16, 0.55), (0.30, 0.16, 0.92), 0.0022))
    if kind == "Jeans":
        cuffs_ = sdf.Part("RolledCuffs")
        for s in SIDES:
            c = body.ankle(s) + v3(0, 0, 0.062)
            cuffs_.add(lambda P, c=c: sd_torus(P, c, r[3] - 0.002, 0.0105), bone=("Left" if s > 0 else "Right") + "LowerLeg")
        out.append(piece("RolledCuffs", "bottom", cuffs_, (-0.25, -0.12, 0.08), (0.25, 0.12, 0.22), 0.002))
    if kind == "Joggers":
        cuffs_ = sdf.Part("AnkleCuffs")
        for s in SIDES:
            c = body.ankle(s) + v3(0, 0, 0.075)
            cuffs_.add(lambda P, c=c: sd_capsule(P, c + v3(0, 0, -0.018), c + v3(0, 0, 0.018), r[3] * 0.92) + ribbing(0.0010, 24)(P - c),
                       bone=("Left" if s > 0 else "Right") + "LowerLeg")
        out.append(piece("AnkleCuffs", "bottom_trim", cuffs_, (-0.25, -0.12, 0.08), (0.25, 0.12, 0.22), 0.002))
    return out


# ------------------------------------------------------------------ shoes

def shoe_pieces(body, kind):
    """Boots (the concept), Sneakers or HighTops, both feet."""
    f = body.female
    sc = 0.93 if f else 1.0
    out = []
    upper, sole, laces, accent = sdf.Part("Shoes"), sdf.Part("Soles"), sdf.Part("Laces"), sdf.Part("ShoeAccents")
    for s in SIDES:
        side = ("Left" if s > 0 else "Right") + "Foot"
        a = body.ankle(s)
        x = a[0]
        def L(dx, dy, dz):
            return v3(x + dx * sc, a[1] + dy * sc, dz * sc)
        if kind == "Boots":
            upper.add(lambda P, c=L(0, 0.0, 0.135), e=L(0, 0.0, 0.070): sd_capsule(P, c, e, 0.056 * sc), bone=side)
            upper.add(lambda P, c=L(0, -0.060, 0.064): sd_ellipsoid(P, c, np.array((0.054, 0.112, 0.056)) * sc), k=0.03, bone=side)
            upper.add(lambda P, c=L(0, -0.128, 0.046): sd_ellipsoid(P, c, np.array((0.050, 0.050, 0.040)) * sc), k=0.02, bone=side)
            upper.cut(lambda P, c=L(0, 0.0, 0.20), e=L(0, 0.0, 0.16): sd_capsule(P, c, e, 0.044 * sc), k=0.004)
            sole.add(lambda P, c=L(0, -0.060, 0.016): sd_box(P, c, np.array((0.060, 0.124, 0.017)) * sc, None, 0.016), bone=side)
            sole.add(lambda P, c=L(0, 0.025, 0.022): sd_box(P, c, np.array((0.056, 0.034, 0.022)) * sc, None, 0.010), k=0.004, bone=side)
            for i in range(4):
                z = 0.098 + i * 0.020
                y = -0.052 - (0.135 - z) * 0.55
                for dirn in (-1, 1):
                    laces.add(lambda P, pa=L(-0.024 * dirn, y + 0.010, z - 0.006), pb=L(0.024 * dirn, y - 0.004, z + 0.010): sd_capsule(P, pa, pb, 0.0034 * sc),
                              bone=side)
        else:
            high = kind == "HighTops"
            upper.add(lambda P, c=L(0, -0.058, 0.058): sd_ellipsoid(P, c, np.array((0.052, 0.116, 0.050)) * sc), bone=side)
            upper.add(lambda P, c=L(0, -0.126, 0.042): sd_ellipsoid(P, c, np.array((0.048, 0.050, 0.034)) * sc), k=0.02, bone=side)
            upper.add(lambda P, c=L(0, 0.002, 0.155 if high else 0.105), e=L(0, 0.004, 0.065): sd_capsule(P, c, e, 0.052 * sc), k=0.02, bone=side)
            upper.cut(lambda P, c=L(0, 0.004, 0.22 if high else 0.16), e=L(0, 0.004, 0.13 if high else 0.098): sd_capsule(P, c, e, 0.043 * sc), k=0.004)
            sole.add(lambda P, c=L(0, -0.058, 0.020): sd_box(P, c, np.array((0.058, 0.128, 0.021)) * sc, None, 0.016), bone=side)
            if high:
                sole.add(lambda P, c=L(0, -0.150, 0.030): sd_ellipsoid(P, c, np.array((0.050, 0.030, 0.026)) * sc), k=0.006, bone=side)   # rubber toe cap
                accent.add(lambda P, c=L(s * 0.052, -0.002, 0.120), s=s: sd_capsule(P, c + v3(0, 0, -0.0015), c + v3(s * 0.003, 0, 0.0015), 0.017 * sc), bone=side)
            else:
                stripe = [L(s * 0.052, 0.018, 0.040), L(s * 0.054, -0.035, 0.062), L(s * 0.050, -0.095, 0.050)]
                accent.add(lambda P, pts=stripe: sd_polyline(P, pts, [0.004 * sc, 0.006 * sc, 0.003 * sc]), bone=side)
            for i in range(4 if high else 3):
                z = 0.080 + i * 0.018
                y = -0.065 - (0.12 - z) * 0.5
                for dirn in (-1, 1):
                    laces.add(lambda P, pa=L(-0.022 * dirn, y + 0.008, z - 0.005), pb=L(0.022 * dirn, y - 0.004, z + 0.008): sd_capsule(P, pa, pb, 0.0032 * sc),
                              bone=side)
    lo, hi = (-0.25, -0.24, -0.01), (0.25, 0.10, 0.26)
    out.append(piece("Shoes", "shoe", upper, lo, hi, 0.0025))
    out.append(piece("Soles", "sole", sole, lo, hi, 0.0025))
    out.append(piece("Laces", "lace", laces, lo, hi, 0.0011))
    if accent.shapes:
        out.append(piece("ShoeAccents", "shoe_accent", accent, lo, hi, 0.0012))
    return out


# ------------------------------------------------------------------ accessories

def backpack_pieces(body, top_shell):
    """The concept's leather backpack: canvas body, leather flap and pocket, buckled straps, shoulder straps."""
    k = body.k
    out = []
    zc = 1.215 * k
    back = surface_point(top_shell, v3(0, 0.40, zc), v3(0, -1, 0))
    c = back + v3(0, 0.070, 0)
    bag = sdf.Part("Pack").add(lambda P: sd_box(P, c, (0.130 * k, 0.060, 0.172 * k), rotation(6, 0, 0), 0.045), bone="Chest")
    for s in SIDES:
        bag.add(lambda P, s=s: sd_box(P, c + v3(s * 0.130 * k, 0.005, -0.060), (0.020, 0.040, 0.070), None, 0.016), k=0.01, bone="Chest")
    out.append(piece("Pack", "pack", bag, *box_around(c, pad=0.24), 0.003))
    leather = sdf.Part("PackLeather")
    leather.add(lambda P: sd_box(P, c + v3(0, 0.030, 0.105 * k), (0.126 * k, 0.040, 0.080 * k), rotation(14, 0, 0), 0.030), bone="Chest")
    leather.add(lambda P: sd_box(P, c + v3(0, 0.062, -0.060 * k), (0.092 * k, 0.020, 0.072 * k), rotation(6, 0, 0), 0.018), k=0.004, bone="Chest")
    for s in (-0.060, 0.060):
        leather.add(lambda P, x=s: sd_box(P, c + v3(x * k, 0.072, 0.040 * k), (0.012, 0.004, 0.085 * k), rotation(10, 0, 0), 0.002), k=0.001,
                    bone="Chest")
    leather.add(lambda P: sd_torus(P, c + v3(0, 0.0, 0.185 * k), 0.032, 0.008, rotation(90, 0, 0)), k=0.004, bone="Chest")   # top handle
    out.append(piece("PackLeather", "pack_leather", leather, *box_around(c, pad=0.25), 0.0025))
    buckles = sdf.Part("Buckles")
    for x in (-0.060, 0.060):
        b = c + v3(x * k, 0.080, 0.010 * k)
        buckles.add(lambda P, b=b: smax(sd_box(P, b, (0.016, 0.004, 0.012), None, 0.002), -sd_box(P, b, (0.009, 0.01, 0.005)), 0.001), bone="Chest")
    out.append(piece("Buckles", "metal", buckles, *box_around(c, pad=0.20), 0.0012))
    straps = sdf.Part("Straps")
    for s in SIDES:
        sh = body.shoulder(s)
        pts = [c + v3(s * 0.070 * k, -0.040, 0.150 * k), sh + v3(-s * 0.075, 0.060, 0.065), sh + v3(-s * 0.080, -0.030, 0.062),
               sh + v3(-s * 0.072, -0.120, -0.030), sh + v3(-s * 0.060, -0.125, -0.150), sh + v3(-s * 0.035, -0.090, -0.250),
               c + v3(s * 0.120 * k, -0.050, -0.150 * k)]
        pts = [pts[0]] + along_surface(top_shell, pts[1:-1], 0.012) + [pts[-1]]
        straps.add(lambda P, pts=pts: sd_polyline(P, pts, [0.012] * len(pts)), bone="Chest")
    out.append(piece("Straps", "pack_leather", straps, (-0.30, -0.25, 0.85 * k), (0.30, 0.35, 1.60 * k), 0.0025))
    return out


def headphones_pieces(body):
    nb = body.neck_base
    p = sdf.Part("Headphones")
    for s in SIDES:
        cup = nb + v3(s * 0.070, -0.050, -0.010)
        n = v3(s * 0.6, -0.8, 0.25)
        n /= np.linalg.norm(n)
        p.add(lambda P, c=cup, n=n: sd_capsule(P, c - n * 0.010, c + n * 0.012, 0.034), bone="UpperChest")
    band = [nb + v3(-0.070, -0.040, 0.025), nb + v3(-0.085, 0.020, 0.050), nb + v3(0, 0.085, 0.065), nb + v3(0.085, 0.020, 0.050), nb + v3(0.070, -0.040, 0.025)]
    p.add(lambda P: sd_polyline(P, band, [0.009] * 5), k=0.008, bone="UpperChest")
    pads = sdf.Part("EarPads")
    for s in SIDES:
        cup = nb + v3(s * 0.070, -0.050, -0.010)
        n = v3(s * 0.6, -0.8, 0.25)
        n /= np.linalg.norm(n)
        pads.add(lambda P, c=cup, n=n: sd_torus(P, c + n * 0.016, 0.025, 0.008, basis_facing(n)), bone="UpperChest")
    return [piece("Headphones", "gadget", p, *box_around(nb, pad=0.15), 0.002), piece("EarPads", "gadget_soft", pads, *box_around(nb, pad=0.15), 0.0018)]


def watch_pieces(body):
    s = 1
    w, d = body.wrist(s), body.arm_dir(s)
    c = w - d * 0.030
    p = sdf.Part("Watch").add(lambda P: sd_torus(P, c, 0.042 if not body.female else 0.037, 0.0055, basis_facing(d)), bone="LeftLowerArm")
    out_dir = np.cross(d, v3(0, 1, 0))
    out_dir = out_dir * np.sign(out_dir[0])
    face = c + out_dir * (0.046 if not body.female else 0.041)
    dial = sdf.Part("WatchFace").add(lambda P: sd_capsule(P, face - out_dir * 0.003, face + out_dir * 0.004, 0.017), bone="LeftLowerArm")
    return [piece("Watch", "gadget", p, *box_around(c, pad=0.07), 0.0012), piece("WatchFace", "metal", dial, *box_around(c, pad=0.08), 0.0010)]


def glasses_piece(face, head_origin):
    """Round glasses sized to a face's eyes."""
    p = sdf.Part("Glasses")
    r = face.eye_r * 1.50
    for s in SIDES:
        e = face.eye(s) + v3(0, -0.020, 0.001) + head_origin
        p.add(lambda P, e=e: sd_torus(P, e, r, 0.0017, rotation(90, 0, 0)), bone="Head")
        temple = [e + v3(s * r, 0.002, 0.0), e + v3(s * (r + 0.010), 0.030, 0.003), head_origin + v3(s * 0.082, 0.010, 0.008)]
        p.add(lambda P, pts=temple: sd_polyline(P, pts, [0.0016, 0.0016, 0.0014]), k=0.002, bone="Head")
    a, b = face.eye(-1) + head_origin + v3(r, -0.020, 0.004), face.eye(1) + head_origin + v3(-r, -0.020, 0.004)
    p.add(lambda P: sd_polyline(P, [a, (a + b) / 2 + v3(0, -0.003, 0.004), b], [0.0018, 0.0018, 0.0018]), k=0.002, bone="Head")
    lo, hi = box_around(head_origin, pad=0.12)
    return piece("Glasses", "frames", p, lo, hi, 0.0008)


def earrings_piece(face, head_origin, hoops=True):
    p = sdf.Part("Earrings")
    for s in SIDES:
        c = head_origin + v3(s * 0.088, 0.004, -0.040)
        if hoops:
            p.add(lambda P, c=c: sd_torus(P, c + v3(0, 0, -0.008), 0.009, 0.0016, rotation(90, 0, 90)), bone="Head")
        else:
            p.add(lambda P, c=c: sd_sphere(P, c, 0.0035), bone="Head")
    return piece("Earrings", "metal", p, *box_around(head_origin, pad=0.12), 0.0007)
