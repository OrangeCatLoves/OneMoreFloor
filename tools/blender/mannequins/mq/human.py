"""The five player bodies, built on MakeHuman's CC0 base mesh (Claude Code, 12 Dec 2026).

Owner's decisions (12 Dec 2026): rebuild on the MakeHuman base ("Use MakeHuman base"), lightly stylised ("realistic
anatomy with a slightly bigger head and eyes and cleaner skin, so faces read from a distance in third person").

Each body is MakeHuman's base mesh with:
- the macro sliders (muscle, weight, height, proportions, age) for its build,
- detail targets for its agreed face (owner, 10 Dec 2026):
  Lean: narrow face, high cheekbones, long straight nose, slim lips.
  Athletic: square jaw, strong brow, straight nose.
  Stocky: broad face, round cheeks, wide nose, full lips, a beard.
  Tall: long face, defined chin, prominent nose.
  Compact: round face, soft chin, small nose, slightly bigger eyes.
- the light stylisation: the head scaled (about its neck) to a set height, slightly bigger eye openings and hands,
- scaled to its standing height, feet on the ground.

Every body has the same vertices in the same order (MakeHuman's topology), which is what lets clothes fitted to one
body become blendshapes for the others. Positions are Blender's: metres, z up, facing -y, the character's left at +x.
No bpy here (numpy only), so it can be checked outside Blender.
"""
import json
import os
from types import SimpleNamespace

import numpy as np

from mq import mh

ORDER = ["Lean", "Athletic", "Stocky", "Tall", "Compact"]

RACE = {"caucasian": 1 / 3, "african": 1 / 3, "asian": 1 / 3}


def both(name, w):
    """A target and its mirror ('eyes/l-eye-scale-incr' and 'eyes/r-eye-scale-incr') at the same weight."""
    return {name: w, mh.mirrored(name): w}


# Shared stylisation: slightly bigger eye openings and hands.
STYLE = {**both("eyes/l-eye-scale-incr", 0.30), **both("hands/l-hand-scale-incr", 0.12)}

SPECS = {
    "Lean": dict(
        height=1.81, head=0.243, iris=(0.20, 0.26, 0.12),
        macro=dict(muscle=0.50, weight=0.20, height=0.62, proportions=0.70, age=0.53),
        detail={"head/head-oval": 0.5, "head/head-scale-horiz-decr": 0.20,
                **both("cheek/l-cheek-bones-incr", 0.6), **both("cheek/l-cheek-volume-decr", 0.25),
                "nose/nose-scale-vert-incr": 0.35, "nose/nose-hump-decr": 0.3, "nose/nose-point-width-decr": 0.2,
                "nose/nose-scale-horiz-decr": 0.15,
                "mouth/mouth-lowerlip-volume-decr": 0.3, "mouth/mouth-upperlip-volume-decr": 0.2,
                "chin/chin-prominent-incr": 0.2, "torso/torso-vshape-incr": 0.15}),
    "Athletic": dict(
        height=1.82, head=0.245, iris=(0.22, 0.12, 0.05),
        macro=dict(muscle=0.90, weight=0.50, height=0.66, proportions=0.95, age=0.55),
        detail={"head/head-square": 0.6, "chin/chin-width-incr": 0.4, "chin/chin-prominent-incr": 0.3,
                "chin/chin-bones-incr": 0.4, "forehead/forehead-nubian-incr": 0.35,
                "eyebrows/eyebrows-trans-forward": 0.3,
                "nose/nose-hump-decr": 0.4, "nose/nose-point-width-decr": 0.2,
                "torso/torso-vshape-incr": 0.4, **both("arms/l-upperarm-shoulder-muscle-incr", 0.3)}),
    "Stocky": dict(
        height=1.745, head=0.245, iris=(0.12, 0.07, 0.035),
        macro=dict(muscle=0.78, weight=0.90, height=0.30, proportions=0.45, age=0.56),
        detail={"head/head-round": 0.4, "head/head-scale-horiz-incr": 0.25, "head/head-fat-incr": 0.4,
                **both("cheek/l-cheek-volume-incr", 0.5),
                "nose/nose-flaring-incr": 0.5, "nose/nose-scale-horiz-incr": 0.4, "nose/nose-point-width-incr": 0.3,
                "mouth/mouth-lowerlip-volume-incr": 0.4, "mouth/mouth-upperlip-volume-incr": 0.3,
                "mouth/mouth-scale-horiz-incr": 0.2, "neck/neck-scale-horiz-incr": 0.4}),
    "Tall": dict(
        height=1.95, head=0.250, iris=(0.16, 0.30, 0.48),
        macro=dict(muscle=0.62, weight=0.42, height=1.00, proportions=0.80, age=0.55),
        detail={"head/head-scale-vert-incr": 0.25, "head/head-rectangular": 0.4, "chin/chin-height-incr": 0.3,
                "chin/chin-prominent-incr": 0.45, "nose/nose-scale-depth-incr": 0.35, "nose/nose-hump-incr": 0.35,
                "nose/nose-scale-vert-incr": 0.2}),
    "Compact": dict(
        height=1.68, head=0.238, iris=(0.25, 0.14, 0.06),
        macro=dict(muscle=0.68, weight=0.60, height=0.08, proportions=0.55, age=0.52),
        detail={"head/head-round": 0.6, "chin/chin-prominent-decr": 0.2, "nose/nose-scale-vert-decr": 0.3,
                "nose/nose-point-up": 0.3, "nose/nose-scale-horiz-decr": 0.15,
                **both("eyes/l-eye-scale-incr", 0.25), **both("cheek/l-cheek-volume-incr", 0.3)}),
}


