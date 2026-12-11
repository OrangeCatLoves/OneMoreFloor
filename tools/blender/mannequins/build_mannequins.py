"""Builds the five male base mannequins and their gear in Blender, headless (Claude Code, 10 Dec 2026).

Run on the home PC through the project's helper (it syncs first):
    tools/homepc/blender.sh tools/blender/mannequins/build_mannequins.py --stage body --bodies Athletic
Stages:
    body     the bodies' meshes only, with a clay + wireframe render to check shape and face layout
    faces    close-ups of the five heads with eyes, lids, brows and ears
    rig      bodies with skeleton and weights, rendered in a test pose that bends every joint
    export   each body as an FBX for Unity (Assets/_OneMoreFloor/Art/Shared/Characters/Mannequins/)
Outputs go under --out (default Temp/mannequins).
"""
import argparse
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from mq import body as mqbody  # noqa: E402
from mq import base as mqbase  # noqa: E402
from mq import hair as mqhair  # noqa: E402
from mq import head as mqhead  # noqa: E402
from mq import sdf as mqsdf  # noqa: E402
from mq import rig  # noqa: E402
from mq import textures  # noqa: E402
from mq import topo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--stage", default="body")
ap.add_argument("--bodies", default=",".join(mqbody.ORDER))
ap.add_argument("--turn-test", action="store_true", help="export turned round (tests the Unity import rules)")
ap.add_argument("--out", default="Temp/mannequins")
ap.add_argument("--width", type=int, default=1600)
ap.add_argument("--samples", type=int, default=32)
opt = ap.parse_args(argv)
OUT = os.path.abspath(opt.out)
os.makedirs(OUT, exist_ok=True)


def log(*a):
    print("MANNEQUINS", *a, flush=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, colour, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def mesh_object(name, mesh, mat=None, location=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in mesh.positions()], [], [tuple(f) for f in mesh.faces])
    me.validate()
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    if mat:
        me.materials.append(mat)
    return ob


def make_mesh(name, verts, faces, mats, face_mat=None, uv=None, face_uv=None):
    """A smooth-shaded mesh object: per-face material indices and per-vertex UVs are optional."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in np.asarray(verts)], [], [tuple(int(i) for i in f) for f in faces])
    me.validate()
    for m in mats:
        me.materials.append(m)
    if face_mat is not None:
        for poly, mi in zip(me.polygons, face_mat):
            poly.material_index = int(mi)
    for poly in me.polygons:
        poly.use_smooth = True
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        uv = np.asarray(uv)
        for loop in me.loops:
            layer.data[loop.index].uv = tuple(uv[loop.vertex_index])
    if face_uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                layer.data[li].uv = tuple(face_uv[poly.index])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def set_uvs(ob, uv):
    me = ob.data
    layer = me.uv_layers.new(name="UVMap") if not me.uv_layers else me.uv_layers[0]
    for loop in me.loops:
        layer.data[loop.index].uv = tuple(uv[loop.vertex_index])


def check_mesh(ob):
    """Counts and closedness: every edge must border exactly two faces."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    loose = sum(1 for v in bm.verts if not v.link_faces)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    other = sum(1 for f in bm.faces if len(f.verts) not in (3, 4))
    bm.free()
    return dict(verts=len(ob.data.vertices), faces=len(ob.data.polygons), quads=quads, triangles=tris,
                open_edges=non_manifold, loose=loose, ngons=other)


def fit_distance(objects, lens, aspect=0.75, margin=1.12):
    """Camera distance that fits every object's bounding box, seen from any side."""
    bpy.context.view_layer.update()
    pts = np.array([ob.matrix_world @ Vector(c) for ob in objects for c in ob.bound_box])
    lo, hi = pts.min(0), pts.max(0)
    width = max(hi[0] - lo[0], hi[1] - lo[1])
    height = hi[2] - lo[2]
    fx = math.atan(18.0 / lens)
    fy = math.atan(18.0 * aspect / lens)
    d = max(width / 2 / math.tan(fx), height / 2 / math.tan(fy)) * margin
    return d + max(hi[0] - lo[0], hi[1] - lo[1]) / 2, ((lo + hi) / 2).tolist()


