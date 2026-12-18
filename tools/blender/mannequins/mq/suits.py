"""Full-body outfits for a goofy cast (Claude Code, 18 Dec 2026).

The owner (18 Dec 2026): the characters should be goofy and fictional, fully covered by an outfit the way a hazmat
suit covers a body, so only the outside needs modelling. He asked what they could wear instead of hazmat suits; this
module builds three suggestions for his style test:
- stunt: a padded one-piece stunt suit with knee and elbow pads, a big full-face helmet with a dark visor, padded
  gloves and high boots;
- puffer: a puffy quilted snowsuit, a knit balaclava under big ski goggles and a bobble hat, mittens and puffy snow
  boots;
- mascot: a plush costume with a big foam head (felt eyes, a round nose, a wide smile), cartoon gloves and big foam
  shoes.

The five MakeHuman bodies (mq.human) stay hidden underneath: each gives its outfit the size, the skeleton and the skin
weights. The suit is a garment cut from the body's skin (mq.wear), so every body's suit has the same vertices. The
headgear, gloves and footwear are fields (mq.sdf) placed from the body's joints, meshed by the builder. Every part can
paint itself: colour, smoothness, metallic and a height for the normal map, as functions of the rest position (so a
texture of any layout can be painted from them).

Coordinates: metres, z up, facing -y, the character's left at +x. Rest = the T-pose the bodies are exported in.
"""
import math
from types import SimpleNamespace

import numpy as np

from mq import face, geo, human, mh, skin, wear
from mq.sdf import norm, sd_box, sd_capsule, sd_ellipsoid, smax, smin, unit, v3

TAU = 2 * math.pi
sstep = geo.sstep

# Player colours (sRGB): one per player in a team, the first is the default.
TEAM = [("teal", (0.05, 0.58, 0.62)), ("orange", (0.96, 0.44, 0.10)), ("purple", (0.46, 0.30, 0.82)),
        ("lime", (0.58, 0.78, 0.14)), ("pink", (0.94, 0.34, 0.56))]
WHITE = np.array([0.93, 0.93, 0.91])
CREAM = np.array([0.94, 0.90, 0.80])
CHARCOAL = np.array([0.11, 0.115, 0.125])
BLACK = np.array([0.035, 0.035, 0.04])

STYLES = {
    "stunt": dict(
        label="Stunt suit",
        wrist_u=1.86, ankle_u=1.58, neck=(0.040, 0.050, 0.065),
        ease=dict(torso=0.030, shoulder=0.027, neck=0.014, arm=0.022, leg=0.026), belly=0.010,
        chest_slope=0.05, sleeve_slope=0.0, leg_slope=0.06, rounds=10, passes=5,
        pads=True, baffles=None, arm_down=64.0,
        head="helmet", head_scale=1.12, glove="glove", glove_fat=1.6, finger_len=0.86, boot="boot",
        boot_top_u=1.50,
    ),
    "puffer": dict(
        label="Puffer snowsuit",
        wrist_u=1.84, ankle_u=1.90, neck=(0.025, 0.035, 0.050),
        ease=dict(torso=0.032, shoulder=0.028, neck=0.042, arm=0.024, leg=0.032), belly=0.010,
        chest_slope=0.0, sleeve_slope=-0.02, leg_slope=-0.035, rounds=10, passes=5, boot_inside=True, relax=20, hull=True,
        pads=False, baffles=dict(torso=(0.100, 0.016), arm=(0.080, 0.013), hem=0.10), arm_down=56.0,
        head="balaclava", head_scale=1.12, glove="mitten", glove_fat=1.6, finger_len=0.9, boot="snowboot",
        boot_top_u=1.42,
    ),
    # Round 2 (owner's approval, 19 Dec 2026): the puffer reworked for mq.costumes' "snowday" outfit: an oversized
    # jacket (more ease, deeper rows), puffier trousers bunched over the boots, a zip flap down the front.
    "snowday": dict(
        label="Snow day",
        wrist_u=1.84, ankle_u=1.90, neck=(0.025, 0.035, 0.050),
        ease=dict(torso=0.046, shoulder=0.036, neck=0.040, arm=0.034, leg=0.046), belly=0.020,
        chest_slope=0.0, sleeve_slope=-0.025, leg_slope=-0.03, rounds=10, passes=5, boot_inside=True, relax=20,
        hull=True, seat_hull=True, pads=False, baffles=dict(torso=(0.105, 0.020), arm=(0.088, 0.016), hem=0.07),
        arm_down=58.0, head="hood", head_scale=1.06, glove="mitten", glove_fat=1.6, finger_len=0.9, boot="snowboot",
        boot_top_u=1.42, zip_flap=True, folds=True,
    ),
    "mascot": dict(
        label="Mascot costume",
        wrist_u=1.86, ankle_u=1.86, neck=(0.030, 0.040, 0.050),
        ease=dict(torso=0.042, shoulder=0.030, neck=0.030, arm=0.030, leg=0.034), belly=0.040,
        chest_slope=0.0, sleeve_slope=-0.03, leg_slope=-0.06, rounds=10, passes=5,
        pads=False, baffles=None, arm_down=52.0,
        head="mascot", head_scale=1.0, glove="cartoon", glove_fat=1.85, finger_len=0.8, boot="foamshoe",
        boot_top_u=1.90,
    ),
}


def style(name):
    if name not in STYLES:
        from mq import outfits
        STYLES.update(outfits.SUITS)
    st = dict(STYLES[name])
    st["name"] = name
    return st


def mix(a, b, t):
    t = np.asarray(t, dtype=np.float64)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def value_noise(P, scale, seed):
    return skin.value_noise(np.asarray(P, dtype=np.float64), scale, seed)


# ------------------------------------------------------------------ the suit: a garment over the whole body

def suit_cut(b, st):
    """> 0 where the suit covers the body: everything but the hands, the feet and the head."""
    ga = (st["wrist_u"] - b.u["arm"]) * b.seg("arm", 1)
    gl = (st["ankle_u"] - b.u["leg"]) * b.seg("leg", 1)
    gn = wear.neckline(b, *st["neck"])
    # Never the head: the neckline turns up away from the neck (so it never cuts the shoulders), which would
    # otherwise take in the chin and jaw, and they'd poke through the headgear.
    gh = (0.5 - b.W[:, b.bone_names.index("Head")]) * 0.06
    return np.minimum(np.minimum(np.minimum(ga, gl), gn), gh)


def suit_ease(b, st):
    e = np.array([st["ease"].get(p, st["ease"]["torso"]) for p in b.part])
    # A rounder belly: more ease over the front of the stomach.
    navel = b.B["Spine"].head
    front = sstep(-(b.N[:, 1]), 0.1, 0.6) * (b.part == "torso")
    e = e + st.get("belly", 0.0) * np.exp(-((b.P[:, 2] - navel[2] + 0.02) / 0.16) ** 2) * front
    nb = geo.adjacency(b.n, b.faces)
    return geo.smooth_values(e, nb, iterations=6, keep=0.4)


def stand_in(hr, faces, iterations=60):
    """The body with its anatomy smoothed away (Taubin smoothing: no shrinking), for fitting suits over: pecs,
    nipples, navel and kneecaps don't show through a padded suit."""
    nb = geo.adjacency(mh.NB, faces)
    deg = np.array([len(a) for a in nb], dtype=np.float64)
    idx = np.concatenate(nb)
    row = np.repeat(np.arange(len(nb)), [len(a) for a in nb])
    P = np.array(hr.P[:mh.NB], dtype=np.float64)

    def lap(Q):
        S = np.zeros_like(Q)
        np.add.at(S, row, Q[idx])
        return S / deg[:, None] - Q
    for _ in range(iterations):
        P = P + 0.5 * lap(P)
        P = P - 0.53 * lap(P)
    full = np.array(hr.P, dtype=np.float64)
    full[:mh.NB] = P
    out = SimpleNamespace(**hr.__dict__)
    out.P = full
    return out


def suit_zones(b, cent, fu):
    z = np.array(["body"] * len(cent), dtype=object)
    sleeve = fu["arm"] > 0.15
    leg = (~sleeve) & (cent[:, 2] < b.hips[2] - 0.02)
    z[sleeve & (cent[:, 0] > 0)] = "sleeve_L"
    z[sleeve & (cent[:, 0] <= 0)] = "sleeve_R"
    z[leg & (cent[:, 0] > 0)] = "leg_L"
    z[leg & (cent[:, 0] <= 0)] = "leg_R"
    return z


def seat_hull(st, bins=96, dz=0.008):
    """From the crotch up to the jacket's hem, the back of each horizontal slice of the trousers takes the slice's
    convex hull: the seat becomes one smooth curve instead of showing the cleft between the buttocks. It reaches 3 cm
    below the crotch (the body's lowest midline point), like the seat of baggy trousers, and fades out there, so the
    legs stay separate below it."""
    def fn(b, cl, V):
        V = V.copy()
        vz = np.zeros(len(V), dtype=bool)
        for fi, f in enumerate(cl.L.faces):
            if cl.zone[fi] in ("body", "leg_L", "leg_R"):
                vz[list(f)] = True
        H = np.ptp(b.P[:, 2])
        z_min = b.P[:, 2].min()
        mid = (np.abs(b.P[:, 0]) < 1e-4) & (b.P[:, 2] > z_min + 0.35 * H) & (b.P[:, 2] < z_min + 0.6 * H)
        cz = float(b.P[mid, 2].min())
        c = np.array([0.0, b.hips[1] + 0.012])
        z0 = b.hips[2] + st["baffles"]["hem"] if st.get("baffles") else b.hips[2] + 0.08
        z_lo, z_hi = cz - 0.03, z0 + 0.05
        sel = np.nonzero(vz & (V[:, 2] > z_lo - dz) & (V[:, 2] < z_hi + dz))[0]
        Q = V[sel]
        n = int((z_hi - z_lo) / dz) + 1
        angs = -math.pi + (np.arange(bins) + 0.5) * (TAU / bins)
        R = np.zeros((n, bins))
        for k in range(n):
            m = np.abs(Q[:, 2] - (z_lo + k * dz)) < dz
            if m.sum() < 8:
                continue
            R[k] = hull_radius(convex_hull(Q[m, :2] - c), angs)
        R = np.where(np.isfinite(R), R, 0.0)
        for _ in range(3):
            R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
            R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        rel = Q[:, :2] - c
        r = np.hypot(rel[:, 0], rel[:, 1])
        ang = np.arctan2(rel[:, 1], rel[:, 0])
        fk = np.clip((Q[:, 2] - z_lo) / dz, 0, n - 1.001)
        fb = (ang + math.pi) / (TAU / bins) - 0.5
        k0, b0 = np.floor(fk).astype(int), np.floor(fb).astype(int)
        tk, tb = fk - k0, fb - b0
        b0m, b1m = b0 % bins, (b0 + 1) % bins
        need = ((1 - tk) * ((1 - tb) * R[k0, b0m] + tb * R[k0, b1m])
                + tk * ((1 - tb) * R[k0 + 1, b0m] + tb * R[k0 + 1, b1m]))
        back = np.abs((ang - math.pi / 2 + math.pi) % TAU - math.pi)
        w = (sstep(Q[:, 2], z_lo, z_lo + 0.03) * (1 - sstep(Q[:, 2], z_hi - 0.04, z_hi))
             * (1 - sstep(back, math.radians(55), math.radians(75))))
        grow = 1 + (np.maximum(need / np.maximum(r, 1e-6), 1.0) - 1) * w
        V[sel, 0] = c[0] + rel[:, 0] * grow
        V[sel, 1] = c[1] + rel[:, 1] * grow
        return V
    return fn