# ------------------------------------------------------------------ landmarks (vertex ids, the same on every body)

_LM = None


def landmarks():
    """Vertex ids found once on the base mesh: the chin's lowest point (menton) and the top of the head."""
    global _LM
    if _LM is not None:
        return _LM
    b = mh.base()
    P = mh.to_blender(b.V)[:mh.NB]
    eye = (mh.joint(mh.to_blender(b.V), "joint-l-eye") + mh.joint(mh.to_blender(b.V), "joint-r-eye")) / 2
    ids = np.arange(len(P))
    mid = np.abs(P[:, 0]) < 0.003
    face = mid & (P[:, 1] < eye[1] + 0.03) & (P[:, 2] < eye[2] - 0.05) & (P[:, 2] > eye[2] - 0.16)
    # The menton: the lowest midline point that is still in front of the throat's turn (most forward below the lips).
    cand = ids[face]
    front = P[cand, 1] < eye[1] + 0.005
    menton = cand[front][np.argmin(P[cand[front], 2])]
    crown = ids[mid][np.argmax(P[mid, 2])]
    _LM = SimpleNamespace(menton=int(menton), crown=int(crown))
    return _LM


# ------------------------------------------------------------------ the shape

def _stack(spec):
    st = mh.macro_stack(gender=1.0, race=RACE, **spec["macro"])
    detail = dict(STYLE)
    for k, w in spec["detail"].items():
        detail[k] = detail.get(k, 0.0) + w
    st += list(detail.items())
    return st


def head_height(P):
    lm = landmarks()
    return P[lm.crown, 2] - P[lm.menton, 2]


def _scale_head(P, k, fall=0.055):
    """Scale the head by k about the middle of the jaw line, fading to no change down the neck: full scale above the
    plane through the chin's lowest point and the skull's base joint, none `fall` metres below it."""
    lm = landmarks()
    base = mh.joint(P, "joint-head")
    menton = P[lm.menton]
    along = menton - base
    n = np.cross(np.array([1.0, 0.0, 0.0]), along)
    n /= np.linalg.norm(n)
    if n[2] < 0:
        n = -n
    pivot = 0.5 * (base + menton)
    d = (P - pivot) @ n
    t = np.clip((d + fall) / fall, 0.0, 1.0)
    w = t * t * (3 - 2 * t)
    return pivot + (P - pivot) * (1.0 + (k - 1.0) * w)[:, None]


