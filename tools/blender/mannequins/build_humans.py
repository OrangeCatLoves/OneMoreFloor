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

from mq import basewear, blend, cards, costumes, face, geo, groom, human, mh, pose, relief, sdf, skin, sneaker, suits, wear  # noqa: E402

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
ap.add_argument("--styles", default="stunt,puffer,mascot", help="suits stage: the outfits to build")
ap.add_argument("--suit-tex", dest="suit_tex", type=int, default=2048, help="suits stage: the suit's texture size")
ap.add_argument("--part-tex", dest="part_tex", type=int, default=1024, help="suits stage: other parts' texture size")
ap.add_argument("--lineup", action="store_true", help="suits stage: also every body side by side, in team colours")
ap.add_argument("--shots", default="turn,poses,hero,faces,teams,detail", help="costumes stage: which renders")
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



# ------------------------------------------------------------------ suits (the owner's style test, 18 Dec 2026)

def painted_material(name, base, mg, nrm=None):
    """Unity's Lit inputs: Base Map (sRGB), Metallic Map (R = metallic, A = smoothness), Normal Map."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = base
    nt.links.new(tb.outputs["Color"], b.inputs["Base Color"])
    mg.colorspace_settings.name = "Non-Color"
    mg.alpha_mode = "CHANNEL_PACKED"
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = mg
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs[0], b.inputs["Metallic"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs[0], b.inputs["Roughness"])
    if nrm is not None:
        nrm.colorspace_settings.name = "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = nrm
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.space = "TANGENT"
        nm.uv_map = "UVMap"
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def paint_object(ob, S, paint, height=None, rest=None, face_part=None, save=None):
    """UV-unwrap a mesh and paint its textures from rest positions (rest: per vertex, default its own):
    paint(X, N, part) -> colour (sRGB), smoothness, metallic, height (unused; `height(X)` makes the normal map).
    Returns the material (and writes PNGs as save_*.png if save). paint may be a list (e.g. one per team colour):
    then every one is painted over the same unwrap and normal map, the first is assigned, and the list returned."""
    many = isinstance(paint, (list, tuple))
    paints = list(paint) if many else [paint]
    t = time.time()
    VT, loops = blend.smart_uv(ob)
    me = ob.data
    faces = [tuple(p.vertices) for p in me.polygons]
    Vr = blend.coords(ob)
    X0 = Vr if rest is None else np.asarray(rest)
    T, _ = geo.triangles(faces)
    VN = geo.vertex_normals(Vr, T)
    tri_v, tri_f, ids, bary = skin.raster(S, faces, loops, VT)
    tri_t = np.array([(lp[0], lp[k], lp[k + 1]) for lp in loops for k in range(1, len(lp) - 1)])
    cov = ids >= 0
    tri = ids[cov]
    bc = bary[cov].astype(np.float64)
    cor = tri_v[tri]
    X = (X0[cor] * bc[..., None]).sum(1)
    N = sdf.unit((VN[cor] * bc[..., None]).sum(1))
    fp = None if face_part is None else np.asarray(face_part)[tri_f[tri]]
    maps = []
    for fn in paints:
        col, sm, metal, _ = fn(X, N, fp)
        base = np.zeros((S, S, 4))
        base[..., 3] = 1.0
        base[cov, :3] = col
        mg = np.zeros((S, S, 4))
        mg[cov, 0] = metal
        mg[cov, 3] = sm
        maps.append((skin.dilate(base, cov, steps=8), skin.dilate(mg, cov, steps=8)))
    base, mg = maps[0]
    nrm = None
    if height is not None:
        # Tangent frames per triangle (dX/du, dX/dv), the height's slope along them, as a tangent-space normal.
        Xa = X0[tri_v]
        Wa = VT[tri_t]
        e1, e2 = Xa[:, 1] - Xa[:, 0], Xa[:, 2] - Xa[:, 0]
        d1, d2 = Wa[:, 1] - Wa[:, 0], Wa[:, 2] - Wa[:, 0]
        det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)
        Tt = ((e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None])[tri]
        Bt = ((e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None])[tri]
        Th = sdf.unit(Tt - (Tt * N).sum(1)[:, None] * N)
        Bh = np.cross(N, Th)
        Bh *= np.sign((Bh * Bt).sum(1) + 1e-12)[:, None]
        e = 0.0004
        dT = (height(X + e * Th) - height(X - e * Th)) / (2 * e)
        dB = (height(X + e * Bh) - height(X - e * Bh)) / (2 * e)
        nts = sdf.unit(np.stack([-dT, -dB, np.ones(len(X))], 1))
        nrm = np.zeros((S, S, 4))
        nrm[..., :3] = (0.5, 0.5, 1.0)
        nrm[..., 3] = 1.0
        nrm[cov, :3] = 0.5 + 0.5 * nts
        nrm = skin.dilate(nrm, cov, steps=8)
    name = ob.name
    nimg = blend.image_from(nrm, f"T_{name}_Normal", colorspace="Non-Color") if nrm is not None else None
    mats = []
    for k, (base, mg) in enumerate(maps):
        tag = "" if k == 0 else f"_{k}"
        imgs = [blend.image_from(base, f"T_{name}_Base{tag}"),
                blend.image_from(mg, f"T_{name}_MG{tag}", colorspace="Non-Color")]
        if save and k == 0:
            blend.save_png(base, os.path.join(OUT, f"{save}_base.png"))
        mats.append(painted_material(f"M_{name}{tag}", imgs[0], imgs[1], nimg))
    me.materials.clear()
    me.materials.append(mats[0])
    log(f"{name}: painted {S}px x{len(mats)}, {cov.sum()} texels, in {time.time() - t:.1f} s")
    return mats if many else mats[0]


def field_object(name, part):
    """A field-made part meshed (surface nets), smoothed, reduced to about part.faces faces, smooth-shaded."""
    t = time.time()
    lo, hi = part.bounds()
    V, Q = sdf.surface_nets(part.field, lo, hi, part.step)
    ob = blend.make_mesh(name, V, Q)
    n0 = len(ob.data.polygons)
    bpy.context.view_layer.objects.active = ob
    if part.smooth:
        sm = ob.modifiers.new("Smooth", "LAPLACIANSMOOTH")
        sm.lambda_factor = 0.5
        sm.iterations = part.smooth
        sm.use_volume_preserve = True
        bpy.ops.object.modifier_apply(modifier=sm.name)
    if n0 > part.faces:
        dec = ob.modifiers.new("Reduce", "DECIMATE")
        dec.ratio = part.faces / n0
        bpy.ops.object.modifier_apply(modifier=dec.name)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    log(f"{name}: {n0} faces meshed, {len(ob.data.polygons)} kept, in {time.time() - t:.1f} s")
    return ob


def weight_matrix(wd, n, names):
    W = np.zeros((n, len(names)))
    for k, w in wd.items():
        W[:, names.index(k)] += w
    s = W.sum(1, keepdims=True)
    return W / np.where(s > 0, s, 1)


def subdivide(V, F, W, names):
    """Catmull-Clark once (Blender's Subdivision Surface), the weights carried along as vertex groups."""
    ob = blend.make_mesh("SubdivTmp", V, F)
    for j, nm in enumerate(names):
        idx = np.nonzero(W[:, j] > 0)[0]
        if len(idx) == 0:
            continue
        g = ob.vertex_groups.new(name=nm)
        for i in idx:
            g.add([int(i)], float(W[i, j]), "REPLACE")
    mod = ob.modifiers.new("Subdiv", "SUBSURF")
    mod.levels = 1
    mod.render_levels = 1
    mod.boundary_smooth = "PRESERVE_CORNERS"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    me = ob.data
    V2 = blend.coords(ob)
    F2 = [tuple(p.vertices) for p in me.polygons]
    gi = {g.index: names.index(g.name) for g in ob.vertex_groups}
    W2 = np.zeros((len(V2), len(names)))
    for v in me.vertices:
        for g in v.groups:
            W2[v.index, gi[g.group]] = g.weight
    bpy.data.objects.remove(ob)
    s = W2.sum(1, keepdims=True)
    return V2, F2, W2 / np.where(s > 0, s, 1)


def build_outfit(hr, bones, W, faces, st, team, tag):
    """One body dressed in one outfit, at rest: [(object, weights n x bones)]."""
    names = [b.name for b in bones]
    out = []
    t = time.time()
    b = wear.Body(suits.stand_in(hr, faces), bones, W, faces)
    piece, fpart = suits.jumpsuit(b, st)
    V, F, Wp = piece.verts, piece.faces, piece.weights
    rest = None
    if st["baffles"]:
        V, F, Wp = subdivide(V, F, Wp, names)
        fpart = np.zeros(len(F), dtype=np.int64)
        Tq, _ = geo.triangles(F)
        Nv = geo.vertex_normals(V, Tq)
        rest = V.copy()
        p, amp = suits.puff(V, b, st)
        V = V + Nv * (amp * p)[:, None]
    suit = blend.make_mesh(f"Suit_{tag}", V, F)
    if len(suit.data.polygons) != len(F):
        log(f"{tag}: the suit lost faces when checked ({len(F)} -> {len(suit.data.polygons)})")
        fpart = None
    log(f"{tag}: suit {len(V)} verts, {len(F)} faces in {time.time() - t:.1f} s")
    paint_object(suit, opt.suit_tex, lambda X, N, fp: suits.paint_suit(X, N, fp if fp is not None else
                                                                     np.zeros(len(X), dtype=np.int64), b, st, team),
                 height=lambda X: suits.suit_height(X, b, st), rest=rest, face_part=fpart)
    out.append((suit, Wp))
    # Hands, feet and head sized from the suit.
    H = suits.head_frame(hr, bones, W)
    parts = dict(suits.head_parts(H, st))
    u_top = st["boot_top_u"]
    for side in ("Left", "Right"):
        # Gloves and boots wider than the suit everywhere they cover it.
        cuff = suits.limb_radius(V, b, "arm", side, st["wrist_u"] - 0.32, st["wrist_u"] + 0.03) + 0.006
        parts[f"Glove{side[0]}"] = suits.Glove(hr, bones, W, side, st, cuff)
        kn, an = b.B[f"{side}LowerLeg"].head, b.B[f"{side}LowerLeg"].tail
        top_z = kn[2] + (an[2] - kn[2]) * (u_top - 1.0)
        if st.get("boot_inside"):
            # The trousers go over the boot: its shaft sits between the leg and the trouser leg.
            sr = suits.limb_radius(b.P, b, "leg", side, u_top - 0.05, 1.95) + 0.010
            er = suits.limb_radius(b.P, b, "leg", side, 1.80, 1.98) + 0.010
            room = suits.limb_radius(V, b, "leg", side, u_top - 0.05, st["ankle_u"] - 0.02, pct=5) - 0.006
            if sr > room:
                log(f"{tag} {side} boot: shaft {sr:.3f} m is wider than the trouser leg allows ({room:.3f} m)")
            sr, er = min(sr, room), min(er, room)
        else:
            lo = min(u_top, st["ankle_u"])
            sr = suits.limb_radius(V, b, "leg", side, lo - 0.05, max(lo, st["ankle_u"]) + 0.03) + 0.004
            er = suits.limb_radius(V, b, "leg", side, st["ankle_u"] - 0.08, st["ankle_u"] + 0.03) + 0.004
        parts[f"Boot{side[0]}"] = suits.Boot(hr, bones, W, side, st, sr, top_z, end_r=er)
    for key, part in parts.items():
        ob = field_object(f"{key}_{tag}", part)
        S = opt.part_tex if key not in ("GloveL", "GloveR") else max(512, opt.part_tex // 2)
        paint_object(ob, S, lambda X, N, fp, part=part: part.paint(X, N, team), height=part.height)
        Vp = blend.coords(ob)
        out.append((ob, weight_matrix(part.weights(Vp), len(Vp), names)))
    # The body underneath, as a dark undersuit (only seen through gaps, if any): without the head, hands and feet,
    # which the headgear, gloves and boots cover whole (they'd only poke through them).
    covered = np.isin(b.part, ["head", "hand", "foot"])
    kept = [f for f in faces if not covered[list(f)].all()]
    under = blend.make_mesh(f"Under_{tag}", hr.P[:mh.NB], kept,
                            [blend.material(f"Under_{tag}", (0.03, 0.03, 0.035), rough=0.8)])
    out.append((under, W[:mh.NB]))
    return out


def stage_suits():
    """The owner's style test (18 Dec 2026): each outfit on the hero body (front, three-quarter, side, back, in a
    relaxed stance) and, with --lineup, every listed body side by side in the team colours."""
    names = [n for n in opt.bodies.split(",") if n]
    if wear.REFERENCE in names:
        names.remove(wear.REFERENCE)
    names = [wear.REFERENCE] + names
    blend.clear_scene()
    cam = blend.setup_studio(samples=opt.samples, look=opt.look or None, exposure=opt.exposure,
                              portrait=opt.portrait)
    faces, _ = body_faces()
    rests = {n: rest_body(n) for n in names}
    for sname in [s for s in opt.styles.split(",") if s]:
        st = suits.style(sname)
        posed = []
        for i, name in enumerate(names):
            hr, bones, W = rests[name]
            team = suits.TEAM[i % len(suits.TEAM)][1]
            if i > 0:
                opt.suit_tex, keep_tex = max(1024, opt.suit_tex // 2), opt.suit_tex
            objs = build_outfit(hr, bones, W, faces, st, team, f"{sname}_{name}")
            if i > 0:
                opt.suit_tex = keep_tex
            rel = pose.relaxed(bones, arm_down=st["arm_down"], elbow=14.0, curl=22.0)
            group = []
            for ob, Wo in objs:
                c = copy_object(ob, f"R_{ob.name}", pose.deform(blend.coords(ob), Wo, bones, rel))
                c["suit_body"] = name
                c["suit_index"] = i
                group.append(c)
                ob.hide_render = True
            posed.append((name, group))
            if not opt.lineup:
                break
        hero = posed[0][1]
        cells = []
        for yaw in (0, -35, -90, 180):
            f = os.path.join(OUT, f"_s_{sname}_{yaw}.png")
            blend.shoot(cam, hero, yaw, f, 480, 760, lens=60,
                        box=(np.array([-0.55, -0.35, 0.0]), np.array([0.55, 0.35, 2.15])))
            cells.append(f)
        blend.contact_sheet(cells, 4, 480, 760, os.path.join(OUT, f"suit_{sname}.jpg"))
        cells = []
        for yaw in (0, -35):
            f = os.path.join(OUT, f"_h_{sname}_{yaw}.png")
            top = max(blend.coords(o)[:, 2].max() for o in hero if not o.name.startswith("R_Under"))
            blend.shoot(cam, hero, yaw, f, 560, 560, lens=85,
                        box=(np.array([-0.26, -0.26, top - 0.50]), np.array([0.26, 0.26, top + 0.01])))
            cells.append(f)
        blend.contact_sheet(cells, 2, 560, 560, os.path.join(OUT, f"suit_{sname}_head.jpg"))
        if opt.detail:
            cells = []
            for yaw, box in ((150, (np.array([-0.30, -0.25, 0.0]), np.array([0.30, 0.25, 0.62]))),
                             (-60, (np.array([-0.30, -0.25, 0.0]), np.array([0.30, 0.25, 0.62]))),
                             (-30, (np.array([0.10, -0.30, 0.55]), np.array([0.60, 0.30, 1.20]))),
                             (200, (np.array([0.10, -0.30, 0.55]), np.array([0.60, 0.30, 1.20])))):
                f = os.path.join(OUT, f"_d_{sname}_{len(cells)}.png")
                blend.shoot(cam, hero, yaw, f, 480, 480, lens=60, box=box)
                cells.append(f)
            blend.contact_sheet(cells, 4, 480, 480, os.path.join(OUT, f"suit_{sname}_detail.jpg"))
        # The posed outfits, for renders in the Trivia set (render_in_set.py). Their painted textures exist only in
        # memory, so they're packed into the file.
        saved = {ob for _, group in posed for ob in group}
        for ob in saved:
            for slot in ob.material_slots:
                if slot.material and slot.material.node_tree:
                    for node in slot.material.node_tree.nodes:
                        if node.type == "TEX_IMAGE" and node.image and not node.image.packed_file:
                            node.image.pack()
        blend_path = os.path.join(OUT, f"suit_{sname}.blend")
        bpy.data.libraries.write(blend_path, saved, fake_user=True)
        if opt.lineup and len(posed) > 1:
            gap = 0.80
            allobs = []
            for k, (name, group) in enumerate(posed):
                dx = (k - (len(posed) - 1) / 2) * gap
                for ob in group:
                    ob.location.x += dx
                    allobs.append(ob)
            f = os.path.join(OUT, f"_l_{sname}.png")
            w = len(posed) * 360
            blend.shoot(cam, allobs, -12, f, w, 820, lens=50)
            blend.contact_sheet([f], 1, w, 820, os.path.join(OUT, f"lineup_{sname}.jpg"))
        for name, group in posed:
            for ob in group:
                ob.hide_render = True
        log(f"{sname}: rendered")



# ------------------------------------------------------------------ round 2 of the style test (owner, 19 Dec 2026)

PART_TEX = {"Body": 2048, "Head": 2048, "Hood": 1024, "Ruff": 1024, "Lens": 1024, "Mask": 1024}


def build_costume(hr, bones, W, faces, st, teams, tag):
    """One body in one round-2 outfit (mq.costumes), at rest: ([(object, weights, materials: one per team)],
    {part key: (object, materials per expression)} for the parts whose face changes)."""
    names = [b.name for b in bones]
    out = []
    faces_of = {}
    H = suits.head_frame(hr, bones, W)
    parts = {}
    if st["suit"]:
        t = time.time()
        sst = suits.style(st["suit"])
        b = wear.Body(suits.stand_in(hr, faces), bones, W, faces)
        piece, _ = suits.jumpsuit(b, sst)
        V, F, Wp = subdivide(piece.verts, piece.faces, piece.weights, names)
        Tq, _ = geo.triangles(F)
        Nv = geo.vertex_normals(V, Tq)
        rest = V.copy()
        p, amp = suits.puff(V, b, sst)
        V = V + Nv * (amp * p + suits.pant_folds(rest, b, sst))[:, None]
        suit = blend.make_mesh(f"Suit_{tag}", V, F)
        log(f"{tag}: suit {len(V)} verts, {len(F)} faces in {time.time() - t:.1f} s")
        zero = np.zeros(1, dtype=np.int64)
        mats = paint_object(suit, opt.suit_tex, [
            (lambda X, N, fp, tm=tm: suits.paint_suit(X, N, np.zeros(len(X), dtype=np.int64), b, sst, tm))
            for tm in teams], height=lambda X: suits.suit_height(X, b, sst), rest=rest)
        out.append((suit, Wp, mats))
        mask = costumes.KnitMask(H, sst)
        gog = costumes.SnowGoggles(H, mask, sst)
        hood = costumes.Hood(H, st)
        parts.update(Mask=mask, Goggles=gog, Lens=costumes.GoggleLens(gog), Hood=hood, Ruff=costumes.Ruff(hood),
                     Cords=costumes.Cords(hood, b))
        for side in ("Left", "Right"):
            # The mitten's cuff goes inside the sleeve.
            cuff = suits.limb_radius(V, b, "arm", side, sst["wrist_u"] - 0.10, sst["wrist_u"] + 0.03, pct=40) - 0.006
            parts[f"Mitten{side[0]}"] = costumes.Mitten(bones, side, "knit", cuff)
            ff = costumes.FootFrame(hr, bones, W, side)
            u_top = sst["boot_top_u"]
            kn, an = b.B[f"{side}LowerLeg"].head, b.B[f"{side}LowerLeg"].tail
            top_z = kn[2] + (an[2] - kn[2]) * (u_top - 1.0)
            sr = suits.limb_radius(b.P, b, "leg", side, u_top - 0.05, 1.95) + 0.010
            er = suits.limb_radius(b.P, b, "leg", side, 1.80, 1.98) + 0.010
            room = suits.limb_radius(V, b, "leg", side, u_top - 0.05, sst["ankle_u"] - 0.02, pct=5) - 0.006
            if sr > room:
                log(f"{tag} {side} boot: shaft {sr:.3f} m is wider than the trouser leg allows ({room:.3f} m)")
            parts[f"Boot{side[0]}"] = costumes.SnowBoot(ff, min(sr, room), top_z, min(er, room))
    else:
        box = costumes.BodyBox(hr, bones, W, st)
        head = costumes.HeadBox(H, st)
        parts.update(Body=box, Head=head, Antenna=costumes.Antenna(head), Caps=costumes.Caps(box))
        parts.update(costumes.duct_set(bones, box, head, st["boot_top_z"]))
        for side in ("Left", "Right"):
            parts[f"Mitt{side[0]}"] = costumes.Mitten(bones, side, "oven", 0.057)
            parts[f"Boot{side[0]}"] = costumes.RainBoot(costumes.FootFrame(hr, bones, W, side), 0.089,
                                                        st["boot_top_z"])
    for key, part in parts.items():
        t = time.time()
        if getattr(part, "is_mesh", False):
            Vm, Fm = part.mesh()
            ob = blend.make_mesh(f"{key}_{tag}", Vm, Fm)
            log(f"{key}_{tag}: {len(Fm)} faces made in {time.time() - t:.1f} s")
        else:
            ob = field_object(f"{key}_{tag}", part)
        S = PART_TEX.get(key, opt.part_tex if not key[:-1] in ("Mitten", "Mitt") else 1024)
        if opt.part_tex < 1024:
            S = min(S, opt.part_tex)            # quick test runs
        if hasattr(part, "expression"):
            fns = [(lambda X, N, fp, e=e, part=part: (setattr(part, "expression", e), part.paint(X, N, teams[0]))[1])
                   for e in costumes.EXPRESSIONS]
            emats = paint_object(ob, S, fns, height=part.height)
            faces_of[key] = (ob, emats)
            mats = [emats[0]] * len(teams)
        elif hasattr(part, "number"):
            mats = paint_object(ob, S, [
                (lambda X, N, fp, k=k, tm=tm, part=part: (setattr(part, "number", k + 1), part.paint(X, N, tm))[1])
                for k, tm in enumerate(teams)], height=part.height)
        else:
            mats = paint_object(ob, S, [(lambda X, N, fp, tm=tm, part=part: part.paint(X, N, tm)) for tm in teams],
                                height=part.height)
        Vp = blend.coords(ob)
        out.append((ob, weight_matrix(part.weights(Vp), len(Vp), names), mats))
    if st["suit"]:
        covered = np.isin(b.part, ["head", "hand", "foot"])
        kept = [f for f in faces if not covered[list(f)].all()]
        mat = blend.material(f"Under_{tag}", (0.03, 0.03, 0.035), rough=0.8)
        under = blend.make_mesh(f"Under_{tag}", hr.P[:mh.NB], kept, [mat])
        out.append((under, W[:mh.NB], [mat] * len(teams)))
    return out, faces_of


def stage_costumes():
    """Round 2 of the style test (owner's approval, 19 Dec 2026): each outfit (--styles) on one body (the first of
    --bodies), posed (idle, attitude, wave, cheer) in a warm studio: a turnaround, the poses, a hero shot, the faces
    it can make, four team colours side by side, close-ups; the posed outfits saved for render_in_set.py."""
    name = [n for n in opt.bodies.split(",") if n][0]
    shots = set(opt.shots.split(","))
    blend.clear_scene()
    cam = blend.setup_stage(samples=opt.samples, look=opt.look or None, exposure=opt.exposure)
    faces, _ = body_faces()
    hr, bones, W = rest_body(name)
    teams = [costumes.TEAM2[k][1] for k in range(4)]
    for sname in [s for s in opt.styles.split(",") if s]:
        st = costumes.style(sname)
        tag = f"{sname}_{name}"
        objs, faces_of = build_costume(hr, bones, W, faces, st, teams, tag)
        posed = {}
        for pname, poser in costumes.poses(bones, st).items():
            group = []
            for ob, Wo, mats in objs:
                c = copy_object(ob, f"{pname}_{ob.name}", poser.deform(blend.coords(ob), Wo))
                c["src"] = ob.name
                group.append(c)
            posed[pname] = group
        for ob, _, _ in objs:
            ob.hide_render = True
        mats_of = {ob.name: mats for ob, _, mats in objs}

        def shot(cells, cols, w, h, out):
            blend.contact_sheet(cells, cols, w, h, os.path.join(OUT, out))

        def heads(group):
            keys = ("Hood_", "Ruff_", "Mask_") if st["suit"] else ("Head_", "Antenna_")
            return [o for o in group if any(o["src"].startswith(k) for k in keys)]
        if "turn" in shots:
            cells = []
            for yaw in (0, -35, -90, 180):
                f = os.path.join(OUT, f"_t_{sname}_{yaw}.png")
                blend.turn_shoot(cam, posed["idle"], yaw, f, 520, 800, lens=60, pitch=4.0)
                cells.append(f)
            shot(cells, 4, 520, 800, f"costume_{sname}_turn.jpg")
        if "poses" in shots:
            cells = []
            for pname, yaw in (("attitude", -28), ("wave", -22), ("cheer", -16)):
                f = os.path.join(OUT, f"_p_{sname}_{pname}.png")
                blend.turn_shoot(cam, posed[pname], yaw, f, 640, 860, lens=60, pitch=5.0)
                cells.append(f)
            shot(cells, 3, 640, 860, f"costume_{sname}_poses.jpg")
        if "hero" in shots:
            f = os.path.join(OUT, f"_h_{sname}.png")
            blend.turn_shoot(cam, posed["attitude"], -30, f, 1080, 1400, lens=75, pitch=6.0, margin=1.04)
            shot([f], 1, 1080, 1400, f"costume_{sname}_hero.jpg")
        if "faces" in shots:
            cells = []
            for k, e in enumerate(costumes.EXPRESSIONS):
                for key, (ob, emats) in faces_of.items():
                    for c in posed["idle"]:
                        if c["src"] == ob.name:
                            c.data.materials[0] = emats[k]
                f = os.path.join(OUT, f"_f_{sname}_{e}.png")
                blend.turn_shoot(cam, posed["idle"], -14, f, 560, 560, lens=85, pitch=3.0, margin=1.12,
                                 frame=heads(posed["idle"]))
                cells.append(f)
            for key, (ob, emats) in faces_of.items():
                for c in posed["idle"]:
                    if c["src"] == ob.name:
                        c.data.materials[0] = emats[0]
            shot(cells, 4, 560, 560, f"costume_{sname}_faces.jpg")
        # Four players: the attitude pose in each team colour, for the team shot and the Trivia set.
        team_groups = []
        for k in range(len(teams)):
            group = []
            for c in posed["attitude"]:
                d = c.copy()
                d.data = c.data.copy()
                d.name = f"P{k + 1}_{c.name}"
                bpy.context.scene.collection.objects.link(d)
                d.data.materials[0] = mats_of[c["src"]][k]
                d["suit_body"] = name
                d["suit_index"] = k
                group.append(d)
            team_groups.append(group)
        if "teams" in shots:
            # Side by side with a small gap, measured on the turned meshes, so wide poses (the robot's arms, which
            # the box keeps away from the body) never reach into a neighbour.
            th = math.radians(10.0)
            ext = []
            for group in team_groups:
                lo, hi = 1e9, -1e9
                for d in group:
                    co = np.empty(len(d.data.vertices) * 3, dtype=np.float32)
                    d.data.vertices.foreach_get("co", co)
                    co = co.reshape(-1, 3)
                    xr = co[:, 0] * math.cos(th) - co[:, 1] * math.sin(th)
                    lo, hi = min(lo, float(xr.min())), max(hi, float(xr.max()))
                ext.append((lo, hi))
            pad = 0.06
            x = -(sum(hi - lo for lo, hi in ext) + pad * (len(ext) - 1)) / 2
            allobs = []
            for (lo, hi), group in zip(ext, team_groups):
                for d in group:
                    d.location.x = x - lo
                x += hi - lo + pad
                allobs += group
            f = os.path.join(OUT, f"_g_{sname}.png")
            blend.backlights_on_backdrop(False)
            blend.turn_shoot(cam, allobs, -10, f, 1800, 960, lens=55, pitch=5.0, margin=1.03)
            blend.backlights_on_backdrop(True)
            shot([f], 1, 1800, 960, f"costume_{sname}_teams.jpg")
            for group in team_groups:
                for d in group:
                    d.location.x = 0.0
        if "detail" in shots:
            g = posed["idle"]
            hand = [o for o in g if o["src"].startswith(("MittenR_", "MittR_"))]
            feet = [o for o in g if o["src"].startswith(("BootL_", "BootR_"))]
            cells = []
            for k, (yaw, fr, mg) in enumerate(((-60, hand, 1.5), (-30, feet, 1.15), (180, heads(g), 1.5),
                                                (-60, heads(g), 1.2))):
                f = os.path.join(OUT, f"_d_{sname}_{k}.png")
                blend.turn_shoot(cam, g, yaw, f, 560, 560, lens=70, pitch=8.0 if k == 1 else 3.0, margin=mg,
                                 frame=fr)
                cells.append(f)
            shot(cells, 4, 560, 560, f"costume_{sname}_detail.jpg")
        saved = {d for group in team_groups for d in group}
        for d in saved:
            for slot in d.material_slots:
                if slot.material and slot.material.node_tree:
                    for node in slot.material.node_tree.nodes:
                        if node.type == "TEX_IMAGE" and node.image and not node.image.packed_file:
                            node.image.pack()
        bpy.data.libraries.write(os.path.join(OUT, f"suit_{sname}.blend"), saved, fake_user=True)
        for group in list(posed.values()) + team_groups:
            for o in group:
                o.hide_render = True
        log(f"{sname}: rendered")

{"faces": stage_faces, "hair": stage_hair, "export": stage_export, "exec": stage_exec,
 "suits": stage_suits, "costumes": stage_costumes}[opt.stage]()
log(f"done in {time.time() - t0:.0f} s")