def chest_peak(b):
    """The height of the chest's most forward point (the pectorals' peak)."""
    m = (b.part == "torso") & (np.abs(np.abs(b.P[:, 0]) - 0.09) < 0.035) & (b.P[:, 1] < b.hips[1])
    Q = b.P[m]
    return float(Q[np.argmin(Q[:, 1]), 2]) + 0.012


def convex_hull(pts):
    """The 2D convex hull of points (n x 2), counter-clockwise (Andrew's monotone chain)."""
    P = sorted(set(map(tuple, np.round(pts, 6))))
    if len(P) < 3:
        return np.array(P)

    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1])
                                   - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(p)
        return h
    lower, upper = half(P), half(P[::-1])
    return np.array(lower[:-1] + upper[:-1])


def hull_radius(H, angs):
    """Distance from the origin (inside the convex polygon H) to its edge along each angle."""
    d = np.stack([np.cos(angs), np.sin(angs)], 1)
    A, B = H, np.roll(H, -1, axis=0)
    E = B - A
    out = np.full(len(angs), np.inf)
    for a, e in zip(A, E):
        den = d[:, 0] * e[1] - d[:, 1] * e[0]
        ok = np.abs(den) > 1e-12
        t = np.where(ok, (a[0] * e[1] - a[1] * e[0]) / np.where(ok, den, 1), np.inf)
        s = np.where(ok, (a[0] * d[:, 1] - a[1] * d[:, 0]) / np.where(ok, den, 1), -1)
        hit = ok & (t > 0) & (s >= -1e-9) & (s <= 1 + 1e-9)
        out = np.where(hit, np.minimum(out, t), out)
    return out


def torso_hull(st, bins=96, dz=0.008):
    """Between the jacket's hem and the armpits, each horizontal slice of the suit's body takes the slice's convex
    hull: the grooves between the pecs and along the spine fill in, for a smooth padded barrel of a chest."""
    def fn(b, cl, V):
        V = V.copy()
        vz = np.zeros(len(V), dtype=bool)
        for fi, f in enumerate(cl.L.faces):
            if cl.zone[fi] == "body":
                vz[list(f)] = True
        sel = np.nonzero(vz)[0]
        Q = V[sel]
        c = np.array([0.0, b.hips[1] + 0.012])
        z0 = b.hips[2] + st["baffles"]["hem"] if st.get("baffles") else b.hips[2] + 0.08
        top = st.get("hull_top", "neck")
        z1 = (b.B["Neck"].head[2] + 0.01 if top == "neck"
              else min(b.B["LeftUpperArm"].head[2], b.B["RightUpperArm"].head[2]) - 0.07)
        n = int((z1 - z0) / dz) + 1
        angs = -math.pi + (np.arange(bins) + 0.5) * (TAU / bins)
        R = np.zeros((n, bins))
        for k in range(n):
            m = np.abs(Q[:, 2] - (z0 + k * dz)) < dz
            if m.sum() < 8:
                continue
            R[k] = hull_radius(convex_hull(Q[m, :2] - c), angs)
        R = np.where(np.isfinite(R), R, 0.0)
        for _ in range(3):
            R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
            R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        rel = Q[:, :2] - c
        r = np.hypot(rel[:, 0], rel[:, 1])
        ang = np.arctan2(rel[:, 1], rel[:, 0])
        fk = np.clip((Q[:, 2] - z0) / dz, 0, n - 1.001)
        fb = (ang + math.pi) / (TAU / bins) - 0.5
        k0, b0 = np.floor(fk).astype(int), np.floor(fb).astype(int)
        tk, tb = fk - k0, fb - b0
        b0m, b1m = b0 % bins, (b0 + 1) % bins
        need = ((1 - tk) * ((1 - tb) * R[k0, b0m] + tb * R[k0, b1m])
                + tk * ((1 - tb) * R[k0 + 1, b0m] + tb * R[k0 + 1, b1m]))
        # Front and back only: at the sides the slices bridge the armholes, which would push the armpits out.
        off = np.minimum(np.abs((ang + math.pi / 2 + math.pi) % TAU - math.pi), np.abs((ang - math.pi / 2 + math.pi) % TAU - math.pi))
        w = (sstep(Q[:, 2], z0, z0 + 0.04) * (1 - sstep(Q[:, 2], z1 - 0.06, z1))
             * (1 - sstep(off, math.radians(50), math.radians(70))))
        grow = 1 + (np.maximum(need / np.maximum(r, 1e-6), 1.0) - 1) * w
        V[sel, 0] = c[0] + rel[:, 0] * grow
        V[sel, 1] = c[1] + rel[:, 1] * grow
        return V
    return fn


def above_hem(fn, st):
    """A drape that stops at the jacket's hem (below it, the trousers keep their own shape)."""
    def g(b, cl, V):
        hem = b.hips[2] + (st["baffles"]["hem"] if st.get("baffles") else 0.08)
        w = sstep(V[:, 2], hem - 0.03, hem + 0.01)[:, None]
        return V + (fn(b, cl, V) - V) * w
    return g


def suit_drapes(st):
    """From the top of the chest down, the suit falls (it can't come in faster than chest_slope per metre), so it
    bridges the creases under the chest, the waist and the small of the back: a padded suit, not a second skin."""
    return ([torso_hull(st)] if st.get("hull") else []) + [
            wear.torso_drape(chest_peak, st["chest_slope"]),
            wear.limb_drape("arm", 0.35, st["sleeve_slope"], [0, 0, 1.0], zone=("sleeve_L", "sleeve_R")),
            wear.limb_drape("leg", 0.30, st["leg_slope"], [0, -1.0, 0], zone=("leg_L", "leg_R"))]


def lay_pads(b, cl, V):
    """Knee and elbow pads, laid out once on the reference body's suit."""
    for side in ("Left", "Right"):
        K = b.B[f"{side}LowerLeg"].head + v3(0, 0, -0.012)
        rel = V - K
        g = 1 - ((rel[:, 0] / 0.062) ** 4 + (rel[:, 2] / 0.080) ** 4) ** 0.25
        g = np.minimum(g, (-rel[:, 1] - 0.012) / 0.04)
        wear.lay_patch(cl, V, g, 0.011, f"knee{side}")
        E = b.B[f"{side}LowerArm"].head
        rel = V - E
        g = 1 - ((rel[:, 0] / 0.056) ** 4 + (rel[:, 2] / 0.046) ** 4) ** 0.25
        g = np.minimum(g, (rel[:, 1] - 0.010) / 0.035)
        wear.lay_patch(cl, V, g, 0.009, f"elbow{side}")
        S = b.B[f"{side}UpperArm"].head
        rel = V - S
        g = 1 - ((rel[:, 0] / 0.070) ** 4 + (rel[:, 1] / 0.075) ** 4) ** 0.25
        g = np.minimum(g, (rel[:, 2] - 0.025) / 0.03)
        wear.lay_patch(cl, V, g, 0.008, f"shoulder{side}")


def even_smooth(V, nbr, fixed, passes, lam=0.5, h=None, max_sub=32):
    """Laplacian smoothing that moves every part of the surface at the same rate. The plain kind (each point toward
    its neighbours' average) shrinks a patch at a rate that goes with its edge length squared, so where the body's
    mesh is dense (nipples, navel) the suit lags behind its surroundings and is left standing as a bump. Here each
    point takes (h_median / h)^2 steps per pass (local time steps), so dense patches keep up."""
    I, J, deg = nbr
    V = V.copy()
    if h is None:
        e = np.linalg.norm(V[I] - V[J], axis=1)
        h = np.bincount(I, weights=e, minlength=len(V)) / np.maximum(deg, 1)
    rate = (np.median(h) / np.maximum(h, 1e-5)) ** 2
    sub = np.clip(np.ceil(rate), 1, max_sub).astype(np.int64)
    lam_i = lam * np.minimum(rate, max_sub) / sub
    for _ in range(passes):
        for k in range(int(sub.max())):
            act = (sub > k) & ~fixed
            if not act.any():
                break
            S = np.stack([np.bincount(I, weights=V[J, c], minlength=len(V)) for c in range(3)], 1)
            avg = S / np.maximum(deg, 1)[:, None]
            V = np.where(act[:, None], V + lam_i[:, None] * (avg - V), V)
    return V, h


def dress_suit(b, cl, relax=8, finals=()):
    """wear.dress with even smoothing: the suit's vertices on body b, and the skin under them (positions, normals)."""
    L = cl.L
    pos = L.at(b.P)
    nrm = wear.unit(L.at(b.N))
    V = pos + nrm * cl.ease[:, None]
    clear = np.maximum(cl.clear, 0.6 * cl.ease)
    h = None
    for _ in range(cl.rounds):
        V, h = even_smooth(V, cl.nbr, cl.edge, cl.passes, h=h)
        V = wear.keep_clear(b, V, clear, cl.keys)
    for d in cl.drapes:
        V = d(b, cl, V)
    V, _ = even_smooth(V, cl.nbr, cl.edge, 2 + relax, h=h)
    V = wear.keep_clear(b, V, clear, cl.keys)
    # keep_clear sets the suit back at its clearance from the body, which prints the body's relief (the pecs) on it
    # again; outward-only passes after it smooth that away without breaking the clearance.
    for d in finals:
        V = d(b, cl, V)
    return V, pos, nrm


def jumpsuit(b, st):
    """The suit on body b: (wear.Piece, per face: 0 suit, 1 pad)."""
    key = f"suit-{st['name']}"

    def make():
        return wear.lay_out(b, key, suit_cut(b, st), suit_ease(b, st), suit_zones, hide=0.02, clear=0.004,
                            rounds=st["rounds"], passes=st.get("passes", 4), drapes=suit_drapes(st))
    cl = wear.on_reference(key, b, make)
    finals = [above_hem(wear.torso_drape(chest_peak, st["chest_slope"]), st), torso_hull(st)] if st.get("hull") else []
    if st.get("seat_hull"):
        finals.insert(0, seat_hull(st))
    V, pos, nrm = dress_suit(b, cl, st.get("relax", 8), finals)
    if st.get("pads") and not getattr(cl, "pads_laid", False):
        lay_pads(b, cl, V)
        cl.pads_laid = True
    piece = wear.finish(b, cl, V, pos, nrm, f"Suit_{b.name}")
    part = np.zeros(len(piece.faces), dtype=np.int64)
    part[len(cl.L.faces) + len(cl.bedges):] = 1
    return piece, part


def arm_coords(X, b):
    """Per point: (u along its side's arm chain, arc length along it)."""
    u = np.full(len(X), -1.0)
    s = np.zeros(len(X))
    for side, sx in (("Left", 1), ("Right", -1)):
        m = X[:, 0] * sx > 0
        if not m.any():
            continue
        J = b.joints(side, "arm")
        u[m] = wear.chain_u(X[m], J)
        s[m] = wear.chain_point(X[m], J)[0]
    return u, s