def _to_height(P, height):
    ground = P[:mh.NB, 2].min()
    P = P - np.array([0.0, 0.0, ground])
    s = height / P[:mh.NB, 2].max()
    return P * s


def build(name):
    """A body: every base-mesh vertex (body and helpers) in its final rest shape (MakeHuman's A-pose), plus its joints.
    Returns a namespace with P (n x 3), name, spec and helpers to read joints. The new designs (owner, 17 Dec 2026)
    are built by mq.designs."""
    if name not in SPECS:
        from mq import designs
        return designs.build(name)
    spec = SPECS[name]
    b = mh.base()
    V, missing = mh.apply(b.V, _stack(spec))
    if missing:
        raise RuntimeError(f"{name}: missing targets {missing}")
    P = mh.to_blender(V)
    P = _to_height(P, spec["height"])
    for _ in range(6):
        k = spec["head"] / head_height(P)
        if abs(k - 1.0) < 1e-5:
            break
        P = _scale_head(P, k)
        P = _to_height(P, spec["height"])
    h = SimpleNamespace(name=name, spec=spec, P=P)
    h.joint = lambda j, P=P: mh.joint(P, j)
    return h


def measure(h):
    """Key proportions (for the report and checks)."""
    P = h.P
    J = h.joint
    eye = 0.5 * (J("joint-l-eye") + J("joint-r-eye"))
    body = P[:mh.NB]
    sh = J("joint-l-shoulder")
    band = body[(body[:, 2] > sh[2] - 0.08) & (body[:, 2] < sh[2] + 0.03)]
    hips = body[(body[:, 2] > J("joint-l-upper-leg")[2] - 0.06) & (body[:, 2] < J("joint-pelvis")[2] + 0.02)]
    return dict(height=body[:, 2].max(), head=head_height(P), heads=body[:, 2].max() / head_height(P),
                eye_z=eye[2], shoulder_width=np.ptp(band[:, 0]) if len(band) else 0.0,
                hip_width=np.ptp(hips[:, 0]) if len(hips) else 0.0, crotch=J("joint-l-upper-leg")[2])


# ------------------------------------------------------------------ skeleton and weights

SIDES = {"l": "Left", "r": "Right"}
FINGERS = {2: "Index", 3: "Middle", 4: "Ring", 5: "Little"}
PARTS = ["Proximal", "Intermediate", "Distal"]
MAX_INFLUENCES = 4


