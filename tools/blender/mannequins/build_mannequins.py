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
from mq import fabrics as mqfabrics  # noqa: E402
from mq import gear as mqgear  # noqa: E402
from mq import pets as mqpets  # noqa: E402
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


def make_mesh(name, verts, faces, mats, face_mat=None, uv=None, face_uv=None, corner_uv=None):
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
    if corner_uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li, q in zip(poly.loop_indices, corner_uv[poly.index]):
                layer.data[li].uv = tuple(q)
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


def add_template_uv(ob, ids):
    """A second UV set whose u is the body-template vertex each vertex sits over (exact in float up to 16M): Unity's
    character builder hides body faces under clothes by it, and its fit checker pairs gear with skin by it."""
    me = ob.data
    layer = me.uv_layers.new(name="TemplateId")
    ids = np.asarray(ids)
    for loop in me.loops:
        layer.data[loop.index].uv = (float(ids[loop.vertex_index]), 0.0)


def build_base(name, turn=False, hats=False, info=None):
    """Everything one base is made of, built and bound to its skeleton: returns (armature, objects, textures).
    hats: also the hairstyle trimmed for each hat (Hair_<Hat>, hidden under the hat). info: a dict that receives
    the body, template, weights, bones and the template's corrected faces (for gear)."""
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
    add_template_uv(body, np.arange(len(m.positions())))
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
    if hats:
        lo, hi = mqhair.head_box(h)
        for hat in mqgear.HATS:
            f = mqgear.hair_under_hat(h, mqhair.hair_field(h, name), hat)
            ob = field_mesh(f"Hair_{hat}", f, lo, hi, 0.0016 * h.k, keep_outside=h.field, target=1000, mat=hair)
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
    if info is not None:
        info.update(b=b, m=m, W=W, bones=bones, col=col,
                    ctx=mqgear.Ctx(b, m, [tuple(pl.vertices) for pl in body.data.polygons]))
    arm = make_armature("Armature", bones)
    for ob, w in parts:
        bind(ob, arm, w, bones)
    for ob, _ in parts:
        if ob.name != "Body":
            check_mesh_normals_only(ob)
    return arm, [ob for ob, _ in parts], {f"T_Mannequin_Skin_{name}": tex_skin, f"T_Mannequin_Eye_{name}": tex_eye,
                                          "T_Mannequin_ShoesSwatch": tex_shoe}


# Pieces that wrap the neck but hang from the chest: they don't turn with the head (the head's share goes to the neck)
# and follow the neck only partly (the rest goes to the upper chest), so a head turn doesn't wring them.
NECK_WRAPS = ("ChunkyWrap", "Striped", "Bandana", "ButtonUp_Collar")


def piece_weights(piece, info):
    W, col = info["W"], info["col"]
    if piece.bones:
        w = np.zeros((len(piece.verts), W.shape[1]))
        for bone, val in piece.bones.items():
            w[:, col[bone]] = val
        return w
    w = W[piece.src].copy()
    if piece.name.startswith(NECK_WRAPS):
        head, neck, chest = col["Head"], col["Neck"], col["UpperChest"]
        w[:, neck] += w[:, head]
        w[:, head] = 0.0
        w[:, chest] += 0.6 * w[:, neck]
        w[:, neck] *= 0.4
    return w


def piece_src(piece, info):
    """Each gear vertex's template vertex: its own, or (hats) the nearest head vertex."""
    src = piece.src.copy()
    if (src < 0).any():
        ctx = info["ctx"]
        src[src < 0] = mqgear.nearest_src(ctx, piece.verts[src < 0], ["head", "neck"])
    return src


def gear_pieces(info):
    """Every item's pieces for this body: {item: [Piece]}."""
    ctx = info["ctx"]
    out = {item: fn(ctx) for item, fn in mqgear.BUILDERS.items()}
    out.update({hat: fn(info["b"].headinfo) for hat, fn in mqgear.HAT_BUILDERS.items()})
    return out


def piece_object(piece, info, arm, mat):
    ob = make_mesh(piece.name, piece.verts, piece.faces, [mat] if mat else [], corner_uv=piece.corner_uv)
    check_mesh_normals_only(ob)
    add_template_uv(ob, piece_src(piece, info))
    bind(ob, arm, piece_weights(piece, info), info["bones"])
    return ob


