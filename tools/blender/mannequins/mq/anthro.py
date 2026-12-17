"""Trusted reference measurements, and the same measurements taken on the MakeHuman bodies (Claude Code, 18 Dec 2026),
numpy only.

Owner, 17 Dec 2026: "I need you to take reference from a trusted source." The new designs are fitted to measured
averages of real men, from two independent surveys averaged together where both measured the same thing:

- NIOSH facial survey: Zhuang Z, Landsittel D, Benson S, Roberge R, Shaffer R. Facial anthropometric differences
  among gender, ethnicity, and age groups. Ann Occup Hyg 2010; 54(4): 391-402. 3,997 US workers measured with calipers
  and tapes. Its Table 4 is a linear model per dimension: the average for a Caucasian man aged 18-29 of 78.7 kg and
  1762.2 mm, plus average changes for African-American, Hispanic and "other" (mainly Asian) workers, per 10 kg of body
  weight and per 100 mm of height. `NIOSH` copies it (mm).
- ANSUR II: the 2012 US Army survey, public male file (4,082 men). `ANSUR_FACE` is the same kind of model fitted by
  least squares to that file (tools: numpy; groups by its DODRace field, South Asian men picked out by birthplace and
  stated ethnicity, n = 11), at NIOSH's reference body so the two read alike.
- Spread: SDs from ANSUR II where it has the dimension; otherwise coefficients of variation pooled over 26 male groups
  (Fang F, Clapham PJ, Chung KC. A systematic review of inter-ethnic variability in facial dimensions. Plast Reconstr
  Surg 2011; 127(2): 874-881, Table 4).
- South Asian nose and mouth widths (NIOSH has no South Asian group): Chitta M, Malathi L. Indian J Plast Surg 2023;
  56(3): 238-244 (Kerala, 106 men, photographs), divided by that study's own measured excess over Farkas's direct
  Indian norms. With ANSUR's 11 men, the weakest data here.
- Profiles: nasofrontal 120-130 and nasolabial 90-95 degrees for men (aesthetic norms, PMC6505355).
- Bodies: ANSUR II percentiles (`ANSUR_PCT`) and each group's limb proportions (`ANSUR_RATIO`).

Measurements follow the surveys' definitions (NIOSH Tables 2 and 3; the ANSUR II Measurer's Handbook): straight-line
caliper distances between landmarks, and tapes as the convex hull of a slice through the body (a tape bridges
hollows). Landmarks that are a point on the face are vertex ids found once on MakeHuman's base mesh (the same on every
body); landmarks defined as an extreme (the widest point of the cheekbones, the jaw angles, the head) are searched for
on each body within a fixed set of candidate vertices.

Axes are the builder's: metres, z up, facing -y, the character's left at +x. Results are in mm (and kg).
"""
from types import SimpleNamespace

import numpy as np

from mq import geo, mh

# ------------------------------------------------------------------ reference data

GROUPS = ("White", "Black", "Hispanic", "Asian", "SouthAsian")
REF_KG, REF_MM = 78.7, 1762.2          # NIOSH's reference body

# NIOSH Table 4: (baseline, African-American, Hispanic, other (mainly Asian), per 10 kg, per 100 mm of height), mm.
NIOSH = {
    "face_width": (141.5, 0.8, 3.6, 5.0, 2.0, 0.1),          # bizygomatic breadth
    "jaw_width": (119.2, -0.4, 3.6, 4.9, 3.5, -1.9),         # bigonial breadth
    "face_length": (118.2, 2.7, 2.8, -0.2, 0.5, 2.6),        # menton-sellion
    "ipd": (62.9, 3.4, 1.3, 1.5, 0.4, 0.6),                  # interpupillary distance
    "mouth_width": (48.6, 3.7, 1.5, 0.1, 0.3, 0.4),          # bicheilion breadth, mouth closed
    "nose_width": (34.3, 7.6, 2.7, 3.5, 0.4, 0.7),           # alare-alare
    "nose_protrusion": (20.7, -2.3, -0.7, -2.1, 0.1, 1.2),   # pronasale-subnasale
    "nose_length": (50.5, -1.2, 0.9, -1.2, -0.1, 1.1),       # subnasale-sellion
    "head_breadth": (151.2, -0.4, 1.5, 3.5, 1.0, 0.5),
    "head_length": (195.0, 1.5, -2.3, -3.1, 0.9, 2.7),       # glabella-opisthocranion
    "head_circ": (567.9, 6.8, 0.2, 3.1, 3.8, 5.3),           # just above the brow ridges
    "forehead_width": (104.0, 0.5, 0.2, -0.5, 1.0, 0.5),     # minimal frontal breadth
    "neck_circ": (397.6, 0.4, 2.2, 2.5, 14.0, -5.7),
}
# ANSUR II, fitted as above: (reference White man, Black, Hispanic, Asian, South Asian, per 10 kg, per 100 mm), mm.
ANSUR_FACE = {
    "face_width": (140.1, 1.2, 2.2, 7.2, 3.6, 2.6, -0.8),
    "face_length": (121.7, 1.8, 1.7, 1.9, -2.1, 0.8, 2.3),
    "ipd": (62.9, 3.5, 1.3, 1.7, 3.2, 0.6, 0.5),
    "head_breadth": (152.9, 0.3, 1.0, 5.7, 1.6, 1.5, -0.6),
    "head_length": (198.9, 1.0, -1.6, -4.8, -4.5, 1.3, 2.1),
    "head_circ": (570.9, 3.0, -0.4, -1.7, -4.4, 4.9, 3.0),
    "neck_circ": (386.1, 1.8, -1.0, -4.9, -9.6, 16.2, -8.8),
}
_N_COL = {"Black": 1, "Hispanic": 2, "Asian": 3}
_A_COL = {"Black": 1, "Hispanic": 2, "Asian": 3, "SouthAsian": 4}
# Kerala men (photographs): nose 42.1 mm, mouth 55.6 mm; the same study measured its women 1.105x (nose, from the
# upper face) and 1.159x (mouth) Farkas's direct Indian norms, and those factors are taken out.
_SA_WIDTHS = {"nose_width": 42.1 / 1.105, "mouth_width": 55.6 / 1.159}

