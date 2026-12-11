"""MakeHuman's CC0 base mesh and shape targets (art-source/makehuman), read with numpy (Claude Code, 12 Dec 2026).

The base mesh (hm08) is one mesh: the body (vertices 0..13379) followed by helper geometry (eyes, eyelashes, teeth,
tongue, tights, skirt, hair) and joint cubes (small boxes whose centres are the skeleton's joints). A target moves a
set of vertices by fixed offsets; a shape is the base plus a weighted sum of targets. The "macro" targets (muscle,
weight, height, proportions, age, ethnic mix) are blended the way MakeHuman blends them (see macro_stack).

Axes: the files use y up, z toward the viewer, decimetres. `to_blender` turns them into metres, z up, facing -y,
the character's left at +x (the builder's axes).
"""
import gzip
import json
import os
from types import SimpleNamespace

import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..",
                                     "art-source", "makehuman"))
NB = 13380                      # body vertices: 0 .. NB-1


def _ranges(spec):
    out = []
    for a, b in spec:
        out.extend(range(a, b + 1))
    return np.array(out, dtype=np.int64)


_BASE = None


def base():
    """The base mesh: V (n x 3, file axes), faces and their UV corners, each face's group, UVs, vertex groups."""
    global _BASE
    if _BASE is not None:
        return _BASE
    V, VT, F, FT, G = [], [], [], [], []
    group = None
    with open(os.path.join(ROOT, "base.obj")) as fh:
        for line in fh:
            if line.startswith("v "):
                V.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                VT.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("g "):
                group = line.split()[1]
            elif line.startswith("f "):
                idx = [p.split("/") for p in line.split()[1:]]
                F.append(tuple(int(a[0]) - 1 for a in idx))
                FT.append(tuple(int(a[1]) - 1 for a in idx))
                G.append(group)
    with open(os.path.join(ROOT, "vertex_groups.json")) as fh:
        groups = {k: _ranges(v) for k, v in json.load(fh).items()}
    mirror = np.arange(len(V))
    with open(os.path.join(ROOT, "hm08.mirror")) as fh:
        for line in fh:
            a = line.split()
            if len(a) >= 2:
                mirror[int(a[0])] = int(a[1])
    _BASE = SimpleNamespace(V=np.array(V), VT=np.array(VT), faces=F, face_uv=FT, face_group=G, groups=groups,
                            mirror=mirror)
    return _BASE


def faces_of(*names):
    """Faces (and their UV corners) in the named face groups; a name ending in '*' matches a prefix."""
    b = base()
    out, uv = [], []
    for f, t, g in zip(b.faces, b.face_uv, b.face_group):
        if g is None:
            continue
        if any(g == n or (n.endswith("*") and g.startswith(n[:-1])) for n in names):
            out.append(f)
            uv.append(t)
    return out, uv


_TARGETS = {}


def target(name):
    """(vertex ids, offsets) of a target, e.g. 'nose/nose-hump-incr'; None if there is no such file."""
    if name in _TARGETS:
        return _TARGETS[name]
    path = os.path.join(ROOT, "targets", name + ".target.gz")
    if not os.path.exists(path):
        _TARGETS[name] = None
        return None
    idx, d = [], []
    for line in gzip.decompress(open(path, "rb").read()).decode().splitlines():
        line = line.strip()
        if not line or line[0] in "#\"":
            continue
        a = line.split()
        idx.append(int(a[0]))
        d.append((float(a[1]), float(a[2]), float(a[3])))
    _TARGETS[name] = (np.array(idx, dtype=np.int64), np.array(d, dtype=np.float64).reshape(-1, 3))
    return _TARGETS[name]


# How each macro slider (0..1) splits between the targets at its ends (MakeHuman's macro.json).
MACRO_PARTS = {
    "gender": [(-0.01, 1.01, "female", "male")],
    "age": [(-0.01, 0.1874998, "baby", "child"), (0.1874999, 0.49998, "child", "young"), (0.49999, 1.01, "young", "old")],
    "muscle": [(-0.01, 0.49998, "minmuscle", "averagemuscle"), (0.49999, 1.01, "averagemuscle", "maxmuscle")],
    "weight": [(-0.01, 0.49998, "minweight", "averageweight"), (0.49999, 1.01, "averageweight", "maxweight")],
    "proportions": [(-0.01, 0.4999, "uncommonproportions", ""), (0.5, 1.01, "", "idealproportions")],
    "height": [(-0.01, 0.49, "minheight", ""), (0.51, 1.01, "", "maxheight")],
}


def _components(name, value):
    out = []
    for lo, hi, low, high in MACRO_PARTS[name]:
        if lo < value < hi:
            t = (value - lo) / (hi - lo)
            if low:
                out.append((low, round(1 - t, 4)))
            if high:
                out.append((high, round(t, 4)))
    return out


def macro_stack(gender=1.0, age=0.5, muscle=0.5, weight=0.5, proportions=0.5, height=0.5, race=None, cutoff=0.01):
    """The weighted macro targets for these slider values (0.5 = average; age 0.5 = 25 years, 1.0 = 90 years).
    Females are not in art-source (only male targets were kept), so gender must stay at 1."""
    race = race or {"caucasian": 1 / 3, "african": 1 / 3, "asian": 1 / 3}
    m = dict(gender=gender, age=age, muscle=muscle, weight=weight, proportions=proportions, height=height)
    c = {k: _components(k, v) for k, v in m.items()}
    stack = []
    for r, rw in race.items():
        for a, aw in c["age"]:
            for g, gw in c["gender"]:
                w = rw * gw * aw
                if w > cutoff:
                    stack.append((f"macrodetails/{r}-{g}-{a}", w))
    for g, gw in c["gender"]:
        for a, aw in c["age"]:
            for mu, mw in c["muscle"]:
                for we, ww in c["weight"]:
                    b = gw * aw * mw * ww
                    if b > cutoff:
                        stack.append((f"macrodetails/universal-{g}-{a}-{mu}-{we}", b))
                    for h, hw in c["height"]:
                        if b * hw > cutoff:
                            stack.append((f"macrodetails/height/{g}-{a}-{mu}-{we}-{h}", b * hw))
                    for p, pw in c["proportions"]:
                        if b * pw > cutoff:
                            stack.append((f"macrodetails/proportions/{g}-{a}-{mu}-{we}-{p}", b * pw))
    return stack


def apply(V, stack):
    """V plus the weighted targets (missing files are skipped, as MakeHuman does for empty ones)."""
    V = np.array(V, dtype=np.float64, copy=True)
    missing = []
    for name, w in stack:
        t = target(name)
        if t is None:
            missing.append(name)
            continue
        idx, d = t
        V[idx] += d * w
    return V, missing


def to_blender(V):
    """File axes (y up, z forward, decimetres) to the builder's (metres, z up, facing -y)."""
    V = np.asarray(V)
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) * 0.1


def joint(V, name):
    """A joint cube's centre, e.g. 'joint-l-knee'."""
    return V[base().groups[name]].mean(0)


def mirrored(name):
    """'l-...' <-> 'r-...' inside a target or joint name."""
    for a, b in (("/l-", "/r-"), ("-l-", "-r-")):
        if a in name:
            return name.replace(a, b)
        if b in name:
            return name.replace(b, a)
    return name