_ROWS = {}


def row_profile(t, sigma, a=0.35):
    """The quilting's row shape |sin(pi t)|**a (0 at the stitch lines, at whole t; 1 mid-row), blurred by a Gaussian of
    sigma (in rows). The sharp shape has a vertical edge at each stitch line, which a mesh can't carry: the crease
    snaps to the nearest row of vertices, and on MakeHuman's topology those loop round the pecs, so the stitch line
    traces them. Blurred to the mesh's spacing, the geometry is smooth; the normal map draws the sharp stitch."""
    key = (round(sigma, 4), a)
    if key not in _ROWS:
        n = 2048
        x = np.arange(n) / n
        f = np.abs(np.sin(math.pi * x)) ** a
        k = np.fft.rfftfreq(n, 1.0 / n)
        _ROWS[key] = np.fft.irfft(np.fft.rfft(f) * np.exp(-2 * (math.pi * k * sigma) ** 2), n)
    tab = _ROWS[key]
    n = len(tab)
    f = (np.asarray(t) % 1.0) * n
    i = np.floor(f).astype(np.int64) % n
    w = f - np.floor(f)
    return tab[i] * (1 - w) + tab[(i + 1) % n] * w


def quilting(X, b, st):
    """The puffer's quilting fields at rest points X: per point, the arm's share w_arm, the body and arm row
    coordinates (stitch lines at whole numbers), the arm's u, and the puff height before the row shape (metres)."""
    bf = st["baffles"]
    u, s_ = arm_coords(X, b)
    hem = b.hips[2] + bf["hem"]
    # On the arm: past the shoulder and well above the jacket's hem (in the T-pose the arms are level with the
    # shoulders; a wide body's hips also lie past the shoulder's x, so u alone would take in the thighs).
    w_arm = sstep(u, 0.08, 0.22) * sstep(X[:, 2], hem + 0.10, hem + 0.20)
    pt, at = bf["torso"]
    pa, aa = bf["arm"]
    t_body = (X[:, 2] - hem) / pt + 0.5
    t_arm = (s_ - 0.03) / pa
    amp = (1 - w_arm) * at + w_arm * aa
    # Plain cuffs and collar, and no quilting below the jacket.
    amp = amp * (1 - sstep(u, st["wrist_u"] - 0.30, st["wrist_u"] - 0.20))
    amp = amp * (1 - sstep(X[:, 2], b.B["Neck"].head[2] - 0.02, b.B["Neck"].head[2] + 0.01))
    jacket = sstep(X[:, 2], hem - 0.004, hem + 0.004) * (w_arm < 0.5) + (w_arm >= 0.5)
    if st.get("zip_flap"):
        front = sstep(b.hips[1] - X[:, 1], 0.02, 0.06)
        amp = amp * (1 - np.exp(-(X[:, 0] / 0.020) ** 2) * front * (1 - w_arm))
        # The rib band at the hem: not quilted.
        amp = amp * (1 - (1 - sstep(X[:, 2], hem + 0.036, hem + 0.046)) * (1 - w_arm))
    return dict(w_arm=w_arm, t_body=t_body, t_arm=t_arm, u=u, pt=pt, pa=pa, amp=amp * np.clip(jacket, 0, 1))


def puff(X, b, st, blur=0.009):
    """The puffer's quilting at rest points X: (puff 0 at a stitch line .. 1 between, its height in metres). A quilted
    jacket: horizontal rows on the body, rows round the sleeves, a seam round each armhole, plain cuffs and collar;
    smooth snow trousers below the jacket's hem. blur (metres): see row_profile."""
    q = quilting(X, b, st)
    p_body = row_profile(q["t_body"], blur / q["pt"])
    p_arm = row_profile(q["t_arm"], blur / q["pa"])
    seam = 1 - 0.9 * np.exp(-((q["u"] - 0.15) / 0.045) ** 2)
    p = ((1 - q["w_arm"]) * p_body + q["w_arm"] * p_arm) * seam
    return np.clip(p, 0.0, 1.0), q["amp"]


def stitch_height(X, b, st, depth=0.0016, width=0.0022):
    """The quilting's stitch lines for the normal map (metres, negative = a groove)."""
    q = quilting(X, b, st)
    d_body = np.abs(q["t_body"] - np.round(q["t_body"])) * q["pt"]
    d_arm = np.abs(q["t_arm"] - np.round(q["t_arm"])) * q["pa"]
    g = (1 - q["w_arm"]) * np.exp(-(d_body / width) ** 2) + q["w_arm"] * np.exp(-(d_arm / width) ** 2)
    g = np.maximum(g, np.exp(-((q["u"] - 0.15) / 0.010) ** 2) * (q["u"] > 0))
    on = np.clip(q["amp"] / st["baffles"]["arm"][1], 0, 1)      # 1 on all quilting, fading over the cuffs and collar
    return -depth * g * on


def jacket_hem(X, b, st):
    return b.hips[2] + st["baffles"]["hem"]


def limb_radius(V, b, chain, side, u_lo, u_hi, pct=98):
    """How far a mesh's points (e.g. the suit's) stand from a limb's axis between u_lo and u_hi along it (the pct
    percentile: 98 = all but the odd point, 5 = the narrowest side)."""
    sx = 1 if side == "Left" else -1
    J = b.joints(side, chain)
    Q = V[V[:, 0] * sx > 0.01]
    u = wear.chain_u(Q, J)
    _, A, _ = wear.chain_point(Q, J)
    sel = (u >= u_lo) & (u <= u_hi)
    if not sel.any():
        return 0.06
    return float(np.percentile(np.linalg.norm(Q[sel] - A[sel], axis=1), pct))


def suit_offset(X, b, st):
    """How far (metres, along the normal) the suit's surface moves out from where it's laid: the quilting's puff
    and the trousers' folds, or the outfit's own (st["offset"], mq.outfits)."""
    if st.get("offset"):
        return st["offset"](X, b, st)
    out = pant_folds(X, b, st)
    if st.get("baffles"):
        p, amp = puff(X, b, st)
        out = out + amp * p
    return out


def paint_suit(X, N, part, b, st, team, number=1):
    """The suit's colour (sRGB), smoothness, metallic and height (metres, for the normal map) at rest points X.
    number: the player's (1-4), for outfits that show it."""
    if st.get("paint"):
        return st["paint"](X, N, b, st, team, number)
    n = len(X)
    team = np.asarray(team)
    col = np.tile(team, (n, 1))
    sm = np.full(n, 0.3)
    me = np.zeros(n)
    h = suit_height(X, b, st)
    neck = b.B["Neck"].head
    if st["name"] == "stunt":
        sm[:] = 0.34
        d = stripe_distance(X, b)
        col = np.where((d < 0.021)[:, None], WHITE, col)
        pip = (d >= 0.021) & (d < 0.026)
        col = np.where(pip[:, None], CHARCOAL, col)
        # The collar band and a zip down the front: dark tape, a metal pull at the top.
        collar = X[:, 2] > neck[2] + 0.022
        col = np.where(collar[:, None], CHARCOAL, col)
        front = X[:, 1] < b.hips[1]
        zip_ = (np.abs(X[:, 0]) < 0.0055) & front & (X[:, 2] > b.hips[2] + 0.08)
        col = np.where(zip_[:, None], CHARCOAL, col)
        sm = np.where(zip_, 0.5, sm)
        pull = (np.abs(X[:, 0]) < 0.009) & front & (np.abs(X[:, 2] - (neck[2] + 0.004)) < 0.016)
        col = np.where(pull[:, None], np.array([0.72, 0.73, 0.75]), col)
        me = np.where(pull, 1.0, me)
        sm = np.where(pull, 0.7, sm)
        # Pads: dark hard plastic.
        pad = part == 1
        col = np.where(pad[:, None], np.array([0.16, 0.165, 0.18]), col)
        sm = np.where(pad, 0.62, sm)
    elif st["name"] == "puffer":
        sm[:] = 0.58
        p, amp = puff(X, b, st)
        hem = jacket_hem(X, b, st)
        t = (X[:, 2] - hem) / st["baffles"]["torso"][0]
        u, _ = arm_coords(X, b)
        # A cream band across the chest (two rows of quilting), a navy collar and navy snow trousers.
        band = (t > 2.0) & (t < 4.0) & (u < 0.10)
        col = np.where(band[:, None], CREAM, col)
        navy = np.array([0.10, 0.12, 0.22])
        collar = X[:, 2] > neck[2] + 0.02
        legs = X[:, 2] < hem
        col = np.where((collar | legs)[:, None], navy, col)
        sm = np.where(legs, 0.30, sm)
        quilted = amp > 0.004
        col = np.where(quilted[:, None], col * (0.66 + 0.34 * sstep(p, 0.0, 0.35))[:, None], col)
    elif st["name"] == "snowday":
        col, sm, me = paint_snowday(X, N, b, st, team)
    else:
        sm[:] = 0.08
        # Plush: a cream belly patch, a costume zip up the back.
        bel = b.B["Spine"].head
        rel = X - v3(0, 0, bel[2] + 0.03)
        e = (rel[:, 0] / 0.135) ** 2 + (rel[:, 2] / 0.19) ** 2
        belly = (e < 1) & (X[:, 1] < bel[1])
        col = np.where(belly[:, None], CREAM, col)
        zip_ = (np.abs(X[:, 0]) < 0.007) & (X[:, 1] > bel[1]) & (X[:, 2] > b.hips[2] + 0.02)
        teeth = zip_ & (np.abs(X[:, 0]) < 0.0035) & (np.sin(X[:, 2] / 0.0018) > 0)
        col = np.where(zip_[:, None], CHARCOAL, col)
        col = np.where(teeth[:, None], np.array([0.7, 0.7, 0.72]), col)
        me = np.where(teeth, 0.9, me)
        sm = np.where(zip_, 0.5, sm)
        tab = (np.abs(X[:, 0]) < 0.011) & (X[:, 1] > bel[1]) & (np.abs(X[:, 2] - (neck[2] + 0.005)) < 0.022)
        col = np.where(tab[:, None], np.array([0.7, 0.7, 0.72]), col)
        me = np.where(tab, 0.9, me)
        col = col * (1 + 0.05 * value_noise(X, 0.004, 3))[:, None]
    return np.clip(col, 0, 1), sm, me, h


