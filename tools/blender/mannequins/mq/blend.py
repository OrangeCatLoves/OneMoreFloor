"""Blender helpers for the mannequin builder: meshes, materials, armatures, the studio and contact sheets
(Claude Code, 12 Dec 2026). Only this module and the builder script touch bpy."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector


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


def image_from(img, name, colorspace="sRGB"):
    """A packed Blender image from an RGBA float array (row 0 = top)."""
    h, w = img.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(np.flipud(img).astype(np.float32).ravel())
    im.pack()
    return im


def textured_material(name, img, rough=0.5, tint=None, gloss=None):
    """A material showing an image; with a tint, image x tint (how Unity's Lit shader combines Base Map and Color).
    gloss: Unity's Smoothness when its source is the image's alpha (roughness = 1 - alpha x gloss)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    b = nt.nodes["Principled BSDF"]
    if tint is None:
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    else:
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        nt.links.new(tex.outputs["Color"], mul.inputs[6])
        mul.inputs[7].default_value = (*tint, 1.0)
        nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if gloss is not None:
        img.alpha_mode = "CHANNEL_PACKED"
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY_ADD"
        mul.inputs[1].default_value = -gloss
        mul.inputs[2].default_value = 1.0
        nt.links.new(tex.outputs["Alpha"], mul.inputs[0])
        nt.links.new(mul.outputs[0], b.inputs["Roughness"])
    return m


def cutout_material(name, img, tint, rough=0.55, clip=0.5):
    """Hair cards: image x tint, cut out by the image's alpha (Unity: Lit with Alpha Clipping; with MSAA its edges get
    alpha-to-coverage, which Eevee's dithered transparency resembles). Both sides drawn."""
    m = textured_material(name, img, rough=rough, tint=tint)
    nt = m.node_tree
    tex = [n for n in nt.nodes if n.type == "TEX_IMAGE"][0]
    img.alpha_mode = "CHANNEL_PACKED"
    b = nt.nodes["Principled BSDF"]
    # A soft threshold around the clip value: alpha-to-coverage feathers the cut edge over a texel or so.
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = clip - 0.15
    ramp.inputs["From Max"].default_value = clip + 0.15
    nt.links.new(tex.outputs["Alpha"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], b.inputs["Alpha"])
    m.use_backface_culling = False
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "DITHERED"
    return m


def set_normals(ob, N):
    """Custom per-vertex normals (e.g. hair cards shaded with the scalp's normals)."""
    me = ob.data
    me.normals_split_custom_set_from_vertices([tuple(n) for n in np.asarray(N, dtype=np.float64)])


def skin_material(name, img, mask, tone, hair, rough=0.5, gloss=None, normal=None):
    """Skin as Unity shows it: the tint texture x the skin tone, turning to the hair colour where the stubble mask
    says (Unity: Lit's detail mask and a detail albedo of hair / tone; see CharacterBuilder)."""
    m = textured_material(name, img, rough=rough, tint=tone, gloss=gloss)
    nt = m.node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image == img)
    mix = next(n for n in nt.nodes if n.type == "MIX")
    mk = nt.nodes.new("ShaderNodeTexImage")
    mk.image = mask
    mask.colorspace_settings.name = "Non-Color"
    colour = nt.nodes.new("ShaderNodeMix")
    colour.data_type = "RGBA"
    colour.blend_type = "MIX"
    nt.links.new(mk.outputs["Color"], colour.inputs["Factor"])
    colour.inputs[6].default_value = (*tone, 1.0)
    colour.inputs[7].default_value = (*hair, 1.0)
    nt.links.new(colour.outputs[2], mix.inputs[7])
    if normal is not None:
        # Muscle definition (Unity: the Lit material's Normal Map).
        normal.colorspace_settings.name = "Non-Color"
        nm_tex = nt.nodes.new("ShaderNodeTexImage")
        nm_tex.image = normal
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.space = "TANGENT"
        nm.uv_map = "UVMap"
        nt.links.new(nm_tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def make_mesh(name, verts, faces, mats=(), face_mat=None, uv=None, corner_uv=None, smooth=True):
    """A mesh object. uv: per vertex; corner_uv: per face, a list of (u, v) per corner."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in np.asarray(verts, dtype=np.float64)], [],
                   [tuple(int(i) for i in f) for f in faces])
    me.validate()
    for m in mats:
        me.materials.append(m)
    if face_mat is not None:
        me.polygons.foreach_set("material_index", np.asarray(face_mat, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth, dtype=bool))
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        layer.data.foreach_set("uv", np.asarray(uv, dtype=np.float32)[lv].ravel())
    if corner_uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        flat = np.array([q for f in corner_uv for q in f], dtype=np.float32)
        layer.data.foreach_set("uv", flat.ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def add_id_uv(ob, ids, name="TemplateId"):
    """A second UV set whose u is each vertex's body vertex id (Unity reads it to hide covered skin)."""
    me = ob.data
    layer = me.uv_layers.new(name=name)
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    uv = np.zeros((len(lv), 2), dtype=np.float32)
    uv[:, 0] = np.asarray(ids, dtype=np.float32)[lv]
    layer.data.foreach_set("uv", uv.ravel())


def coords(ob):
    co = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def set_coords(ob, P):
    ob.data.vertices.foreach_set("co", np.asarray(P, dtype=np.float64).ravel())
    ob.data.update()


def evaluated_coords(ob):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)


