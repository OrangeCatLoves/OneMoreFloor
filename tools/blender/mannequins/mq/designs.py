"""The new five mannequins (owner, 17 Dec 2026): each design's background, build and look, and the fit that gives his
face and body the measured averages for that background, height and build (Claude Code, 18 Dec 2026). numpy only.

The originals (human.SPECS, git tag mannequins-original-5) stay as they are; these are built beside them.

How a design is made:
1. MakeHuman's macros give the starting shape: the background's blend of MakeHuman's three ethnic base shapes, and
   the build's muscle, fat, height and proportions. No stylisation (the originals' 30% larger eye openings are gone).
2. Fixed "definition" for every face: less facial fat, no eye bags or double chin, a straighter nose bridge, a firmer
   chin. Attractive faces are close to the average in proportion, symmetric and, in men, somewhat masculine
   (Langlois JH, Roggman LA. Attractive faces are only average. Psychol Sci 1990; 1(2): 115-121. Rhodes G. The
   evolutionary psychology of facial beauty. Annu Rev Psychol 2006; 57: 199-226).
3. Body fit: MakeHuman's measurement targets (chest, waist, hips, shoulders, arms, thighs, calves, neck, leg length)
   are solved so the body's tapes land on the design's ANSUR II percentiles (anthro.measure_body).
4. Face fit: the head's and face's shape targets and the head's size are solved so every caliper measure lands on
   the surveys' average for his background, his height and the weight from step 3 (anthro.face_targets), moved by the
   design's `push` (in SDs, all within half an SD: a slightly stronger jaw and cheekbones, a slightly narrower nose),
   with the nose's angles toward the male norms.

The solver is a bounded, damped Gauss-Newton on the misses in SDs plus a cost on each slider's size (so it prefers
the smallest change). Results are saved in fits.json next to build_humans.py, so builds don't solve again.
"""
import json
import os
import time
from types import SimpleNamespace

import numpy as np

from mq import anthro, human, mh

FIT_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fits.json")
ORDER = ["Lean2", "Athletic2", "Stocky2", "Tall2", "Compact2"]


def both(name, w=1.0):
    return human.both(name, w)


# Every new face: less fat, no bags or double chin, a straighter bridge, a firmer chin, a defined upper lip.
# (MakeHuman's cheekbone target moves the cheekbones forward, not outward, so it is a fixed touch here, not fitted.)
DEFINITION = {"head/head-fat-decr": 0.35, **both("cheek/l-cheek-volume-decr", 0.3), "neck/neck-double-decr": 0.6,
              **both("eyes/l-eye-bag-decr", 0.5), "nose/nose-hump-decr": 0.25, "nose/nose-point-width-decr": 0.2,
              "chin/chin-prominent-incr": 0.25, "mouth/mouth-cupidsbow-incr": 0.3,
              **both("cheek/l-cheek-bones-incr", 0.3)}

