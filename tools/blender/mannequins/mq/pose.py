"""Posing the MakeHuman bodies with their skeleton (Claude Code, 12 Dec 2026), numpy only.

MakeHuman's base mesh stands in an A-pose (arms 50 degrees down, elbows bent forward, feet apart). Unity's Humanoid
rig treats the bind pose as its T-pose, so each body is re-posed into a T-pose before anything is fitted to it:
arms straight out along x, palms down, fingers straight, legs straight down, feet flat. `tpose` gives each bone's
world rotation for that; `deform` moves the vertices with the skin weights (linear blend skinning). The builder then
smooths the bent joints (Blender's Corrective Smooth) and makes the result the rest shape.

A pose here is a dict: bone name -> 3x3 world rotation of that bone relative to its rest orientation, about its own
head. Bones not listed keep their parent's rotation.
"""
import numpy as np


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def arc(a, b):
    """The smallest rotation taking direction a to direction b."""
    a, b = unit(a), unit(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    s = np.linalg.norm(v)
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        # Opposite: turn half a circle about any axis perpendicular to a.
        p = unit(np.cross(a, [1.0, 0.0, 0.0] if abs(a[0]) < 0.9 else [0.0, 1.0, 0.0]))
        return 2 * np.outer(p, p) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c) / (s * s))


def frame(x, z):
    """A rotation whose columns are x, (z cross x) and z, with z made perpendicular to x."""
    x = unit(x)
    z = unit(np.asarray(z) - np.dot(z, x) * x)
    return np.stack([x, np.cross(z, x), z], 1)


def axis_angle(axis, degrees):
    a = unit(axis)
    t = np.radians(degrees)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def world(bones, pose):
    """Every bone's world rotation (inheriting from its parent where the pose doesn't set it) and its posed head:
    returns (dict name -> R, dict name -> head)."""
    by = {b.name: b for b in bones}
    R, H = {}, {}
    for b in bones:                                    # parents come before children in bone_table order
        if b.parent is None:
            R[b.name] = pose.get(b.name, np.eye(3))
            H[b.name] = b.head.copy()
            continue
        p = by[b.parent]
        Rp, Hp = R[b.parent], H[b.parent]
        H[b.name] = Hp + Rp @ (b.head - p.head)
        R[b.name] = pose.get(b.name, Rp)
    return R, H


def deform(P, W, bones, pose):
    """Linear blend skinning of points P (n x 3) with weights W (n x bones)."""
    R, H = world(bones, pose)
    out = np.zeros_like(P)
    for j, b in enumerate(bones):
        w = W[:, j]
        idx = np.nonzero(w)[0]
        if len(idx) == 0:
            continue
        out[idx] += w[idx, None] * ((P[idx] - b.head) @ R[b.name].T + H[b.name])
    return out


def posed_bones(bones, pose):
    """Copies of the bones at their posed heads and tails (their up vectors turned too)."""
    from types import SimpleNamespace
    R, H = world(bones, pose)
    out = []
    for b in bones:
        r = R[b.name]
        out.append(SimpleNamespace(name=b.name, parent=b.parent, head=H[b.name], tail=H[b.name] + r @ (b.tail - b.head),
                                   up=b.up, src=getattr(b, "src", None)))
    return out


def tpose(h, bones):
    """The pose taking MakeHuman's A-pose to a T-pose (see the module notes)."""
    J = h.joint
    by = {b.name: b for b in bones}
    pose = {}
    down = np.array([0.0, 0.0, -1.0])
    for s, side, sx in (("l", "Left", 1.0), ("r", "Right", -1.0)):
        out = np.array([sx, 0.0, 0.0])
        # Arm: upper arm straight out, forearm in line with it.
        ua, la, hand = by[f"{side}UpperArm"], by[f"{side}LowerArm"], by[f"{side}Hand"]
        Ru = arc(ua.tail - ua.head, out)
        pose[ua.name] = Ru
        Rl = arc(Ru @ (la.tail - la.head), out) @ Ru
        pose[la.name] = Rl
        # Hand: from the wrist to the middle knuckle along the arm, the back of the hand up.
        wrist = J(f"joint-{s}-hand")
        long_axis = J(f"joint-{s}-finger-3-1") - wrist
        across = J(f"joint-{s}-finger-2-1") - J(f"joint-{s}-finger-5-1")       # index knuckle minus little knuckle
        back = sx * np.cross(across, long_axis)
        a_now = Rl @ long_axis
        b_now = Rl @ back
        Rh = frame(out, [0.0, 0.0, 1.0]) @ frame(a_now, b_now).T @ Rl
        pose[hand.name] = Rh
        # Fingers: each segment flattened into the hand's plane (straight), keeping its spread.
        for label in ("Index", "Middle", "Ring", "Little"):
            parent_R = Rh
            for part in ("Proximal", "Intermediate", "Distal"):
                bn = by[f"{side}{label}{part}"]
                e = parent_R @ (bn.tail - bn.head)
                flat = e - np.dot(e, [0, 0, 1.0]) * np.array([0, 0, 1.0])
                if part != "Proximal":
                    # Later segments line up with the proximal one (no sideways kinks).
                    flat = pose[f"{side}{label}Proximal"] @ (by[f"{side}{label}Proximal"].tail - by[f"{side}{label}Proximal"].head)
                R = arc(e, flat) @ parent_R
                pose[bn.name] = R
                parent_R = R
        # Thumb: keeps its place relative to the hand.
        # Legs: straight down (only the sideways spread is removed); feet keep their rest orientation, flat.
        th, ca = by[f"{side}UpperLeg"], by[f"{side}LowerLeg"]
        d = th.tail - th.head
        Rt = arc(d, [0.0, d[1], d[2]])
        pose[th.name] = Rt
        e = Rt @ (ca.tail - ca.head)
        pose[ca.name] = arc(e, [0.0, e[1], e[2]]) @ Rt
        pose[f"{side}Foot"] = np.eye(3)
        pose[f"{side}Toes"] = np.eye(3)
    return pose