def studio(target, distance, views, label, lens=70, wire=None):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = opt.samples
    scene.render.resolution_x = opt.width
    scene.render.resolution_y = round(opt.width * 0.75)
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.21, 0.23, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    for name, loc, energy, size in (("Key", (2.5, -3.5, 3.6), 700, 2.5), ("Fill", (-3.0, -2.5, 2.0), 260, 3.0),
                                    ("Rim", (0.5, 3.5, 3.0), 450, 2.0)):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.size = size
        ob = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    floor = bpy.data.meshes.new("Floor")
    floor.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    fo = bpy.data.objects.new("Floor", floor)
    scene.collection.objects.link(fo)
    floor.materials.append(material("Floor", (0.30, 0.31, 0.33), rough=0.9))
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = lens
    for view, yaw in views:
        a = math.radians(yaw)
        cam.location = Vector(target) + Vector((math.sin(a) * distance, -math.cos(a) * distance, 0.05))
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(OUT, f"{label}-{view}.jpg")
        scene.render.image_settings.file_format = "JPEG"
        t = time.time()
        bpy.ops.render.render(write_still=True)
        log(f"rendered {label}-{view} in {time.time() - t:.1f} s")


def add_wire(ob, thickness=0.0007):
    """A dark wireframe copy just outside the surface, to show the face layout."""
    w = ob.copy()
    w.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(w)
    mod = w.modifiers.new("Wire", "WIREFRAME")
    mod.thickness = thickness
    mod.use_replace = True
    mod.offset = 1.0
    disp = w.modifiers.new("Push", "DISPLACE")
    disp.strength = 0.0006
    disp.mid_level = 0.0
    w.modifiers.move(1, 0)
    w.data.materials.clear()
    w.data.materials.append(material("Wire", (0.02, 0.03, 0.05), rough=0.8))
    return w


def setup_studio():
    """Lights, floor, world and camera, made once; `shoot` points the camera and renders."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = opt.samples
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.21, 0.23, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    for name, loc, energy, size in (("Key", (2.5, -3.5, 3.6), 900, 3.0), ("Fill", (-3.0, -2.5, 2.0), 320, 3.0),
                                    ("Rim", (0.5, 3.5, 3.0), 500, 2.5)):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.size = size
        ob = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    floor = bpy.data.meshes.new("Floor")
    floor.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    fo = bpy.data.objects.new("Floor", floor)
    scene.collection.objects.link(fo)
    floor.materials.append(material("Floor", (0.30, 0.31, 0.33), rough=0.9))
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def shoot(cam, objects, yaw, path, w, h, lens=70, zoom=None):
    """Render `objects` (others hidden) from direction `yaw` (0 = front), framed to fit, to `path`."""
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = w, h
    keep = set(objects)
    for ob in scene.objects:
        if ob.type == "MESH" and ob.name != "Floor":
            ob.hide_render = ob not in keep
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objects:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        M = np.array(ev.matrix_world)
        co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        pts.append(co)
        ev.to_mesh_clear()
    pts = np.vstack(pts)
    lo, hi = pts.min(0), pts.max(0)
    if zoom is not None:
        lo, hi = np.array(zoom[0]), np.array(zoom[1])
    a = math.radians(yaw)
    right = np.array([math.cos(a), math.sin(a), 0.0])
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    across = np.ptp(corners @ right)
    tall = hi[2] - lo[2]
    cam.data.lens = lens
    cam.data.sensor_fit = "HORIZONTAL"
    fx = math.atan(18.0 / lens)
    fy = math.atan(18.0 * h / w / lens)
    d = max(across / 2 / math.tan(fx), tall / 2 / math.tan(fy)) * 1.08 + np.ptp(corners @ np.array([-math.sin(a), math.cos(a), 0])) / 2
    c = (lo + hi) / 2
    cam.location = Vector(c) + Vector((math.sin(a) * d, -math.cos(a) * d, 0.0))
    cam.rotation_euler = (Vector(c) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = path
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def contact_sheet(cells, cols, cw, ch, path):
    """Stitch rendered PNGs (row-major) into one JPEG."""
    rows = (len(cells) + cols - 1) // cols
    sheet = np.ones((rows * ch, cols * cw, 4), dtype=np.float32) * 0.1
    for i, f in enumerate(cells):
        img = bpy.data.images.load(f)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * ch
        sheet[y0:y0 + ch, c * cw:(c + 1) * cw] = px[:ch, :cw]
        bpy.data.images.remove(img)
        os.remove(f)
    out = bpy.data.images.new("Sheet", cols * cw, rows * ch)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = path
    out.file_format = "JPEG"
    out.save()


def make_armature(name, bones, location=(0, 0, 0)):
    """An armature object with the given bones (heads, tails, parents), rolled so each bone's z axis faces `up`."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for b in bones:
        e = arm.edit_bones.new(b.name)
        e.head = Vector(b.head)
        e.tail = Vector(b.tail)
        e.align_roll(Vector(b.up))
        e.use_deform = True
        eb[b.name] = e
    for b in bones:
        if b.parent:
            eb[b.name].parent = eb[b.parent]
            eb[b.name].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def bind(mesh_ob, arm_ob, W, bones):
    """Vertex groups from the weight matrix, an Armature modifier, and the mesh parented to the armature."""
    for j, b in enumerate(bones):
        vg = mesh_ob.vertex_groups.new(name=b.name)
        idx = np.nonzero(W[:, j])[0]
        for i in idx:
            vg.add([int(i)], float(W[i, j]), "REPLACE")
    mod = mesh_ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_ob
    mesh_ob.parent = arm_ob


