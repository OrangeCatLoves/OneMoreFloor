"""The Humanoid skeleton and skin weights for any body (Claude Code, 10 Dec 2026).

Bone names are Unity's Humanoid names, so Unity maps them without guessing. Every body has the same bones in the
same hierarchy; the joints sit at that body's own joint centres (from mq.body landmarks). The rest pose is a T-pose.

Weights come from where each template vertex sits on its part (mq.topo tags), so every body gets the same weights
per vertex. That is what lets clothing copy the weights of the skin beneath it.
"""
from types import SimpleNamespace

import numpy as np

from mq.sdf import unit, v3

SIDES = {1: "Left", -1: "Right"}
FINGER_NAMES = ["Index", "Middle", "Ring", "Little"]
PARTS = ["Proximal", "Intermediate", "Distal"]
MAX_INFLUENCES = 4


def smooth(x, a, b):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _m(p, s):
    return v3(p[0] * s, p[1], p[2])


def skeleton(body):
    """Bones as (name, parent, head, tail, roll axis). Positions in metres, Blender axes."""
    L, p = body.L, body.p
    span = p.shoulder_z - p.hip_z
    bones = []

    def add(name, parent, head, tail, up):
        bones.append(SimpleNamespace(name=name, parent=parent, head=np.asarray(head, float), tail=np.asarray(tail, float),
                                     up=np.asarray(up, float)))

    fwd, upz = v3(0, -1, 0), v3(0, 0, 1)
    hips = v3(0, 0.010, p.hip_z + 0.045)
    spine = v3(0, 0.018, p.hip_z + 0.20 * span)
    chest = v3(0, 0.022, p.hip_z + 0.45 * span)
    upper = v3(0, 0.024, p.hip_z + 0.72 * span)
    neck = v3(0, 0.026, 0.5 * (p.neck_front_z + p.neck_back_z) - 0.005)
    head = v3(0, 0.014, L.eye[2] - 0.080 * p.head_scale)
    add("Hips", None, hips, spine, fwd)
    add("Spine", "Hips", spine, chest, fwd)
    add("Chest", "Spine", chest, upper, fwd)
    add("UpperChest", "Chest", upper, neck, fwd)
    add("Neck", "UpperChest", neck, head, fwd)
    add("Head", "Neck", head, v3(0, 0.010, p.crown_z), fwd)
    for s, side in SIDES.items():
        sh = _m(L.shoulder, s)
        add(f"{side}Shoulder", "UpperChest", _m(v3(0.030, 0.006, p.shoulder_z + 0.026), s), sh, upz)
        add(f"{side}UpperArm", f"{side}Shoulder", sh, _m(L.elbow, s), upz)
        add(f"{side}LowerArm", f"{side}UpperArm", _m(L.elbow, s), _m(L.wrist, s), upz)
        knuckle = v3(L.knuckles_x, L.wrist[1] - 0.006, L.wrist[2] - 0.002)
        add(f"{side}Hand", f"{side}LowerArm", _m(L.wrist, s), _m(knuckle, s), upz)
        for name, fing in zip(FINGER_NAMES, L.fingers):
            pts = [_m(q, s) for q in fing.points]
            parent = f"{side}Hand"
            for i, part in enumerate(PARTS):
                bname = f"{side}{name}{part}"
                add(bname, parent, pts[i], pts[i + 1], upz)
                parent = bname
        pts = [_m(q, s) for q in L.thumb.points]
        parent = f"{side}Hand"
        for i, part in enumerate(PARTS):
            bname = f"{side}Thumb{part}"
            add(bname, parent, pts[i], pts[i + 1], upz)
            parent = bname
        hip = _m(L.hip, s)
        knee = _m(L.knee, s)
        ankle = _m(L.ankle, s)
        ball = _m(v3(L.ankle[0] + 0.004, -0.095, 0.026), s)
        toe = _m(v3(L.ankle[0] + 0.008, -0.165, 0.022), s)
        add(f"{side}UpperLeg", "Hips", hip, knee, fwd)
        add(f"{side}LowerLeg", f"{side}UpperLeg", knee, ankle, fwd)
        add(f"{side}Foot", f"{side}LowerLeg", ankle, ball, upz)
        add(f"{side}Toes", f"{side}Foot", ball, toe, upz)
    return bones


def shoulder_share(ax, z, shoulder_x, shoulder_z, arm=False):
    """The upper arm's share of a vertex near the shoulder: 0 on the chest, 1 past the deltoid (by distance out
    from the midline). Torso vertices fade to none below the armpit, so lowering the arm doesn't drag the side of the
    chest or the hips (wide bodies reach the arm's x range all the way down)."""
    w = smooth(ax, shoulder_x - 0.080, shoulder_x + 0.030)
    if not arm:
        w = w * smooth(z, shoulder_z - 0.17, shoulder_z - 0.05)
    return w