# Body targets are ANSUR II percentiles. Colours: iris in linear RGB; skin and hair are indexes into the builder's
# palettes (build_humans.SKIN_TONES / HAIR_COLOURS).
DESIGNS = {
    "Lean2": dict(
        label="Lean", group="SouthAsian", height=1.81, background="South Asian",
        build="slim runner, lightly toned", hair="quiff", beard=0.30,
        race={"caucasian": 0.65, "african": 0.20, "asian": 0.15},
        macro=dict(muscle=0.62, weight=0.30, height=0.62, proportions=0.75, age=0.5),
        body={"chest_circ": 30, "waist_circ": 8, "buttock_circ": 15, "bideltoid": 50, "biceps_flexed": 30,
              "thigh_circ": 15, "calf_circ": 30, "neck_circ": 30},
        push={"jaw_width": 0.3, "face_width": 0.2, "mouth_width": 0.2, "nose_width": -0.3},
        extra={"stomach/stomach-tone-incr": 0.4},
        definition=dict(chest=0.6, abs=0.9, arms=0.6, back=0.7, legs=1.0),
        iris=(0.10, 0.055, 0.025)),
    "Athletic2": dict(
        label="Athletic", group="Asian", height=1.82, background="East Asian",
        build="fitness model: broad shoulders, narrow waist, defined abs", hair="two-block", beard=0.0,
        race={"asian": 0.85, "caucasian": 0.10, "african": 0.05},
        macro=dict(muscle=0.85, weight=0.45, height=0.66, proportions=0.85, age=0.5),
        body={"chest_circ": 60, "waist_circ": 20, "buttock_circ": 30, "bideltoid": 90, "biceps_flexed": 85,
              "thigh_circ": 35, "calf_circ": 45, "neck_circ": 55},
        push={"jaw_width": 0.4, "face_width": 0.3, "mouth_width": 0.2, "nose_width": -0.2},
        extra={"stomach/stomach-tone-incr": 0.8, "torso/torso-vshape-incr": 0.3},
        definition=dict(chest=1.0, abs=1.0, arms=1.0, back=1.0, legs=1.0),
        iris=(0.09, 0.05, 0.022)),
    "Stocky2": dict(
        label="Stocky", group="Hispanic", height=1.745, background="Latino",
        build="powerlifter: thick chest and neck, a little softness", hair="crew", beard=1.0,
        race={"caucasian": 0.55, "asian": 0.35, "african": 0.10},
        macro=dict(muscle=0.85, weight=0.75, height=0.35, proportions=0.6, age=0.55),
        body={"chest_circ": 93, "waist_circ": 70, "buttock_circ": 75, "bideltoid": 85, "biceps_flexed": 93,
              "thigh_circ": 85, "calf_circ": 75, "neck_circ": 93},
        push={"jaw_width": 0.45, "face_width": 0.2, "mouth_width": 0.2, "nose_width": -0.1},
        extra={},
        definition=dict(chest=0.7, abs=0.25, arms=0.8, back=0.9, legs=0.7),
        iris=(0.12, 0.065, 0.028)),
    "Tall2": dict(
        label="Tall", group="White", height=1.95, background="Northern European",
        build="long-limbed basketball build, moderate muscle", hair="side-part", beard=0.4,
        race={"caucasian": 0.95, "african": 0.025, "asian": 0.025},
        macro=dict(muscle=0.68, weight=0.42, height=1.0, proportions=0.8, age=0.52),
        body={"chest_circ": 50, "waist_circ": 30, "buttock_circ": 40, "bideltoid": 75, "biceps_flexed": 55,
              "thigh_circ": 45, "calf_circ": 40, "neck_circ": 50},
        push={"jaw_width": 0.4, "face_width": 0.25, "mouth_width": 0.15, "nose_width": -0.2},
        extra={"stomach/stomach-tone-incr": 0.4},
        definition=dict(chest=0.7, abs=0.7, arms=0.75, back=0.7, legs=0.85),
        iris=(0.16, 0.30, 0.48)),
    "Compact2": dict(
        label="Compact", group="Black", height=1.68, background="Black (African American)",
        build="boxer: dense muscle", hair="twists", beard=0.15,
        race={"african": 0.80, "caucasian": 0.20},
        macro=dict(muscle=0.85, weight=0.55, height=0.15, proportions=0.6, age=0.5),
        body={"chest_circ": 65, "waist_circ": 30, "buttock_circ": 50, "bideltoid": 70, "biceps_flexed": 75,
              "thigh_circ": 55, "calf_circ": 60, "neck_circ": 70},
        push={"jaw_width": 0.4, "face_width": 0.2, "mouth_width": 0.1, "nose_width": -0.25},
        extra={"stomach/stomach-tone-incr": 0.6},
        definition=dict(chest=0.9, abs=1.0, arms=1.0, back=0.9, legs=0.8),
        iris=(0.07, 0.04, 0.02)),
}


# ------------------------------------------------------------------ the sliders the fits move

def _param(key, neg, pos, lo=-1.0, hi=1.0, prior=0.6, step=0.04):
    """A signed slider: below zero applies `neg` targets, above zero `pos` (dicts target -> factor). `step` is the
    solver's finite-difference step."""
    return SimpleNamespace(key=key, neg=neg, pos=pos, lo=lo, hi=hi, prior=prior, step=step)


def _pair(key, base, lo="decr", hi="incr", sym=False, **kw):
    a, b = f"{base}-{lo}", f"{base}-{hi}"
    return _param(key, both(a) if sym else {a: 1.0}, both(b) if sym else {b: 1.0}, **kw)