def rotate_world(arm_ob, bone, axis, degrees):
    """Pose a bone by a rotation given in world axes (fine for test poses)."""
    from mathutils import Quaternion
    pb = arm_ob.pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    M = (arm_ob.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3())
    q = Quaternion(Vector(axis), math.radians(degrees))
    local = (M.inverted() @ q.to_matrix() @ M).to_quaternion()
    pb.rotation_quaternion = local @ pb.rotation_quaternion


def test_pose(arm_ob):
    """Arms down with elbows bent, one knee and hip bent, fingers curled, spine twisted, head turned."""
    for s, side in ((1, "Left"), (-1, "Right")):
        rotate_world(arm_ob, f"{side}LowerArm", (0, 0, 1), -s * 75)
        rotate_world(arm_ob, f"{side}UpperArm", (0, 1, 0), s * 62)
        rotate_world(arm_ob, f"{side}Shoulder", (0, 1, 0), s * 10)
        for f in ("Index", "Middle", "Ring", "Little"):
            for part in ("Proximal", "Intermediate", "Distal"):
                rotate_world(arm_ob, f"{side}{f}{part}", (0, 1, 0), s * 55)
        rotate_world(arm_ob, f"{side}ThumbIntermediate", (0, 0, 1), s * 30)
    rotate_world(arm_ob, "LeftUpperLeg", (1, 0, 0), -55)
    rotate_world(arm_ob, "LeftLowerLeg", (1, 0, 0), 85)
    rotate_world(arm_ob, "RightUpperLeg", (0, 1, 0), -20)
    rotate_world(arm_ob, "Spine", (0, 0, 1), 15)
    rotate_world(arm_ob, "Chest", (1, 0, 0), 12)
    rotate_world(arm_ob, "Head", (0, 0, 1), 30)
    bpy.context.view_layer.update()


def stage_rig():
    clear_scene()
    names = [n for n in opt.bodies.split(",") if n]
    clay = material("Clay", (0.62, 0.55, 0.50), rough=0.55)
    cam = setup_studio()
    cells = []
    cw, ch = 420, 620
    groups = []
    for name in names:
        t = time.time()
        b = mqbody.Body(name)
        m = topo.build(b)
        bones = rig.skeleton(b)
        W = rig.weights(b, m, bones)
        arm = make_armature(f"Armature_{name}", bones)
        ob = mesh_object(f"SK_Mannequin_{name}", m, clay)
        check_mesh(ob)
        bind(ob, arm, W, bones)
        log(f"{name}: {len(bones)} bones, {int((W > 0).sum(1).max())} influences max, in {time.time() - t:.1f} s")
        groups.append((ob, arm))
    for ob, arm in groups:
        test_pose(arm)
    views = [("front", 0, None), ("side", 90, None), ("threequarter", -35, None), ("shoulder", -20, "shoulder")]
    for view, yaw, zoom in views:
        for gi, (ob, arm) in enumerate(groups):
            box = None
            if zoom == "shoulder":
                sh = arm.pose.bones["LeftUpperArm"].head
                box = ((sh[0] - 0.20, sh[1] - 0.15, sh[2] - 0.22), (sh[0] + 0.12, sh[1] + 0.15, sh[2] + 0.12))
            f = os.path.join(OUT, f"_cell_{view}_{gi}.png")
            shoot(cam, [ob], yaw, f, cw, ch, lens=70, zoom=box)
            cells.append(f)
    contact_sheet(cells, len(groups), cw, ch, os.path.join(OUT, "rig.jpg"))
    log("wrote rig.jpg")


def image_from(img, name):
    h, w = img.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(np.flipud(img).astype(np.float32).ravel())
    im.pack()
    return im