def stripe_distance(X, b):
    """Distance (metres) from the stunt suit's racing stripe: along the top of each arm from the collar, down each
    side of the body and the outside of each leg."""
    d = np.full(len(X), 1.0)
    neck = b.B["Neck"].head
    armpit_z = b.B["LeftUpperArm"].head[2] - 0.07
    for side, sx in (("Left", 1), ("Right", -1)):
        m = X[:, 0] * sx > 0
        if not m.any():
            continue
        Q = X[m]
        J = b.joints(side, "arm")
        u = wear.chain_u(Q, J)
        _, A, _ = wear.chain_point(Q, J)
        rel = Q - A
        top = (rel[:, 2] > 0) & (np.abs(Q[:, 0]) > abs(neck[0]) + 0.075) & (u < 2.2)
        da = np.where(top, np.abs(rel[:, 1]), 1.0)
        J = b.joints(side, "leg")
        u = wear.chain_u(Q, J)
        _, A, _ = wear.chain_point(Q, J)
        rel = Q - A
        outer = (rel[:, 0] * sx > 0) & (u > 0.05) & (Q[:, 2] < b.hips[2])
        dl = np.where(outer, np.abs(rel[:, 1] - 0.004), 1.0)
        body = (Q[:, 2] >= b.hips[2] - 0.02) & (Q[:, 2] < armpit_z) & (np.abs(Q[:, 0]) > 0.09)
        db = np.where(body, np.abs(Q[:, 1] - (b.hips[1] + 0.006)), 1.0)
        d[m] = np.minimum(np.minimum(da, dl), db)
    return d


def suit_height(X, b, st):
    """The suit's surface relief (metres): quilting, seams and the knit of the collar."""
    if st.get("height"):
        return st["height"](X, b, st)
    h = np.zeros(len(X))
    if st["name"] == "stunt":
        # Diamond quilting over the shoulders (front and back).
        q = 0.055
        a = (X[:, 0] + X[:, 2]) / q
        c = (X[:, 0] - X[:, 2]) / q
        line = np.minimum(np.abs(a - np.round(a)), np.abs(c - np.round(c))) * q
        yoke = sstep(X[:, 2], b.B["UpperChest"].head[2] + 0.02, b.B["UpperChest"].head[2] + 0.07)
        yoke *= 1 - sstep(np.abs(X[:, 0]), 0.19, 0.23)
        h -= 0.0012 * np.exp(-(line / 0.002) ** 2) * yoke
        # Panel seams: a soft groove along each side of the stripe.
        d = stripe_distance(X, b)
        h -= 0.0006 * np.exp(-((d - 0.0235) / 0.0015) ** 2)
    elif st["name"] == "mascot":
        h += 0.0004 * value_noise(X, 0.0025, 7) + 0.0003 * value_noise(X, 0.0011, 8)
    elif st["name"] == "puffer":
        h += stitch_height(X, b, st) + 0.00012 * value_noise(X, 0.004, 11)
    elif st["name"] == "snowday":
        h += snowday_height(X, b, st)
    return h


# ------------------------------------------------------------------ the snow day suit (round 2)

NAVY = np.array([0.085, 0.10, 0.19])


def leg_coords(X, b, side):
    """Per point: u along the side's leg chain, the axis point, and the angle round the leg (0 = front)."""
    J = b.joints(side, "leg")
    u = wear.chain_u(X, J)
    _, A, _ = wear.chain_point(X, J)
    rel = X - A
    return u, A, np.arctan2(rel[:, 0], -rel[:, 1])


def pant_folds(X, b, st):
    """Snow trousers' folds (metres, out along the normal) at rest points X: rings bunched above the hems, a flare
    over the boots, soft creases behind the knees. Wide and smooth, for the mesh; the normal map adds the creases."""
    out = np.zeros(len(X))
    if not st.get("folds"):
        return out
    hem = jacket_hem(X, b, st)
    au = st["ankle_u"]
    for side, sx in (("Left", 1), ("Right", -1)):
        m = (X[:, 0] * sx > 0) & (X[:, 2] < hem - 0.04)
        if not m.any():
            continue
        Q = X[m]
        u, A, az = leg_coords(Q, b, side)
        knee = b.B[f"{side}LowerLeg"].head
        zone = sstep(u, au - 0.36, au - 0.26) * (1 - sstep(u, au - 0.02, au + 0.02))
        ph = (Q[:, 2] - 0.10) / 0.056 + 0.22 * np.sin(2 * az + sx) + 0.10 * np.sin(3 * az)
        stack = 0.0075 * (row_profile(ph, 0.16) - 0.4) * zone
        flare = 0.005 * sstep(u, au - 0.30, au - 0.02)
        back = sstep(-np.cos(az), -0.2, 0.6)
        kz = (Q[:, 2] - knee[2]) / 0.052
        crease = -0.0045 * (1 - row_profile(kz + 0.5, 0.2)) * np.exp(-((Q[:, 2] - knee[2]) / 0.07) ** 2) * back
        out[m] = stack + flare + crease
    return out


def snowday_height(X, b, st):
    h = stitch_height(X, b, st) * (X[:, 2] > jacket_hem(X, b, st) + 0.046) + 0.00012 * value_noise(X, 0.004, 11)
    q = quilting(X, b, st)
    hem = jacket_hem(X, b, st)
    # The rib band at the hem.
    rib = (X[:, 2] >= hem - 0.002) & (X[:, 2] < hem + 0.044) & (q["w_arm"] < 0.5)
    ang = np.arctan2(X[:, 0], -(X[:, 1] - b.hips[1]))
    h += np.where(rib, 0.0005 * np.cos(TAU * ang * 0.16 / 0.0055), 0.0)
    # The zip and the flap's stitching.
    front = X[:, 1] < b.hips[1] - 0.03
    body = (q["w_arm"] < 0.5) & (X[:, 2] > hem)
    h -= 0.0012 * np.exp(-(X[:, 0] / 0.0025) ** 2) * front * body
    h -= 0.0004 * np.exp(-((np.abs(X[:, 0]) - 0.017) / 0.0010) ** 2) * front * body
    # The chest pocket's zip.
    d = pocket_distance(X, b)
    h -= 0.0010 * np.exp(-(d / 0.0025) ** 2)
    # Trousers: soft creases and the knee patches' stitching.
    legs = X[:, 2] < hem - 0.01
    for side, sx in (("Left", 1), ("Right", -1)):
        m = legs & (X[:, 0] * sx > 0)
        if not m.any():
            continue
        Q = X[m]
        u, A, az = leg_coords(Q, b, side)
        knee = b.B[f"{side}LowerLeg"].head
        cz = (Q[:, 2] - knee[2]) / 0.018 + 0.6 * np.sin(2.3 * az)
        crease = -0.0006 * np.exp(-(np.abs(cz - np.round(cz)) / 0.18) ** 2) * np.exp(-((Q[:, 2] - knee[2]) / 0.09) ** 2)
        low = Q[:, 2] < 0.30
        cz2 = (Q[:, 2] - 0.1) / 0.022 + 0.5 * np.sin(3 * az + sx)
        crease += -0.0007 * np.exp(-(np.abs(cz2 - np.round(cz2)) / 0.2) ** 2) * low
        h[m] += crease * 0.7
    return h


def pocket_distance(X, b):
    """Distance from the chest pocket's slanted zip (left chest), for points on the front."""
    a = np.array([0.070, 1.345])
    c = np.array([0.150, 1.390])
    p = np.stack([X[:, 0], X[:, 2]], 1)
    ba = c - a
    t = np.clip(((p - a) @ ba) / (ba @ ba), 0, 1)
    d = np.linalg.norm(p - (a + t[:, None] * ba), axis=1)
    return np.where(X[:, 1] < b.hips[1] - 0.04, d, 1.0)


def knee_patch(Q, b, side):
    """The knee patch's shape (< 1 inside) for points on one leg."""
    knee = b.B[f"{side}LowerLeg"].head
    rel = Q - knee
    e = np.hypot(rel[:, 0] / 0.060, (rel[:, 2] + 0.01) / 0.085)
    return np.where(rel[:, 1] < -0.02, e, 9.0)


def patch_icon(p, team):
    """The sleeve patch (a round badge, p in metres from its centre): a mountain with a snowcap under a sun, on
    cream, ringed in navy. Returns (colour, coverage)."""
    n = len(p)
    r = np.linalg.norm(p, axis=1)
    col = np.tile(CREAM, (n, 1))
    cov = (r < 0.034).astype(float)
    col = np.where((r > 0.028)[:, None], NAVY, col)
    x, y = p[:, 0], p[:, 1]
    mount = (y < 0.012 - 1.25 * np.abs(x + 0.002)) & (y > -0.020) & (r < 0.028)
    cap = mount & (y > -0.004)
    sun = np.hypot(x - 0.012, y - 0.012) < 0.0065
    col = np.where(sun[:, None], np.array([0.99, 0.74, 0.16]), col)
    col = np.where(mount[:, None], np.asarray(team) * 0.85, col)
    col = np.where(cap[:, None], np.array([0.97, 0.97, 0.95]), col)
    ground = (y <= -0.020) & (r < 0.028)
    col = np.where(ground[:, None], np.asarray(team) * 0.6, col)
    return col, cov


def paint_snowday(X, N, b, st, team):
    n = len(X)
    team = np.asarray(team)
    q = quilting(X, b, st)
    p, amp = puff(X, b, st)
    hem = jacket_hem(X, b, st)
    col = np.tile(team, (n, 1)) * (1 + 0.025 * value_noise(X, 0.01, 12))[:, None]
    sm = np.full(n, 0.56)
    me = np.zeros(n)
    quilted = amp > 0.004
    col = np.where(quilted[:, None], col * (0.64 + 0.36 * sstep(p, 0.0, 0.35))[:, None], col)
    body = q["w_arm"] < 0.5
    # The hem's rib band and the collar: navy.
    rib = (X[:, 2] >= hem - 0.002) & (X[:, 2] < hem + 0.044) & body
    rib |= (q["w_arm"] > 0.5) & (q["u"] > st["wrist_u"] - 0.17)
    collar = X[:, 2] > b.B["Neck"].head[2] + 0.02
    col = np.where((rib | collar)[:, None], NAVY * 1.2, col)
    sm = np.where(rib, 0.2, sm)
    # The zip: navy tape, silver teeth.
    front = X[:, 1] < b.hips[1] - 0.03
    jacket = body & (X[:, 2] > hem - 0.002)
    zip_ = (np.abs(X[:, 0]) < 0.0045) & front & jacket
    teeth = zip_ & (np.abs(X[:, 0]) < 0.0022) & (np.sin(X[:, 2] / 0.0016) > 0)
    col = np.where(zip_[:, None], NAVY, col)
    col = np.where(teeth[:, None], np.array([0.75, 0.76, 0.78]), col)
    me = np.where(teeth, 1.0, me)
    sm = np.where(teeth, 0.7, sm)
    # The chest pocket's zip and its pull.
    d = pocket_distance(X, b)
    pz = d < 0.0040
    col = np.where(pz[:, None], NAVY, col)
    tab = (np.abs(X[:, 0] - 0.152) < 0.0065) & (X[:, 2] < 1.388) & (X[:, 2] > 1.388 - 0.026) & (X[:, 1] < b.hips[1] - 0.04)
    col = np.where(tab[:, None], CREAM, col)
    sm = np.where(tab, 0.3, sm)
    # The sleeve patch, on top of the left upper arm (the outside, once the arm hangs).
    u, s_ = arm_coords(X, b)
    J = b.joints("Left", "arm")
    left = (X[:, 0] > 0.18) & (q["w_arm"] > 0.5)
    if left.any():
        Q = X[left]
        _, A, _ = wear.chain_point(Q, J)
        rel = Q - A
        top = rel[:, 2] > 0.02
        pc = np.stack([s_[left] - 0.115, rel[:, 1]], 1)
        pcol, pcov = patch_icon(pc, team)
        pcov = pcov * top
        sub_ = col[left]
        col[left] = np.where((pcov > 0.5)[:, None], pcol, sub_)
    # Trousers: navy, darker knee patches, wet and dirty low down, a dusting of snow.
    legs = X[:, 2] < hem - 0.002
    col = np.where(legs[:, None], NAVY * 1.1 * (1 + 0.04 * value_noise(X, 0.008, 13))[:, None], col)
    sm = np.where(legs, 0.34, sm)
    wet = legs * (1 - sstep(X[:, 2], 0.16, 0.30 + 0.03 * value_noise(X, 0.05, 14)))
    col = col * (1 - 0.26 * wet)[:, None]
    sm = sm + (0.55 - sm) * wet
    return np.clip(col, 0, 1), sm, me