GEAR_COLOUR = {"Tee": (0.10, 0.32, 0.36), "Sweater": (0.42, 0.08, 0.07), "ButtonUp": (0.55, 0.60, 0.70),
               "Jeans": (0.08, 0.14, 0.30), "Cargo": (0.22, 0.24, 0.13), "Shorts": (0.07, 0.09, 0.16),
               "Beanie": (0.55, 0.35, 0.08), "Cap": (0.06, 0.10, 0.22), "Bucket": (0.50, 0.45, 0.33),
               "ChunkyWrap": (0.70, 0.64, 0.52), "Striped": (0.60, 0.12, 0.10), "Bandana": (0.55, 0.05, 0.05)}
OUTFITS = [("Tee", "Jeans", "Beanie", "Striped"), ("Sweater", "Cargo", "Cap", "ChunkyWrap"),
           ("ButtonUp", "Shorts", "Bucket", "Bandana")]


def stage_gear():
    """Check render: every body in the three outfits, posed (arms down, a knee up, a twist)."""
    clear_scene()
    names = [n for n in opt.bodies.split(",") if n]
    cam = setup_studio()
    trim = material("Trim", (0.75, 0.62, 0.35), rough=0.4)
    mats = {k: material(k, c, rough=0.75) for k, c in GEAR_COLOUR.items()}
    cells, cw, ch = [], 420, 640
    groups = []
    for name in names:
        t = time.time()
        info = {}
        arm, objs, _ = build_base(name, hats=True, info=info)
        pieces = gear_pieces(info)
        gear_obs = {}
        for item, plist in pieces.items():
            gear_obs[item] = [piece_object(pc, info, arm, mats[item] if pc.name == item else trim) for pc in plist]
            log(f"{name} {item}: " + ", ".join(f"{pc.name} {len(pc.verts)}v" for pc in plist))
        test_pose(arm)
        groups.append((name, arm, objs, gear_obs))
        log(f"{name} gear built in {time.time() - t:.1f} s")
    for oi, outfit in enumerate(OUTFITS):
        for view, yaw in (("front", 0), ("threequarter", -40)):
            for name, arm, objs, gear_obs in groups:
                hat = outfit[2]
                show = [o for o in objs if o.name.split(".")[0] not in ("Trunks", "Hair") and not o.name.startswith("Hair_")]
                show += [o for o in objs if o.name.split(".")[0] == f"Hair_{hat}"]
                for item in outfit:
                    show += gear_obs[item]
                f = os.path.join(OUT, f"_cell_{oi}_{view}_{name}.png")
                shoot(cam, show, yaw, f, cw, ch, lens=70)
                cells.append(f)
    contact_sheet(cells, len(groups), cw, ch, os.path.join(OUT, "gear.jpg"))
    log("wrote gear.jpg")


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


CHAR_DIR = os.path.dirname(UNITY_DIR)                     # Assets/_OneMoreFloor/Art/Shared/Characters
GEAR_DIR = os.path.join(CHAR_DIR, "Gear")
PET_DIR = os.path.join(CHAR_DIR, "Pets")
SKIN_TONES = [(0.96, 0.84, 0.76), (0.93, 0.78, 0.68), (0.86, 0.68, 0.55), (0.80, 0.60, 0.46), (0.68, 0.48, 0.34),
              (0.55, 0.37, 0.25), (0.45, 0.30, 0.20), (0.36, 0.23, 0.15)]
HAIR_COLOURS = [(0.04, 0.035, 0.03), (0.16, 0.11, 0.08), (0.26, 0.17, 0.11), (0.45, 0.30, 0.17), (0.62, 0.46, 0.28),
                (0.80, 0.66, 0.42), (0.55, 0.22, 0.10), (0.60, 0.60, 0.62)]
DEFAULT_LOOK = {"Lean": (1, 2), "Athletic": (3, 0), "Stocky": (5, 1), "Tall": (0, 4), "Compact": (7, 0)}


def to_unity(p):
    """Builder space (z up, facing -y, left +x) to Unity's (y up, facing +z, left -x)."""
    return [round(float(-p[0]), 5), round(float(p[2]), 5), round(float(-p[1]), 5)]