def textured_material(name, img, rough=0.5, tint=None):
    """A material showing an image; with a tint, image x tint (how Unity's Lit shader combines Base Map and Color)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    b = nt.nodes["Principled BSDF"]
    if tint is None:
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    else:
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = tuple(tint)
        nt.links.new(tex.outputs["Color"], mul.inputs[0])
        nt.links.new(mul.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m


def face_objects(head, skin, eye, brow, prefix=""):
    """The face's pieces as three objects with one material each (Unity orders submeshes its own way, so materials
    are matched by object name): Face (lids and ears, skin), Eyes, Brows."""
    groups = {"skin": ("Face", skin), "eye": ("Eyes", eye), "brow": ("Brows", brow)}
    acc = {k: ([], [], []) for k in groups}
    for pname, mat, v, f, uv in mqhead.face_parts(head):
        verts, faces, vuv = acc[mat]
        base = len(verts)
        verts.extend([tuple(q) for q in v])
        vuv.extend([tuple(t) for t in uv] if uv is not None else [mqbase.PLAIN_UV] * len(v))
        faces.extend([tuple(i + base for i in fc) for fc in f])
    out = []
    for key, (name, mat) in groups.items():
        verts, faces, vuv = acc[key]
        out.append(make_mesh(prefix + name, verts, faces, [mat], uv=vuv))
    return out


HAIR_DEFAULT = {"Lean": (0.055, 0.032, 0.020), "Athletic": (0.018, 0.013, 0.011), "Stocky": (0.035, 0.022, 0.015),
                "Tall": (0.26, 0.15, 0.07), "Compact": (0.012, 0.010, 0.010)}


def field_mesh(name, field, lo, hi, step, keep_outside=None, target=3000, mat=None):
    """Mesh a field (surface nets), optionally keep only faces outside another field (drops the hidden inner shell
    of hair), reduce to about `target` faces, smooth-shade."""
    import bmesh
    t = time.time()
    V, Q = mqsdf.surface_nets(field, lo, hi, step)
    if keep_outside is not None and len(Q):
        centres = V[Q].mean(1)
        Q = Q[keep_outside(centres) > -0.0006]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in q) for q in Q])
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    faces = len(me.polygons)
    # Smooth away the grid's stair-steps first, so reducing doesn't leave facets.
    sm = ob.modifiers.new("Smooth", "LAPLACIANSMOOTH")
    sm.lambda_factor = 0.6
    sm.iterations = 3
    sm.use_volume_preserve = True
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=sm.name)
    if faces > target:
        mod = ob.modifiers.new("Reduce", "DECIMATE")
        mod.ratio = target / faces
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    log(f"{name}: {faces} faces meshed, {len(ob.data.polygons)} kept, in {time.time() - t:.1f} s")
    return ob


def hair_objects(b, hair_mat):
    """The design's hair (and the stocky design's beard) as meshes in body space."""
    h = b.headinfo
    lo, hi = mqhair.head_box(h)
    out = [field_mesh(f"Hair_{b.name}", mqhair.hair_field(h, b.name), lo, hi, 0.0016 * h.k, keep_outside=h.field,
                      target=1400, mat=hair_mat)]
    if b.name == "Stocky":
        out.append(field_mesh(f"Beard_{b.name}", mqhair.beard_field(h), lo, hi, 0.0014 * h.k, keep_outside=h.field,
                              target=900, mat=hair_mat))
    return out


def stage_faces():
    clear_scene()
    names = [n for n in opt.bodies.split(",") if n]
    skin = material("Skin", (0.60, 0.42, 0.31), rough=0.5)
    brow = material("Brow", (0.05, 0.03, 0.02), rough=0.7)
    cam = setup_studio()
    groups = []
    for name in names:
        b = mqbody.Body(name)
        m = topo.build(b)
        skin_tex = textured_material(f"Skin_{name}", image_from(mqbase.skin_texture(b.headinfo), f"T_Skin_{name}"), rough=0.5,
                                     tint=(0.60, 0.42, 0.31))
        ob = make_mesh(f"SK_Mannequin_{name}", m.positions(), m.faces, [skin_tex], uv=mqbase.skin_uvs(m, b.headinfo))
        check_mesh(ob)
        eye = textured_material(f"Eye_{name}", image_from(textures.eye(512, b.headinfo.q.iris), f"T_Eye_{name}"), rough=0.08)
        hair = material(f"Hair_{name}", HAIR_DEFAULT[name], rough=0.55)
        groups.append(([ob] + face_objects(b.headinfo, skin_tex, eye, hair, prefix=f"{name}_") + hair_objects(b, hair), b))
    cw, ch = 520, 620
    cells = []
    for view, yaw in (("front", 0), ("threequarter", -35), ("side", -90)):
        for gi, (objs, b) in enumerate(groups):
            e, k = b.L.eye, b.p.head_scale
            box = ((e[0] - 0.10 * k, e[1] - 0.12 * k, e[2] - 0.17 * k), (e[0] + 0.10 * k, e[1] + 0.12 * k, e[2] + 0.13 * k))
            f = os.path.join(OUT, f"_cell_{view}_{gi}.png")
            shoot(cam, objs, yaw, f, cw, ch, lens=85, zoom=box)
            cells.append(f)
    contact_sheet(cells, len(groups), cw, ch, os.path.join(OUT, "faces.jpg"))
    log("wrote faces.jpg")


def stage_body():
    clear_scene()
    names = [n for n in opt.bodies.split(",") if n]
    clay = material("Clay", (0.62, 0.55, 0.50), rough=0.55)
    groups = []
    for i, name in enumerate(names):
        t = time.time()
        b = mqbody.Body(name)
        m = topo.build(b)
        ob = mesh_object(f"SK_Mannequin_{name}", m, clay)
        stats = check_mesh(ob)
        log(f"{name}: {stats} in {time.time() - t:.1f} s")
        groups.append([ob, add_wire(ob)])
    cam = setup_studio()
    cw, ch = 420, 620
    views = [("front", 0), ("side", 90), ("back", 180), ("threequarter", -35)]
    cells = []
    for view, yaw in views:
        for gi, group in enumerate(groups):
            f = os.path.join(OUT, f"_cell_{view}_{gi}.png")
            shoot(cam, group, yaw, f, cw, ch, lens=70)
            cells.append(f)
    contact_sheet(cells, len(groups), cw, ch, os.path.join(OUT, "bodies.jpg"))
    log("wrote bodies.jpg")


UNITY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "Assets", "_OneMoreFloor", "Art",
                         "Shared", "Characters", "Mannequins")


def shoe_objects(b, mats):
    """Both sneakers as one object (upper, sole, laces) plus each vertex's foot and toe weights."""
    verts, faces, fmat, wfoot = [], [], [], []
    for side in (1, -1):
        lo, hi = mqbase.shoe_box(b, side)
        V, Q = mqsdf.surface_nets(mqbase.shoe_field(b, side), lo, hi, 0.0018)
        ob = make_mesh("tmp", V, Q, [])
        sm = ob.modifiers.new("Smooth", "LAPLACIANSMOOTH")
        sm.lambda_factor, sm.iterations = 0.5, 2
        dec = ob.modifiers.new("Reduce", "DECIMATE")
        dec.ratio = 650 / max(len(Q), 1)
        deps = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(deps).to_mesh()
        V2 = np.array([v.co[:] for v in me.vertices])
        F2 = [tuple(p.vertices) for p in me.polygons]
        ob.evaluated_get(deps).to_mesh_clear()
        bpy.data.objects.remove(ob)
        base = len(verts)
        verts.extend(V2)
        centres = np.array([V2[list(f)].mean(0) for f in F2])
        fmat.extend(mqbase.shoe_region(centres, b, side))
        faces.extend([tuple(i + base for i in f) for f in F2])
        foot, toe = mqbase.shoe_weights(V2, b, side)
        wfoot.extend([(side, a_, c_) for a_, c_ in zip(foot, toe)])
    return verts, faces, fmat, wfoot