# One SD (mm) among men: ANSUR II where it has the dimension, else Fang et al.'s pooled CV x the mean.
SD = {
    "face_width": 6.2, "face_length": 6.7, "ipd": 3.4, "head_breadth": 5.5, "head_length": 7.0, "head_circ": 16.0,
    "neck_circ": 25.8,
    "jaw_width": 0.056 * 119.2, "mouth_width": 0.079 * 48.6, "nose_width": 0.072 * 34.3,
    "nose_length": 0.070 * 50.5,
    "nose_protrusion": 2.0,          # assumption: a CV of about 0.10
    "forehead_width": 0.05 * 104.0,  # assumption: between Fang's zy-zy (0.042) and ex-ex (0.049) CVs
}
PROFILE = {"nasofrontal": (125.0, 5.0), "nasolabial": (95.0, 5.0)}      # target, tolerance (degrees)
# The lower face in profile (anthro.chin_neck): the lips against Ricketts' E-line, mm (+ = in front of the line).
# Ricketts' adult norm (European descent): upper lip 4 mm, lower lip 2 mm behind the line. Lips sit further forward
# in East Asian, African and Latin American norms, so those designs aim for lips just behind the line. The
# cervicomental angle: Ellenbogen & Karlin (1980), a well-defined youthful neck at 105-120 degrees.
ELINE = {"White": {"eline_ul": (-4.0, 2.0), "eline_ll": (-2.0, 2.0)}}
ELINE_DEFAULT = {"eline_ul": (-2.0, 2.0), "eline_ll": (-1.0, 2.0)}
NECK = {"cma": (112.0, 7.0)}
# Eyelids at rest, looking ahead (clinical norms): the upper lid's edge 4-5 mm above the pupil's centre (MRD1), the
# lower 5-5.5 mm below it (MRD2); the eye opening about 30 mm from corner to corner (Farkas's en-ex, men).
# (target, tolerance) in mm; East Asian upper lids sit a little lower.
EYELIDS = {"mrd1": (4.5, 0.5), "mrd2": (5.5, 0.5), "fissure": (30.0, 2.0)}
EYELIDS_ASIAN = {"mrd1": (4.0, 0.5)}

# ANSUR II percentiles (5, 10, ..., 95) of the body measures, mm (weight kg).
ANSUR_PCT = {
    "chest_circ": [922, 948, 967, 983, 996, 1009, 1021, 1032, 1043, 1056, 1067, 1078, 1090, 1104, 1117, 1133, 1151, 1172, 1207],
    "waist_circ": [768, 797, 820, 838, 857, 875, 891, 907, 920, 937, 952, 967, 983, 1000, 1016, 1035, 1060, 1086, 1131],
    "buttock_circ": [899, 922, 941, 955, 967, 977, 988, 997, 1008, 1017, 1026, 1036, 1047, 1057, 1068, 1082, 1099, 1118, 1149],
    "neck_circ": [360, 367, 372, 375, 379, 383, 386, 389, 392, 395, 399, 402, 405, 410, 414, 418, 424, 432, 443],
    "biceps_flexed": [303, 315, 323, 329, 335, 340, 344, 348, 353, 357, 362, 366, 370, 375, 380, 386, 393, 402, 418],
    "thigh_circ": [532, 551, 565, 576, 586, 595, 602, 610, 617, 624, 631, 638, 646, 654, 662, 672, 683, 698, 723],
    "calf_circ": [346, 355, 362, 367, 372, 376, 380, 384, 387, 392, 395, 398, 403, 407, 412, 417, 423, 430, 443],
    "bideltoid": [459, 470, 477, 483, 489, 493, 497, 502, 505, 509, 513, 517, 521, 526, 531, 537, 544, 553, 567],
    "hip_breadth": [308, 316, 321, 326, 329, 333, 336, 339, 342, 344, 347, 351, 353, 357, 361, 365, 370, 377, 387],
    "weight": [64.4, 68.2, 70.8, 73.4, 75.6, 77.4, 79.2, 81.0, 82.8, 84.6, 86.4, 88.0, 89.8, 92.0, 94.4, 96.6, 100.0, 104.4, 110.7],
    "stature": [1648, 1669, 1685, 1699, 1710, 1720, 1729, 1738, 1745, 1755, 1764, 1773, 1782, 1791, 1802, 1813, 1827, 1844, 1870],
}
ANSUR_SD = {"chest_circ": 87.4, "waist_circ": 111.7, "buttock_circ": 76.7, "neck_circ": 25.8, "biceps_flexed": 34.6,
            "thigh_circ": 58.4, "calf_circ": 29.7, "bideltoid": 32.5, "hip_breadth": 24.2, "weight": 14.2,
            "stature": 68.5}