def relaxed(bones, arm_down=72.0, elbow=12.0, curl=18.0):
    """An idle stance from the T-pose: arms down at the sides (slightly forward), elbows a little bent, fingers loosely
    curled. For renders of how the bind pose deforms in the game's most common pose."""
    by = {b.name: b for b in bones}
    pose = {}
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        fwd = np.array([0.0, -1.0, 0.0])
        Ru = axis_angle(fwd, -sx * arm_down) @ axis_angle([0, 0, 1.0], -sx * 8.0)      # 8 degrees forward
        pose[f"{side}UpperArm"] = Ru
        # Elbow bends the forearm forward, about the arm's local up axis turned with it.
        Rl = axis_angle(Ru @ np.array([0, 0, 1.0]), -sx * elbow) @ Ru
        pose[f"{side}LowerArm"] = Rl
        # Lowering the arms turns the palms (down in the T-pose) to face the thighs, as arms hang.
        Rh = Rl
        pose[f"{side}Hand"] = Rh
        for label in ("Index", "Middle", "Ring", "Little", "Thumb"):
            R = Rh
            for part in ("Proximal", "Intermediate", "Distal"):
                bn = by[f"{side}{label}{part}"]
                d = R @ unit(bn.tail - bn.head)
                bend_axis = np.cross(d, R @ np.array([0, 0, 1.0]))
                c = curl * (0.6 if label == "Thumb" else 1.0) * (1.0 if part == "Proximal" else 1.3)
                R = axis_angle(bend_axis, -c) @ R
                pose[bn.name] = R
    return pose


def legs_apart(bones, degrees=20.0):
    """The rest pose with each leg swung out sideways (for baking: the thighs don't touch)."""
    return {"LeftUpperLeg": axis_angle([0, 1.0, 0], -degrees), "RightUpperLeg": axis_angle([0, 1.0, 0], degrees)}


# ------------------------------------------------------------------ expressive poses (Claude Code, 19 Dec 2026)

# Each limb's hinge at rest, as the axis a positive turn about bends it (elbows bend the forearm forward, knees the
# shin back).
HINGE = {("Left", "arm"): (0.0, 0.0, -1.0), ("Right", "arm"): (0.0, 0.0, 1.0),
         ("Left", "leg"): (1.0, 0.0, 0.0), ("Right", "leg"): (1.0, 0.0, 0.0)}
CHAIN = {"arm": ("UpperArm", "LowerArm", "Hand"), "leg": ("UpperLeg", "LowerLeg", "Foot")}