# ------------------------------------------------------------------ the head's frame

def head_frame(hr, bones, W):
    names = [b.name for b in bones]
    by = {b.name: b for b in bones}
    P = hr.P[:mh.NB]
    wh = W[:mh.NB, names.index("Head")]
    wn = W[:mh.NB, names.index("Neck")]
    Hp = P[wh > 0.5]
    e = face.eye_frames(hr)
    eye = 0.5 * (e["l"].centre + e["r"].centre)
    men = P[human.landmarks().menton]
    top, back, front = Hp[:, 2].max(), Hp[:, 1].max(), Hp[:, 1].min()
    c = np.array([0.0, 0.5 * (front + back) + 0.012, 0.5 * (top + men[2]) + 0.01])
    neck = by["Neck"].head
    near = P[((wh + wn) > 0.4) & (P[:, 2] > neck[2] - 0.02)]
    return SimpleNamespace(c=c, eye=eye, eye_l=e["l"].centre, men=men, top=top, back=back, front=front,
                           half_w=float(np.abs(Hp[:, 0]).max()), neck=neck, Hp=Hp, near=near)


class RadiusMap:
    """A closed surface seen from a centre: its radius per direction (binned by azimuth and elevation, the largest
    radius in each bin, holes filled, blurred), looked up bilinearly. Azimuth 0 = the front (-y), + toward +x."""

    def __init__(self, P, c, n_az=96, n_el=48, blur=2):
        self.c = np.asarray(c, dtype=np.float64)
        self.n_az, self.n_el = n_az, n_el
        rel = np.asarray(P, dtype=np.float64) - self.c
        az, el, r = self.angles(rel)
        ia = np.floor((az + math.pi) / TAU * n_az).astype(int) % n_az
        ie = np.clip(np.floor((el + math.pi / 2) / math.pi * n_el).astype(int), 0, n_el - 1)
        R = np.full((n_az, n_el), np.nan)
        np.fmax.at(R, (ia, ie), r)
        for _ in range(400):
            miss = np.isnan(R)
            if not miss.any():
                break
            acc = np.zeros_like(R)
            cnt = np.zeros_like(R)
            for S in self._neighbours(R):
                ok = ~np.isnan(S)
                acc += np.where(ok, S, 0.0)
                cnt += ok
            R = np.where(miss & (cnt > 0), acc / np.maximum(cnt, 1), R)
        for _ in range(blur):
            R = (2 * R + sum(self._neighbours(R))) / 6.0
        self.R = R

    @staticmethod
    def _neighbours(R):
        up = np.concatenate([R[:, :1], R[:, :-1]], 1)
        down = np.concatenate([R[:, 1:], R[:, -1:]], 1)
        return [np.roll(R, 1, 0), np.roll(R, -1, 0), up, down]

    @staticmethod
    def angles(rel):
        r = norm(rel)
        az = np.arctan2(rel[:, 0], -rel[:, 1])
        el = np.arcsin(np.clip(rel[:, 2] / np.maximum(r, 1e-12), -1, 1))
        return az, el, r

    def __call__(self, rel):
        az, el, _ = self.angles(rel)
        fa = (az + math.pi) / TAU * self.n_az - 0.5
        fe = np.clip((el + math.pi / 2) / math.pi * self.n_el - 0.5, 0, self.n_el - 1)
        a0 = np.floor(fa).astype(int)
        ta = fa - a0
        a0 %= self.n_az
        a1 = (a0 + 1) % self.n_az
        e0 = np.floor(fe).astype(int)
        e1 = np.minimum(e0 + 1, self.n_el - 1)
        te = fe - e0
        R = self.R
        return ((1 - ta) * ((1 - te) * R[a0, e0] + te * R[a0, e1]) + ta * ((1 - te) * R[a1, e0] + te * R[a1, e1]))


def blurred(rm, times):
    out = RadiusMap.__new__(RadiusMap)
    out.__dict__.update(rm.__dict__)
    R = rm.R
    for _ in range(times):
        R = (2 * R + sum(RadiusMap._neighbours(R))) / 6.0
    out.R = R
    return out


def superellipsoid(P, c, radii, e=2.5):
    """A rounded box-ish ellipsoid (exponent e: 2 = ellipsoid); its distance is approximate."""
    q = np.abs((P - c) / np.asarray(radii))
    k = (q ** e).sum(1) ** (1.0 / e)
    return (k - 1) * min(radii)


def sd_cylinder(P, a, b, r):
    """A capped cylinder from a to b."""
    ab = np.asarray(b, dtype=np.float64) - a
    L = float(np.linalg.norm(ab))
    u = ab / L
    rel = P - a
    h = rel @ u
    rad = norm(rel - h[:, None] * u)
    dx, dy = rad - r, np.abs(h - L / 2) - L / 2
    return np.minimum(np.maximum(dx, dy), 0) + np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))


def sd_capped_cone(P, a, b, ra, rb):
    """A cone from a (radius ra) to b (radius rb) with flat ends (Inigo Quilez's exact capped cone)."""
    a = np.asarray(a, dtype=np.float64)
    ba = np.asarray(b, dtype=np.float64) - a
    rba = rb - ra
    baba = float(ba @ ba)
    pa = P - a
    papa = (pa * pa).sum(1)
    paba = (pa @ ba) / baba
    x = np.sqrt(np.maximum(papa - paba * paba * baba, 0.0))
    cax = np.maximum(0.0, x - np.where(paba < 0.5, ra, rb))
    cay = np.abs(paba - 0.5) - 0.5
    k = rba * rba + baba
    f = np.clip((rba * (x - ra) + paba * baba) / k, 0.0, 1.0)
    cbx = x - ra - f * rba
    cby = paba - f
    sgn = np.where((cbx < 0) & (cay < 0), -1.0, 1.0)
    return sgn * np.sqrt(np.minimum(cax * cax + cay * cay * baba, cbx * cbx + cby * cby * baba))


def torus(P, c, axis, R, r):
    a = unit(np.asarray(axis, dtype=np.float64))
    rel = P - c
    h = rel @ a
    rho = norm(rel - h[:, None] * a)
    return np.hypot(rho - R, h) - r


# ------------------------------------------------------------------ parts made from fields

class Part:
    """A field-made part: field(P) < 0 inside; bounds(); paint(X, N, team) -> colour, smoothness, metallic, height;
    weights(V) -> {bone: weights}. step: the meshing grid; faces: about how many to keep."""
    step = 0.0025
    faces = 6000
    smooth = 3

    def height(self, X):
        return np.zeros(len(X))


class Helmet(Part):
    faces = 9000

    def __init__(self, H, st):
        g = st["head_scale"]
        self.H = H
        self.c = H.c + v3(0, 0.010, 0.016)
        self.radii = (np.array([H.half_w + 0.040, (H.back - H.front) / 2 + 0.046, (H.top - H.men[2]) / 2 + 0.042])
                      * g)
        self.zv = H.eye[2] - 0.004
        self.hv = 0.043 * g
        self.az0 = math.radians(64)
        self.bottom = (H.men[2] - 0.045, H.men[2] - 0.012)       # front, back
        # Visor hinges: short discs on each side, just behind the visor's ends.
        self.hubs = []
        for sx in (1, -1):
            y, z = self.c[1] - self.radii[1] * 0.36, self.zv + 0.004
            lo, hi = 0.0, self.radii[0] * 1.3
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                if superellipsoid(np.array([[sx * mid, y, z]]), self.c, self.radii, 2.4)[0] < 0:
                    lo = mid
                else:
                    hi = mid
            self.hubs.append((v3(sx * (hi - 0.006), y, z), v3(sx * (hi + 0.005), y, z)))

    def bottom_z(self, P):
        t = sstep(P[:, 1], self.H.front, self.H.back)
        return self.bottom[0] * (1 - t) + self.bottom[1] * t

    def visor(self, P):
        rel = P - self.c
        az = np.arctan2(rel[:, 0], -rel[:, 1])
        dz = (P[:, 2] - self.zv) / self.hv
        # Slightly taller in the middle, a curve that dips at the sides.
        dz = dz + 0.18 * (az / self.az0) ** 2
        return ((np.abs(az) / self.az0) ** 6 + np.abs(dz) ** 6) ** (1 / 6)

    def field(self, P):
        d = superellipsoid(P, self.c, self.radii, 2.4)
        chin = sd_ellipsoid(P, v3(0, self.H.front + 0.010, self.H.men[2] + 0.020), (0.080, 0.070, 0.062))
        d = smin(d, chin, 0.04)
        d = smax(d, self.bottom_z(P) - P[:, 2], 0.03)
        m = self.visor(P)
        d = d - 0.0045 * sstep(1.0 - m, 0.0, 0.05) - 0.003 * sstep(1.09 - m, 0, 0.03) * sstep(m, 0.97, 1.0)
        for a, b in self.hubs:
            d = smin(d, sd_cylinder(P, a, b, 0.019) - 0.002, 0.003)
        return d

    def bounds(self):
        lo = self.c - self.radii - 0.03
        hi = self.c + self.radii + 0.03
        lo[1] = min(lo[1], self.H.front - 0.10)
        lo[2] = min(lo[2], self.H.men[2] - 0.10)
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(np.asarray(team), (n, 1))
        sm = np.full(n, 0.86)
        me = np.zeros(n)
        m = self.visor(X)
        rel = X - self.c
        # A white stripe over the top, front to back, with dark pinstripes.
        over = (X[:, 2] > self.zv + self.hv + 0.012) | (rel[:, 1] > 0)
        ax = np.abs(X[:, 0])
        col = np.where(((ax < 0.026) & over)[:, None], WHITE, col)
        col = np.where(((ax >= 0.026) & (ax < 0.031) & over)[:, None], CHARCOAL, col)
        # The rubber edge round the bottom and the visor.
        rim = X[:, 2] < self.bottom_z(X) + 0.014
        gasket = (m >= 1.0) & (m < 1.09)
        col = np.where((rim | gasket)[:, None], CHARCOAL, col)
        sm = np.where(rim | gasket, 0.35, sm)
        # Chin vents.
        cz = self.H.men[2] + 0.030
        vent = (np.abs(X[:, 0]) < 0.030) & (rel[:, 1] < 0) & (np.abs(np.sin((X[:, 2] - cz) / 0.0045)) < 0.55) \
            & (np.abs(X[:, 2] - cz) < 0.016) & (m > 1.12)
        col = np.where(vent[:, None], CHARCOAL, col)
        # The visor: smoky black, glossy.
        vis = m < 1.0
        tint = mix(np.array([0.05, 0.06, 0.09]), np.array([0.10, 0.07, 0.14]), sstep(X[:, 2], self.zv - self.hv,
                                                                                       self.zv + self.hv))
        col = np.where(vis[:, None], tint, col)
        sm = np.where(vis, 0.97, sm)
        me = np.where(vis, 0.3, me)
        # Visor hinges.
        hub = np.zeros(n, dtype=bool)
        for a, b in self.hubs:
            hub |= sd_cylinder(X, a, b, 0.019) < 0.0035
        col = np.where(hub[:, None], CHARCOAL * 1.6, col)
        sm = np.where(hub, 0.5, sm)
        return col, sm, me, np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Balaclava(Part):
    """A knit hood over the head and neck: the head's shape (as a radius map from the head's centre), smoothed,
    scaled up a little and thickened."""
    faces = 7000

    def __init__(self, H, st):
        self.H = H
        self.s = st["head_scale"]
        self.rm = blurred(RadiusMap(H.near, H.c, 96, 48, blur=3), 2)
        self.knit = 0.011
        self.cut = H.neck[2] + 0.010

    def outer(self, rel):
        return self.rm(rel) * self.s + self.knit

    def field(self, P):
        rel = P - self.H.c
        d = norm(rel) - self.outer(rel)
        return smax(d, self.cut - P[:, 2], 0.01)

    def bounds(self):
        return self.H.c - 0.24, self.H.c + v3(0.24, 0.24, 0.20)

    def paint(self, X, N, team):
        n = len(X)
        col = np.tile(np.array([0.86, 0.84, 0.80]), (n, 1)) * (1 + 0.05 * value_noise(X, 0.006, 4))[:, None]
        return np.clip(col, 0, 1), np.full(n, 0.06), np.zeros(n), self.height(X)

    def height(self, X):
        rel = X - self.H.c
        arc = np.arctan2(rel[:, 0], -rel[:, 1]) * np.hypot(rel[:, 0], rel[:, 1])
        rib = np.cos(TAU * arc / 0.0055)
        row = np.cos(TAU * X[:, 2] / 0.0042)
        return 0.00045 * rib + 0.00015 * row * (rib > 0)

    def weights(self, V):
        w = sstep(V[:, 2], self.H.neck[2] + 0.02, self.H.neck[2] + 0.07)
        return {"Head": w, "Neck": 1 - w}