# Each group's mean crotch height / stature and arm span / stature (ANSUR II, men).
ANSUR_RATIO = {
    "White": {"crotch": 0.4794, "span": 1.0262}, "Black": {"crotch": 0.4951, "span": 1.0609},
    "Hispanic": {"crotch": 0.4787, "span": 1.0371}, "Asian": {"crotch": 0.4711, "span": 1.0267},
    "SouthAsian": {"crotch": 0.4760, "span": 1.0469},     # only 11 men
}
# ANSUR measures the biceps flexed; the model's arm hangs relaxed, about 25 mm smaller for these builds (assumption).
RELAXED_ARM = 25.0
# Whole-body density with normal breathing (kg per litre) to turn the mesh's volume into a weight.
DENSITY = 1.02


def percentile(measure, p):
    """The value at percentile p (5..95) of an ANSUR II measure."""
    return float(np.interp(p, np.arange(5, 100, 5), ANSUR_PCT[measure]))


def rank(measure, value):
    """The ANSUR II percentile of a value (clamped to 5..95)."""
    return float(np.interp(value, ANSUR_PCT[measure], np.arange(5, 100, 5)))


def _model(row, cols, group, height_mm, weight_kg):
    base, *offsets, per10kg, per100mm = row
    m = base + per10kg * (weight_kg - REF_KG) / 10 + per100mm * (height_mm - REF_MM) / 100
    if group in cols:
        m += offsets[cols[group] - 1]
    return m


def face_targets(group, height_mm, weight_kg):
    """{dimension: (mean, sd)} for a man of this group, height and weight: the mean of the NIOSH and ANSUR II models
    where both have the dimension (see the module notes)."""
    out = {}
    for k, row in NIOSH.items():
        n = _model(row, _N_COL, group, height_mm, weight_kg)
        if k in ANSUR_FACE:
            a = _model(ANSUR_FACE[k], _A_COL, group, height_mm, weight_kg)
            if group == "SouthAsian":
                # NIOSH has no South Asian group: its White value plus ANSUR's South Asian difference.
                n += ANSUR_FACE[k][_A_COL["SouthAsian"]]
            m = 0.5 * (n + a)
        else:
            m = n
            if group == "SouthAsian" and k in _SA_WIDTHS:
                m = _SA_WIDTHS[k] + (row[4] * (weight_kg - REF_KG) / 10 + row[5] * (height_mm - REF_MM) / 100)
        out[k] = (m, SD[k])
    return out


# ------------------------------------------------------------------ landmarks on the base mesh

_M = None


def _target_mag(name):
    idx, d = mh.target(name)
    mag = np.zeros(len(mh.base().V))
    mag[idx] = np.linalg.norm(d, axis=1)
    return mag


