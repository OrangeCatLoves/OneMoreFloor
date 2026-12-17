"""Builds the five player bodies on MakeHuman's CC0 base mesh, headless in Blender (Claude Code, 12 Dec 2026).

    blender --background --factory-startup --python tools/blender/mannequins/build_humans.py -- --stage faces
Stages:
    faces    each body in its T-pose with eyes, lashes, brows and the painted skin: face close-ups (front, three
             quarter, side) and full-body views in a relaxed stance
Outputs go under --out (default Temp/mannequins).
"""
import argparse
import math
import os
import sys
import time
from types import SimpleNamespace

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from mq import basewear, blend, cards, face, groom, human, mh, pose, relief, sdf, skin, sneaker  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--stage", default="faces")
ap.add_argument("--bodies", default=",".join(human.ORDER))
ap.add_argument("--out", default="Temp/mannequins")
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--tex", type=int, default=2048)
ap.add_argument("--ao", type=int, default=1024, help="ambient-occlusion bake size (0 = none)")
ap.add_argument("--detail", action="store_true", help="also close-ups of mouth, eye, hand and ear")
ap.add_argument("--feet", action="store_true", help="also close-ups of the sneakers")
ap.add_argument("--repaint", default="", help="bodies whose skin to paint again ('all', or names); others reuse "
                                             "skin_<body>.png and stubble_<body>.png from --out if there")
ap.add_argument("--hairtex", type=int, default=2048)
ap.add_argument("--portrait", action="store_true", help="preview renders with portrait lighting (key, dim fill, rim)")
ap.add_argument("--views", default="0,0;-35,0;-90,0;180,0;-140,35", help="hair stage: yaw,pitch;...")
ap.add_argument("--cell", default="440x540", help="hair stage: each view's size")
ap.add_argument("--look", default="AgX - Punchy", help="Blender colour look for previews ('' = none)")
ap.add_argument("--exposure", type=float, default=0.0)
ap.add_argument("--script", default="", help="exec stage: the Python file to run")
ap.add_argument("--bald", action="store_true", help="no hair (checking face shapes)")
ap.add_argument("--keep-gear", dest="keep_gear", action="store_true",
                help="export: keep the clothes already in MannequinData.json (they were fitted to the old bodies)")
opt = ap.parse_args(argv)
OUT = os.path.abspath(opt.out)
os.makedirs(OUT, exist_ok=True)

# The palettes (sRGB, as Unity reads them) and each design's default look (skin tone, hair colour).
SKIN_TONES = [(0.96, 0.84, 0.76), (0.93, 0.78, 0.68), (0.86, 0.68, 0.55), (0.80, 0.60, 0.46), (0.68, 0.48, 0.34),
              (0.55, 0.37, 0.25), (0.45, 0.30, 0.20), (0.36, 0.23, 0.15)]
HAIR_COLOURS = [(0.04, 0.035, 0.03), (0.16, 0.11, 0.08), (0.26, 0.17, 0.11), (0.45, 0.30, 0.17), (0.62, 0.46, 0.28),
                (0.80, 0.66, 0.42), (0.55, 0.22, 0.10), (0.60, 0.60, 0.62)]
DEFAULT_LOOK = {"Lean": (1, 2), "Athletic": (3, 0), "Stocky": (5, 1), "Tall": (0, 4), "Compact": (7, 0),
                # The new five (owner, 17 Dec 2026): each background's usual skin tone and hair colour.
                "Lean2": (4, 0), "Athletic2": (3, 0), "Stocky2": (3, 1), "Tall2": (0, 4), "Compact2": (6, 0)}
SKIN_PREVIEW = {k: SKIN_TONES[v[0]] for k, v in DEFAULT_LOOK.items()}
HAIR_PREVIEW = {k: HAIR_COLOURS[v[1]] for k, v in DEFAULT_LOOK.items()}
SKIN_SMOOTHNESS = 0.6            # Unity's Smoothness for skin (x the texture's alpha)
HAIR_SMOOTHNESS = 0.75           # Unity's Smoothness for hair (x the texture's alpha)
CARD_SMOOTHNESS = 0.32           # the new designs' hair cards (their alpha is the cut-out, so a plain value)
SHOE_SMOOTHNESS = 1.0            # Unity's Smoothness for the sneakers (x the texture's alpha)
EYE_SMOOTHNESS = 0.92
LASH_COLOUR, LASH_SMOOTHNESS = (0.15, 0.13, 0.12), 0.4
TRUNKS_COLOUR, TRUNKS_SMOOTHNESS = (0.06, 0.06, 0.07), 0.2


