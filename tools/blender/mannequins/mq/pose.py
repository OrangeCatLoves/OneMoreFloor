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