def bone_table():
    """(our bone, parent, head joint, tail joint, MakeHuman game-engine bone whose CC0 weights it takes). Bone names are
    Unity's Humanoid names. Joints are MakeHuman's joint cubes (the bone ends MakeHuman's own game-engine skeleton
    uses), so the weights match the joints."""
    t = [("Hips", None, "joint-pelvis", "joint-spine-4", "pelvis"),
         ("Spine", "Hips", "joint-spine-4", "joint-spine-3", "spine_01"),
         ("Chest", "Spine", "joint-spine-3", "joint-spine-2", "spine_02"),
         ("UpperChest", "Chest", "joint-spine-2", "joint-spine-1", "spine_03"),
         ("Neck", "UpperChest", "joint-neck", "joint-head", "neck_01"),
         ("Head", "Neck", "joint-head", "joint-head-2", "head")]
    for s, side in SIDES.items():
        t += [(f"{side}Shoulder", "UpperChest", f"joint-{s}-clavicle", f"joint-{s}-shoulder", f"clavicle_{s}"),
              (f"{side}UpperArm", f"{side}Shoulder", f"joint-{s}-shoulder", f"joint-{s}-elbow", f"upperarm_{s}"),
              (f"{side}LowerArm", f"{side}UpperArm", f"joint-{s}-elbow", f"joint-{s}-hand", f"lowerarm_{s}"),
              (f"{side}Hand", f"{side}LowerArm", f"joint-{s}-hand", f"joint-{s}-finger-3-1", f"hand_{s}")]
        mhname = {1: "thumb", 2: "index", 3: "middle", 4: "ring", 5: "pinky"}
        for f in range(1, 6):
            parent = f"{side}Hand"
            label = "Thumb" if f == 1 else FINGERS[f]
            for i, part in enumerate(PARTS):
                bn = f"{side}{label}{part}"
                t.append((bn, parent, f"joint-{s}-finger-{f}-{i + 1}", f"joint-{s}-finger-{f}-{i + 2}",
                          f"{mhname[f]}_0{i + 1}_{s}"))
                parent = bn
        t += [(f"{side}UpperLeg", "Hips", f"joint-{s}-upper-leg", f"joint-{s}-knee", f"thigh_{s}"),
              (f"{side}LowerLeg", f"{side}UpperLeg", f"joint-{s}-knee", f"joint-{s}-ankle", f"calf_{s}"),
              (f"{side}Foot", f"{side}LowerLeg", f"joint-{s}-ankle", f"joint-{s}-foot-1", f"foot_{s}"),
              (f"{side}Toes", f"{side}Foot", f"joint-{s}-foot-1", f"joint-{s}-toe-2-4", f"ball_{s}")]
    return t


def _up(name):
    """The direction each bone's local z faces (its roll), in the T-pose: forward for the spine, head and legs, up
    for arms, hands and fingers (the back of the hand), up for the feet."""
    if any(k in name for k in ("Arm", "Hand", "Shoulder", "Thumb", "Index", "Middle", "Ring", "Little")):
        return np.array([0.0, 0.0, 1.0])
    if name.endswith(("Foot", "Toes")):
        return np.array([0.0, 0.0, 1.0])
    return np.array([0.0, -1.0, 0.0])


def skeleton(h, P=None):
    """Bones at this body's joints: namespaces with name, parent, head, tail, up (roll) and the MakeHuman bone."""
    P = h.P if P is None else P
    out = []
    for name, parent, a, b, src in bone_table():
        out.append(SimpleNamespace(name=name, parent=parent, head=mh.joint(P, a), tail=mh.joint(P, b), up=_up(name),
                                   src=src))
    return out


_W = None


def weights(bones, n=None):
    """The skin weights (n vertices x bones) from MakeHuman's CC0 game-engine weights, at most MAX_INFLUENCES per
    vertex, normalised. Its root bone's share (if any) goes to the hips."""
    global _W
    if _W is None:
        with open(os.path.join(mh.ROOT, "weights.game_engine.json")) as fh:
            _W = json.load(fh)["weights"]
    n = n or len(mh.base().V)
    col = {b.src: j for j, b in enumerate(bones)}
    col["Root"] = col["pelvis"]
    W = np.zeros((n, len(bones)))
    for bone, pairs in _W.items():
        if not pairs:
            continue
        a = np.asarray(pairs, dtype=np.float64)
        idx = a[:, 0].astype(np.int64)
        keep = idx < n
        np.add.at(W[:, col[bone]], idx[keep], a[keep, 1])
    return limit(W)


def limit(W, k=MAX_INFLUENCES):
    """Keep each row's k largest weights and renormalise (rows with no weight stay zero)."""
    W = W.copy()
    if W.shape[1] > k:
        cut = np.sort(W, axis=1)[:, -k][:, None]
        W[W < cut] = 0.0
        # Ties at the cut can leave more than k; drop the extras from the left.
        over = (W > 0).sum(1) > k
        for i in np.nonzero(over)[0]:
            nz = np.nonzero(W[i])[0]
            order = nz[np.argsort(W[i, nz])]
            W[i, order[:len(nz) - k]] = 0.0
    s = W.sum(1, keepdims=True)
    return np.where(s > 0, W / np.where(s > 0, s, 1), 0.0)