def linear(c):
    """An sRGB colour (how Unity reads the palette's colours) as linear, for Blender's material inputs."""
    c = np.asarray(c, dtype=np.float64)
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


def log(*a):
    print("HUMANS", *a, flush=True)


def body_faces():
    b = mh.base()
    F = [(f, t) for f, t, g in zip(b.faces, b.face_uv, b.face_group) if g == "body"]
    return [f for f, _ in F], [[tuple(b.VT[i]) for i in t] for _, t in F]


def rest_body(name):
    """The body in its T-pose rest: (h with P = every vertex at rest, bones at rest, weights)."""
    t = time.time()
    h = human.build(name)
    bonesA = human.skeleton(h)
    W = human.weights(bonesA)
    T = pose.tpose(h, bonesA)
    P = pose.deform(h.P, W, bonesA, T)
    faces, _ = body_faces()
    ob = blend.make_mesh("TposeBake", h.P[:mh.NB], faces)
    # Smooth where the skinning blends bones (shoulders, elbows, wrists, hips, knees); nothing on the head.
    mask = np.clip((1.0 - W[:mh.NB].max(1)) / 0.35, 0, 1)
    nb = geo_adj(faces)
    from mq import geo
    mask = np.clip(geo.smooth_values(mask, nb, iterations=3, keep=0.4) * 1.6, 0, 1)
    head = W[:mh.NB, [i for i, b in enumerate(bonesA) if b.name in ("Head", "Neck")]].sum(1)
    mask *= 1 - np.clip(head * 2, 0, 1)
    P[:mh.NB] = blend.corrective_smooth(ob, P[:mh.NB], mask, iterations=10, factor=0.5)
    bpy.data.objects.remove(ob)
    bones = pose.posed_bones(bonesA, T)
    # Back on the ground at the set height (straightening the legs lifts the feet a little).
    ground = P[:mh.NB, 2].min()
    s = h.spec["height"] / (P[:mh.NB, 2].max() - ground)
    off = np.array([0.0, 0.0, ground])
    P = (P - off) * s
    for bn in bones:
        bn.head = (bn.head - off) * s
        bn.tail = (bn.tail - off) * s
    # Standing on the shoes' insoles (the spec's heights are barefoot).
    lift = np.array([0.0, 0.0, sneaker.LIFT])
    P = P + lift
    for bn in bones:
        bn.head = bn.head + lift
        bn.tail = bn.tail + lift
    hr = SimpleNamespace(name=name, spec=h.spec, P=P, lift=sneaker.LIFT)
    hr.joint = lambda j, P=P: mh.joint(P, j)
    log(f"{name}: T-pose rest in {time.time() - t:.1f} s")
    return hr, bones, W


_ADJ = None


def geo_adj(faces):
    global _ADJ
    if _ADJ is None:
        from mq import geo
        _ADJ = geo.adjacency(mh.NB, faces)
    return _ADJ


def bake_ao(ob, size, others=(), distance=0.022, samples=256):
    """Ambient occlusion over `ob`'s UVs (size x size, row 0 = top, 1 = open), within `distance` metres."""
    scene = bpy.context.scene
    engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.device = "CPU"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Bake")
    scene.world.light_settings.distance = distance
    img = bpy.data.images.new("AO", size, size, alpha=False, float_buffer=True)
    mat = bpy.data.materials.new("AOBake")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    saved = list(ob.data.materials)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for o in scene.objects:
        o.hide_render = o is not ob and o not in others and o.type == "MESH"
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    t = time.time()
    bpy.ops.object.bake(type="AO", margin=6, use_clear=True)
    log(f"AO bake {size} in {time.time() - t:.1f} s")
    px = np.array(img.pixels[:], dtype=np.float32).reshape(size, size, 4)[..., 0]
    ob.data.materials.clear()
    for m in saved:
        ob.data.materials.append(m)
    for o in scene.objects:
        o.hide_render = False
    scene.render.engine = engine
    bpy.data.images.remove(img)
    return np.flipud(px)


def blur(a, r):
    """A box blur of radius r texels, twice (close to a Gaussian)."""
    for _ in range(2):
        k = 2 * r + 1
        p = np.pad(a, r, mode="edge")
        c = np.cumsum(np.cumsum(p, 0), 1)
        c = np.pad(c, ((1, 0), (1, 0)))
        a = (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)
    return a


def upsample(a, n):
    """Bilinear resize of a square 2D array to n x n."""
    m = a.shape[0]
    x = (np.arange(n) + 0.5) * m / n - 0.5
    x0 = np.clip(np.floor(x).astype(int), 0, m - 1)
    x1 = np.clip(x0 + 1, 0, m - 1)
    f = np.clip(x - x0, 0, 1)
    rows = a[x0] * (1 - f)[:, None] + a[x1] * f[:, None]
    return rows[:, x0] * (1 - f)[None] + rows[:, x1] * f[None]