def two_bone(S, T, b1, b2, h0, pole):
    """World rotations (R1, R2) for a two-bone limb whose first joint is at S, reaching for T: the middle joint
    (elbow, knee) bends toward `pole`; the hinge stays a hinge (no twist between the two bones)."""
    S, T, pole = (np.asarray(x, dtype=np.float64) for x in (S, T, pole))
    a0 = unit(b1.tail - b1.head)
    c0 = unit(b2.tail - b2.head)
    l1 = float(np.linalg.norm(b1.tail - b1.head))
    l2 = float(np.linalg.norm(b2.tail - b2.head))
    h0 = unit(np.asarray(h0) - np.dot(h0, a0) * a0)
    g0 = np.cross(h0, a0)
    D = float(np.linalg.norm(T - S))
    D = min(max(D, abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
    u = unit(T - S)
    p = unit(pole - np.dot(pole, u) * u)
    al = np.arccos(np.clip((l1 * l1 + D * D - l2 * l2) / (2 * l1 * D), -1, 1))
    E = S + l1 * (np.cos(al) * u + np.sin(al) * p)
    a = unit(E - S)
    f = unit(S + u * D - E)
    g = f - np.dot(f, a) * a
    g = unit(g) if np.linalg.norm(g) > 1e-6 else -p
    h = np.cross(a, g)
    R1 = np.stack([a, g, h], 1) @ np.stack([a0, g0, h0], 1).T
    c = R1 @ c0
    phi = np.degrees(np.arctan2(np.dot(h, np.cross(c, f)), np.dot(c, f)))
    return R1, axis_angle(h, phi) @ R1


class Poser:
    """A pose built up step by step: local turns (about rest-frame axes, in the parent's posed frame), limbs aimed by
    angle or reaching for points (two-bone IK), and a shift of the whole body (offset, applied after skinning).
    Targets are world points, offset included; feet planted where they stand at rest unless told otherwise."""

    def __init__(self, bones):
        self.bones = bones
        self.by = {b.name: b for b in bones}
        self.local = {}
        self.fixed = {}
        self.offset = np.zeros(3)

    def turn(self, name, axis, degrees):
        self.local[name] = axis_angle(axis, degrees) @ self.local.get(name, np.eye(3))
        return self

    def rotations(self):
        R = {}
        for b in self.bones:
            if b.name in self.fixed:
                R[b.name] = self.fixed[b.name]
            else:
                Rp = R[b.parent] if b.parent else np.eye(3)
                R[b.name] = Rp @ self.local.get(b.name, np.eye(3))
        return R

    def heads(self):
        """Posed joint positions (offset included) and world rotations."""
        R = self.rotations()
        _, H = world(self.bones, R)
        return {k: v + self.offset for k, v in H.items()}, R

    def reach(self, side, chain, target, pole, end=None):
        """The limb's end joint (wrist, ankle) to target; end: the hand's or foot's world rotation (default: carried
        on from the forearm, or for a foot, level as at rest)."""
        n1, n2, n3 = (f"{side}{x}" for x in CHAIN[chain])
        H, _ = self.heads()
        R1, R2 = two_bone(H[n1] - self.offset, np.asarray(target) - self.offset, self.by[n1], self.by[n2],
                          HINGE[(side, chain)], pole)
        self.fixed[n1], self.fixed[n2] = R1, R2
        if end is not None:
            self.fixed[n3] = end
        elif chain == "leg":
            self.fixed[n3] = np.eye(3)
        else:
            self.fixed.pop(n3, None)
        return self

    def plant(self, side, step=(0.0, 0.0, 0.0), toe_out=0.0, pole=(0.0, -1.0, 0.0)):
        """A foot on the ground where it stands at rest (moved by step), turned out by toe_out degrees."""
        foot = self.by[f"{side}Foot"]
        sx = 1.0 if side == "Left" else -1.0
        return self.reach(side, "leg", foot.head + np.asarray(step), pole,
                          end=axis_angle([0, 0, 1.0], sx * toe_out))

    def arm(self, side, down, forward=8.0, elbow=12.0, ext=0.0):
        """An arm by angles (as in `relaxed`): down from level (negative: raised), forward, the elbow bent; ext turns
        the arm outward about itself first (90: the palm faces forward and the elbow bends the forearm up)."""
        sx = 1.0 if side == "Left" else -1.0
        Ru = axis_angle([0, -1.0, 0], -sx * down) @ axis_angle([0, 0, 1.0], -sx * forward) @ axis_angle([1.0, 0, 0],
                                                                                                     -ext)
        self.fixed[f"{side}UpperArm"] = Ru
        self.fixed[f"{side}LowerArm"] = axis_angle(Ru @ np.array([0, 0, 1.0]), -sx * elbow) @ Ru
        self.fixed.pop(f"{side}Hand", None)
        return self

    def hand_frame(self, side, along, back):
        """A hand's world rotation from where its fingers point (along) and the back of the hand faces (back)."""
        by = self.by
        h = by[f"{side}Hand"]
        x0 = unit(h.tail - h.head)
        self.fixed[f"{side}Hand"] = frame(along, back) @ frame(x0, [0, 0, 1.0]).T
        return self

    def hand(self, side, axis, degrees):
        """Turn a hand at the wrist (about a world axis), after its forearm is set."""
        R = self.rotations()
        self.fixed[f"{side}Hand"] = axis_angle(axis, degrees) @ R[f"{side}LowerArm"]
        return self

    def curl(self, degrees, thumb=0.6):
        """Fingers loosely curled (local turns, as in `relaxed`)."""
        for side in ("Left", "Right"):
            for label in ("Index", "Middle", "Ring", "Little", "Thumb"):
                for part in ("Proximal", "Intermediate", "Distal"):
                    bn = self.by.get(f"{side}{label}{part}")
                    if bn is None:
                        continue
                    d = unit(bn.tail - bn.head)
                    c = degrees * (thumb if label == "Thumb" else 1.0) * (1.0 if part == "Proximal" else 1.3)
                    self.turn(bn.name, np.cross(d, [0, 0, 1.0]), -c)
        return self

    def deform(self, P, W):
        return deform(P, W, self.bones, self.rotations()) + self.offset