def _joint_fractions(points):
    pts = np.asarray(points)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    c = np.cumsum(seg) / seg.sum()
    return c[:-1]                                   # where the 2nd and 3rd bones start, as fractions


def weights(body, mesh, bones):
    """A (vertices x bones) weight matrix: at most MAX_INFLUENCES per vertex, each row summing to 1."""
    L, p = body.L, body.p
    names = [b.name for b in bones]
    col = {n: i for i, n in enumerate(names)}
    head = {b.name: b.head for b in bones}
    P = mesh.positions()
    n = len(P)
    W = np.zeros((n, len(bones)))
    part = np.array(mesh.part)
    side = np.array(mesh.side)
    u = np.array(mesh.u)
    kk = np.array(mesh.k)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    sx = np.where(x >= 0, 1, -1)
    sname = np.where(sx > 0, "Left", "Right")

    def put(idx, bone_names, w):
        """Add weight w (array over idx) to the bone named per vertex (an array of names or one name)."""
        if isinstance(bone_names, str):
            W[idx, col[bone_names]] += w
        else:
            for b in np.unique(bone_names):
                sel = bone_names == b
                W[idx[sel], col[b]] += np.broadcast_to(w, idx.shape)[sel]

    # ---- the spine chain, by height (torso, shoulder slopes, crotch)
    zs, zc, zu, zn = (head[b][2] for b in ("Spine", "Chest", "UpperChest", "Neck"))
    def spine_split(idx, scale):
        zz = z[idx]
        a = smooth(zz, zs - 0.045, zs + 0.045)
        b = smooth(zz, zc - 0.055, zc + 0.055)
        c = smooth(zz, zu - 0.055, zu + 0.055)
        d = smooth(zz, zn - 0.015, zn + 0.035)
        put(idx, "Hips", scale * (1 - a))
        put(idx, "Spine", scale * (a - b))
        put(idx, "Chest", scale * (b - c))
        put(idx, "UpperChest", scale * (c - d))
        put(idx, "Neck", scale * d)

    torso = np.where(np.isin(part, ["torso", "shoulder", "armroot"]))[0]
    # Around each shoulder the upper arm's share is one smooth field of position: none on the chest, all of it
    # past the deltoid, rising across the torso's window and the two rings into the arm. The armpit follows less.
    sh_x = p.shoulder_x
    zt = z[torso]
    a_x = np.abs(x[torso])
    arm_share = shoulder_share(a_x, zt, sh_x, p.shoulder_z)
    to_clav = 0.40 * smooth(a_x, 0.045, 0.12) * smooth(zt, p.shoulder_z - 0.08, p.shoulder_z + 0.02) * (1 - arm_share)
    spine_split(torso, 1.0 - to_clav - arm_share)
    put(torso, np.char.add(sname[torso], "Shoulder"), to_clav)
    put(torso, np.char.add(sname[torso], "UpperArm"), arm_share)
    # The bottom two torso rings share with the thighs, so bending the hip doesn't crease at one line.
    for ring_u, share in ((0.0, 0.40), (0.07, 0.12)):
        ring = torso[(u[torso] == ring_u) & (part[torso] == "torso")]
        move = share * smooth(np.abs(x[ring]), 0.015, 0.07)
        W[ring] *= (1 - move)[:, None]
        put(ring, np.char.add(sname[ring], "UpperLeg"), move)
    crotch = np.where(part == "crotch")[0]
    put(crotch, "Hips", np.full(len(crotch), 0.7))
    put(crotch, "LeftUpperLeg", np.full(len(crotch), 0.15))
    put(crotch, "RightUpperLeg", np.full(len(crotch), 0.15))

    # ---- arms
    arm = np.where(part == "arm")[0]
    ua = u[arm]
    sd = np.where(side[arm] > 0, "Left", "Right")
    # The deltoid's rings finish the shoulder field (the rest goes to the clavicle, as it would by the field).
    w_sh = 1.0 - shoulder_share(np.abs(x[arm]), z[arm], p.shoulder_x, p.shoulder_z, arm=True)
    w_la = smooth(ua, 0.86, 1.14)
    w_hand = 0.40 * smooth(ua, 1.84, 2.0)
    put(arm, np.char.add(sd, "Shoulder"), w_sh)
    put(arm, np.char.add(sd, "UpperArm"), (1 - w_sh) * (1 - w_la))
    put(arm, np.char.add(sd, "LowerArm"), (1 - w_sh) * w_la - w_hand)
    put(arm, np.char.add(sd, "Hand"), w_hand)

    # ---- hands: palm, knuckles and webs, fingers, thumbs
    hand = np.where(part == "hand")[0]
    sd = np.where(side[hand] > 0, "Left", "Right")
    w_fore = 0.2 * (1 - smooth(u[hand], 0.16, 0.36))
    put(hand, np.char.add(sd, "LowerArm"), w_fore)
    rest = 1 - w_fore
    # Knuckles and webs lean on the nearest finger's first bone; the thumb's window leans on the thumb.
    for s, side_name in SIDES.items():
        hs = hand[side[hand] == s]
        if not len(hs):
            continue
        bases = np.array([_m(f.points[0], s) for f in L.fingers])
        d = np.linalg.norm(P[hs][:, None, :] - bases[None], axis=2)
        nearest = d.argmin(1)
        knuckle = smooth(u[hs], 0.70, 1.0) * 0.45
        tb = _m(L.thumb.points[0], s)
        thumb = 0.35 * (1 - smooth(np.linalg.norm(P[hs] - tb, axis=1), 0.010, 0.030))
        thumb *= (u[hs] <= 0.56)
        r = rest[np.searchsorted(hand, hs)]
        put(hs, f"{side_name}Hand", r * (1 - knuckle - thumb))
        for i, fname in enumerate(FINGER_NAMES):
            sel = nearest == i
            put(hs[sel], f"{side_name}{fname}Proximal", (r * knuckle)[sel])
        put(hs, f"{side_name}ThumbProximal", r * thumb)
    for part_name, axes in (("finger", None), ("thumb", None)):
        idx = np.where(part == part_name)[0]
        for s, side_name in SIDES.items():
            for k in range(5):
                sel = idx[(side[idx] == s) & (kk[idx] == k)]
                if not len(sel):
                    continue
                fing = L.thumb if k == 4 else L.fingers[k]
                fname = "Thumb" if k == 4 else FINGER_NAMES[k]
                j1, j2 = _joint_fractions(fing.points)
                t = u[sel]
                w_hand = 0.30 * (1 - smooth(t, 0.0, 0.14))
                w_int = smooth(t, j1 - 0.06, j1 + 0.06)
                w_dis = smooth(t, j2 - 0.05, j2 + 0.05)
                put(sel, f"{side_name}Hand", w_hand)
                put(sel, f"{side_name}{fname}Proximal", (1 - w_hand) * (1 - w_int))
                put(sel, f"{side_name}{fname}Intermediate", (1 - w_hand) * (w_int - w_dis))
                put(sel, f"{side_name}{fname}Distal", (1 - w_hand) * w_dis)

    # ---- legs
    leg = np.where(part == "leg")[0]
    ul = u[leg]
    sd = np.where(side[leg] > 0, "Left", "Right")
    w_hips = 0.30 * (1 - smooth(ul, 0.10, 0.30))
    w_low = smooth(ul, 0.90, 1.10)
    w_foot = smooth(ul, 1.86, 2.10)
    put(leg, "Hips", w_hips)
    put(leg, np.char.add(sd, "UpperLeg"), (1 - w_hips) * (1 - w_low))
    put(leg, np.char.add(sd, "LowerLeg"), (1 - w_hips) * w_low * (1 - w_foot))
    put(leg, np.char.add(sd, "Foot"), (1 - w_hips) * w_low * w_foot)

    # ---- neck and head
    neck = np.where(part == "neck")[0]
    un = u[neck]
    put(neck, "UpperChest", 0.5 * (1 - smooth(un, 0.0, 0.38)))
    put(neck, "Head", 0.4 * smooth(un, 0.38, 0.72))
    put(neck, "Neck", 1 - 0.5 * (1 - smooth(un, 0.0, 0.38)) - 0.4 * smooth(un, 0.38, 0.72))
    hd = np.where(part == "head")[0]
    w_n = 0.2 * (1 - smooth(u[hd], -0.098, -0.070))
    put(hd, "Neck", w_n)
    put(hd, "Head", 1 - w_n)

    # ---- tidy: no negatives, keep the strongest four, rows sum to 1
    W = np.clip(W, 0.0, None)
    if MAX_INFLUENCES:
        order = np.argsort(-W, axis=1)
        drop = order[:, MAX_INFLUENCES:]
        np.put_along_axis(W, drop, 0.0, axis=1)
    W[W < 0.004] = 0.0
    sums = W.sum(1, keepdims=True)
    missing = np.where(sums[:, 0] <= 0)[0]
    if len(missing):
        raise ValueError(f"{len(missing)} vertices have no weights, e.g. parts {set(part[missing][:10])}")
    return W / sums