def build_head_parts(hr, name):
    """Eyes, lashes and brows as (name, verts, faces, uv or None)."""
    parts = []
    ev, ef, euv = [], [], []
    for s, f in face.eye_frames(hr).items():
        V, F, UV = face.eyeball(f)
        base = len(ev)
        ev.extend(V)
        euv.extend(UV)
        ef.extend([tuple(i + base for i in q) for q in F])
    parts.append(("Eyes", np.array(ev), ef, np.array(euv)))
    lv, lf = face.lashes(hr)
    parts.append(("Lashes", lv, lf, None))
    bv, bf = face.brows(hr, name)
    parts.append(("Brows", bv, bf, None))
    return parts


def scalp_of(hr, Pt):
    """How much hair colour shows on the scalp (skin points Pt): the hair module's mask for the body's style."""
    if opt.bald:
        return np.zeros(len(Pt))
    if hr.spec.get("v2"):
        return cards.scalp_mask(hr, hr.spec["hair"], Pt)
    return groom.stubble_mask(hr.name, hr, Pt)


def beard_of(hr):
    """How much beard shadow the skin gets (0..1): the new designs say; of the originals only Stocky has a beard."""
    return float(hr.spec.get("beard", 1.0 if hr.name == "Stocky" else 0.0))


def skin_for(name, hr, W, bones, body, others=()):
    """The body's skin material: the painted tint texture and stubble mask, cached as PNGs under --out (painted again
    with --repaint)."""
    png = os.path.join(OUT, f"skin_{name}.png")
    mpng = os.path.join(OUT, f"stubble_{name}.png")
    npng = os.path.join(OUT, f"normal_{name}.png")
    v2 = bool(hr.spec.get("v2"))
    again = opt.repaint == "all" or name in opt.repaint.split(",")
    normal_img = None
    if again or not (os.path.exists(png) and os.path.exists(mpng) and (os.path.exists(npng) or not v2)):
        ao = None
        shade = None
        if v2:
            t = time.time()
            nmap, H = relief.maps(hr.P, bones, S=opt.tex, strength=hr.spec.get("definition"))
            shade = relief.cavity(H)
            blend.save_png(nmap, npng)
            normal_img = blend.image_from(nmap, f"T_Normal_{name}", colorspace="Non-Color")
            log(f"{name}: muscle definition in {time.time() - t:.1f} s")
        if opt.ao:
            # Baked with the legs apart: heavy thighs touch in the rest pose, which would leave a dark ring on each
            # inner thigh that shows as soon as the legs move.
            fb, fuv = body_faces()                   # every face (the shown body may have some hidden)
            spread = blend.make_mesh(f"AOBody_{name}", pose.deform(hr.P, W, bones, pose.legs_apart(bones))[:mh.NB], fb,
                                     corner_uv=fuv)
            ao = np.clip(upsample(blur(bake_ao(spread, opt.ao, others=others), 2), opt.tex), 0, 1) ** 0.7
            bpy.data.objects.remove(spread)
        if shade is not None:
            ao = shade if ao is None else ao * shade
        t = time.time()
        img, mask = skin.paint(hr, hr.P, W, bones, S=opt.tex, ao=ao, beard=beard_of(hr),
                               stubble=lambda Pt: scalp_of(hr, Pt),
                               v2=bool(hr.spec.get("v2")))
        log(f"{name}: skin painted in {time.time() - t:.1f} s")
        blend.save_png(img, png)
        blend.save_png(mask, mpng)
        skin_img = blend.image_from(img, f"T_Skin_{name}")
        mask_img = blend.image_from(mask, f"T_Stubble_{name}", colorspace="Non-Color")
    else:
        skin_img = bpy.data.images.load(png)
        mask_img = bpy.data.images.load(mpng)
        if v2:
            normal_img = bpy.data.images.load(npng)
    return blend.skin_material(f"Skin_{name}", skin_img, mask_img, linear(SKIN_PREVIEW[name]),
                               linear(HAIR_PREVIEW[name]), gloss=SKIN_SMOOTHNESS, normal=normal_img)


