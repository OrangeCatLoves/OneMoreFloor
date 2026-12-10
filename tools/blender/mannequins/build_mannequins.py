"""Builds the five male base mannequins and their gear in Blender, headless (Claude Code, 10 Dec 2026).

Run on the home PC through the project's helper (it syncs first):
    tools/homepc/blender.sh tools/blender/mannequins/build_mannequins.py --stage body --bodies Athletic
Stages:
    body     the bodies' meshes only, with a clay + wireframe render to check shape and face layout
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
from mq import rig  # noqa: E402
from mq import topo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--stage", default="body")
ap.add_argument("--bodies", default=",".join(mqbody.ORDER))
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


def stage_export():
    """One FBX per body: the rest pose (T-pose), the skeleton and the skinned body mesh."""
    import export_unity
    os.makedirs(UNITY_DIR, exist_ok=True)
    for name in [n for n in opt.bodies.split(",") if n]:
        clear_scene()
        t = time.time()
        b = mqbody.Body(name)
        m = topo.build(b)
        bones = rig.skeleton(b)
        W = rig.weights(b, m, bones)
        # The builder works facing -y; Unity's +Z front needs +y in Blender, so turn everything half a turn.
        turn = np.array([-1.0, -1.0, 1.0])
        m.set_positions(m.positions() * turn)
        for bone in bones:
            bone.head, bone.tail, bone.up = bone.head * turn, bone.tail * turn, bone.up * turn
        arm = make_armature("Armature", bones)
        skin = material("M_Mannequin_Skin", (0.62, 0.55, 0.50))
        ob = mesh_object("Body", m, skin)
        stats = check_mesh(ob)                      # also turns every face outward (Unity draws front faces only)
        if stats["open_edges"] or stats["loose"]:
            raise RuntimeError(f"{name}: mesh not closed: {stats}")
        bind(ob, arm, W, bones)
        path = os.path.join(UNITY_DIR, f"SK_Mannequin_{name}.fbx")
        export_unity.export_character(path, arm, [ob])

        log(f"exported {path} ({len(m.P)} vertices, {len(bones)} bones) in {time.time() - t:.1f} s")


t0 = time.time()
{"body": stage_body, "rig": stage_rig, "export": stage_export}[opt.stage]()
log(f"done in {time.time() - t0:.0f} s")
