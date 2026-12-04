"""Builds the player characters in Blender (Claude Code, 4 Dec 2026). See tools/blender/characters/README.md.

Run on the home PC (Blender 5.2.3):
  tools/homepc/blender.sh tools/blender/characters/build_players.py -- --stage heads [--out Temp/characters]
Stages:
  heads   both heads with every hair style, rendered from the front, three-quarter and side (previews only)
"""
import argparse
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdf  # noqa: E402
import heads  # noqa: E402
import designs  # noqa: E402
import bodies  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--stage", default="heads")
ap.add_argument("--out", default="Temp/characters")
ap.add_argument("--step", type=float, default=0.0018, help="meshing grid step in metres")
ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--width", type=int, default=1600)
ap.add_argument("--keys", default="M1,F1", help="closeup stage: the designs to show, comma-separated")
opt = ap.parse_args(argv)
OUT = os.path.abspath(opt.out)
os.makedirs(OUT, exist_ok=True)

EYE_HEIGHT = 1.635          # the skeleton's eye height (m)
HEAD_SCALE = 1.15           # heads are modelled at 1.0 and shown 15% bigger: the concept's big-headed proportions


def log(*a):
    print("PLAYERS", *a, flush=True)


# ------------------------------------------------------------------ scene

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, colour, rough=0.5, metal=0.0, sss=0.0, attribute=None, image=None, emission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if sss:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (0.9, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.006
    if attribute:
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = attribute
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = (*colour, 1)
        nt.links.new(a.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    if image is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*colour, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    return m


def make_object(name, verts, faces, mat=None, colours=None, offset=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    me.from_pydata((verts + np.asarray(offset)).tolist(), [], faces.tolist())
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    if colours is not None:
        attr = me.color_attributes.new("Detail", "FLOAT_COLOR", "POINT")
        rgba = np.concatenate([colours, np.ones((len(colours), 1))], 1).astype(np.float32)
        attr.data.foreach_set("color", rgba.ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def mesh_part(part, lo, hi, step=None):
    t = time.time()
    v, f = sdf.mesh_part(part, lo, hi, step or opt.step)
    log(f"{part.name}: {len(v)} verts, {len(f)} quads in {time.time() - t:.1f} s")
    return v, f


def eye_image(name, iris, size=(512, 256)):
    """An eyeball texture for a UV sphere whose pole looks forward: rows near the top are the iris and pupil."""
    w, h = size
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    U, V = np.meshgrid(u, v)
    ang = (1.0 - V) * 180.0                      # degrees from the front pole
    col = np.ones((h, w, 3)) * np.array([0.93, 0.92, 0.90])
    col *= (0.86 + 0.14 * np.clip(1 - (ang - 40) / 120, 0, 1))[..., None]
    iris_edge, pupil = 41.0, 18.0                # a big iris, tucked under the upper lid: the concept's friendly eyes
    streak = 0.82 + 0.18 * np.sin(U * 2 * math.pi * 23) * np.sin(U * 2 * math.pi * 7 + 1.3)
    t = np.clip((ang - pupil) / (iris_edge - pupil), 0, 1)
    ir = np.array(iris)[None, None, :] * (0.55 + 0.75 * t[..., None] * (1 - t[..., None]) * 2.2) * streak[..., None]
    ir = ir * (1 - 0.60 * np.clip((ang - (iris_edge - 5.0)) / 5.0, 0, 1))[..., None]  # dark ring at the edge
    inside = ang < iris_edge
    col[inside] = ir[inside]
    col[ang < pupil] = np.array([0.02, 0.015, 0.012])
    img = bpy.data.images.new(name, w, h)
    rgba = np.concatenate([col, np.ones((h, w, 1))], 2).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def eyeball(name, centre, r, mat, offset):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=r, location=tuple(np.asarray(centre) + np.asarray(offset)),
                                         rotation=(math.radians(90), 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    for poly in ob.data.polygons:
        poly.use_smooth = True
    ob.data.materials.append(mat)
    return ob


# ------------------------------------------------------------------ heads stage

SKIN = {"light": (0.80, 0.53, 0.40), "warm": (0.74, 0.47, 0.33), "tan": (0.60, 0.37, 0.24), "brown": (0.36, 0.20, 0.12)}
HAIR = {"brown": (0.085, 0.045, 0.024), "dark": (0.03, 0.022, 0.02), "plum": (0.10, 0.04, 0.11), "chestnut": (0.15, 0.065, 0.03)}


def build_head(face, hair_fn, skin, hair_colour, offset, label, extra=None, eyes=None, beard=0.0058):
    f = face.female
    head_part = heads.head(face)
    lo, hi = (-0.115, -0.135, -0.235), (0.115, 0.125, 0.135)
    v, q = mesh_part(head_part, lo, hi)
    col = heads.head_colour(face)(v)
    skin_rgb = SKIN.get(skin, skin) if isinstance(skin, str) else skin
    hair_rgb = HAIR.get(hair_colour, hair_colour) if isinstance(hair_colour, str) else hair_colour
    m_skin = material(f"Skin_{label}", skin_rgb, rough=0.48, sss=0.18, attribute="Detail")
    make_object(f"Head_{label}", v, q, m_skin, col, offset)
    m_hair = material(f"Hair_{label}", hair_rgb, rough=0.55)
    v, q = mesh_part(heads.brows(face), (-0.07, -0.10, 0.02), (0.07, -0.06, 0.05), 0.0008)
    make_object(f"Brows_{label}", v, q, m_hair, None, offset)
    m_teeth = material(f"Teeth_{label}", (0.93, 0.91, 0.86), rough=0.3)
    v, q = mesh_part(heads.teeth(face), (-0.04, -0.105, -0.07), (0.04, -0.075, -0.045), 0.0007)
    make_object(f"Teeth_{label}", v, q, m_teeth, None, offset)
    iris = eyes or ((0.30, 0.17, 0.08) if not f else (0.26, 0.15, 0.08))
    m_eye = material(f"Eye_{label}", (1, 1, 1), rough=0.06, image=eye_image(f"EyeTex_{label}", iris))
    for s in (-1, 1):
        eyeball(f"Eye_{label}_{s}", face.eye(s), face.eye_r, m_eye, offset)
    m_lash = material(f"Lash_{label}", (0.03, 0.02, 0.02), rough=0.6)
    v, q = mesh_part(heads.lashes(face), (-0.066, -0.10, -0.01), (0.066, -0.05, 0.035), 0.0005)
    make_object(f"Lashes_{label}", v, q, m_lash, None, offset)
    if not f and beard > 0:
        v, q = mesh_part(heads.beard(face, head_part, beard, moustache=beard > 0.003), (-0.11, -0.125, -0.165), (0.11, 0.045, 0.03), 0.0016)
        make_object(f"Beard_{label}", v, q, m_hair, None, offset)
    hp = hair_fn(face, head_part)
    tie = None
    if isinstance(hp, tuple):
        hp, tie = hp
    v, q = mesh_part(hp, (-0.13, -0.13, -0.24), (0.13, 0.17, 0.25), 0.0022)
    make_object(f"Hair_{label}", v, q, m_hair, None, offset)
    if tie is not None:
        m_tie = material(f"Tie_{label}", (0.85, 0.35, 0.08), rough=0.4)
        v, q = mesh_part(heads.hair_tie(tie), (-0.04, 0.02, 0.08), (0.04, 0.10, 0.17), 0.0008)
        make_object(f"HairTie_{label}", v, q, m_tie, None, offset)
    # A plain collar so the neck doesn't end in the air: the hoodie comes later.
    m_cloth = material(f"Collar_{label}", (0.10, 0.52, 0.58) if not f else (0.88, 0.62, 0.16), rough=0.8)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.085, depth=0.06, location=(offset[0], offset[1] + 0.02, offset[2] - 0.205))
    c = bpy.context.active_object
    c.data.materials.append(m_cloth)


def studio(target, distance, views, label, lens=85):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = opt.samples
    scene.render.resolution_x = opt.width
    scene.render.resolution_y = round(opt.width * 9 / 16)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.06, 0.07, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6

    def area(name, loc, power, colour, size):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = power
        d.color = colour
        d.size = size
        o = bpy.data.objects.new(name, d)
        scene.collection.objects.link(o)
        o.location = loc
        direction = np.asarray(target) - np.asarray(loc)
        o.rotation_euler = vec_to_euler(direction)
        return o

    area("Key", (target[0] - 0.9, target[1] - 1.2, target[2] + 0.8), 110, (1.0, 0.88, 0.76), 0.9)
    area("Fill", (target[0] + 1.2, target[1] - 0.9, target[2] + 0.2), 35, (0.85, 0.82, 1.0), 1.2)
    area("Rim", (target[0] + 0.3, target[1] + 1.1, target[2] + 0.7), 140, (1.0, 0.78, 0.6), 0.6)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = lens
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    for view, yaw in views:
        a = math.radians(yaw)
        loc = (target[0] + distance * math.sin(a), target[1] - distance * math.cos(a), target[2] + 0.02)
        cam.location = loc
        cam.rotation_euler = vec_to_euler(np.asarray(target) - np.asarray(loc))
        scene.render.filepath = os.path.join(OUT, f"{label}-{view}.jpg")
        scene.render.image_settings.file_format = "JPEG"
        t = time.time()
        bpy.ops.render.render(write_still=True)
        log(f"rendered {label}-{view} in {time.time() - t:.1f} s")


def vec_to_euler(d):
    from mathutils import Vector
    return Vector(d).to_track_quat("-Z", "Y").to_euler()


def stage_heads():
    clear_scene()
    male, female = heads.Face(False), heads.Face(True)
    z = EYE_HEIGHT
    build_head(male, heads.hair_quiff, "light", "brown", (-0.15, 0, z), "M")
    build_head(female, heads.hair_bun, "warm", "brown", (0.15, 0, z), "F")
    studio((0, 0, z + 0.005), 1.75, [("front", 0), ("threequarter", -32), ("side", -80)], "heads")


def stage_hair():
    clear_scene()
    male, female = heads.Face(False), heads.Face(True)
    z = EYE_HEIGHT
    build_head(male, heads.hair_curly, "tan", "dark", (-0.45, 0, z), "M2")
    build_head(male, heads.hair_crop, "brown", "dark", (-0.15, 0, z), "M3")
    build_head(female, heads.hair_ponytail, "light", "plum", (0.15, 0, z), "F2")
    build_head(female, heads.hair_long, "tan", "chestnut", (0.45, 0, z), "F3")
    studio((0, 0, z - 0.04), 2.9, [("front", 0), ("threequarter", -35), ("back", 150)], "hair")


def build_design_head(key, offset, extras=True, scale=1.0):
    """A design's head (with hair, brows, eyes...) at offset, scaled about that point."""
    before = set(bpy.data.objects)
    _build_design_head(key)
    for ob in set(bpy.data.objects) - before:
        ob.location = ob.location * scale + Vector(offset)
        ob.scale = (scale, scale, scale)


def _build_design_head(key, offset=(0, 0, 0)):
    d = designs.DESIGNS[key]
    face = heads.Face(d["female"], **d["face"])
    skin = dict(designs.SKIN_TONES)[d["skin"]]
    hair = dict(designs.HAIR_COLOURS)[d["hair_colour"]]
    build_head(face, d["hair"], skin, hair, offset, key, eyes=designs.EYE_COLOURS[d["eyes"]], beard=d["beard"])
    if d["hair"] is heads.hair_afro_puff:
        v, q = mesh_part(heads.headband(face), (-0.11, -0.11, 0.04), (0.11, 0.10, 0.16), 0.0012)
        make_object(f"Headband_{key}", v, q, material(f"Band_{key}", (0.85, 0.55, 0.12), rough=0.5), None, offset)


TOP_COLOURS = {"Teal": (0.02, 0.30, 0.34), "Mustard": (0.74, 0.40, 0.03), "Coral": (0.76, 0.22, 0.16), "Lavender": (0.52, 0.40, 0.68),
               "Navy": (0.07, 0.11, 0.28), "Forest": (0.10, 0.28, 0.16), "Charcoal": (0.13, 0.13, 0.14), "Burgundy": (0.40, 0.07, 0.11),
               "Cream": (0.84, 0.78, 0.66), "Sky": (0.38, 0.58, 0.78)}
BOTTOM_COLOURS = {"Cargo": (0.11, 0.11, 0.12), "Jeans": (0.16, 0.25, 0.42), "Joggers": (0.30, 0.30, 0.32)}
SHOE_COLOURS = {"Boots": ((0.11, 0.065, 0.035), (0.04, 0.035, 0.03)), "Sneakers": ((0.86, 0.86, 0.84), (0.92, 0.92, 0.90)),
                "HighTops": ((0.70, 0.12, 0.10), (0.92, 0.91, 0.88))}


def role_material(role, outfit, cache):
    """The preview material for a piece's role, coloured from the outfit."""
    if role in cache:
        return cache[role]
    top = TOP_COLOURS[outfit["top_colour"]]
    shoe, sole = SHOE_COLOURS[outfit["shoes"]]
    spec = {
        "top": (top, 0.85, 0.0), "top_trim": (tuple(c * 0.82 for c in top), 0.9, 0.0), "top_secondary": (TOP_COLOURS["Cream"], 0.85, 0.0),
        "tee": ((0.82, 0.77, 0.66), 0.9, 0.0), "metal": ((0.80, 0.58, 0.22), 0.32, 0.9), "string": ((0.86, 0.82, 0.74), 0.8, 0.0),
        "accent": (outfit.get("accent", (0.86, 0.60, 0.14)), 0.6, 0.0),
        "bottom": (BOTTOM_COLOURS[outfit["bottom"]], 0.9, 0.0), "bottom_trim": (tuple(c * 0.8 for c in BOTTOM_COLOURS[outfit["bottom"]]), 0.9, 0.0),
        "shoe": (shoe, 0.55, 0.0), "sole": (sole, 0.7, 0.0), "lace": ((0.55, 0.40, 0.24), 0.8, 0.0), "shoe_accent": ((0.10, 0.30, 0.60), 0.6, 0.0),
        "pack": ((0.36, 0.31, 0.25), 0.85, 0.0), "pack_leather": ((0.17, 0.075, 0.035), 0.5, 0.0),
        "gadget": ((0.04, 0.04, 0.045), 0.45, 0.0), "gadget_soft": ((0.12, 0.12, 0.13), 0.8, 0.0), "frames": ((0.05, 0.04, 0.035), 0.35, 0.0),
    }[role]
    m = material(f"{role}", spec[0], rough=spec[1], metal=spec[2])
    cache[role] = m
    return m


def build_character(key, offset, outfit=None):
    """A whole character: the design's head on its body, in an outfit (the design's own by default)."""
    d = designs.DESIGNS[key]
    outfit = dict(d["outfit"], **(outfit or {}))
    body = bodies.Body(d["female"])
    origin = np.asarray(offset, float)
    build_design_head(key, tuple(origin + bodies.v3(0, 0, body.eye_height)), scale=HEAD_SCALE)
    face = heads.Face(d["female"], **d["face"])
    skin = dict(designs.SKIN_TONES)[d["skin"]]
    cache = {}
    pieces = [bodies.hand(body, -1), bodies.hand(body, 1)]
    pieces += bodies.top_pieces(body, outfit["top"])
    pieces += bodies.bottom_pieces(body, outfit["bottom"])
    pieces += bodies.shoe_pieces(body, outfit["shoes"])
    acc = outfit.get("accessories", [])
    top_shell = next(p["part"] for p in pieces if p["name"] == "Top")
    head_pieces = []
    if "Backpack" in acc:
        pieces += bodies.backpack_pieces(body, top_shell)
    if "Headphones" in acc:
        pieces += bodies.headphones_pieces(body)
    if "Watch" in acc:
        pieces += bodies.watch_pieces(body)
    # Pieces worn on the head are made head-local, then scaled and placed with the head.
    if "Glasses" in acc:
        head_pieces.append(bodies.glasses_piece(face, bodies.v3(0, 0, 0)))
    if "Earrings" in acc:
        head_pieces.append(bodies.earrings_piece(face, bodies.v3(0, 0, 0), hoops=d["female"]))
    head_origin = bodies.v3(0, 0, body.eye_height)
    for pc in pieces + head_pieces:
        v, q = mesh_part(pc["part"], pc["lo"], pc["hi"], pc["step"])
        if not len(v):
            log(f"EMPTY piece {pc['name']}")
            continue
        if pc in head_pieces:
            v = v * HEAD_SCALE + head_origin
        mat = material(f"Skin_{key}_{pc['name']}", skin, rough=0.48, sss=0.18) if pc["role"] == "skin" else role_material(pc["role"], outfit, cache)
        make_object(f"{pc['name']}_{key}", v, q, mat, None, tuple(origin))


def stage_outfits():
    clear_scene()
    build_character("M1", (-0.45, 0, 0))
    build_character("F1", (0.45, 0, 0), dict(accent=(0.45, 0.22, 0.55)))
    floor = bpy.data.meshes.new("Floor")
    floor.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    fo = bpy.data.objects.new("Floor", floor)
    bpy.context.scene.collection.objects.link(fo)
    fo.data.materials.append(material("FloorWood", (0.30, 0.14, 0.07), rough=0.35))
    studio((0, 0, 0.95), 5.2, [("front", 0), ("threequarter", -32), ("back", 160)], "outfits", lens=50)


# Triangle budgets per piece in the web preview (the game's budgets come later, with LODs).
BUDGET = {"Head": 9000, "Hair": 8000, "Beard": 3000, "Brows": 900, "Teeth": 500, "Lashes": 600, "Headband": 900, "HairTie": 600,
          "Top": 12000, "Hood": 4000, "Cuffs": 1600, "Waistband": 1600, "Zip": 900, "Pocket": 900, "Tag": 200, "Patch": 300,
          "Strings": 500, "Aglets": 200, "Tee": 700, "Collar": 1600, "Pouch": 1600, "Sleeves": 7000, "Snaps": 400, "Emblem": 700,
          "Bottom": 9000, "Belt": 1400, "CargoPockets": 1600, "RolledCuffs": 1400, "AnkleCuffs": 1400,
          "Shoes": 4000, "Soles": 2200, "Laces": 1400, "ShoeAccents": 700, "Hand_L": 3000, "Hand_R": 3000,
          "Pack": 3000, "PackLeather": 3200, "Buckles": 500, "Straps": 1600, "Headphones": 2200, "EarPads": 900,
          "Watch": 700, "WatchFace": 300, "Glasses": 1600, "Earrings": 500}


def decimate(ob, target):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if tris <= target:
        return tris
    m = ob.modifiers.new("Decimate", "DECIMATE")
    m.ratio = target / tris
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    for poly in me.polygons:
        poly.use_smooth = True
    return sum(len(p.vertices) - 2 for p in me.polygons)


def export_material(role):
    """A plain material named by role; the configurator tints it."""
    name = "role:" + role
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.7, 0.7, 0.7, 1)
        bsdf.inputs["Roughness"].default_value = 0.6
    return m


def add_piece(name, verts, faces, role, colours=None):
    ob = make_object(name, verts, faces, export_material(role), colours)
    key = name.split(":")[-1].split("_")[0] if ":" in name else name
    return ob


def stage_export():
    """Both genders, every option, as GLB files for the configurator, plus characters.json."""
    import json
    summary = {}
    for female in (False, True):
        clear_scene()
        gender = "female" if female else "male"
        body = bodies.Body(female)
        eye = bodies.v3(0, 0, body.eye_height)
        keys = [k for k, d in designs.DESIGNS.items() if d["female"] == female]
        made = []

        def keep(name, v, q, role, colours=None, head=False, budget_key=None):
            if not len(v):
                log(f"EMPTY {name}")
                return
            if head:
                v = v * HEAD_SCALE + eye
            ob = make_object(name, v, q, export_material(role), colours)
            tris = decimate(ob, BUDGET.get(budget_key or name.split(":")[-1], 3000))
            made.append((name, tris))

        for key in keys:
            d = designs.DESIGNS[key]
            face = heads.Face(female, **d["face"])
            head_part = heads.head(face)
            v, q = mesh_part(head_part, (-0.115, -0.135, -0.235), (0.115, 0.125, 0.135))
            keep(f"design:{key}:Head", v, q, "skin", heads.head_colour(face)(v), head=True)
            v, q = mesh_part(heads.brows(face), (-0.07, -0.10, 0.02), (0.07, -0.06, 0.06), 0.0008)
            keep(f"design:{key}:Brows", v, q, "hair", head=True)
            v, q = mesh_part(heads.teeth(face), (-0.045, -0.105, -0.07), (0.045, -0.075, -0.042), 0.0007)
            keep(f"design:{key}:Teeth", v, q, "teeth", head=True)
            v, q = mesh_part(heads.lashes(face), (-0.066, -0.10, -0.01), (0.066, -0.05, 0.035), 0.0005)
            keep(f"design:{key}:Lashes", v, q, "lashes", head=True)
            if d["beard"] > 0:
                v, q = mesh_part(heads.beard(face, head_part, d["beard"], moustache=d["beard"] > 0.003), (-0.11, -0.125, -0.165), (0.11, 0.045, 0.03), 0.0016)
                keep(f"design:{key}:Beard", v, q, "hair", head=True)
            hp = d["hair"](face, head_part)
            tie = None
            if isinstance(hp, tuple):
                hp, tie = hp
            v, q = mesh_part(hp, (-0.13, -0.13, -0.24), (0.13, 0.17, 0.25), 0.0022)
            keep(f"design:{key}:Hair", v, q, "hair", head=True)
            if tie is not None:
                v, q = mesh_part(heads.hair_tie(tie), (-0.04, 0.02, 0.08), (0.04, 0.10, 0.17), 0.0008)
                keep(f"design:{key}:HairTie", v, q, "hair_accessory", head=True)
            if d["hair"] is heads.hair_afro_puff:
                v, q = mesh_part(heads.headband(face), (-0.11, -0.11, 0.0), (0.11, 0.10, 0.16), 0.0012)
                keep(f"design:{key}:Headband", v, q, "hair_accessory", head=True)
            # Eyes: UV spheres with this design's iris painted on.
            iris = designs.EYE_COLOURS[d["eyes"]]
            m_eye = bpy.data.materials.new(f"eye:{key}")
            m_eye.use_nodes = True
            nt = m_eye.node_tree
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = eye_image(f"eye_{key}", iris)
            nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
            nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.08
            for sgn in (-1, 1):
                c = face.eye(sgn) * HEAD_SCALE + eye
                bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=face.eye_r * HEAD_SCALE, location=tuple(c),
                                                     rotation=(math.radians(90), 0, 0))
                ob = bpy.context.active_object
                ob.name = f"design:{key}:Eye{'L' if sgn > 0 else 'R'}"
                for poly in ob.data.polygons:
                    poly.use_smooth = True
                ob.data.materials.append(m_eye)
            # Glasses and earrings fit each face.
            gp = bodies.glasses_piece(face, bodies.v3(0, 0, 0))
            v, q = mesh_part(gp["part"], gp["lo"], gp["hi"], gp["step"])
            keep(f"glasses:{key}:Glasses", v, q, "frames", head=True)
            ep = bodies.earrings_piece(face, bodies.v3(0, 0, 0), hoops=female)
            v, q = mesh_part(ep["part"], ep["lo"], ep["hi"], ep["step"])
            keep(f"earrings:{key}:Earrings", v, q, "metal", head=True)

        def pieces_of(category, option, pcs):
            for pc in pcs:
                v, q = mesh_part(pc["part"], pc["lo"], pc["hi"], pc["step"])
                keep(f"{category}:{option}:{pc['name']}", v, q, pc["role"], budget_key=pc["name"])

        pieces_of("body", "Hands", [bodies.hand(body, -1), bodies.hand(body, 1)])
        zip_shell = None
        for kind in ("ZipHoodie", "Pullover", "Crewneck", "Varsity"):
            pcs = bodies.top_pieces(body, kind)
            if kind == "ZipHoodie":
                zip_shell = next(p["part"] for p in pcs if p["name"] == "Top")
            pieces_of("top", kind, pcs)
        for kind in ("Cargo", "Jeans", "Joggers"):
            pieces_of("bottom", kind, bodies.bottom_pieces(body, kind))
        for kind in ("Boots", "Sneakers", "HighTops"):
            pieces_of("shoes", kind, bodies.shoe_pieces(body, kind))
        pieces_of("acc", "Backpack", bodies.backpack_pieces(body, zip_shell))
        pieces_of("acc", "Headphones", bodies.headphones_pieces(body))
        pieces_of("acc", "Watch", bodies.watch_pieces(body))

        path = os.path.join(OUT, f"{gender}.glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True,
                                  export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                                  export_draco_position_quantization=14, export_draco_normal_quantization=10,
                                  export_vertex_color="ACTIVE", export_materials="EXPORT", export_normals=True)
        total = sum(t for _, t in made)
        log(f"exported {path}: {len(made)} meshes, {total} triangles, {os.path.getsize(path) / 1e6:.1f} MB")
        summary[gender] = dict(meshes=len(made), triangles=total)

    def srgb(c):
        return "#" + "".join(f"{round(255 * (x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055)):02x}" for x in c)
    info = dict(
        designs={k: dict(female=d["female"], name=d["name"], note=d["note"], skin=d["skin"], hair_colour=d["hair_colour"],
                         beard=d["beard"] > 0, outfit=d["outfit"]) for k, d in designs.DESIGNS.items()},
        skin=[dict(name=n, rgb=c, hex=srgb(c)) for n, c in designs.SKIN_TONES],
        hair=[dict(name=n, rgb=c, hex=srgb(c)) for n, c in designs.HAIR_COLOURS],
        top=[dict(name=n, rgb=c, hex=srgb(c)) for n, c in TOP_COLOURS.items()],
        summary=summary)
    with open(os.path.join(OUT, "characters.json"), "w") as f:
        json.dump(info, f, indent=1)
    log("wrote characters.json")


def stage_lineup():
    clear_scene()
    z = EYE_HEIGHT
    for i, key in enumerate(["M1", "M2", "M3", "M4", "M5"]):
        build_design_head(key, ((i - 2) * 0.30, 0, z + 0.17))
    for i, key in enumerate(["F1", "F2", "F3", "F4", "F5"]):
        build_design_head(key, ((i - 2) * 0.30, 0, z - 0.21))
    studio((0, 0, z - 0.02), 3.7, [("front", 0), ("threequarter", -30)], "lineup")


def stage_closeup():
    """A few designs' heads, close, to check details."""
    clear_scene()
    keys = [k for k in opt.keys.split(",") if k]
    z = EYE_HEIGHT
    for i, key in enumerate(keys):
        build_design_head(key, ((i - (len(keys) - 1) / 2) * 0.30, 0, z))
    studio((0, 0, z - 0.01), 0.75 + 0.30 * (len(keys) - 1), [("front", 0), ("threequarter", -30)], "closeup")


t0 = time.time()
{"closeup": stage_closeup, "heads": stage_heads, "hair": stage_hair, "lineup": stage_lineup, "outfits": stage_outfits, "export": stage_export}[opt.stage]()
log(f"done in {time.time() - t0:.0f} s")