def head_objects(hr, name, faces):
    """Eyes, lashes, brows, hair (and the beard) for a body at rest, as Blender objects by name."""
    if opt.bald:
        hair_objs = {}
        hair_mat = blend.material(f"Brow_{name}", linear(HAIR_PREVIEW[name]), rough=0.6)
    else:
        hair_objs, hair_mat, tex = build_hair_parts(hr, name, faces)
        blend.save_png(tex, os.path.join(OUT, f"hair_{name}.png"))
    objs = dict(hair_objs)
    eye_img = blend.image_from(face.eye_texture(hr.spec["iris"], face.eye_frames(hr)["l"].radius * face.EYE_FIT),
                               f"T_Eye_{name}")
    for pname, V, F, UV in build_head_parts(hr, name):
        if pname == "Eyes":
            mat = blend.textured_material(f"Eye_{name}", eye_img, rough=1 - EYE_SMOOTHNESS)
            objs[pname] = blend.make_mesh(f"Eyes_{name}", V, F, [mat], uv=UV)
        elif pname == "Lashes":
            objs[pname] = blend.make_mesh(f"Lashes_{name}", V, F, [blend.material("Lash", linear(LASH_COLOUR), rough=1 - LASH_SMOOTHNESS)])
        else:
            objs[pname] = blend.make_mesh(f"Brows_{name}", V, F, [hair_mat], uv=np.tile(groom.BROW_UV, (len(V), 1)))
    return objs


LIFT_COLLAR_CHECK = sneaker.LIFT + 0.050     # report uncovered foot vertices below this

def shoe_texture(name, shoe, f, faces, face_loops, VT, S=1024):
    """The left shoe's texture: each texel's surface point painted (sneaker.paint); also saved to --out."""
    from mq import geo
    tri_v, tri_f, ids, bary = skin.raster(S, faces, face_loops, VT)
    cov = ids >= 0
    tv = tri_v[ids[cov]]
    bw = bary[cov]
    Pt = (shoe.verts[tv] * bw[..., None]).sum(1)
    T, _ = geo.triangles(faces)
    Nv = geo.vertex_normals(shoe.verts, T)
    Nt = (Nv[tv] * bw[..., None]).sum(1)
    part = shoe.part[tri_f[ids[cov]]]
    img = np.zeros((S, S, 4))
    img[cov] = sneaker.paint(shoe, f, Pt, part, Nt)
    img = skin.dilate(img, cov, steps=8)
    blend.save_png(img, os.path.join(OUT, f"shoe_{name}.png"))
    return img


def wear_objects(hr, W, bones, faces):
    """Trunks and both sneakers for a body at rest: (trunks object, the trunks (weights, hidden body vertices), shoes
    object, its weights, the body vertices the shoes hide (a mask))."""
    name = hr.name
    names = [b.name for b in bones]
    tr = basewear.build_trunks(hr, faces, W, bones)
    trunks = blend.make_mesh(f"Trunks_{name}", tr.verts, tr.faces,
                             [blend.material(f"Trunks_{name}", linear(TRUNKS_COLOUR), rough=1 - TRUNKS_SMOOTHNESS)])
    t0 = time.time()
    by = {b.name: b for b in bones}
    f = sneaker.fit(hr.P[:mh.NB], faces, by["LeftToes"].head[1])
    shoe = sneaker.build(f)
    wf = W[:mh.NB, names.index("LeftFoot")] + W[:mh.NB, names.index("LeftToes")]
    wr = W[:mh.NB, names.index("RightFoot")] + W[:mh.NB, names.index("RightToes")]
    hidden = sneaker.hidden_body(hr.P[:mh.NB], shoe, f, 1, wf) | sneaker.hidden_body(hr.P[:mh.NB], shoe, f, -1, wr)
    out = sneaker.outside_foot(hr.P[:mh.NB], wf, shoe, f)
    out = out[hr.P[out, 2] < LIFT_COLLAR_CHECK]
    if len(out):
        Q = hr.P[out]
        log(f"{name}: {len(out)} foot vertices not covered by the shoe, z {Q[:, 2].min() * 1000:.0f}..{Q[:, 2].max() * 1000:.0f} mm, "
            f"y {Q[:, 1].min() * 1000:.0f}..{Q[:, 1].max() * 1000:.0f} mm")
    # UVs on the left shoe, painted per texel; the right shoe is its mirror and shares them.
    tmp = blend.make_mesh("ShoeUV", shoe.verts, shoe.faces, [])
    VT, loops = blend.smart_uv(tmp)
    faces_bl = [tuple(p.vertices) for p in tmp.data.polygons]
    bpy.data.objects.remove(tmp)
    if len(faces_bl) != len(shoe.faces):
        raise RuntimeError("Blender changed the shoe's faces")
    img = shoe_texture(name, shoe, f, faces_bl, loops, VT)
    mat = blend.textured_material(f"Shoes_{name}", blend.image_from(img, f"T_Shoes_{name}"), rough=0.5,
                                  gloss=SHOE_SMOOTHNESS)
    verts, sfaces, cuv, sw = [], [], [], []
    for side in (1, -1):
        V, F = (shoe.verts, faces_bl) if side > 0 else sneaker.mirror(shoe.verts, faces_bl)
        base = len(verts)
        verts.extend(V)
        sfaces.extend([tuple(i + base for i in q) for q in F])
        cuv.extend([[tuple(VT[k]) for k in (lp if side > 0 else lp[::-1])] for lp in loops])
        foot, toes = sneaker.weights(V, f.ball_y)
        w = np.zeros((len(V), len(bones)))
        nm = "Left" if side > 0 else "Right"
        w[:, names.index(f"{nm}Foot")] = foot
        w[:, names.index(f"{nm}Toes")] = toes
        sw.append(w)
    shoes = blend.make_mesh(f"Shoes_{name}", np.array(verts), sfaces, [mat], corner_uv=cuv)
    log(f"{name}: sneakers {len(shoe.faces)} faces each, {sum(len(q) - 2 for q in shoe.faces)} triangles, "
        f"in {time.time() - t0:.1f} s")
    return trunks, tr, shoes, np.vstack(sw), hidden