def marks():
    """Fixed landmark ids and candidate vertex sets, found once on the base mesh."""
    global _M
    if _M is not None:
        return _M
    from mq import human
    b = mh.base()
    P = mh.to_blender(b.V)
    body = np.arange(mh.NB)
    B = P[:mh.NB]
    eye_l = P[b.groups["helper-l-eye"]].mean(0)
    eye_r = P[b.groups["helper-r-eye"]].mean(0)
    m = 0.5 * (eye_l + eye_r)
    R = B - m
    mid = np.abs(B[:, 0]) < 1e-4
    # The outer ears (pinnae): what MakeHuman's ear wing, flap and lobe targets move (its ear scale target also moves
    # a wide region around the ear, so it isn't used).
    ear = np.zeros(mh.NB, bool)
    for s_ in ("l", "r"):
        for part in ("wing-incr", "flap-incr", "lobe-incr"):
            g = _target_mag(f"ears/{s_}-ear-{part}")[:mh.NB]
            ear |= g > 0.04 * g.max()

    def arg(sel, key):
        ids = body[sel]
        return int(ids[np.argmin(key[sel])])
    # The glabella: the most forward point between the brows (on the brow ridge, not the forehead above it).
    glabella = arg(mid & (R[:, 2] > 0.005) & (R[:, 2] < 0.025) & (R[:, 1] < 0), R[:, 1])
    sellion = arg(mid & (R[:, 2] > -0.012) & (R[:, 2] < 0.02) & (R[:, 1] < -0.005), -R[:, 1])
    pronasale = arg(mid & (R[:, 2] > -0.07) & (R[:, 2] < -0.01), R[:, 1])
    pz, py = R[pronasale, 2], R[pronasale, 1]
    subnasale = arg(mid & (R[:, 2] > pz - 0.030) & (R[:, 2] < pz - 0.004) & (R[:, 1] < py + 0.030), -R[:, 1])
    menton = human.landmarks().menton
    # The lips (MakeHuman's lip targets move exactly the lips): the mouth's corners are the outermost lip vertices
    # near the front.
    lip = (_target_mag("mouth/mouth-upperlip-volume-incr") + _target_mag("mouth/mouth-lowerlip-volume-incr"))[:mh.NB]
    lip_v = lip > 0.12 * lip.max()
    front = R[lip_v, 1].min()
    corner_sel = lip_v & (R[:, 1] < front + 0.016) & (R[:, 0] > 0)
    cheilion_l = arg(corner_sel, -R[:, 0])
    cheilion_r = int(b.mirror[cheilion_l])
    # Nose wings: the vertices MakeHuman's flaring target moves most.
    fl = _target_mag("nose/nose-flaring-incr")[:mh.NB]
    alae = body[fl > 0.45 * fl.max()]
    # The cheekbones' widest region: from the outer eye corner back to just in front of the ear, around eye level.
    ear_front = R[ear & (R[:, 0] > 0), 1].min()
    ear_top = R[ear, 2].max()
    zyg = body[(~ear) & (R[:, 2] > -0.040) & (R[:, 2] < 0.002) & (R[:, 1] > -0.010) & (R[:, 1] < ear_front - 0.003)
               & (np.abs(R[:, 0]) > 0.035)]
    # The jaw angles: where MakeHuman's jaw-bone target moves most, and 12 mm around it.
    jb = _target_mag("chin/chin-bones-incr")[:mh.NB]
    go_l = arg((R[:, 0] > 0.02) & (jb > 0), -jb)
    jaw = body[np.linalg.norm(B - B[go_l], axis=1) < 0.012]
    jaw = np.concatenate([jaw, b.mirror[jaw]])
    # The skull: above the ears and behind the eyes for its breadth; the midline behind the eyes for its length.
    skull = body[(~ear) & (R[:, 2] > ear_top) & (R[:, 1] > 0.0)]
    back = body[mid & (R[:, 2] > -0.03) & (R[:, 1] > 0.0)]
    # The forehead just above the brow ridge, its front part (the temples' narrowest).
    gz, gy = R[glabella, 2], R[glabella, 1]
    fore = body[(~ear) & (R[:, 2] > gz + 0.018) & (R[:, 2] < gz + 0.032) & (R[:, 1] < gy + 0.030)]
    # The navel: where MakeHuman's navel target moves most.
    nv = _target_mag("stomach/stomach-navel-in")[:mh.NB]
    navel = int(np.argmax(nv))
    head_v = body[R[:, 2] > R[menton, 2] - 0.005]
    _M = SimpleNamespace(glabella=glabella, sellion=sellion, pronasale=pronasale, subnasale=subnasale, menton=menton,
                         cheilion=(cheilion_l, cheilion_r), alae=alae, zyg=zyg, jaw=jaw, gonion=go_l, skull=skull,
                         back=back, fore=fore, ear=np.nonzero(ear)[0], navel=navel, head=head_v)
    return _M


# ------------------------------------------------------------------ helpers

_TRI = None


def body_tris():
    """The body's triangles (vertex ids < NB)."""
    global _TRI
    if _TRI is None:
        b = mh.base()
        F = [f for f, g in zip(b.faces, b.face_group) if g == "body"]
        T, _ = geo.triangles(F)
        _TRI = T[T.max(1) < mh.NB]
    return _TRI


def hull_perimeter(Q):
    """Perimeter of the convex hull of 2D points (a tape around them)."""
    Q = np.unique(np.round(np.asarray(Q, dtype=np.float64), 7), axis=0)
    if len(Q) < 3:
        return 0.0
    Q = Q[np.lexsort((Q[:, 1], Q[:, 0]))]

    def half(pts):
        h = []
        for p in pts:
            while len(h) >= 2 and np.cross(h[-1] - h[-2], p - h[-2]) <= 0:
                h.pop()
            h.append(p)
        return h
    lo = half(Q)
    hi = half(Q[::-1])
    H = np.array(lo[:-1] + hi[:-1])
    return float(np.linalg.norm(np.diff(np.vstack([H, H[:1]]), axis=0), axis=1).sum())


def slice_points(P, T, origin, normal):
    """Where the triangles T cross the plane (origin, normal): the crossing points on their edges."""
    n = normal / np.linalg.norm(normal)
    d = (P - origin) @ n
    dt = d[T]
    cross = (dt.min(1) < 0) & (dt.max(1) > 0)
    T = T[cross]
    out = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        da, db = d[T[:, a]], d[T[:, b]]
        m = (da < 0) != (db < 0)
        t = da[m] / (da[m] - db[m])
        out.append(P[T[m, a]] + (P[T[m, b]] - P[T[m, a]]) * t[:, None])
    return np.vstack(out) if out else np.zeros((0, 3))