BODY_PARAMS = [
    _pair("chest", "torso/measure-bust-circ", prior=1.0),
    _pair("waist", "torso/measure-waist-circ", prior=1.0),
    _pair("hips", "torso/measure-hips-circ", prior=1.0),
    _pair("shoulders", "torso/measure-shoulder-dist", prior=1.0),
    _pair("delts", "arms/l-upperarm-shoulder-muscle", sym=True, prior=1.0),
    _pair("arms", "arms/measure-upperarm-circ", prior=1.0),
    _pair("thighs", "legs/measure-thigh-circ", prior=1.0),
    _pair("calves", "legs/measure-calf-circ", prior=1.0),
    _pair("neck", "neck/measure-neck-circ", prior=1.0),
    _pair("legs", "legs/upperlegs-height", prior=1.0),
]
BODY_MEASURES = ["chest_circ", "waist_circ", "buttock_circ", "bideltoid", "biceps_flexed", "thigh_circ", "calf_circ",
                 "neck_circ", "crotch_ratio"]

FACE_PARAMS = [
    _param("head_size", {}, {}, lo=-0.15, hi=0.15, prior=0.05, step=0.01),       # the whole head's scale - 1
    _pair("head_w", "head/head-scale-horiz"),
    _pair("head_h", "head/head-scale-vert"),
    _pair("head_d", "head/head-scale-depth"),
    _pair("head_back", "head/head-back-scale-depth"),
    # The jaw's width: MakeHuman's triangular head shape widens the jaw and narrows the forehead (negative: the
    # inverted triangle); its square shape widens both. (Its jaw-bone target moves the jaw angle down, not out.)
    _param("jaw_tri", {"head/head-invertedtriangular": 1.0}, {"head/head-triangular": 1.0}),
    _param("square", {}, {"head/head-square": 1.0}, lo=0.0),
    _pair("chin_h", "chin/chin-height"),
    _pair("chin_w", "chin/chin-width"),
    _pair("temples", "forehead/forehead-temple"),
    _pair("nose_w", "nose/nose-scale-horiz"),
    _pair("nose_flare", "nose/nose-flaring"),
    _pair("nose_len", "nose/nose-scale-vert"),
    _pair("nose_depth", "nose/nose-scale-depth"),
    _pair("nose_greek", "nose/nose-greek"),
    _pair("nose_tip", "nose/nose-point", lo="down", hi="up"),
    _pair("septum", "nose/nose-septumangle"),
    _pair("mouth_w", "mouth/mouth-scale-horiz", prior=1.0),
    _pair("eyes_apart", "eyes/l-eye-trans", lo="in", hi="out", sym=True),
    _pair("brow", "eyebrows/eyebrows-trans", lo="backward", hi="forward"),
    # The lower face in profile: the chin's projection, the mouth set back or forward, the neck's depth.
    _pair("chin_prom", "chin/chin-prominent"),
    _param("mouth_back", {"mouth/mouth-trans-forward": 1.0}, {"mouth/mouth-trans-backward": 1.0}),
    _pair("neck_depth", "neck/neck-scale-depth"),
]
# The eyelids, fitted last: their opening from the front against the clinical norms (anthro.EYELIDS).
EYE_PARAMS = [
    _pair("lid1", "eyes/l-eye-height1", sym=True, prior=1.0, step=0.15),
    _pair("lid2", "eyes/l-eye-height2", sym=True, prior=1.0, step=0.15),
    _pair("lid3", "eyes/l-eye-height3", sym=True, prior=1.0, step=0.15),
    _pair("push1", "eyes/l-eye-push1", lo="in", hi="out", sym=True, prior=1.0, step=0.15),
    _pair("push2", "eyes/l-eye-push2", lo="in", hi="out", sym=True, prior=1.0, step=0.15),
]
EYE_MEASURES = ["mrd1", "mrd2", "fissure"]
FACE_MEASURES = ["face_width", "jaw_width", "face_length", "ipd", "mouth_width", "nose_width", "nose_protrusion",
                 "nose_length", "head_breadth", "head_length", "head_circ", "forehead_width", "nasofrontal",
                 "nasolabial", "eline_ul", "eline_ll", "cma"]
CROTCH_SD = 0.012          # ANSUR II: SD of crotch height / stature among men, about 0.012