def copy_object(ob, name, P=None):
    """A copy of a mesh object, optionally with new vertex positions."""
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    bpy.context.scene.collection.objects.link(c)
    if P is not None:
        blend.set_coords(c, P)
    return c


def stage_faces():
    """The review renders: each head with its hair (front, three-quarter, side, back), and the bodies in a relaxed
    stance (front, three-quarter, back). With --detail, close-ups of mouth, eye, hand and ear."""
    names = [n for n in opt.bodies.split(",") if n]
    blend.clear_scene()
    cam = blend.setup_studio(samples=opt.samples, look=opt.look or None, exposure=opt.exposure,
                              portrait=opt.portrait)
    faces, cuv = body_faces()
    cells_face, cells_body = [], []
    groups = []
    for gi, name in enumerate(names):
        hr, bones, W = rest_body(name)
        trunks, tr, shoes, sw, hidden = wear_objects(hr, W, bones, faces)
        tw = tr.weights
        under = hidden.copy()
        under[tr.hidden] = True                      # as in Unity while the trunks are worn
        keep = [i for i, f in enumerate(faces) if not under[list(f)].all()]
        body = blend.make_mesh(f"Body_{name}", hr.P[:mh.NB], [faces[i] for i in keep], corner_uv=[cuv[i] for i in keep])
        heads = head_objects(hr, name, faces)
        body.data.materials.append(skin_for(name, hr, W, bones, body, others=[heads["Eyes"]]))
        log(f"{name}: " + ", ".join(f"{k} {len(v.data.polygons)}" for k, v in heads.items()) +
            f", Trunks {len(trunks.data.polygons)}, Shoes {len(shoes.data.polygons)}, body faces hidden by the shoes "
            f"{len(faces) - len(keep)}")
        # The relaxed stance: the head's parts stay where they are; trunks and shoes follow their weights.
        rel = pose.relaxed(bones)
        Pr = pose.deform(hr.P, W, bones, rel)
        relaxed = [copy_object(body, f"BodyRelaxed_{name}", Pr[:mh.NB])]
        relaxed += [copy_object(o, f"{k}R_{name}") for k, o in heads.items()]
        relaxed += [copy_object(trunks, f"TrunksR_{name}", pose.deform(blend.coords(trunks), tw, bones, rel)),
                    copy_object(shoes, f"ShoesR_{name}", pose.deform(blend.coords(shoes), sw, bones, rel))]
        groups.append((name, hr, [body] + list(heads.values()), relaxed))
    cw, ch = 480, 560
    for name, hr, head_objs, body_objs in groups:
        e = face.eye_frames(hr)
        mid = 0.5 * (e["l"].centre + e["r"].centre)
        box = (mid + np.array([-0.12, -0.13, -0.17]), mid + np.array([0.12, 0.16, 0.14]))
        for yaw in (0, -35, -90, 180):
            f = os.path.join(OUT, f"_c_{name}_{yaw}.png")
            blend.shoot(cam, head_objs, yaw, f, cw, ch, lens=85, box=box)
            cells_face.append(f)
    blend.contact_sheet(cells_face, 4, cw, ch, os.path.join(OUT, "faces.jpg"))
    bw, bh = 400, 820
    for yaw in (0, -35, 180):
        for name, hr, head_objs, body_objs in groups:
            f = os.path.join(OUT, f"_b_{name}_{yaw}.png")
            blend.shoot(cam, body_objs, yaw, f, bw, bh, lens=60,
                        box=(np.array([-0.5, -0.3, 0.0]), np.array([0.5, 0.3, 1.98])))
            cells_body.append(f)
    blend.contact_sheet(cells_body, len(groups), bw, bh, os.path.join(OUT, "bodies.jpg"))
    if opt.feet:
        cells = []
        for name, hr, head_objs, body_objs in groups:
            shoe = [o for o in body_objs if o.name.startswith("ShoesR_")][0]
            V = blend.coords(shoe)
            V = V[V[:, 0] > 0]
            box = (V.min(0) - [0.02, 0.02, 0.0], V.max(0) + [0.02, 0.02, 0.06])
            for yaw, pitch in ((-30, 10), (-90, 0), (0, 8), (-25, 55), (150, 12)):
                f = os.path.join(OUT, f"_f_{name}_{yaw}_{pitch}.png")
                blend.shoot(cam, body_objs, yaw, f, 480, 400, lens=85, box=box, pitch=pitch)
                cells.append(f)
        blend.contact_sheet(cells, 5, 480, 400, os.path.join(OUT, "feet.jpg"))
    if opt.detail:
        cells = []
        for name, hr, head_objs, body_objs in groups:
            e = face.eye_frames(hr)
            mid = 0.5 * (e["l"].centre + e["r"].centre)
            el = e["l"].centre
            hand = hr.joint("joint-l-upper-leg")
            for objs, yaw, box in ((head_objs, 0, (mid + [-0.035, -0.06, -0.105], mid + [0.035, 0.0, -0.05])),
                                   (head_objs, -20, (el + [-0.03, -0.04, -0.022], el + [0.03, 0.0, 0.03])),
                                   (body_objs, -50, (hand + [0.0, -0.15, -0.30], hand + [0.25, 0.15, 0.05])),
                                   (head_objs, 110, (mid + [0.03, 0.0, -0.10], mid + [0.12, 0.14, 0.06]))):
                f = os.path.join(OUT, f"_d_{name}_{len(cells)}.png")
                blend.shoot(cam, objs, yaw, f, 480, 480, lens=85, box=box)
                cells.append(f)
        blend.contact_sheet(cells, 4, 480, 480, os.path.join(OUT, "detail.jpg"))
    log("wrote faces.jpg and bodies.jpg")