def slice_segments(P, T, origin, normal):
    """The slice of triangles T by the plane (origin, normal) as segments (k x 2 x 3)."""
    n = normal / np.linalg.norm(normal)
    d = (P - origin) @ n
    dt = d[T]
    T = T[(dt.min(1) < 0) & (dt.max(1) > 0)]
    segs = []
    for tri in T:
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            da, db = d[tri[a]], d[tri[b]]
            if (da < 0) != (db < 0):
                t = da / (da - db)
                pts.append(P[tri[a]] + (P[tri[b]] - P[tri[a]]) * t)
        if len(pts) == 2:
            segs.append(pts)
    return np.array(segs) if segs else np.zeros((0, 2, 3))


def tape(P, T, origin, normal):
    """A tape measure around the slice of T through (origin, normal), in metres."""
    Q = slice_points(P, T, origin, normal)
    if len(Q) < 3:
        return 0.0
    n = normal / np.linalg.norm(normal)
    u = np.cross(n, [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    rel = Q - origin
    return hull_perimeter(np.stack([rel @ u, rel @ v], 1))


def volume(P, T):
    """Volume enclosed by triangles T (m^3), from the body's centre to limit the error of small openings."""
    c = P[T].reshape(-1, 3).mean(0)
    a, b, d = P[T[:, 0]] - c, P[T[:, 1]] - c, P[T[:, 2]] - c
    return abs(float(np.einsum("ij,ij->i", a, np.cross(b, d)).sum()) / 6.0)


# ------------------------------------------------------------------ the measurements

def measure_face(P):
    """The NIOSH face and head dimensions on a body (all vertices, builder axes), mm."""
    M = marks()
    b = mh.base()
    B = P[:mh.NB]
    eye_l = P[b.groups["helper-l-eye"]].mean(0)
    eye_r = P[b.groups["helper-r-eye"]].mean(0)

    def dist(i, j):
        return float(np.linalg.norm(B[i] - B[j])) * 1000

    def breadth(ids):
        x = B[ids, 0]
        return float(x.max() - x.min()) * 1000
    pr = profile(P)
    yz = lambda a, c: float(np.linalg.norm(a - c)) * 1000
    menton = B[M.menton, 1:]
    out = {
        "face_width": breadth(M.zyg),
        "jaw_width": breadth(M.jaw),
        "face_length": yz(menton, pr.sellion),
        "ipd": float(np.linalg.norm(eye_l - eye_r)) * 1000,
        "mouth_width": dist(*M.cheilion),
        "nose_width": breadth(M.alae),
        "nose_protrusion": yz(pr.pronasale, pr.subnasale),
        "nose_length": yz(pr.subnasale, pr.sellion),
        "head_breadth": breadth(M.skull),
        "forehead_width": breadth(M.fore),
    }
    out.update(profile_angles(P, pr))
    cn = chin_neck(P, pr)
    out.update({k: cn[k] for k in ("eline_ul", "eline_ll", "chin", "cma")})
    g = np.array([0.0, *pr.glabella])
    op = B[M.back[np.argmax(B[M.back, 1])]]
    out["head_length"] = float(op[1] - g[1]) * 1000
    # Head circumference: a tape just above the brow ridges and around the back of the head's furthest point.
    T = body_tris()
    head = np.zeros(mh.NB, bool)
    head[M.head] = True
    head[M.ear] = False
    Th = T[head[T].all(1)]
    a = g + np.array([0.0, 0.0, 0.008])
    n = np.cross(np.array([1.0, 0.0, 0.0]), op - a)
    out["head_circ"] = tape(B, Th, a, n) * 1000
    return out


def neck_circ(P, bones_at):
    """Neck circumference halfway up the neck, square to it (ANSUR: just below the larynx)."""
    neck, head = bones_at("joint-neck"), bones_at("joint-head")
    axis = head - neck
    c = neck + 0.5 * axis
    T = body_tris()
    B = P[:mh.NB]
    near = np.linalg.norm(B - c, axis=1) < 0.11
    Tn = T[near[T].all(1)]
    return tape(B, Tn, c, axis) * 1000


def profile(P, step=0.0004):
    """The face's midline profile and its landmarks. The outer profile is the most forward point of the midline slice
    in each height band (so the inside of the nose and mouth is ignored). Returns a namespace of (y, z) points:
    glabella, sellion, pronasale, subnasale, labrale (upper lip), and the profile itself (z descending)."""
    M = marks()
    B = P[:mh.NB]
    T = body_tris()
    head = np.zeros(mh.NB, bool)
    head[M.head] = True
    Th = T[head[T].all(1)]
    # The mesh has a vertex line on the midline, so slice just beside it, and fill each segment in densely.
    S = slice_segments(B, Th, np.array([0.0003, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]))
    f = np.linspace(0.0, 1.0, 41)[None, :, None]
    Q = (S[:, :1] + (S[:, 1:] - S[:, :1]) * f).reshape(-1, 3)[:, 1:]
    eye = 0.5 * (P[mh.base().groups["helper-l-eye"]].mean(0) + P[mh.base().groups["helper-r-eye"]].mean(0))
    eye_z = eye[2]
    Q = Q[(Q[:, 1] > eye_z - 0.11) & (Q[:, 1] < eye_z + 0.06) & (Q[:, 0] < eye[1] + 0.03)]      # the face's front
    bins = np.floor((Q[:, 1] - Q[:, 1].min()) / step).astype(int)
    order = np.lexsort((Q[:, 0], bins))
    first = np.r_[True, np.diff(bins[order]) != 0]
    prof = Q[order][first]                       # one (y, z) per band: the most forward (smallest y)
    prof = prof[np.argsort(-prof[:, 1])]         # top to bottom
    y, z = prof[:, 0], prof[:, 1]

    def pick(lo, hi, fn):
        sel = np.nonzero((z >= lo) & (z <= hi))[0]
        return sel[fn(y[sel])]
    g = pick(eye_z + 0.004, eye_z + 0.030, np.argmin)
    prn = pick(eye_z - 0.070, eye_z - 0.015, np.argmin)
    n = pick(z[prn], z[g], np.argmax)
    # Below the tip: the profile runs back under the nose to the subnasale, then forward over the upper lip.
    sn = i = prn
    while i + 1 < len(y) and y[i + 1] > y[sn] - 0.0005:      # until the profile is 0.5 mm in front of its deepest
        i += 1
        if y[i] > y[sn]:
            sn = i
    ls = i = sn
    while i + 1 < len(y) and y[i + 1] < y[ls] + 0.0005:      # until it is 0.5 mm behind the lip's front
        i += 1
        if y[i] < y[ls]:
            ls = i
    pt = lambda k: np.array([y[k], z[k]])
    return SimpleNamespace(glabella=pt(g), sellion=pt(n), pronasale=pt(prn), subnasale=pt(sn), labrale=pt(ls),
                           line=prof)


def lower_profile(P, step=0.0004):
    """The midline profile from above the eyes down the neck: (y, z) points top to bottom, the most forward per band
    (all of the body's triangles, so the jaw's underside and the throat are included)."""
    B = P[:mh.NB]
    S = slice_segments(B, body_tris(), np.array([0.0003, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]))
    f = np.linspace(0.0, 1.0, 41)[None, :, None]
    Q = (S[:, :1] + (S[:, 1:] - S[:, :1]) * f).reshape(-1, 3)[:, 1:]
    eye = 0.5 * (P[mh.base().groups["helper-l-eye"]].mean(0) + P[mh.base().groups["helper-r-eye"]].mean(0))
    Q = Q[(Q[:, 1] > eye[2] - 0.26) & (Q[:, 1] < eye[2] + 0.06) & (Q[:, 0] < eye[1] + 0.06)]
    bins = np.floor((Q[:, 1] - Q[:, 1].min()) / step).astype(int)
    order = np.lexsort((Q[:, 0], bins))
    first = np.r_[True, np.diff(bins[order]) != 0]
    prof = Q[order][first]
    return prof[np.argsort(-prof[:, 1])]


def chin_neck(P, pr=None):
    """The lower face in profile (mm and degrees): the lips against Ricketts' E-line (nose tip to soft-tissue chin;
    + = in front of the line), the chin against the vertical through the soft-tissue nasion (Gonzalez-Ulloa's zero
    meridian with the head level; + = in front) and the cervicomental angle (the jaw's underside against the front of
    the neck, at the deepest point between them; Ellenbogen & Karlin's youthful neck: 105-120 degrees)."""
    from mq import human
    pr = pr or profile(P)
    prof = lower_profile(P)
    y, z = prof[:, 0], prof[:, 1]
    men = P[human.landmarks().menton]
    seg = np.nonzero((z < pr.labrale[1] - 0.004) & (z > men[2] + 0.003))[0]
    up = seg[z[seg] > pr.labrale[1] - 0.025]
    li = up[np.argmin(y[up])]
    chin = seg[z[seg] < men[2] + 0.025]
    pog = chin[np.argmin(y[chin])]
    pt = lambda k: np.array([y[k], z[k]])
    # The cervical point: the deepest point behind the chord from the menton to the neck 7 cm below it.
    sub = np.nonzero((z < men[2] - 0.002) & (z > men[2] - 0.075))[0]
    A = np.array([men[1], men[2]])
    E = pt(sub[-1])
    d = (E - A) / np.linalg.norm(E - A)
    behind = (np.stack([y[sub], z[sub]], 1) - A) @ np.array([d[1], -d[0]])
    behind *= np.sign(np.array([d[1], -d[0]])[0] or 1.0)          # + toward the back (+y)
    c = sub[np.argmax(behind)]
    C = pt(c)
    low = np.nonzero(z < z[c] - 0.035)[0]
    N = pt(low[0]) if len(low) else E

    def ang(a, o, b):
        u, v = a - o, b - o
        return float(np.degrees(np.arccos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))))
    prn, g = pr.pronasale, pt(pog)
    e = (g - prn) / np.linalg.norm(g - prn)
    fwd = np.array([e[1], -e[0]])
    if fwd[0] > 0:
        fwd = -fwd                                                   # toward the front (-y)
    eline = lambda q: float((q - prn) @ fwd) * 1000
    return {"eline_ul": eline(pr.labrale), "eline_ll": eline(pt(li)), "chin": float(pr.sellion[0] - g[0]) * 1000,
            "cma": ang(A, C, N), "points": dict(li=pt(li), pog=g, menton=A, cervical=C, neck=N)}