class Goggles(Part):
    """Big ski goggles over the balaclava: a curved frame round a mirrored lens, a nose notch, a strap round the
    head."""
    step = 0.0018
    faces = 7000

    def __init__(self, H, bal, st):
        self.H, self.bal = H, bal
        self.smooth_rm = blurred(bal.rm, 6)
        rel = H.eye - H.c
        self.el = math.asin(rel[2] / np.linalg.norm(rel))
        self.az0 = math.radians(68)
        self.he = 0.36 * (1 + 0.1 * (st["head_scale"] - 1))
        self.lift = 0.020

    def angles(self, P):
        rel = P - self.H.c
        az = np.arctan2(rel[:, 0], -rel[:, 1])
        el = np.arcsin(np.clip(rel[:, 2] / np.maximum(norm(rel), 1e-9), -1, 1))
        return rel, az, el

    def band(self, P):
        rel, az, el = self.angles(P)
        dv = (el - self.el) / self.he
        notch = 0.42 * np.exp(-(az / 0.26) ** 2)
        dv = np.where(dv < 0, dv / (1 - notch), dv)
        return ((np.abs(az) / self.az0) ** 5 + np.abs(dv) ** 5) ** 0.2

    def field(self, P):
        rel, az, el = self.angles(P)
        r = norm(rel)
        inner = self.bal.rm(rel) * self.bal.s + self.bal.knit - 0.004
        front = np.maximum(self.smooth_rm(rel) * self.bal.s + self.bal.knit, inner + 0.004) + self.lift
        m = self.band(P)
        front = front - 0.0045 * sstep(0.86 - m, 0.0, 0.05)
        shell = smax(r - front, inner - r, 0.004)
        d = smax(shell, (m - 1.0) * 0.045, 0.006)
        # The strap: a band round the head at the goggles' height.
        out = self.bal.outer(rel)
        strap = smax(smax(r - (out + 0.006), (out - 0.003) - r, 0.002), np.abs(P[:, 2] - self.H.eye[2]) - 0.020,
                     0.003)
        return smin(d, strap, 0.006)

    def bounds(self):
        return self.H.c - 0.25, self.H.c + v3(0.25, 0.25, 0.12)

    def paint(self, X, N, team):
        n = len(X)
        m = self.band(X)
        rel, az, el = self.angles(X)
        col = np.tile(np.asarray(team), (n, 1))
        sm = np.full(n, 0.80)
        me = np.zeros(n)
        lens = m < 0.86
        t = sstep((el - self.el) / self.he, -0.9, 0.9)
        irid = mix(mix(np.array([0.16, 0.34, 0.95]), np.array([0.90, 0.22, 0.60]), sstep(t, 0.0, 0.55)),
                   np.array([1.0, 0.72, 0.18]), sstep(t, 0.45, 1.0))
        col = np.where(lens[:, None], irid, col)
        sm = np.where(lens, 0.96, sm)
        me = np.where(lens, 1.0, me)
        strap = m > 1.04
        stripe = np.sin(az * 9) > 0.55
        col = np.where(strap[:, None], np.where(stripe[:, None], WHITE, BLACK), col)
        sm = np.where(strap, 0.3, sm)
        return col, sm, me, np.zeros(n)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class Beanie(Part):
    """A rib-knit bobble hat over the balaclava: a folded cuff above the goggles, a pompom on top."""
    faces = 7000

    def __init__(self, H, bal, st):
        self.H, self.bal = H, bal
        self.front_z = H.eye[2] + 0.052
        self.back_z = H.eye[2] - 0.010
        top = H.c + v3(0, 0.012, 1.0)
        rel = top - H.c
        rt = float(bal.outer(rel[None])[0])
        self.pom = H.c + v3(0, 0.012, rt + 0.050)
        self.pom_r = 0.052

    def edge_z(self, P):
        rel = P - self.H.c
        az = np.arctan2(rel[:, 0], -rel[:, 1])
        t = 0.5 * (1 + np.cos(az))
        return self.back_z * (1 - t) + self.front_z * t

    def field(self, P):
        rel = P - self.H.c
        r = norm(rel)
        out = self.bal.outer(rel)
        above = P[:, 2] - self.edge_z(P)
        cuff = 1 - sstep(above, 0.040, 0.048)
        _, el, _ = RadiusMap.angles(rel)
        crown = 0.016 * sstep(el, 0.7, 1.45)
        thick = 0.009 + 0.009 * cuff + crown
        d = smax(r - (out + thick), (out - 0.004) - r, 0.003)
        d = smax(d, -above, 0.004)
        pom = norm(P - self.pom) - self.pom_r - 0.005 * value_noise(P, 0.012, 9)
        return smin(d, pom, 0.012)

    def bounds(self):
        return self.H.c - 0.26, self.H.c + v3(0.26, 0.26, 0.40)

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        pom = norm(X - self.pom) < self.pom_r + 0.012
        col = np.tile(team * 0.92, (n, 1)) * (1 + 0.05 * value_noise(X, 0.006, 5))[:, None]
        col = np.where(pom[:, None], CREAM * (1 + 0.06 * value_noise(X, 0.003, 6))[:, None], col)
        return np.clip(col, 0, 1), np.full(n, 0.05), np.zeros(n), self.height(X)

    def height(self, X):
        rel = X - self.H.c
        arc = np.arctan2(rel[:, 0], -rel[:, 1]) * np.hypot(rel[:, 0], rel[:, 1])
        h = 0.0006 * np.cos(TAU * arc / 0.007)
        pom = norm(X - self.pom) < self.pom_r + 0.012
        return np.where(pom, 0.0008 * value_noise(X, 0.0022, 12), h)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


class MascotHead(Part):
    """A big foam costume head: a pear-ish dome, felt eyes with pupils and brows, a round nose, a wide open smile and
    a felt tuft on top."""
    faces = 12000
    step = 0.003

    def __init__(self, H, st):
        self.H = H
        self.c = H.c + v3(0, 0.010, 0.012)
        self.radii = np.array([0.205, 0.192, 0.205])
        self.base_z = H.neck[2] - 0.005
        # Features sit on the dome's surface; find it along each feature's direction.
        self.eye_c, self.pupil_c, self.brow = {}, {}, {}
        for sx in (1, -1):
            self.eye_c[sx] = self.on_dome(sx * 0.29, 0.20, 0.0)
            self.pupil_c[sx] = self.on_dome(sx * 0.28, 0.165, 0.011)
            self.brow[sx] = (self.on_dome(sx * 0.14, 0.47, 0.004), self.on_dome(sx * 0.42, 0.45, 0.004))
        self.nose = self.on_dome(0.0, -0.02, 0.012)
        self.mouth = self.on_dome(0.0, -0.27, 0.0)
        self.tuft = [self.on_dome(a, 1.25, 0.0) for a in (-0.5, 0.0, 0.5)]

    def dome(self, P):
        rel = P - self.c
        k = 1 + 0.10 * np.clip(-rel[:, 2] / self.radii[2], 0, 1)
        q = rel / np.stack([self.radii[0] * k, self.radii[1] * k, np.full(len(P), self.radii[2])], 1)
        return (norm(q) - 1) * self.radii.min()

    def on_dome(self, az, el, out):
        d = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
        lo, hi = 0.05, 0.40
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if self.dome((self.c + d * mid)[None])[0] < 0:
                lo = mid
            else:
                hi = mid
        return self.c + d * (hi + out), d

    def _flat(self, P, at, radii, depth):
        c, n = at
        R = np.stack([unit(np.cross([0, 0, 1.0], n)), unit(np.cross(n, unit(np.cross([0, 0, 1.0], n)))), n], 1)
        return sd_ellipsoid(P, c, (radii[0], radii[1], depth), R)

    def features(self, P):
        f = {}
        f["eye"] = np.minimum(*(self._flat(P, self.eye_c[s], (0.050, 0.066), 0.016) for s in (1, -1)))
        f["pupil"] = np.minimum(*(self._flat(P, self.pupil_c[s], (0.027, 0.034), 0.012) for s in (1, -1)))
        brows = []
        for s in (1, -1):
            (a, _), (b, _) = self.brow[s]
            brows.append(sd_capsule(P, a, b, 0.010))
        f["brow"] = np.minimum(*brows)
        f["nose"] = sd_ellipsoid(P, self.nose[0], (0.034, 0.026, 0.026))
        c, n = self.mouth
        # A wide smile: an ellipsoid cut by a curve that rises toward the corners.
        top = c[2] + 0.010 + 0.8 * (P[:, 0] - c[0]) ** 2
        f["mouth"] = smax(sd_ellipsoid(P, c + v3(0, 0.022, -0.006), (0.112, 0.05, 0.050)), P[:, 2] - top, 0.008)
        tufts = []
        for (p, n) in self.tuft:
            tufts.append(sd_capsule(P, p - n * 0.01, p + n * 0.050 + v3(0, 0.02, 0.02), 0.020, 0.004))
        f["tuft"] = np.minimum.reduce(tufts)
        return f

    def field(self, P):
        d = self.dome(P)
        d = smax(d, self.base_z - P[:, 2], 0.04)
        f = self.features(P)
        d = smax(d, -f["mouth"], 0.008)
        for k, kk in (("eye", 0.006), ("pupil", 0.002), ("brow", 0.004), ("nose", 0.01), ("tuft", 0.012)):
            d = smin(d, f[k], kk)
        return d

    def bounds(self):
        lo = self.c - self.radii * 1.12 - 0.03
        hi = self.c + self.radii * 1.12 + 0.03
        hi[2] += 0.06
        lo[1] -= 0.04
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        f = self.features(X)
        col = np.tile(team, (n, 1)) * (1 + 0.05 * value_noise(X, 0.004, 13))[:, None]
        sm = np.full(n, 0.10)
        me = np.zeros(n)
        # Cheeks.
        for s in (1, -1):
            c, _ = self.on_dome(s * 0.58, -0.10, 0.0)
            w = np.exp(-(norm(X - c) / 0.040) ** 2) * 0.55
            col = mix(col, np.array([0.98, 0.50, 0.56]), w)
        inside = (self.dome(X) < -0.003) & (X[:, 2] > self.base_z + 0.02) & (X[:, 1] < self.c[1])
        mouth = (f["mouth"] < 0.002) | inside
        tongue = mouth & (X[:, 2] < self.mouth[0][2] - 0.030) & (np.abs(X[:, 0]) < 0.050)
        col = np.where(mouth[:, None], np.array([0.22, 0.04, 0.07]), col)
        col = np.where(tongue[:, None], np.array([0.94, 0.42, 0.48]), col)
        eye = f["eye"] < 0.0015
        col = np.where(eye[:, None], np.array([0.97, 0.97, 0.95]), col)
        pupil = f["pupil"] < 0.0012
        col = np.where(pupil[:, None], BLACK, col)
        sm = np.where(pupil, 0.75, sm)
        for s in (1, -1):
            hl = self.pupil_c[s][0] + v3(-0.009 * s + 0.006, -0.004, 0.012)
            spot = pupil & (norm(X - hl) < 0.0075)
            col = np.where(spot[:, None], WHITE, col)
        brow = f["brow"] < 0.0015
        col = np.where(brow[:, None], np.array([0.10, 0.08, 0.09]), col)
        nose = f["nose"] < 0.0015
        col = np.where(nose[:, None], np.array([0.16, 0.07, 0.09]), col)
        sm = np.where(nose, 0.65, sm)
        tuft = f["tuft"] < 0.002
        col = np.where(tuft[:, None], team * 0.75, col)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        return 0.0004 * value_noise(X, 0.0025, 14)

    def weights(self, V):
        return {"Head": np.ones(len(V))}