GROOM = {}          # each body's hair and beard (for the beard's weights)


def build_hair_parts(hr, name, faces):
    """Hair (and the beard) with the body's hair texture: (objects by name, the texture)."""
    t = time.time()
    if hr.spec.get("v2"):
        style = hr.spec["hair"]
        strs, _ = cards.strands(hr, style)
        V, F, UV, N, _ = cards.cards(strs, style)
        tex = cards.texture(S=opt.hairtex)
        img = blend.image_from(tex, f"T_Hair_{name}")
        mat = blend.cutout_material(f"Hair_{name}", img, tint=linear(HAIR_PREVIEW[name]), rough=1 - CARD_SMOOTHNESS)
        ob = blend.make_mesh(f"Hair_{name}", V, F, [mat], uv=UV)
        blend.set_normals(ob, N)
        GROOM[name] = SimpleNamespace(hair=SimpleNamespace(verts=V, faces=F, uv=UV, normals=N), beard=None)
        log(f"{name}: hair cards {len(strs)}, {len(F)} quads, in {time.time() - t:.1f} s")
        return {"Hair": ob}, mat, tex
    hair = groom.build_hair(hr, name)
    beard = groom.build_beard(hr, faces) if name == "Stocky" else None
    tex = groom.hair_texture(hair, beard, S=opt.hairtex)
    hcuv, buv = groom.mesh_uv(hair, beard)
    img = blend.image_from(tex, f"T_Hair_{name}")
    mat = blend.textured_material(f"Hair_{name}", img, rough=0.5, tint=linear(HAIR_PREVIEW[name]),
                                  gloss=HAIR_SMOOTHNESS)
    GROOM[name] = SimpleNamespace(hair=hair, beard=beard)
    objs = {"Hair": blend.make_mesh(f"Hair_{name}", hair.verts, hair.faces, [mat], corner_uv=hcuv)}
    if beard is not None:
        objs["Beard"] = blend.make_mesh(f"Beard_{name}", beard.verts, beard.faces, [mat], uv=buv)
    log(f"{name}: hair in {time.time() - t:.1f} s ({', '.join(f'{k} {len(v.data.polygons)}' for k, v in objs.items())})")
    return objs, mat, tex