def mesh_vertices(ob):
    co = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def stage_export():
    """Everything Unity and the web review need: five body FBXs (with hats' hairstyles), one FBX per item (the
    Athletic shape plus a blendshape per other body), the two pets, their textures, and MannequinData.json."""
    import json
    import export_unity
    names = [n for n in opt.bodies.split(",") if n]
    names = sorted(names, key=lambda n: n != mqgear.REFERENCE)      # the reference body first (see mq/gear.py)
    for d in (os.path.join(UNITY_DIR, "Textures"), os.path.join(GEAR_DIR, "Textures"), PET_DIR):
        os.makedirs(d, exist_ok=True)
    data = {"version": 1, "skinTones": SKIN_TONES, "hairColours": HAIR_COLOURS, "bodies": [], "items": [],
            "materials": []}
    gear, infos = {}, {}
    for name in names:
        clear_scene()
        t = time.time()
        info = {}
        arm, objs, texs = build_base(name, hats=True, info=info)
        path = os.path.join(UNITY_DIR, f"SK_Mannequin_{name}.fbx")
        export_unity.export_character(path, arm, objs)
        for tname, img in texs.items():
            textures.save_png(img, os.path.join(UNITY_DIR, "Textures", f"{tname}.png"))
        log(f"exported {path}: " + ", ".join(f"{ob.name} {len(ob.data.polygons)}" for ob in objs) + f" in {time.time() - t:.1f} s")
        for item, plist in gear_pieces(info).items():
            gear.setdefault(item, {})[name] = plist
        infos[name] = info
        skin_i, hair_i = DEFAULT_LOOK[name]
        data["bodies"].append({
            "name": name, "file": f"SK_Mannequin_{name}", "skinTone": skin_i, "hairColour": hair_i,
            "anchors": [{"name": k, "bone": v["bone"], "position": to_unity(v["position"])}
                        for k, v in mqgear.anchors(info["ctx"]).items()]})
    # Gear: the reference body's pieces, with the other bodies as blendshapes.
    ref = infos[mqgear.REFERENCE]
    slot_of = {item: slot for slot, items in mqgear.SLOTS.items() for item in items}
    slot_of.update({hat: "Hat" for hat in mqgear.HATS})
    for item, per_body in gear.items():
        clear_scene()
        arm = make_armature("Armature", ref["bones"])
        objs = []
        for i, pc in enumerate(per_body[mqgear.REFERENCE]):
            ob = piece_object(pc, ref, arm, None)
            ob.shape_key_add(name="Basis", from_mix=False)
            for name in names:
                if name == mqgear.REFERENCE:
                    continue
                other = per_body[name][i]
                if len(other.verts) != len(pc.verts) or len(other.faces) != len(pc.faces):
                    raise RuntimeError(f"{item}/{pc.name}: {name} has {len(other.verts)} vertices, "
                                       f"{mqgear.REFERENCE} has {len(pc.verts)}")
                sk = ob.shape_key_add(name=name, from_mix=False)
                sk.data.foreach_set("co", other.verts.astype(np.float32).ravel())
            objs.append(ob)
        path = os.path.join(GEAR_DIR, f"SK_Gear_{item}.fbx")
        export_unity.export_character(path, arm, objs)
        main = per_body[mqgear.REFERENCE][0]
        # Only clothes cut from the template hide skin; scarves and hats sit over it.
        hidden = mqgear.hidden_template_vertices(ref["ctx"], main) if slot_of[item] in ("Shirt", "Pants") else []
        data["items"].append({"name": item, "slot": slot_of[item], "file": f"SK_Gear_{item}",
                              "pieces": [pc.name for pc in per_body[mqgear.REFERENCE]],
                              "hidden": [int(i) for i in hidden], "hair": f"Hair_{item}" if item in mqgear.HATS else "",
                              "anchor": "", "copyWeights": item not in mqgear.HATS})
        log(f"exported {path}: " + ", ".join(f"{ob.name} {len(ob.data.polygons)}" for ob in objs) + f", hides {len(hidden)}")
    for tname, img in mqfabrics.textures().items():
        textures.save_png(img, os.path.join(GEAR_DIR, "Textures", f"{tname}.png"))
    for piece, (tex, col, smooth, metal) in mqfabrics.MATERIALS.items():
        data["materials"].append({"piece": piece, "texture": tex, "colour": list(col), "smoothness": smooth,
                                  "metallic": metal, "emission": None})
    # Pets.
    pet_tex = {"T_Pet_CatFur": mqpets.cat_texture(), "T_Pet_CatEye": mqpets.cat_eye_texture()}
    for tname, img in pet_tex.items():
        textures.save_png(img, os.path.join(PET_DIR, f"{tname}.png"))
    anchor_of = {"Cat": "ShoulderPet", "Robot": "HoverPet"}
    for pet, (bones, parts_fn) in mqpets.PETS.items():
        clear_scene()
        arm = make_armature("Armature", bones)
        objs = []
        for pname, field, lo, hi, step, target, wfn, uvfn in parts_fn():
            ob = field_mesh(pname, field, lo, hi, step, target=target)
            V = mesh_vertices(ob)
            if uvfn is not None:
                set_uvs(ob, uvfn(V))
            else:
                set_uvs(ob, np.full((len(V), 2), 0.5))
            check_mesh_normals_only(ob)
            bind(ob, arm, wfn(V), bones)
            objs.append(ob)
        path = os.path.join(PET_DIR, f"SK_Pet_{pet}.fbx")
        export_unity.export_character(path, arm, objs)
        data["items"].append({"name": pet, "slot": "Pet", "file": f"SK_Pet_{pet}", "pieces": [o.name for o in objs],
                              "hidden": [], "hair": "", "anchor": anchor_of[pet], "copyWeights": False})
        log(f"exported {path}: " + ", ".join(f"{ob.name} {len(ob.data.polygons)}" for ob in objs))
    for piece, (tex, col, smooth, metal, emis) in mqpets.PET_MATERIALS.items():
        data["materials"].append({"piece": piece, "texture": tex, "colour": list(col), "smoothness": smooth,
                                  "metallic": metal, "emission": list(emis) if emis else None})
    with open(os.path.join(CHAR_DIR, "MannequinData.json"), "w", encoding="utf8", newline="\n") as fh:
        json.dump(data, fh, separators=(",", ":"))
    log("wrote MannequinData.json")