def corrective_smooth(ob, target, mask, iterations=12, factor=0.5):
    """Move a mesh to `target` (same vertices) and smooth away the skinning's pinches where `mask` > 0, keeping the
    rest shape's detail (Blender's Corrective Smooth, bound to the mesh's current shape). Returns the coordinates."""
    ob.shape_key_add(name="Basis", from_mix=False)
    key = ob.shape_key_add(name="Target", from_mix=False)
    key.data.foreach_set("co", np.asarray(target, dtype=np.float32).ravel())
    key.value = 0.0
    vg = ob.vertex_groups.new(name="SmoothMask")
    for i in np.nonzero(mask > 1e-3)[0]:
        vg.add([int(i)], float(min(mask[i], 1.0)), "REPLACE")
    mod = ob.modifiers.new("CS", "CORRECTIVE_SMOOTH")
    mod.rest_source = "BIND"
    mod.smooth_type = "LENGTH_WEIGHTED"
    mod.iterations = iterations
    mod.factor = factor
    mod.vertex_group = vg.name
    mod.use_only_smooth = False
    with bpy.context.temp_override(object=ob, active_object=ob):
        bpy.ops.object.correctivesmooth_bind(modifier=mod.name)
    key.value = 1.0
    out = evaluated_coords(ob)
    ob.modifiers.remove(mod)
    ob.shape_key_clear()
    ob.vertex_groups.remove(vg)
    return out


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
        idx = np.nonzero(W[:, j])[0]
        if len(idx) == 0:
            continue
        vg = mesh_ob.vertex_groups.new(name=b.name)
        for i in idx:
            vg.add([int(i)], float(W[i, j]), "REPLACE")
    mod = mesh_ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_ob
    mesh_ob.parent = arm_ob


