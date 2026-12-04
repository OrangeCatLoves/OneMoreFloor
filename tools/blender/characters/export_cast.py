"""Export complete interchangeable preview layers, without decimating the study."""
import bpy,json,math
import sculpt_mesh as g
import sculpt_faces as heads
import sculpt_wardrobe as clothes
from cast_catalog import DESIGNS,SKIN,HAIR,TOP

def write_bundle(out,gender):
    meshes=[o for o in bpy.data.objects if o.type=='MESH'];triangles={}
    for ob in meshes:
        ob.data.calc_loop_triangles();triangles[ob.name]=len(ob.data.loop_triangles)
        for v in ob.data.vertices:
            if not all(math.isfinite(x) for x in v.co):raise RuntimeError(ob.name+': nonfinite vertex')
    path=out/(gender+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,export_apply=True,
        export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,
        export_draco_position_quantization=16,export_draco_normal_quantization=12,
        export_materials='EXPORT',export_vertex_color='ACTIVE',export_normals=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/('Cast_'+gender+'.blend')))
    result={'mesh_count':len(meshes),'all_options_triangles':sum(triangles.values()),'parts':triangles,'glb_bytes':path.stat().st_size}
    print('CAST_EXPORTED',gender,result['mesh_count'],result['all_options_triangles'],flush=True)
    return result

def manifest(out,summary):
    info={'designs':DESIGNS,'skin':SKIN,'hair':HAIR,'top':TOP,'summary':summary,'version':'reference-study-2'}
    (out/'characters.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    (out.parent/'mesh-audit.json').write_text(json.dumps(summary,indent=2),encoding='utf8')

def refresh(root,out,args):
    """Rebuild selected layers after a visual review; preserve other verified meshes."""
    summary={};categories=set(args.parts.split(','))
    if not categories<=set(['face','hair','top','eyes']):raise ValueError('Refresh supports face,hair,top,eyes')
    for female in [False,True]:
        gender='female' if female else 'male'
        bpy.ops.wm.open_mainfile(filepath=str(out/('Cast_'+gender+'.blend')))
        g.M={m.name.split(':',1)[1]:m for m in bpy.data.materials if m.name.startswith('role:')}
        for o in list(bpy.data.objects):
            if o.name.split(':')[0] in categories:bpy.data.objects.remove(o,do_unlink=True)
        def collect(category,option,fn):
            print('REFRESH',gender,category,option,flush=True)
            before=set(bpy.data.objects);fn();g.join_by_role(list(set(bpy.data.objects)-before),category,option)
        if 'face' in categories:
            for key,d in DESIGNS.items():
                if d['female']==female:collect('face',key,lambda key=key,d=d:heads.build_face(key,female,d['beard'],iris='#506B3D' if key=='F2' else '#73442C'))
        if 'eyes' in categories:
            for o in bpy.data.objects:
                if o.type!='MESH' or not any(m.name.startswith('eye:') for m in o.data.materials):continue
                key=o.name.split(':')[1];old=list(o.data.materials)
                mat=heads.make_eye_texture(key,'#506B3D' if key=='F2' else '#73442C')
                o.data.materials.clear();o.data.materials.append(mat)
                for m in old:
                    if m.users==0:bpy.data.materials.remove(m)
                mat.name='eye:'+key
                for loop in o.data.loops:
                    v=o.data.vertices[loop.vertex_index].co;ex=(.045 if female else .049)*(1 if v.x>0 else -1)
                    o.data.uv_layers.active.data[loop.index].uv=(.5+(v.x-ex)/.052,.5+(v.z-heads.EYE_Z-.005)/.052)
        if 'hair' in categories:
            for style in [d['hair'] for d in DESIGNS.values() if d['female']==female]:
                collect('hair',style,lambda style=style:heads.build_hair(style,female))
        if 'top' in categories:
            for kind in ['ZipHoodie','Pullover','Crewneck','Varsity']:
                collect('top',kind,lambda kind=kind:clothes.top(kind,female))
        bpy.data.orphans_purge(do_recursive=True)
        summary[gender]=write_bundle(out,gender)
    manifest(out,summary)

def run(root,out,args):
    summary={}
    for female in [False,True]:
        gender='female' if female else 'male';bpy.ops.wm.read_factory_settings(use_empty=True);g.setup_materials()
        def collect(category,option,fn):
            print('BUILD',gender,category,option,flush=True)
            before=set(bpy.data.objects);fn();parts=list(set(bpy.data.objects)-before)
            return g.join_by_role(parts,category,option)
        for key,d in DESIGNS.items():
            if d['female']!=female:continue
            collect('face',key,lambda key=key,d=d:heads.build_face(key,female,d['beard'],iris='#506B3D' if key=='F2' else '#73442C'))
        for style in [d['hair'] for d in DESIGNS.values() if d['female']==female]:
            collect('hair',style,lambda style=style:heads.build_hair(style,female))
        collect('body','hands',clothes.build_body)
        for kind in ['ZipHoodie','Pullover','Crewneck','Varsity']:collect('top',kind,lambda kind=kind:clothes.top(kind,female))
        for kind in ['Cargo','Jeans','Joggers']:collect('bottom',kind,lambda kind=kind:clothes.bottom(kind,female))
        for kind in ['Boots','Sneakers','HighTops']:collect('shoes',kind,lambda kind=kind:clothes.shoes(kind))
        for kind in ['Backpack','Glasses','Earrings','Watch','Headphones']:collect('acc',kind,lambda kind=kind:clothes.accessory(kind,female))
        summary[gender]=write_bundle(out,gender)
    manifest(out,summary)