def relaxed_pose(arm_ob, t):
    """The review page's idle at time t (seconds, loops every 4 s): arms relaxed at the sides, fingers loosely curled,
    slow breathing, a slight weight shift and the head looking about."""
    for pb in arm_ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
    w = 2 * math.pi * t / 4.0
    breathe = math.sin(w)
    for s, side in ((1, "Left"), (-1, "Right")):
        rotate_world(arm_ob, f"{side}LowerArm", (0, 0, 1), -s * (14 + 2 * breathe))
        rotate_world(arm_ob, f"{side}UpperArm", (1, 0, 0), 4 + 1.5 * math.sin(w + s))
        rotate_world(arm_ob, f"{side}UpperArm", (0, 1, 0), s * (71 - 1.2 * breathe))
        rotate_world(arm_ob, f"{side}Shoulder", (0, 1, 0), s * (4 - 0.8 * breathe))
        rotate_world(arm_ob, f"{side}Hand", (1, 0, 0), 6)
        for f, curl in (("Index", 16), ("Middle", 20), ("Ring", 24), ("Little", 28)):
            for part in ("Proximal", "Intermediate", "Distal"):
                rotate_world(arm_ob, f"{side}{f}{part}", (0, 1, 0), s * curl)
        rotate_world(arm_ob, f"{side}ThumbIntermediate", (0, 0, 1), s * 12)
    rotate_world(arm_ob, "Chest", (1, 0, 0), -1.6 * breathe)
    rotate_world(arm_ob, "Spine", (0, 1, 0), 1.2 * math.sin(w / 2))
    rotate_world(arm_ob, "Head", (0, 0, 1), 7 * math.sin(w / 2 + 0.6))
    rotate_world(arm_ob, "Neck", (1, 0, 0), -2 + 1.5 * math.sin(w / 2))
    bpy.context.view_layer.update()


def idle_action(arm_ob, fps=24, seconds=8):
    """Bake relaxed_pose into an action on the armature (8 s, a clean loop)."""
    scn = bpy.context.scene
    scn.render.fps = fps
    arm_ob.animation_data_create()
    act = bpy.data.actions.new("Idle")
    arm_ob.animation_data.action = act
    for f in range(fps * seconds + 1):
        relaxed_pose(arm_ob, f / fps)
        for pb in arm_ob.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
    scn.frame_start, scn.frame_end = 1, fps * seconds + 1
    return act


def gear_material(piece, cache, images):
    if piece in cache:
        return cache[piece]
    tex, col, smooth, metal = mqfabrics.MATERIALS[piece]
    if tex not in images:
        images[tex] = image_from(FABRICS[tex], tex)
    m = textured_material(f"M_Gear_{piece}", images[tex], rough=1 - smooth)
    cache[piece] = m
    return m


FABRICS = {}


def to_gltf(p):
    """Builder space (z up, facing -y) to glTF's (y up, facing +z)."""
    return [round(float(p[0]), 5), round(float(p[2]), 5), round(float(-p[1]), 5)]