def profile_angles(P, pr=None):
    """The nose-forehead angle (glabella-sellion-pronasale) and the nose-lip angle (the underside of the nose against
    the upper lip, at the subnasale), degrees."""
    pr = pr or profile(P)

    def ang(a, o, c):
        u, v = a - o, c - o
        return float(np.degrees(np.arccos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))))
    # The underside of the nose: the profile point halfway up from the subnasale to the tip.
    line = pr.line
    zc = 0.5 * (pr.subnasale[1] + pr.pronasale[1])
    k = np.argmin(np.abs(line[:, 1] - zc))
    return {"nasofrontal": ang(pr.glabella, pr.sellion, pr.pronasale),
            "nasolabial": ang(line[k], pr.subnasale, pr.labrale)}


def summary(meas, targets):
    """Lines 'dimension: model / reference (z)' for a report."""
    out = []
    for k, (mu, sd) in targets.items():
        if k in meas:
            out.append(f"{k}: {meas[k]:.1f} / {mu:.1f} mm ({(meas[k] - mu) / sd:+.2f} SD)")
    return out


# ------------------------------------------------------------------ body measures

ARM_PARTS = ("UpperArm", "LowerArm", "Hand", "Thumb", "Index", "Middle", "Ring", "Little")


def _share(W, bones, pred):
    cols = [i for i, b in enumerate(bones) if pred(b.name)]
    return W[:mh.NB, cols].sum(1)


