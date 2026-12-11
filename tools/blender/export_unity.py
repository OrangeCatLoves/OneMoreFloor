"""Shared OneMoreFloor FBX preset: metres, named meshes/empties, Unity +Z front."""
import bpy
import math
from mathutils import Matrix

def export_selection(path):
    """Caller selects export meshes/markers and applies mesh transforms first."""
    # Blender's automatic space bake double-converts grandchildren below a
    # rotated empty. Rebase local coordinates explicitly, preserving every
    # world-space vertex and pivot, then export with automatic baking disabled.
    objects=[o for o in bpy.context.selected_objects if o.type in ('MESH','EMPTY')]
    bpy.context.view_layer.update()
    poses={o:o.matrix_world.copy() for o in objects};original={};copies={}
    basis=Matrix.Rotation(-math.pi/2,4,'X');inverse=basis.inverted()
    def depth(o):return 0 if not o.parent else 1+depth(o.parent)
    levels=sorted({depth(o) for o in objects})
    try:
        for o in objects:
            if o.type!='MESH':continue
            original[o]=o.data
            if o.data not in copies:
                data=o.data.copy();data.transform(basis);copies[o.data]=data
            o.data=copies[o.data]
        for level in levels:
            for o in objects:
                if depth(o)==level:o.matrix_world=poses[o]@inverse
            bpy.context.view_layer.update()
        bpy.ops.export_scene.fbx(
            filepath=str(path),use_selection=True,object_types={'MESH','EMPTY'},
            global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
            axis_forward='-Z',axis_up='Y',bake_space_transform=False,
            use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,
            use_custom_props=True,path_mode='RELATIVE')
    finally:
        for o,data in original.items():o.data=data
        for level in levels:
            for o in objects:
                if depth(o)==level:o.matrix_world=poses[o]
            bpy.context.view_layer.update()
        for data in copies.values():bpy.data.meshes.remove(data)


def export_character(path, armature, meshes, forward='-Z', up='Y'):
    """Skinned characters (Claude Code, 10 Dec 2026): an armature and the meshes bound to it, Unity +Z front.

    Characters face -Y in Blender (Blender's own front) and are written with Blender's default axes (-Z forward,
    Y up); in Unity they face +Z with their left at -X (checked 11 Dec 2026: LeftToes at z +0.095). Unity shows the
    Armature and mesh nodes with an X rotation, which is harmless. Things tested in Unity that fail: writing Z up
    and letting Unity bake the axis change breaks Humanoid avatars (the body lies flat when animated), and a
    character turned to face +Y in Blender faces -Z in Unity, which also breaks the Humanoid arm mapping. The static preset above rebases mesh data, which would
    break a skeleton, so it isn't used here. Shape keys survive because modifiers aren't applied (the only modifier
    is the Armature, written as skin data).
    """
    bpy.ops.object.select_all(action='DESELECT')
    for o in [armature] + list(meshes):
        o.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY'},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL',
        axis_forward=forward, axis_up=up, bake_space_transform=False,
        use_mesh_modifiers=False, mesh_smooth_type='FACE', use_tspace=False,
        use_armature_deform_only=True, add_leaf_bones=False, armature_nodetype='NULL',
        primary_bone_axis='Y', secondary_bone_axis='X',
        bake_anim=False, use_custom_props=False, path_mode='AUTO', embed_textures=False)