# ---- hands and feet

def _finger_chain(by, side, label):
    return [by[f"{side}{label}{p}"] for p in ("Proximal", "Intermediate", "Distal")]


def _chain_dist(P, pts):
    d = np.full(len(P), np.inf)
    for a, b in zip(pts[:-1], pts[1:]):
        d = np.minimum(d, sd_capsule(P, a, b, 0.0))
    return d


class Glove(Part):
    """A glove, mitten or cartoon glove over one hand, with a cuff over the suit's sleeve."""
    step = 0.0018
    faces = 6000

    def __init__(self, hr, bones, W, side, st, cuff_r):
        by = {b.name: b for b in bones}
        names = [b.name for b in bones]
        self.side, self.kind, self.fat = side, st["glove"], st["glove_fat"]
        self.flen = st.get("finger_len", 1.0)
        P = hr.P[:mh.NB]
        self.bones = by
        hand, lower = by[f"{side}Hand"], by[f"{side}LowerArm"]
        self.wrist = hand.head
        self.fore = unit(hand.head - lower.head)
        knu = {f: by[f"{side}{f}Proximal"].head for f in ("Index", "Middle", "Ring", "Little")}
        xa = unit(knu["Middle"] - self.wrist)
        ya = unit(knu["Index"] - knu["Little"])
        ya = unit(ya - (ya @ xa) * xa)
        za = np.cross(xa, ya)
        if za[2] < 0:
            za = -za
        ya = np.cross(za, xa)
        self.R = np.stack([xa, ya, za], 1)
        self.index_sign = float(np.sign((knu["Index"] - knu["Little"]) @ ya))
        # The palm box from the hand's own vertices.
        wh = W[:mh.NB, names.index(f"{side}Hand")]
        Q = (P[wh > 0.5] - self.wrist) @ self.R
        lo, hi = np.percentile(Q, 2, axis=0), np.percentile(Q, 98, axis=0)
        lo[0] = max(lo[0], -0.01)
        self.palm_c = self.wrist + self.R @ ((lo + hi) / 2)
        self.palm_h = (hi - lo) / 2
        self.fingers = {}
        for label in ("Thumb", "Index", "Middle", "Ring", "Little"):
            ch = _finger_chain(by, side, label)
            pts = [ch[0].head] + [b.tail for b in ch]
            ids = [names.index(b.name) for b in ch]
            wf = W[:mh.NB, ids].sum(1)
            F = P[wf > 0.5]
            r = float(np.percentile(_chain_dist(F, pts), 85)) if len(F) else 0.009
            self.fingers[label] = (pts, max(r, 0.007))
        self.cuff_r = cuff_r
        self.cuff_len = {"glove": 0.075, "mitten": 0.070, "cartoon": 0.060}[self.kind]

    def finger_field(self, P, label, fat, spread=0.0):
        pts, r = self.fingers[label]
        pts = [np.asarray(p) for p in pts]
        if spread:
            base = pts[0]
            ax = self.R[:, 2]
            rot = _axis_rot(ax, spread)
            pts = [base + rot @ (p - base) for p in pts]
        # Shorter, stubbier fingers (each joint pulled toward the knuckle).
        base = pts[0]
        pts = [base + (p - base) * self.flen for p in pts]
        return _chain_dist(P, pts) - r * fat

    def field(self, P):
        fat = self.fat
        R = self.R
        if self.kind == "glove":
            palm = sd_box(P, self.palm_c, self.palm_h + 0.0045 * fat, R=R, rounding=0.012)
            d = palm
            for label in ("Index", "Middle", "Ring", "Little"):
                d = smin(d, self.finger_field(P, label, fat), 0.006)
            d = smin(d, self.finger_field(P, "Thumb", fat * 1.05), 0.006)
            pts, _ = self.fingers["Middle"]
            guard_c = pts[0] + R[:, 2] * (self.palm_h[2] + 0.008) - R[:, 0] * 0.004
            guard = sd_ellipsoid(P, guard_c, (0.016, self.palm_h[1] + 0.010, 0.011), R)
            d = smin(d, guard, 0.005)
        elif self.kind == "mitten":
            palm = sd_box(P, self.palm_c, self.palm_h + 0.007 * fat, R=R, rounding=0.016)
            mitt = None
            for label in ("Index", "Middle", "Ring", "Little"):
                f = self.finger_field(P, label, fat)
                mitt = f if mitt is None else smin(mitt, f, 0.030)
            d = smin(palm, mitt, 0.02)
            d = smin(d, self.finger_field(P, "Thumb", fat), 0.006)
        else:
            palm = sd_box(P, self.palm_c, self.palm_h * np.array([1.0, 1.0, 1.0]) + 0.010 * fat, R=R,
                          rounding=0.022)
            d = palm
            sp = {"Index": 7.0, "Middle": 0.0, "Ring": -7.0}
            for label in ("Index", "Middle", "Ring"):
                d = smin(d, self.finger_field(P, label, fat, spread=sp[label] * self.index_sign), 0.006)
            d = smin(d, self.finger_field(P, "Thumb", fat * 0.95), 0.008)
        # The cuff over the sleeve.
        a = self.wrist + self.fore * 0.012
        b = self.wrist - self.fore * self.cuff_len
        if self.kind == "cartoon":
            cuff = sd_capsule(P, a, b + self.fore * 0.02, self.cuff_r * 0.92, self.cuff_r * 1.08)
            roll = torus(P, b + self.fore * 0.018, self.fore, self.cuff_r * 1.05, 0.016)
            cuff = smin(cuff, roll, 0.01)
        elif self.kind == "mitten":
            cuff = sd_capsule(P, a, b, self.cuff_r * 0.95, self.cuff_r * 1.12)
        else:
            cuff = sd_capsule(P, a, b, self.cuff_r * 0.93, self.cuff_r * 1.06)
        return smin(d, cuff, 0.012)

    def bounds(self):
        pts = [self.wrist - self.fore * (self.cuff_len + 0.06)]
        for p, _ in self.fingers.values():
            pts += list(p)
        pts = np.array(pts)
        r = self.cuff_r * 1.15 + 0.045
        lo = np.minimum(pts.min(0) - 0.07, np.minimum(self.wrist, self.wrist - self.fore * self.cuff_len) - r)
        hi = np.maximum(pts.max(0) + 0.07, np.maximum(self.wrist, self.wrist - self.fore * self.cuff_len) + r)
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        along = (X - self.wrist) @ self.fore
        if self.kind == "glove":
            col = np.tile(CHARCOAL, (n, 1))
            sm = np.full(n, 0.45)
            pts, _ = self.fingers["Middle"]
            guard_c = pts[0] + self.R[:, 2] * (self.palm_h[2] + 0.008)
            rel = (X - guard_c) @ self.R
            guard = (np.abs(rel[:, 0]) < 0.020) & (np.abs(rel[:, 1]) < self.palm_h[1] + 0.012) & (rel[:, 2] > -0.004)
            col = np.where(guard[:, None], team, col)
            sm = np.where(guard, 0.75, sm)
            strap = (along < -0.020) & (along > -0.045)
            col = np.where(strap[:, None], team, col)
        elif self.kind == "mitten":
            col = np.tile(team, (n, 1))
            sm = np.full(n, 0.5)
            cuff = along < -(self.cuff_len - 0.022)
            col = np.where(cuff[:, None], CREAM, col)
            sm = np.where(cuff, 0.06, sm)
            rel = (X - self.wrist) @ self.R
            seam = np.abs(np.sin(math.pi * rel[:, 0] / 0.045)) ** 0.6
            col = np.where(cuff[:, None], col, col * (0.7 + 0.3 * seam)[:, None])
        else:
            col = np.tile(np.array([0.96, 0.96, 0.94]), (n, 1)) * (1 + 0.03 * value_noise(X, 0.004, 15))[:, None]
            sm = np.full(n, 0.12)
        return np.clip(col, 0, 1), sm, np.zeros(n), self.height(X)

    def height(self, X):
        if self.kind == "mitten":
            along = (X - self.wrist) @ self.fore
            arc = np.arctan2(X @ self.R[:, 2], X @ self.R[:, 1]) * 0.04
            return np.where(along < -(self.cuff_len - 0.022), 0.0005 * np.cos(TAU * arc / 0.006), 0.0)
        return np.zeros(len(X))

    def weights(self, V):
        segs = [(f"{self.side}Hand", self.wrist, self.wrist + self.R[:, 0] * 0.085),
                (f"{self.side}LowerArm", self.wrist - self.fore * 0.25, self.wrist - self.fore * 0.01)]
        for label in ("Thumb", "Index", "Middle", "Ring", "Little"):
            ch = _finger_chain(self.bones, self.side, label)
            for b in ch:
                segs.append((b.name, b.head, b.tail))
        return segment_weights(V, segs, 0.006)