class Model:
    """A design's shape as a function of the fitted sliders."""

    def __init__(self, name):
        self.name = name
        self.d = DESIGNS[name]
        b = mh.base()
        st = mh.macro_stack(gender=1.0, race=self.d["race"], **self.d["macro"])
        fixed = dict(DEFINITION)
        for k, w in self.d.get("extra", {}).items():
            fixed[k] = fixed.get(k, 0.0) + w
        st += list(fixed.items())
        self.V0, missing = mh.apply(b.V, st)
        if missing:
            raise RuntimeError(f"{name}: missing targets {missing}")
        self._dense = {}
        self.x = {p.key: 0.0 for p in BODY_PARAMS + FACE_PARAMS + EYE_PARAMS}

    def dense(self, t):
        if t not in self._dense:
            got = mh.target(t)
            if got is None:
                raise RuntimeError(f"missing target {t}")
            a = np.zeros_like(self.V0)
            a[got[0]] = got[1]
            self._dense[t] = a
        return self._dense[t]

    def stack(self, x=None):
        """The fitted sliders as (target, weight) pairs."""
        x = self.x if x is None else x
        out = {}
        for p in BODY_PARAMS + FACE_PARAMS + EYE_PARAMS:
            w = x.get(p.key, 0.0)
            for t, f in (p.pos if w > 0 else p.neg).items():
                out[t] = out.get(t, 0.0) + abs(w) * f
        return out

    def shape(self, x=None):
        x = self.x if x is None else x
        V = self.V0.copy()
        for t, w in self.stack(x).items():
            if w:
                V += w * self.dense(t)
        P = human._to_height(mh.to_blender(V), self.d["height"])
        k = 1.0 + x.get("head_size", 0.0)
        if abs(k - 1.0) > 1e-9:
            P = human._scale_head(P, k)
            P = human._to_height(P, self.d["height"])
        return P


_W = {}


def measure(P, which):
    """The fit's measures on a shape: 'body' (ANSUR), 'face' (NIOSH/ANSUR) or 'eyes' (the lids), as a dict."""
    if which == "face":
        return anthro.measure_face(P)
    if which == "eyes":
        return anthro.eye_opening(P)
    h = SimpleNamespace(P=P)
    bones = human.skeleton(h)
    if "W" not in _W:
        _W["W"] = human.weights(bones)
    return anthro.measure_body(P, bones, _W["W"])


def body_targets(name):
    d = DESIGNS[name]
    t = {k: (anthro.percentile(k, p), anthro.ANSUR_SD[k]) for k, p in d["body"].items()}
    t["crotch_ratio"] = (anthro.ANSUR_RATIO[d["group"]]["crotch"], CROTCH_SD)
    return t


def face_targets(name, weight_kg):
    d = DESIGNS[name]
    t = anthro.face_targets(d["group"], d["height"] * 1000, weight_kg)
    t = {k: (mu + d["push"].get(k, 0.0) * sd, sd) for k, (mu, sd) in t.items()}
    for k, (mu, tol) in anthro.PROFILE.items():
        t[k] = (mu, tol)
    t.update(anthro.ELINE.get(d["group"], anthro.ELINE_DEFAULT))
    t.update(anthro.NECK)
    return t


def eye_targets(name):
    t = dict(anthro.EYELIDS)
    if DESIGNS[name]["group"] == "Asian":
        t.update(anthro.EYELIDS_ASIAN)
    return t


def solve(model, params, which, targets, iterations=10, log=print):
    """Damped Gauss-Newton with bounds on the misses (in SDs) plus each slider's size over its prior."""
    keys = [p.key for p in params]
    lo = np.array([p.lo for p in params])
    hi = np.array([p.hi for p in params])
    prior = np.array([p.prior for p in params])
    names = [k for k in targets if k in {"face": FACE_MEASURES, "body": BODY_MEASURES, "eyes": EYE_MEASURES}[which]]
    mu = np.array([targets[k][0] for k in names])
    sd = np.array([targets[k][1] for k in names])

    def resid(xv):
        x = dict(model.x)
        x.update(zip(keys, xv))
        m = measure(model.shape(x), which)
        return np.concatenate([(np.array([m[k] for k in names]) - mu) / sd, xv / prior]), m

    xv = np.array([model.x[k] for k in keys])
    r, m = resid(xv)
    lam = 1e-2
    for it in range(iterations):
        J = np.zeros((len(r), len(xv)))
        for i in range(len(xv)):
            step = params[i].step
            if xv[i] + step > hi[i]:
                step = -step
            e = xv.copy()
            e[i] += step
            J[:, i] = (resid(e)[0] - r) / step
        g = J.T @ r
        A = J.T @ J
        improved = False
        for _ in range(6):
            delta = -np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-6), g)
            xn = np.clip(xv + delta, lo, hi)
            rn, mn = resid(xn)
            if rn @ rn < r @ r:
                xv, r, m = xn, rn, mn
                lam = max(lam / 3, 1e-4)
                improved = True
                break
            lam *= 4
        miss = r[:len(names)]
        log(f"  {which} fit {it + 1}: cost {r @ r:.3f}, worst miss {names[int(np.argmax(np.abs(miss)))]} "
            f"{miss[np.argmax(np.abs(miss))]:+.2f} SD")
        if not improved or np.abs(miss).max() < 0.1:
            break
    model.x.update(zip(keys, xv))
    return m


