"""Dev check (Claude Code): import an exported mannequin FBX and print which way it faces (prefix CHK)."""
import bpy, glob, os
bpy.ops.wm.read_factory_settings(use_empty=True)
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
f = os.path.join(root, "Assets/_OneMoreFloor/Art/Shared/Characters/Mannequins/SK_Mannequin_Athletic.fbx")
print("CHK mtime", os.path.getmtime(f))
bpy.ops.import_scene.fbx(filepath=f)
for o in bpy.data.objects:
    if o.type == "MESH" and o.name in ("Eyes", "Shoes"):
        import mathutils
        ws = [o.matrix_world @ v.co for v in o.data.vertices]
        print("CHK", o.name, "y range", min(v.y for v in ws), max(v.y for v in ws))
    if o.type == "ARMATURE":
        b = o.data.bones["LeftToes"]
        print("CHK toes", (o.matrix_world @ b.head_local)[:])