def setup_studio(samples=32, floor=True, look=None, exposure=0.0, portrait=False):
    """Lights, floor, world and camera, made once; `shoot` points the camera and renders.
    portrait: a smaller key 45 degrees to the side and above, a dim fill and a rim light (about 4:1 key to fill),
    which shows the face's and body's shape; the default is the earlier flat, even light."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    # Soft shadows from area lights are traced; a few more rays and steps keep their edges from speckling.
    for attr, value in (("shadow_ray_count", 4), ("shadow_step_count", 16), ("shadow_resolution_scale", 1.0)):
        if hasattr(scene.eevee, attr):
            setattr(scene.eevee, attr, value)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure
    if look:
        try:
            scene.view_settings.look = look
        except TypeError:
            print("no look", look)
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.21, 0.23, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    lights = (("Key", (2.5, -3.5, 3.6), 900, 3.0), ("Fill", (-3.0, -2.5, 2.0), 320, 3.0), ("Rim", (0.5, 3.5, 3.0), 500, 2.5))
    if portrait:
        lights = (("Key", (2.6, -2.9, 3.3), 1100, 1.4), ("Fill", (-3.4, -2.6, 1.7), 190, 4.0),
                  ("Rim", (-1.8, 3.2, 3.4), 650, 1.6), ("Kick", (2.8, 2.6, 2.2), 260, 1.2))
        world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.40
    for name, loc, energy, size in lights:
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.size = size
        ob = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if floor:
        me = bpy.data.meshes.new("Floor")
        me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
        fo = bpy.data.objects.new("Floor", me)
        scene.collection.objects.link(fo)
        me.materials.append(material("Floor", (0.30, 0.31, 0.33), rough=0.9))
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def shoot(cam, objects, yaw, path, w, h, lens=70, box=None, pitch=0.0):
    """Render `objects` (other meshes hidden) from direction `yaw` (0 = front, 90 = the character's left), framed to
    fit their bounds or `box` (lo, hi), to `path` (PNG)."""
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = w, h
    keep = set(objects)
    for ob in scene.objects:
        if ob.type == "MESH" and ob.name != "Floor":
            ob.hide_render = ob not in keep
    bpy.context.view_layer.update()
    if box is None:
        deps = bpy.context.evaluated_depsgraph_get()
        pts = []
        for ob in objects:
            ev = ob.evaluated_get(deps)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            M = np.array(ev.matrix_world)
            pts.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
            ev.to_mesh_clear()
        pts = np.vstack(pts)
        lo, hi = pts.min(0), pts.max(0)
    else:
        lo, hi = np.asarray(box[0], float), np.asarray(box[1], float)
    a = math.radians(yaw)
    right = np.array([math.cos(a), math.sin(a), 0.0])
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    across = np.ptp(corners @ right)
    tall = hi[2] - lo[2]
    cam.data.lens = lens
    cam.data.sensor_fit = "HORIZONTAL"
    fx = math.atan(18.0 / lens)
    fy = math.atan(18.0 * h / w / lens)
    depth = np.ptp(corners @ np.array([-math.sin(a), math.cos(a), 0]))
    d = max(across / 2 / math.tan(fx), tall / 2 / math.tan(fy)) * 1.06 + depth / 2
    c = (lo + hi) / 2
    p = math.radians(pitch)
    cam.location = Vector(c) + Vector((math.sin(a) * d * math.cos(p), -math.cos(a) * d * math.cos(p), d * math.sin(p)))
    cam.rotation_euler = (Vector(c) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = path
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def contact_sheet(cells, cols, cw, ch, path, quality=90):
    """Stitch rendered PNGs (row-major) into one JPEG, deleting the cells."""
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
    bpy.context.scene.render.image_settings.quality = quality
    out.save()
    bpy.data.images.remove(out)


def save_png(img, path):
    """Write an RGBA float array (row 0 = top) as a PNG with Blender's image API."""
    h, w = img.shape[:2]
    im = bpy.data.images.new("save_" + os.path.basename(path), w, h, alpha=True)
    im.pixels.foreach_set(np.flipud(img).astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def smart_uv(ob, angle=66.0, margin=0.006):
    """Unwrap a mesh with Smart UV Project; returns (uv per loop, the loop indices of each polygon)."""
    import math
    bpy.context.view_layer.update()            # drops objects removed since (they show up as None otherwise)
    for o in bpy.context.view_layer.objects:
        if o is not None:
            o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = ob.data
    uv = np.zeros(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    loops = [list(range(p.loop_start, p.loop_start + p.loop_total)) for p in me.polygons]
    return uv.reshape(-1, 2), loops


# ------------------------------------------------------------------ the character studio (Claude Code, 19 Dec 2026)

SWEEP = "Sweep"


def setup_stage(samples=48, look="AgX - Punchy", exposure=0.0, wall=(0.030, 0.045, 0.085), floor=(0.20, 0.165, 0.14),
                hdri="studio.exr", hdri_strength=0.30):
    """A warm studio for character shots: a seamless sweep (the floor curving up into a back wall, its colour fading
    from floor to wall), a warm key, a cool rim, a soft fill and a warm kicker, and one of Blender's own CC0 HDRIs
    for reflections. The camera looks along +y; `turn_shoot` turns the characters instead of moving it."""
    import math as _m
    import os as _os
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    for attr, value in (("shadow_ray_count", 4), ("shadow_step_count", 16), ("shadow_resolution_scale", 1.0),
                        ("use_raytracing", True)):
        if hasattr(scene.eevee, attr):
            setattr(scene.eevee, attr, value)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure
    if look:
        try:
            scene.view_settings.look = look
        except TypeError:
            print("no look", look)
    world = bpy.data.worlds.new("Stage")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = hdri_strength
    path = _os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", hdri) if hdri else ""
    if path and _os.path.exists(path):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(path)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.25, 0.26, 0.28, 1)
    # The sweep: a profile in y-z (floor, a quarter circle, the wall), across x.
    yw, R = 2.6, 1.6
    prof = [(y, 0.0) for y in np.linspace(-9.0, yw - R, 12)]
    for k in range(1, 17):
        a = k / 16 * _m.pi / 2
        prof.append((yw - R + R * _m.sin(a), R - R * _m.cos(a)))
    prof += [(yw, z) for z in np.linspace(R + 0.5, 9.0, 6)]
    xs = np.linspace(-12.0, 12.0, 9)
    verts = [(x, y, z) for x in xs for (y, z) in prof]
    n = len(prof)
    faces = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(len(xs) - 1)
             for j in range(n - 1)]
    me = bpy.data.meshes.new(SWEEP)
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    sw = bpy.data.objects.new(SWEEP, me)
    scene.collection.objects.link(sw)
    m = bpy.data.materials.new("M_Sweep")
    m.use_nodes = True
    mt = m.node_tree
    bsdf = mt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    tc = mt.nodes.new("ShaderNodeTexCoord")
    sep = mt.nodes.new("ShaderNodeSeparateXYZ")
    mt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    ramp = mt.nodes.new("ShaderNodeValToRGB")
    mt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*floor, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (*wall, 1)
    mp = mt.nodes.new("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value = 0.0
    mp.inputs["From Max"].default_value = 2.0
    mt.links.new(sep.outputs["Z"], mp.inputs["Value"])
    mt.links.new(mp.outputs["Result"], ramp.inputs["Fac"])
    mt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    me.materials.append(m)
    lights = (("Key", (-2.3, -2.9, 3.4), 1150, 1.8, (1.0, 0.87, 0.72)),
              ("Fill", (3.2, -2.6, 1.7), 150, 4.0, (0.86, 0.92, 1.0)),
              ("Rim", (2.4, 2.4, 3.0), 950, 1.4, (0.72, 0.84, 1.0)),
              ("Kick", (-2.6, 2.2, 1.9), 420, 1.2, (1.0, 0.80, 0.64)))
    for name, loc, energy, size, colour in lights:
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.size = size
        lamp.color = colour
        ob = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def backlights_on_backdrop(on=True):
    """Whether the stage's rim and kick lights reach the backdrop. Turn it off for wide shots: the two sit close to
    the wall and leave bright patches on it near the frame's edges. Uses light linking (EEVEE supports it)."""
    sweep = bpy.data.objects.get(SWEEP)
    coll = bpy.data.collections.get("NoBacklight") or bpy.data.collections.new("NoBacklight")
    if sweep is not None and sweep.name not in coll.objects:
        coll.objects.link(sweep)
        for co in coll.collection_objects:
            co.light_linking.link_state = "EXCLUDE"
    for name in ("Rim", "Kick"):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            ob.light_linking.receiver_collection = None if on else coll


def turned_bounds(objects, yaw):
    """The objects' bounds once each is turned by -yaw about z at its own origin."""
    import math as _m
    deps = bpy.context.evaluated_depsgraph_get()
    a = _m.radians(-yaw)
    Rz = np.array([[_m.cos(a), -_m.sin(a), 0], [_m.sin(a), _m.cos(a), 0], [0, 0, 1.0]])
    pts = []
    for ob in objects:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        loc = np.array(ob.location)
        pts.append(co.reshape(-1, 3) @ Rz.T + loc)
    pts = np.vstack(pts)
    return pts.min(0), pts.max(0)


def turn_shoot(cam, objects, yaw, path, w, h, lens=60, pitch=5.0, margin=1.06, box=None, shift=(0.0, 0.0),
               frame=None):
    """Render `objects` (other meshes but the sweep hidden), each turned at its origin so the camera, looking along
    +y, sees them from `yaw` (0 = front, 90 = their left); framed to fit their turned bounds, or `box` (lo, hi of
    the turned objects). shift: the frame's centre moved by (x, z) metres."""
    import math as _m
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = w, h
    keep = set(objects)
    for ob in scene.objects:
        if ob.type == "MESH" and ob.name != SWEEP:
            ob.hide_render = ob not in keep
    for ob in objects:
        ob.rotation_euler = (0.0, 0.0, _m.radians(-yaw))
    bpy.context.view_layer.update()
    if box is not None:
        lo, hi = np.asarray(box[0], float), np.asarray(box[1], float)
    else:
        lo, hi = turned_bounds(frame or objects, yaw)
    across, tall, depth = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    cam.data.lens = lens
    cam.data.sensor_fit = "HORIZONTAL"
    fx = _m.atan(18.0 / lens)
    fy = _m.atan(18.0 * h / w / lens)
    d = max(across / 2 / _m.tan(fx), tall / 2 / _m.tan(fy)) * margin + depth / 2
    c = (lo + hi) / 2 + np.array([shift[0], 0.0, shift[1]])
    p = _m.radians(pitch)
    cam.location = Vector(c) + Vector((0.0, -d * _m.cos(p), d * _m.sin(p)))
    cam.rotation_euler = (Vector(c) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = path
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    for ob in objects:
        ob.rotation_euler = (0.0, 0.0, 0.0)
