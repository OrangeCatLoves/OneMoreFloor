"""Build and render the replacement character studies; never writes game assets.

Blender -b --python build_cast.py -- --stage faces|anchor|export --keys M1,F1
Output defaults to the art-owned, local-only characters/preview folder.
"""
from pathlib import Path
import bpy,sys,math,json,argparse,time
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
import sculpt_mesh as g
import sculpt_faces as heads
from cast_catalog import DESIGNS,SKIN,HAIR,TOP

root=Path(__file__).resolve().parents[3]
p=argparse.ArgumentParser();p.add_argument('--stage',default='faces');p.add_argument('--keys',default='M1,F1');p.add_argument('--width',type=int,default=1440);p.add_argument('--samples',type=int,default=48);p.add_argument('--parts',default='hair,top')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=root/'art-source/characters/preview';OUT.mkdir(parents=True,exist_ok=True)

def colour(role,hexcode):
    mat=g.M[role];col=(*g.linear(hexcode),1);mat.diffuse_color=col;nt=mat.node_tree
    mix=next((n for n in nt.nodes if n.type=='MIX_RGB'),None)
    if mix:mix.inputs[1].default_value=col
    else:nt.nodes.get('Principled BSDF').inputs['Base Color'].default_value=col

def palette(key):
    d=DESIGNS[key];colour('skin',SKIN[d['skin']]);colour('top',TOP[d['color']])
    rgb=g.linear(TOP[d['color']])
    for role,k in [('top_trim',.78),('lining',.53)]:
        g.M[role].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*(c*k for c in rgb),1)
    hc=HAIR['Plum'] if key=='F2' else HAIR['Black'] if key in ['M2','M3','M5','F3'] else HAIR['Auburn'] if key=='F5' else HAIR['Chestnut']
    colour('hair',hc)
    g.M['hair_high'].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*(min(1,c*1.22) for c in g.linear(hc)),1)

def studio(target=(0,0,1.6),distance=2.7,face=True,tag='anchors'):
    scene=bpy.context.scene;scene.render.engine='BLENDER_EEVEE';scene.eevee.taa_render_samples=a.samples
    scene.render.resolution_x=a.width;scene.render.resolution_y=int(a.width*.7);scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=0
    world=bpy.data.worlds.new('Character studio');world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.026,.032,.044,1);world.node_tree.nodes['Background'].inputs[1].default_value=.35;scene.world=world
    def light(name,pos,power,color,size):
        data=bpy.data.lights.new(name,'AREA');data.energy=power;data.color=g.linear(color);data.shape='DISK';data.size=size
        ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);ob.location=pos;ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    light('Large warm key',(-2,-3,3.8),330,'#FFE8CC',3)
    light('Cool fill',(2,-1.5,2.2),115,'#DBE8FF',2.8)
    light('Amber edge',(1,2,3.1),440,'#FFD0A1',2)
    stage=g.material('studio','#272C36',.85)
    g.box('Stage',(0,0,-.045),(200,200,.08),'studio',0)
    data=bpy.data.cameras.new('Portrait');data.lens=80 if face else 58;cam=bpy.data.objects.new('Portrait',data);scene.collection.objects.link(cam);scene.camera=cam
    for label,yaw in [('front',0),('threequarter',-.32)]:
        cam.location=(distance*math.sin(yaw),-distance*math.cos(yaw),target[2]+(.02 if face else .13));cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(OUT/(tag+'-'+label+'.jpg'));scene.render.image_settings.file_format='JPEG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.quality=95
        bpy.ops.render.render(write_still=True)

def faces():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    keys=a.keys.split(',')
    for i,key in enumerate(keys):
        g.setup_materials();palette(key);before=set(bpy.data.objects);d=DESIGNS[key]
        heads.build_face(key,d['female'],d['beard']);heads.build_hair(d['hair'],d['female'])
        for ob in set(bpy.data.objects)-before:ob.location.x+=(i-(len(keys)-1)/2)*.40
    studio(distance=2.2 if len(keys)==2 else 1.3,tag='face-study')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'FaceStudy.blend'))

if a.stage=='faces':faces()
else:
    import sculpt_wardrobe as clothes
    if a.stage=='anchor':
        bpy.ops.wm.read_factory_settings(use_empty=True)
        keys=a.keys.split(',')
        for i,key in enumerate(keys):
            print('BUILD_ANCHOR',key,flush=True)
            g.setup_materials();palette(key);before=set(bpy.data.objects);d=DESIGNS[key]
            heads.build_face(key,d['female'],d['beard']);heads.build_hair(d['hair'],d['female'])
            clothes.build_body();clothes.top(d['top'],d['female']);clothes.bottom(d['bottom'],d['female']);clothes.shoes(d['shoes'])
            for acc in d['acc']:clothes.accessory(acc,d['female'])
            for ob in set(bpy.data.objects)-before:ob.location.x+=(i-(len(keys)-1)/2)*.8
        studio((0,0,.96),5.2,False,'full-study');bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'AnchorStudy.blend'))
    elif a.stage=='export':
        import export_cast
        export_cast.run(root,OUT,a)
    elif a.stage=='refresh':
        import export_cast
        export_cast.refresh(root,OUT,a)
