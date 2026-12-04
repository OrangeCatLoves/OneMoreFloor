"""Round-three character design review. Focused geometry before cast expansion."""
from pathlib import Path
import shutil
import bpy,math,sys,argparse
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).parent))
import sculpt_mesh as g
import hero_forms as hero
import hero_outfit as outfit

root=Path(__file__).resolve().parents[3];out=root/'art-source/characters/preview/hero';out.mkdir(parents=True,exist_ok=True)
shutil.copy2(Path(__file__).parent/'preview/hero-review.html',out.parent/'hero-review.html')
shutil.copy2(root/'art-source/characters/review-02/F1-portrait.jpg',out/'F1-before.jpg')
(out.parent/'references').mkdir(exist_ok=True)
shutil.copy2(root/'art-source/concept/floors/trivia/trivia_tier1_game-show-reverse_03.png',out.parent/'references/reverse.png')
args=argparse.ArgumentParser();args.add_argument('--width',type=int,default=1200);args.add_argument('--full',action='store_true');a=args.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);g.setup_materials()
def color(role,hex):
    mat=g.M[role];value=(*g.linear(hex),1);mat.diffuse_color=value
    mix=next((n for n in mat.node_tree.nodes if n.type=='MIX_RGB'),None)
    (mix.inputs[1] if mix else mat.node_tree.nodes['Principled BSDF'].inputs['Base Color']).default_value=value
color('skin','#E3A27A');color('hair','#3A241C');color('lips','#C8786E')
head=hero.build_head();hair=hero.bun_hair()
if a.full:
    rotate=Matrix.Rotation(-.09,4,'X')@Matrix.Rotation(-.035,4,'Y')
    for ob in head+hair:
        bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);ob.select_set(False)
        for v in ob.data.vertices:
            t=max(0,min(1,(v.co.z+.21)/.11));pivot=Vector((0,.025,-.12));rotated=rotate@(v.co-pivot)+pivot
            v.co=v.co.lerp(rotated,t)
        ob.location.z+=1.62
    color('top','#D98D0E');color('top_trim','#B68427');color('lining','#805C27');color('string','#D9C49C');color('tee','#30333E');color('bottom','#343039');color('shoe','#302627')
    outfit.build()
    # glTF exports vertex colours directly. Bake the skin multiplier into them
    # so the standard material reproduces Blender's complexion in the browser.
    skinbase=g.linear('#E3A27A')
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH' or not ob.data.materials or ob.data.materials[0]!=g.M['skin']:continue
        colors=ob.data.color_attributes.get('Complexion')
        if colors:
            for point in colors.data:point.color=(*(point.color[i]*skinbase[i] for i in range(3)),point.color[3])
    nt=g.M['skin'].node_tree;p=nt.nodes.get('Principled BSDF');attr=next(n for n in nt.nodes if n.type=='VERTEX_COLOR')
    for link in list(p.inputs['Base Color'].links):nt.links.remove(link)
    nt.links.new(attr.outputs['Color'],p.inputs['Base Color'])
    g.M['hair'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.64
scene=bpy.context.scene;scene.render.engine='BLENDER_EEVEE';scene.eevee.taa_render_samples=64
scene.render.resolution_x=a.width;scene.render.resolution_y=a.width;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
world=bpy.data.worlds.new('Studio');world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.11,.12,.15,1);world.node_tree.nodes['Background'].inputs[1].default_value=.35;scene.world=world
def lamp(name,pos,power,size,c):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size;data.color=g.linear(c);data.specular_factor=.15 if size>.5 else 1
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=pos;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
lamp('Soft key',(-.7,-1.1,1.1),55,1.2,'#FFE4CD');lamp('Fill',(.8,-.5,.3),18,1.0,'#E2EBFF');lamp('Hair rim',(.5,.7,.7),65,.9,'#FFCEA0')
lamp('Eye glint',(-.3,-.9,.4),5,.10,'#FFFFFF')
data=bpy.data.cameras.new('Face review');data.lens=75;camera=bpy.data.objects.new('Face review',data);scene.collection.objects.link(camera);scene.camera=camera
if a.full:
    # Scale the inspection rig with the subject, preserving its colour balance.
    for ob in list(scene.objects):
        if ob.type=='LIGHT':ob.location*=3;ob.location.z+=1;ob.data.energy*=9;ob.data.size*=3;ob.rotation_euler=(Vector((0,0,1))-ob.location).to_track_quat('-Z','Y').to_euler()
    ground=g.material('ground','#343139',.83);gp=ground.node_tree.nodes['Principled BSDF'];gp.inputs['Emission Color'].default_value=(*g.linear('#343139'),1);gp.inputs['Emission Strength'].default_value=.4
    g.box('StudioGround',(0,0,-.022),(200,200,.04),'ground',0)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'F1-full.blend'))
    objects=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.name!='StudioGround']
    # Keep semantic components in the saved source; consolidate material groups
    # in the preview export to avoid hundreds of tiny draw calls.
    objects=g.join_by_role(objects,'hero','F1')
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.gltf(filepath=str(out/'F1.glb'),export_format='GLB',use_selection=True,export_yup=True,export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6)
    for name,yaw,dist,z,targetz in [('full',-.20,4.6,1.25,.91),('back',2.7,4.6,1.25,.91),('portrait',.50,1.42,1.64,1.56)]:
        camera.location=(dist*math.sin(yaw),-dist*math.cos(yaw),z);camera.rotation_euler=(Vector((0,0,targetz))-camera.location).to_track_quat('-Z','Y').to_euler()
        scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out/('F1-'+name+'.png'));bpy.ops.render.render(write_still=True)
    sys.exit(0)
for name,yaw in [('front',0),('threequarter',-.50),('side',-1.2)]:
    target=Vector((0,0,-.005));camera.location=(.90*math.sin(yaw),-.90*math.cos(yaw),.025);camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out/('F1-head-'+name+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'F1-head.blend'))