def build_base(name, turn=False):
    """Everything one base is made of, built and bound to its skeleton: returns (armature, objects, textures)."""
    b = mqbody.Body(name)
    m = topo.build(b)
    bones = rig.skeleton(b)
    W = rig.weights(b, m, bones)
    col = {bn.name: i for i, bn in enumerate(bones)}
    h = b.headinfo
    tex_skin = mqbase.skin_texture(h)
    tex_eye = textures.eye(512, h.q.iris)
    skin = textured_material("M_Mannequin_Skin", image_from(tex_skin, f"T_Mannequin_Skin_{name}"), rough=0.55)
    eye = textured_material("M_Mannequin_Eye", image_from(tex_eye, f"T_Mannequin_Eye_{name}"), rough=0.06)
    hair = material("M_Mannequin_Hair", HAIR_DEFAULT[name], rough=0.55)
    tex_shoe = mqbase.shoe_texture()
    shoe_mat = textured_material("M_Mannequin_Shoes", image_from(tex_shoe, "T_Mannequin_ShoesSwatch"), rough=0.6)
    trunk_mat = material("M_Mannequin_Trunks", (0.06, 0.06, 0.07), rough=0.8)

    body = make_mesh("Body", m.positions(), m.faces, [skin], uv=mqbase.skin_uvs(m, h))
    stats = check_mesh(body)
    if stats["open_edges"] or stats["loose"]:
        raise RuntimeError(f"{name}: body mesh not closed: {stats}")
    normals = np.array([v.normal[:] for v in body.data.vertices])
    parts = [(body, W)]

    def one_bone(n, bone):
        w = np.zeros((n, len(bones)))
        w[:, col[bone]] = 1.0
        return w

    for ob in face_objects(h, skin, eye, hair):
        parts.append((ob, one_bone(len(ob.data.vertices), "Head")))
    for ob in hair_objects(b, hair):
        ob.name = "Hair" if ob.name.startswith("Hair") else "Beard"
        parts.append((ob, one_bone(len(ob.data.vertices), "Head")))
    sv, sf, smat, sw = shoe_objects(b, None)
    shoes = make_mesh("Shoes", sv, sf, [shoe_mat], face_uv=[mqbase.shoe_swatch_uv(i) for i in smat])
    ws = np.zeros((len(sv), len(bones)))
    for i, (side, a_, c_) in enumerate(sw):
        sidename = "Left" if side > 0 else "Right"
        ws[i, col[f"{sidename}Foot"]] = a_
        ws[i, col[f"{sidename}Toes"]] = c_
    parts.append((shoes, ws))
    tv, tf, src = mqbase.trunks(m, normals, [tuple(pl.vertices) for pl in body.data.polygons])
    trunks = make_mesh("Trunks", tv, tf, [trunk_mat])
    parts.append((trunks, W[src]))

    if turn:
        # Off by default: the builder's -y front already becomes Unity's +Z (see export_unity.export_character).
        tmat = np.diag([-1.0, -1.0, 1.0])
        for ob, _ in parts:
            co = np.empty(len(ob.data.vertices) * 3)
            ob.data.vertices.foreach_get("co", co)
            ob.data.vertices.foreach_set("co", (co.reshape(-1, 3) @ tmat).ravel())
            ob.data.update()
        for bone in bones:
            bone.head, bone.tail, bone.up = bone.head @ tmat, bone.tail @ tmat, bone.up @ tmat
    arm = make_armature("Armature", bones)
    for ob, w in parts:
        bind(ob, arm, w, bones)
    for ob, _ in parts:
        if ob.name != "Body":
            check_mesh_normals_only(ob)
    return arm, [ob for ob, _ in parts], {f"T_Mannequin_Skin_{name}": tex_skin, f"T_Mannequin_Eye_{name}": tex_eye,
                                          "T_Mannequin_ShoesSwatch": tex_shoe}