def crotch_z(B):
    """The crotch: the lowest midline point of the trunk."""
    mid = np.abs(mh.to_blender(mh.base().V)[:mh.NB, 0]) < 1e-4
    H = B[:, 2].max() - B[:, 2].min()
    z0 = B[:, 2].min()
    sel = mid & (B[:, 2] > z0 + 0.35 * H) & (B[:, 2] < z0 + 0.6 * H)
    return float(B[sel, 2].min())


def _max_tape(B, T, origins, normal):
    return max(tape(B, T, o, normal) for o in origins)


def measure_body(P, bones, W):
    """ANSUR II body measures on a body in MakeHuman's rest pose (arms 50 degrees down), mm and kg. `bones` and `W`
    are that body's skeleton and skin weights (human.skeleton, human.weights)."""
    B = P[:mh.NB]
    T = body_tris()
    by = {b.name: b for b in bones}
    up = np.array([0.0, 0.0, 1.0])
    arm = _share(W, bones, lambda n: any(k in n for k in ARM_PARTS))
    trunk = arm < 0.5
    Tt = T[trunk[T].all(1)]
    out = {"stature": (B[:, 2].max() - B[:, 2].min()) * 1000,
           "weight": volume(B, T) * 1000 * DENSITY}
    # Chest: horizontal at the nipples (the most forward point of each pectoral).
    zl = B[:, 2] - B[:, 2].min()
    top = zl.max()
    sel = (B[:, 0] > 0.05) & (B[:, 0] < 0.16) & (zl > top * 0.69) & (zl < top * 0.77) & trunk
    nip = B[np.nonzero(sel)[0][np.argmin(B[sel, 1])]]
    out["chest_circ"] = tape(B, Tt, nip, up) * 1000
    # Waist: horizontal at the navel (ANSUR's omphalion waist).
    out["waist_circ"] = tape(B, Tt, B[marks().navel], up) * 1000
    # Buttocks and hips: the largest horizontal tape and breadth between the crotch and the hip joints.
    cz = crotch_z(B)
    hz = 0.5 * (by["LeftUpperLeg"].head[2] + by["RightUpperLeg"].head[2])
    best_c, best_b = 0.0, 0.0
    for z in np.linspace(cz + 0.01, hz + 0.02, 12):
        o = np.array([0.0, 0.0, z])
        c = tape(B, Tt, o, up)
        if c > best_c:
            Q = slice_points(B, Tt, o, up)
            best_c, best_b = c, float(Q[:, 0].max() - Q[:, 0].min())
    out["buttock_circ"] = best_c * 1000
    out["hip_breadth"] = best_b * 1000
    # Thigh: the largest tape square to the thigh, from the crotch down 6 cm (ANSUR: at the gluteal furrow).
    leg = _share(W, bones, lambda n: n == "LeftUpperLeg") > 0.5
    Tl = T[leg[T].all(1)]
    th = by["LeftUpperLeg"]
    ax = (th.tail - th.head) / np.linalg.norm(th.tail - th.head)
    s0 = (cz - th.head[2]) / ax[2]
    out["thigh_circ"] = _max_tape(B, Tl, [th.head + ax * (s0 + d) for d in np.linspace(0.0, 0.06, 7)], ax) * 1000
    # Calf: the largest tape square to the shin, 15-45% down from the knee.
    calf = _share(W, bones, lambda n: n == "LeftLowerLeg") > 0.5
    Tc = T[calf[T].all(1)]
    sh = by["LeftLowerLeg"]
    v = sh.tail - sh.head
    out["calf_circ"] = _max_tape(B, Tc, [sh.head + v * f for f in np.linspace(0.15, 0.45, 7)], v) * 1000
    # Upper arm: relaxed, square to the arm at the biceps (45-60% down); reported against ANSUR's flexed biceps.
    ua_m = _share(W, bones, lambda n: n == "LeftUpperArm") > 0.5
    Ta = T[ua_m[T].all(1)]
    ua = by["LeftUpperArm"]
    u = ua.tail - ua.head
    out["arm_relaxed"] = _max_tape(B, Ta, [ua.head + u * f for f in np.linspace(0.45, 0.6, 4)], u) * 1000
    out["biceps_flexed"] = out["arm_relaxed"] + RELAXED_ARM
    # Bideltoid: the shoulder joints' spread plus each deltoid's thickness outward (the arm turned down to the side).
    un = u / np.linalg.norm(u)
    o = np.array([-un[2], 0.0, un[0]])
    o /= np.linalg.norm(o)
    near = ua_m | (_share(W, bones, lambda n: n == "LeftShoulder") > 0.3)
    rel = B[near] - ua.head
    along = rel @ un
    top_part = (along > -0.02) & (along < 0.3 * np.linalg.norm(u))
    thick = float((rel[top_part] @ o).max()) if top_part.any() else 0.0
    out["bideltoid"] = (by["LeftUpperArm"].head[0] - by["RightUpperArm"].head[0] + 2 * thick) * 1000
    out["neck_circ"] = neck_circ(P, lambda j: mh.joint(P, j))
    out["crotch_ratio"] = (cz - B[:, 2].min()) / (B[:, 2].max() - B[:, 2].min())
    return out