def stage_hair():
    """Heads with hair, brows, lashes and eyes, from the --views angles (quick checks while tuning hair)."""
    names = [n for n in opt.bodies.split(",") if n]
    blend.clear_scene()
    cam = blend.setup_studio(samples=opt.samples, look=opt.look or None, exposure=opt.exposure,
                              portrait=opt.portrait)
    faces, cuv = body_faces()
    cells = []
    cw, ch = (int(v) for v in opt.cell.split("x"))
    views = [tuple(float(a) for a in v.split(",")) for v in opt.views.split(";")]
    for name in names:
        hr, bones, W = rest_body(name)
        body = blend.make_mesh(f"Body_{name}", hr.P[:mh.NB], faces, corner_uv=cuv)
        heads = head_objects(hr, name, faces)
        body.data.materials.append(skin_for(name, hr, W, bones, body, others=[heads["Eyes"]]))
        objs = [body] + list(heads.values())
        e = face.eye_frames(hr)
        mid = 0.5 * (e["l"].centre + e["r"].centre)
        box = (mid + np.array([-0.12, -0.13, -0.17]), mid + np.array([0.12, 0.16, 0.14]))
        for yaw, pitch in views:
            f = os.path.join(OUT, f"_h_{name}_{yaw}_{pitch}.png")
            blend.shoot(cam, objs, yaw, f, cw, ch, lens=85, box=box, pitch=pitch)
            cells.append(f)
    blend.contact_sheet(cells, len(views), cw, ch, os.path.join(OUT, "hair.jpg"))
    log("wrote hair.jpg")


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CHAR_DIR = os.path.join(ROOT, "Assets", "_OneMoreFloor", "Art", "Shared", "Characters")
UNITY_DIR = os.path.join(CHAR_DIR, "Mannequins")


def to_unity(p):
    """Builder space (z up, facing -y, left +x) to Unity's (y up, facing +z, left -x)."""
    return [round(float(-p[0]), 5), round(float(p[2]), 5), round(float(-p[1]), 5)]


def limit_influences(W, n=4):
    """At most n bones per vertex (Unity's default), renormalised."""
    W = np.asarray(W, float).copy()
    if W.shape[1] > n:
        cut = np.argsort(-W, axis=1)[:, n:]
        np.put_along_axis(W, cut, 0.0, axis=1)
    s_ = W.sum(1, keepdims=True)
    return W / np.where(s_ > 0, s_, 1)


def nearest_weights(V, P, W, cand):
    """Each point takes the skin weights of the nearest candidate body vertex."""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(cand))
    for i, c in enumerate(cand):
        kd.insert(P[c], i)
    kd.balance()
    return W[np.array([cand[kd.find(v)[1]] for v in V])]


def body_anchors(hr, bones):
    """Where pets sit, with the bone each follows: on the left shoulder, and hovering by the right of the head."""
    by = {b.name: b for b in bones}
    sh = by["LeftUpperArm"].head
    x = 0.86 * sh[0]
    P = hr.P[:mh.NB]
    near = ((np.abs(P[:, 0] - x) < 0.015) & (np.abs(P[:, 1] - sh[1] - 0.005) < 0.02) & (np.abs(P[:, 2] - sh[2]) < 0.15))
    top = P[near, 2].max()
    e = face.eye_frames(hr)
    eye = 0.5 * (e["l"].centre + e["r"].centre)
    return {"ShoulderPet": ("LeftShoulder", np.array([x, sh[1] + 0.005, top + 0.040])),
            "HoverPet": ("UpperChest", np.array([-(sh[0] + 0.16), eye[1] - 0.02, eye[2] + 0.03]))}