def _axis_rot(axis, degrees):
    a = unit(np.asarray(axis, dtype=np.float64))
    t = math.radians(degrees)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def segment_weights(V, segs, falloff):
    """Weights from the nearest bone segments: each point's two nearest, blended by distance."""
    D = np.stack([sd_capsule(V, a, b, 0.0) for _, a, b in segs], 1)
    order = np.argsort(D, 1)
    out = {}
    d0 = D[np.arange(len(V)), order[:, 0]]
    d1 = D[np.arange(len(V)), order[:, 1]]
    w1 = np.exp(-(d1 - d0) / falloff)
    w0 = 1.0 / (1 + w1)
    w1 = w1 / (1 + w1)
    for j, (name, _, _) in enumerate(segs):
        w = np.where(order[:, 0] == j, w0, 0.0) + np.where(order[:, 1] == j, w1, 0.0)
        if w.any():
            out[name] = out.get(name, 0.0) + w
    return out


class Boot(Part):
    """Footwear over one foot: a stunt boot (high shaft, straps, buckles), a puffy snow boot, or a big foam shoe."""
    step = 0.0028
    faces = 7000

    def __init__(self, hr, bones, W, side, st, shaft_r, top_z, end_r=None):
        by = {b.name: b for b in bones}
        names = [b.name for b in bones]
        self.side, self.kind = side, st["boot"]
        sx = 1 if side == "Left" else -1
        P = hr.P[:mh.NB]
        wf = W[:mh.NB, names.index(f"{side}Foot")] + W[:mh.NB, names.index(f"{side}Toes")]
        F = P[(wf > 0.5) & (P[:, 0] * sx > 0)]
        self.F = F
        self.bones = by
        self.ankle = by[f"{side}Foot"].head
        self.ball = by[f"{side}Toes"].head
        self.lower = by[f"{side}LowerLeg"]
        self.x0, self.x1 = F[:, 0].min(), F[:, 0].max()
        self.toe_y, self.heel_y = F[:, 1].min(), F[:, 1].max()
        self.zb = F[:, 2].min()
        self.xc = 0.5 * (self.x0 + self.x1)
        self.w = self.x1 - self.x0
        self.shaft_r, self.top_z = shaft_r, top_z
        self.end_r = shaft_r if end_r is None else end_r
        self.inside = bool(st.get("boot_inside"))
        lh, lt = self.lower.head, self.lower.tail
        self.a = self.ankle + v3(0, 0.004, -0.02)
        self.top = lh + (lt - lh) * ((lh[2] - top_z) / (lh[2] - lt[2]))
        self.straps = [self.a + (self.top - self.a) * z for z in (0.40, 0.75)]
        self.buckles = [c + v3(sx * (shaft_r * 0.97 + 0.012), -0.004, 0) for c in self.straps]
        big = {"boot": 1.12, "snowboot": 1.18, "foamshoe": 1.35}[self.kind]
        self.big = big
        zs = self.zb
        hw = self.w / 2
        if self.kind == "foamshoe":
            self.heel = (v3(self.xc, self.heel_y - 0.050, zs + 0.048), (hw + 0.022, 0.068, 0.062))
            self.toe = (v3(self.xc + 0.008 * sx, self.toe_y + 0.035, zs + 0.040), (hw * 1.25 + 0.030, 0.105, 0.064))
            self.sole_t = 0.030
        else:
            self.heel = (v3(self.xc, self.heel_y - 0.045, zs + 0.045), ((hw + 0.014) * big, 0.060 * big, 0.060 * big))
            self.toe = (v3(self.xc + 0.004 * sx, self.toe_y + 0.052, zs + 0.028), ((hw + 0.015) * big, 0.066 * big,
                                                                                     0.042 * big))
            self.sole_t = 0.022 if self.kind == "boot" else 0.026

    def upper(self, P):
        (hc, hr), (tc, tr) = self.heel, self.toe
        d = sd_ellipsoid(P, hc, hr)
        d = smin(d, sd_ellipsoid(P, tc, tr), 0.05)
        mid_a = hc + v3(0, -0.01, 0.012)
        mid_b = tc + v3(0, 0.03, 0.012)
        d = smin(d, sd_capsule(P, mid_a, mid_b, 0.046 * self.big), 0.03)
        if self.kind == "foamshoe":
            collar = sd_capsule(P, self.ankle + v3(0, 0.004, -0.03), self.ankle + v3(0, 0.006, 0.050),
                                self.end_r + 0.010)
            d = smin(d, collar, 0.03)
        else:
            a, top = self.a, self.top
            if self.inside:
                # Under the trousers: a plain shaft just over the leg; only the foot shows.
                r_a, r_t = self.end_r, self.shaft_r
            else:
                r_a = max(self.end_r + 0.008, 0.052)
                r_t = self.shaft_r + 0.010
            if self.inside:
                shaft = sd_capsule(P, a, top, r_a, r_t)
            else:
                # A flat top, like a real boot's opening, with the suit going in (a round cap reads as a bulb).
                shaft = sd_capped_cone(P, a, top, r_a, r_t)
            if self.kind == "boot":
                ax = unit(top - a)
                for k, z in enumerate((0.40, 0.75)):
                    c = a + (top - a) * z
                    rel = P - c
                    h = rel @ ax
                    rho = norm(rel - h[:, None] * ax)
                    band = smax(rho - (r_a + (r_t - r_a) * z + 0.0028), np.abs(h) - 0.009, 0.0015)
                    d = smin(d, band, 0.002)
            d = smin(d, shaft, 0.03)
        return d

    def sole(self, P):
        Q = P.copy()
        Q[:, 2] = self.zb + 0.02
        d_xy = self.upper(Q) - 0.006
        zc = (self.zb + 0.004) / 2
        h = (self.zb + 0.004) / 2 + (0.0 if self.kind != "foamshoe" else 0.006)
        return smax(d_xy, np.abs(P[:, 2] - zc) - h, 0.006)

    def field(self, P):
        d = smin(self.upper(P), self.sole(P), 0.01)
        if self.kind == "boot":
            for bk in self.buckles:
                d = smin(d, sd_box(P, bk, np.array([0.006, 0.013, 0.010]), rounding=0.003), 0.002)
        return smax(d, -P[:, 2], 0.002)

    def bounds(self):
        lo = np.array([self.x0 - 0.08, self.toe_y - 0.08, -0.01])
        hi = np.array([self.x1 + 0.08, self.heel_y + 0.08, max(self.top_z, self.ankle[2]) + 0.06])
        r = max(self.shaft_r, self.end_r) + 0.07
        for c in (self.ankle, self.top):
            lo = np.minimum(lo, c - r)
            hi = np.maximum(hi, c + r)
        lo[2] = -0.01
        return lo, hi

    def paint(self, X, N, team):
        n = len(X)
        team = np.asarray(team)
        sole = X[:, 2] < self.zb + 0.006
        if self.kind == "boot":
            col = np.tile(BLACK * 1.3, (n, 1))
            sm = np.full(n, 0.55)
            me = np.zeros(n)
            top = X[:, 2] > self.top_z - 0.022
            col = np.where(top[:, None], team, col)
            ax = unit(self.top - self.a)
            opening = ((X - self.top) @ ax > -0.004) & (N @ ax > 0.7)
            col = np.where(opening[:, None], BLACK * 0.6, col)
            sm = np.where(opening, 0.2, sm)
            ring = np.zeros(n, dtype=bool)
            for c in self.straps:
                ring |= (np.abs(X[:, 2] - c[2]) < 0.011) & (X[:, 2] > self.ankle[2])
            col = np.where(ring[:, None], CHARCOAL * 1.4, col)
            bk = np.zeros(n, dtype=bool)
            for c in self.buckles:
                bk |= sd_box(X, c, np.array([0.006, 0.013, 0.010]), rounding=0.003) < 0.0015
            col = np.where(bk[:, None], np.array([0.75, 0.76, 0.78]), col)
            me = np.where(bk, 1.0, me)
            sm = np.where(bk, 0.75, sm)
            col = np.where(sole[:, None], np.array([0.30, 0.30, 0.31]), col)
            sm = np.where(sole, 0.2, sm)
        elif self.kind == "snowboot":
            col = np.tile(np.array([0.90, 0.89, 0.86]), (n, 1))
            sm = np.full(n, 0.40)
            me = np.zeros(n)
            rand = X[:, 2] < self.zb + 0.034
            col = np.where(rand[:, None], CHARCOAL * 1.5, col)
            sm = np.where(rand, 0.5, sm)
            strap = (np.abs(X[:, 1] - (self.ankle[1] - 0.060)) < 0.016) & ~rand
            col = np.where(strap[:, None], team, col)
            sm = np.where(strap, 0.3, sm)
            col = np.where(sole[:, None], np.array([0.22, 0.22, 0.23]), col)
        else:
            col = np.tile(team, (n, 1))
            sm = np.full(n, 0.25)
            me = np.zeros(n)
            (tc, tr) = self.toe
            cap = ((X[:, 1] < tc[1] - tr[1] * 0.25) & (X[:, 2] < self.zb + 0.07))
            col = np.where(cap[:, None], CREAM, col)
            soleband = X[:, 2] < self.zb + 0.012
            col = np.where(soleband[:, None], CREAM, col)
            sm = np.where(soleband, 0.3, sm)
        return np.clip(col, 0, 1), sm, me, self.height(X)

    def height(self, X):
        sole = X[:, 2] < self.zb + 0.006
        return np.where(sole, -0.0012 * (np.abs(np.sin(X[:, 1] / 0.004)) < 0.4), 0.0)

    def weights(self, V):
        sx = 1 if self.side == "Left" else -1
        foot = self.bones[f"{self.side}Foot"]
        toes = self.bones[f"{self.side}Toes"]
        w_leg = sstep(V[:, 2], self.ankle[2] + 0.005, self.ankle[2] + 0.06)
        if self.kind == "foamshoe":
            w_leg = w_leg * 0.3
        w_toe = sstep(self.ball[1] - V[:, 1], 0.0, 0.03) * (1 - w_leg) * 0.6
        return {f"{self.side}LowerLeg": w_leg, f"{self.side}Foot": (1 - w_leg) - w_toe,
                f"{self.side}Toes": w_toe}


def head_parts(H, st):
    if st["head"] == "helmet":
        return {"Helmet": Helmet(H, st)}
    if st["head"] == "balaclava":
        bal = Balaclava(H, st)
        return {"Balaclava": bal, "Goggles": Goggles(H, bal, st), "Beanie": Beanie(H, bal, st)}
    return {"MascotHead": MascotHead(H, st)}