def fit(name, log=print):
    """Solve a design's body, then face, twice over (the head's size moves the body's scale a little)."""
    t0 = time.time()
    model = Model(name)
    bt = body_targets(name)
    for rnd in range(2):
        mb = solve(model, BODY_PARAMS, "body", bt, log=log)
        ft = face_targets(name, mb["weight"])
        mf = solve(model, FACE_PARAMS, "face", ft, log=log)
        me = solve(model, EYE_PARAMS, "eyes", eye_targets(name), log=log)
    P = model.shape()
    mb, mf = measure(P, "body"), measure(P, "face")
    log(f"{name}: fitted in {time.time() - t0:.0f} s")
    return dict(sliders={k: round(float(v), 4) for k, v in model.x.items()}, body=mb, face=mf, eyes=me,
                body_targets=bt, face_targets=face_targets(name, mb["weight"]), eye_targets=eye_targets(name))


def save(results):
    old = {}
    if os.path.exists(FIT_FILE):
        with open(FIT_FILE) as fh:
            old = json.load(fh)
    old.update(results)
    with open(FIT_FILE, "w", newline="\n") as fh:
        json.dump(old, fh, indent=1, sort_keys=True, default=float)


def fitted(name):
    with open(FIT_FILE) as fh:
        return json.load(fh)[name]


def close_mouth(P, squeeze=0.75, band=0.002, fade=0.006, push=0.0022):
    """Close the lips (MakeHuman's rest mouth is slightly parted: the lips' edges curl in over a band about 4 mm
    tall, which reads as an open mouth). Near the line where the lips meet, heights are pulled toward the line
    (by `squeeze` within `band` of it, fading out by `fade`), and the curled-in edges come forward by up to `push`,
    so the lips meet at a thin line. Body vertices only; the teeth stay behind."""
    from mq import face, geo, skin
    e = face.eye_frames(SimpleNamespace(P=P))
    mid = 0.5 * (e["l"].centre + e["r"].centre)
    xs, top, line, bot, half, front = skin.lip_curves(P, mid)
    B = P[:mh.NB] - mid
    ax = np.abs(B[:, 0])
    zl = np.interp(ax, xs, line)
    d = B[:, 2] - zl
    behind = B[:, 1] - np.interp(ax, xs, front)
    across = 1 - geo.sstep(ax, half * 0.95, half * 1.15)
    shallow = 1 - geo.sstep(behind, 0.010, 0.016)              # not the inside of the mouth
    w = across * shallow * (1 - geo.sstep(np.abs(d), band, fade))
    out = B.copy()
    out[:, 2] = zl + d * (1 - squeeze * w)
    curl = geo.sstep(behind, 0.001, 0.004) * (1 - geo.sstep(np.abs(d), 0.0015, 0.004)) * across * shallow
    out[:, 1] -= push * curl
    P = P.copy()
    P[:mh.NB] = out + mid
    return P


def build(name):
    """A new design's body (the same namespace as human.build): the macros, the definition and the saved fit, with
    the mouth closed."""
    model = Model(name)
    model.x.update(fitted(name)["sliders"])
    P = close_mouth(model.shape())
    d = DESIGNS[name]
    spec = dict(height=d["height"], iris=d["iris"], label=d["label"], hair=d["hair"], beard=d["beard"], v2=True,
                definition=d["definition"])
    h = SimpleNamespace(name=name, spec=spec, P=P)
    h.joint = lambda j, P=P: mh.joint(P, j)
    return h