def stage_export():
    """The bodies for Unity: one FBX each (the Humanoid skeleton; the body, eyes, lashes, brows, hair, beard, trunks
    and sneakers bound to it), their textures, and MannequinData.json (bodies and palettes; the pets carried over;
    the clothes come back with the gear stage)."""
    import json
    import shutil
    sys.path.insert(0, os.path.dirname(HERE))
    import export_unity
    names = [n for n in opt.bodies.split(",") if n]
    tex_dir = os.path.join(UNITY_DIR, "Textures")
    os.makedirs(tex_dir, exist_ok=True)
    faces, cuv = body_faces()
    entries = {}
    for name in names:
        blend.clear_scene()
        t = time.time()
        hr, bones, W = rest_body(name)
        bn = [b.name for b in bones]
        trunks, tr, shoes, sw, hidden = wear_objects(hr, W, bones, faces)
        keep = [i for i, f in enumerate(faces) if not hidden[list(f)].all()]
        body = blend.make_mesh("Body", hr.P[:mh.NB], [faces[i] for i in keep], corner_uv=[cuv[i] for i in keep])
        blend.add_id_uv(body, np.arange(mh.NB))
        heads = head_objects(hr, name, faces)
        skin_for(name, hr, W, bones, body, others=[heads["Eyes"]])        # paints the skin, or reuses it
        Wb = limit_influences(W[:mh.NB])
        head = bn.index("Head")
        cand = np.where(Wb[:, head] + Wb[:, bn.index("Neck")] > 0.05)[0]
        parts = [(body, Wb)]
        for k, ob in heads.items():
            ob.name = k
            if k == "Hair":
                w = nearest_weights(blend.coords(ob), hr.P[:mh.NB], Wb, cand)
            elif k == "Beard":
                src = GROOM[name].beard.src
                a = np.array([q[0] for q in src])
                b_ = np.array([q[1] for q in src])
                tt = np.array([q[2] for q in src])[:, None]
                w = limit_influences(W[a] * (1 - tt) + W[b_] * tt)
            else:
                w = np.zeros((len(ob.data.vertices), len(bones)))
                w[:, head] = 1.0
            parts.append((ob, w))
        trunks.name, shoes.name = "Trunks", "Shoes"
        parts += [(trunks, limit_influences(tr.weights)), (shoes, sw)]
        arm = blend.make_armature("Armature", bones)
        for ob, w in parts:
            blend.bind(ob, arm, w, bones)
        path = os.path.join(UNITY_DIR, f"SK_Mannequin_{name}.fbx")
        export_unity.export_character(path, arm, [ob for ob, _ in parts])
        for kind, src_png in (("Skin", f"skin_{name}.png"), ("Stubble", f"stubble_{name}.png"),
                              ("Hair", f"hair_{name}.png"), ("Shoes", f"shoe_{name}.png")):
            shutil.copyfile(os.path.join(OUT, src_png), os.path.join(tex_dir, f"T_Mannequin_{kind}_{name}.png"))
        blend.save_png(face.eye_texture(hr.spec["iris"], face.eye_frames(hr)["l"].radius * face.EYE_FIT),
                       os.path.join(tex_dir, f"T_Mannequin_Eye_{name}.png"))
        skin_i, hair_i = DEFAULT_LOOK[name]
        entries[name] = {"name": name, "file": f"SK_Mannequin_{name}", "skinTone": skin_i, "hairColour": hair_i,
                         "height": round(float(hr.P[:mh.NB, 2].max()), 4),
                         "trunksHidden": [int(i) for i in tr.hidden],
                         "anchors": [{"name": k, "bone": v[0], "position": to_unity(v[1])}
                                     for k, v in body_anchors(hr, bones).items()]}
        log(f"exported {path}: " + ", ".join(f"{ob.name} {len(ob.data.polygons)}" for ob, _ in parts) +
            f" in {time.time() - t:.1f} s")
    data_path = os.path.join(CHAR_DIR, "MannequinData.json")
    old = json.load(open(data_path, encoding="utf8")) if os.path.exists(data_path) else {}
    bodies = [entries.get(b["name"], b) for b in old.get("bodies", [])]
    bodies += [e for n, e in entries.items() if n not in {b["name"] for b in bodies}]
    bodies.sort(key=lambda b: human.ORDER.index(b["name"]))
    pets = [i for i in old.get("items", []) if i["slot"] == "Pet"]
    pet_pieces = {p for i in pets for p in i["pieces"]}
    look = {"skinSmoothness": SKIN_SMOOTHNESS, "hairSmoothness": HAIR_SMOOTHNESS, "shoeSmoothness": SHOE_SMOOTHNESS,
            "eyeSmoothness": EYE_SMOOTHNESS, "lashColour": LASH_COLOUR, "lashSmoothness": LASH_SMOOTHNESS,
            "trunksColour": TRUNKS_COLOUR, "trunksSmoothness": TRUNKS_SMOOTHNESS}
    data = {"version": 2, "skinTones": SKIN_TONES, "hairColours": HAIR_COLOURS, "look": look, "bodies": bodies,
            "items": [i for i in old.get("items", []) if i["slot"] != "Pet" and opt.keep_gear] + pets,
            "materials": [m for m in old.get("materials", []) if m["piece"] in pet_pieces or opt.keep_gear]}
    with open(data_path, "w", encoding="utf8", newline="\n") as fh:
        json.dump(data, fh, separators=(",", ":"))
    log(f"wrote {data_path}: {len(bodies)} bodies, {len(data['items'])} items")


t0 = time.time()
def stage_exec():
    """Dev hook: run a Python file (--script) with this module's names (rest_body, wear_objects, ...)."""
    exec(compile(open(opt.script, encoding="utf8").read(), opt.script, "exec"), globals())


{"faces": stage_faces, "hair": stage_hair, "export": stage_export, "exec": stage_exec}[opt.stage]()
log(f"done in {time.time() - t0:.0f} s")