def check_mesh_normals_only(ob):
    """Turn each closed piece's faces outward (ears, eyes, shoes); open pieces (hair, lids) keep their own faces.
    Unity draws only front faces, so a piece wound inward shows as just its rim."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    seen = set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        piece, stack = [], [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            piece.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        if all(len(e.link_faces) == 2 for f in piece for e in f.edges):
            bmesh.ops.recalc_face_normals(bm, faces=piece)
    bm.to_mesh(ob.data)
    bm.free()


def stage_export():
    """One FBX per body (T-pose rest, the skeleton and every base part) and its skin and eye textures."""
    import export_unity
    os.makedirs(os.path.join(UNITY_DIR, "Textures"), exist_ok=True)
    for name in [n for n in opt.bodies.split(",") if n]:
        clear_scene()
        t = time.time()
        arm, objs, texs = build_base(name, turn=opt.turn_test)   # --turn-test: import-rule test only
        path = os.path.join(UNITY_DIR, f"SK_Mannequin_{name}.fbx")
        export_unity.export_character(path, arm, objs)
        for tname, img in texs.items():
            textures.save_png(img, os.path.join(UNITY_DIR, "Textures", f"{tname}.png"))
        counts = {ob.name: len(ob.data.polygons) for ob in objs}
        log(f"exported {path}: {counts} in {time.time() - t:.1f} s")


t0 = time.time()
{"body": stage_body, "faces": stage_faces, "rig": stage_rig, "export": stage_export}[opt.stage]()
log(f"done in {time.time() - t0:.0f} s")