def export_gltf(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLTF_SEPARATE", export_texture_dir="textures",
                              export_yup=True, export_skins=True, export_animations=True, export_morph=False,
                              export_materials="EXPORT", export_image_format="AUTO", export_apply=False)


def stage_review():
    """Files for the web review page (Temp/mannequins/review): a glTF per body with every hairstyle, every gear item
    fitted to that body and the idle animation; one glTF with both pets; data.json with the items, anchors, hidden
    body vertices, palettes and materials."""
    import json
    out = os.path.join(opt.out, "review")
    os.makedirs(out, exist_ok=True)
    FABRICS.update(mqfabrics.textures())
    names = [n for n in opt.bodies.split(",") if n]
    slot_of = {item: slot for slot, items in mqgear.SLOTS.items() for item in items}
    data = {"skinTones": SKIN_TONES, "hairColours": HAIR_COLOURS, "bodies": [], "items": [], "materials": {}}
    for name in names:
        clear_scene()
        info = {}
        arm, objs, _ = build_base(name, hats=True, info=info)
        cache, images = {}, {}
        hidden = {}
        for item, plist in gear_pieces(info).items():
            for pc in plist:
                piece_object(pc, info, arm, gear_material(pc.name, cache, images))
            if slot_of.get(item) in ("Shirt", "Pants"):
                hidden[item] = [int(i) for i in mqgear.hidden_template_vertices(info["ctx"], plist[0])]
            if name == names[0]:
                data["items"].append({"name": item, "slot": slot_of.get(item, "Hat"),
                                      "pieces": [pc.name for pc in plist]})
        idle_action(arm)
        export_gltf(os.path.join(out, f"{name}.gltf"))
        skin_i, hair_i = DEFAULT_LOOK[name]
        data["bodies"].append({"name": name, "file": f"{name}.gltf", "skinTone": skin_i, "hairColour": hair_i,
                               "hidden": hidden,
                               "anchors": {k: {"bone": v["bone"], "position": to_gltf(v["position"])}
                                           for k, v in mqgear.anchors(info["ctx"]).items()}})
        log(f"review: {name}")
    # Pets, side by side in one file (the page attaches each to its anchor).
    clear_scene()
    images = {"T_Pet_CatFur": image_from(mqpets.cat_texture(), "T_Pet_CatFur"),
              "T_Pet_CatEye": image_from(mqpets.cat_eye_texture(), "T_Pet_CatEye"),
              "T_Gear_Trim": image_from(FABRICS["T_Gear_Trim"], "T_Gear_Trim")}
    for pet, (bones, parts_fn) in mqpets.PETS.items():
        parm = make_armature(f"Pet_{pet}", bones)
        for pname, field, lo, hi, step, target, wfn, uvfn in parts_fn():
            tex, col, smooth, metal, emis = mqpets.PET_MATERIALS[pname]
            ob = field_mesh(pname, field, lo, hi, step, target=target,
                            mat=textured_material(f"M_Pet_{pname}", images[tex], rough=1 - smooth))
            V = mesh_vertices(ob)
            set_uvs(ob, uvfn(V) if uvfn is not None else np.full((len(V), 2), 0.5))
            check_mesh_normals_only(ob)
            bind(ob, parm, wfn(V), bones)
        data["items"].append({"name": pet, "slot": "Pet", "pieces": [p[0] for p in parts_fn()],
                              "anchor": {"Cat": "ShoulderPet", "Robot": "HoverPet"}[pet]})
    export_gltf(os.path.join(out, "Pets.gltf"))
    for piece, (tex, col, smooth, metal) in mqfabrics.MATERIALS.items():
        data["materials"][piece] = {"colour": list(col), "smoothness": smooth, "metallic": metal}
    for piece, (tex, col, smooth, metal, emis) in mqpets.PET_MATERIALS.items():
        data["materials"][piece] = {"colour": list(col), "smoothness": smooth, "metallic": metal,
                                    "emission": list(emis) if emis else None}
    with open(os.path.join(out, "data.json"), "w", encoding="utf8", newline="\n") as fh:
        json.dump(data, fh, separators=(",", ":"))
    log("review files written")


t0 = time.time()
{"body": stage_body, "faces": stage_faces, "rig": stage_rig, "export": stage_export, "gear": stage_gear,
 "review": stage_review}[opt.stage]()
log(f"done in {time.time() - t0:.0f} s")