def body_summary(meas, targets):
    """Lines 'measure: model / target (ANSUR percentile)'."""
    out = []
    for k, tv in targets.items():
        if k in meas:
            v = meas[k]
            pct = f"P{rank(k, v):.0f}" if k in ANSUR_PCT else ""
            out.append(f"{k}: {v:.1f} / {tv:.1f} {pct}")
    return out


# ------------------------------------------------------------------ the eye opening as seen from the front

def eye_opening(P, side="l"):
    """The visible eye opening, from the front: where the eyeball shows in front of the skin. Returns mm: mrd1 (top
    edge above the eye's centre), mrd2 (bottom edge below it) and fissure (corner to corner)."""
    from mq import face
    h = SimpleNamespace(P=P)
    E = face.eye_frames(h)[side]
    c, R = E.centre, E.radius * face.EYE_FIT
    B = P[:mh.NB]
    T = body_tris()
    near = np.linalg.norm(B - c, axis=1) < 0.05
    T = T[near[T].any(1)]
    D = np.array([[0.0, 1.0, 0.0]])

    def run(O, s):
        _, _, tskin, _ = geo.raycast(O, D, B, T)
        dd = O[:, [0, 2]] - c[[0, 2]]
        q = R * R - (dd ** 2).sum(1)
        ts = np.where(q > 0, (c[1] - O[:, 1]) - np.sqrt(np.maximum(q, 0.0)), np.inf)
        f = np.where(np.isfinite(tskin), tskin, 1.0) - ts          # > 0 where the eyeball is in front
        vis = f > 1e-5
        if not vis.any():
            return None
        idx = np.nonzero(vis)[0]
        k = idx[np.argmin(np.abs(s[idx]))]
        a = e = k
        while a > 0 and vis[a - 1]:
            a -= 1
        while e + 1 < len(s) and vis[e + 1]:
            e += 1

        def edge(i, j):          # where f crosses zero between sample i (visible) and j (not)
            if j < 0 or j >= len(s) or not np.isfinite(f[j]):
                return s[i]
            return s[i] + (s[j] - s[i]) * f[i] / (f[i] - f[j])
        return edge(a, a - 1), edge(e, e + 1)
    s = np.arange(-0.016, 0.016, 0.0002)
    O = np.tile(c, (len(s), 1))
    O[:, 1] -= 0.08
    O[:, 2] += s
    v = run(O, s)
    if v is None:
        return {"mrd1": 0.0, "mrd2": 0.0, "fissure": 0.0}
    lo, hi = v
    xs = np.arange(-0.022, 0.022, 0.0002)
    best = (0.0, 0.0)
    for z in np.linspace(lo, hi, 7)[1:-1]:
        O = np.tile(c, (len(xs), 1))
        O[:, 1] -= 0.08
        O[:, 0] += xs
        O[:, 2] += z
        w = run(O, xs)
        if w is not None and w[1] - w[0] > best[1] - best[0]:
            best = w
    return {"mrd1": hi * 1000, "mrd2": -lo * 1000, "fissure": (best[1] - best[0]) * 1000}
