"""Character study primitives: explicit surfaces, sewn lofts and tapered locks.

Metres; Z up, face -Y. Preview meshes are kept separate by wardrobe layer.
"""
import bpy, math, random
import numpy as np
from mathutils import Vector

M={}
PREFIX=''

def linear(hexcode):
    values=[int(hexcode.lstrip('#')[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values)

def material(role,color,rough=.65,metal=0,skin=False):
    m=bpy.data.materials.new('role:'+role);m.diffuse_color=(*linear(color),1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    if skin:
        p.inputs['Subsurface Weight'].default_value=.07;p.inputs['Subsurface Scale'].default_value=.008
        p.inputs['Subsurface Radius'].default_value=(1,.4,.2)
        a=m.node_tree.nodes.new('ShaderNodeVertexColor');a.layer_name='Complexion'
        mix=m.node_tree.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
        mix.inputs[1].default_value=m.diffuse_color;m.node_tree.links.new(a.outputs['Color'],mix.inputs[2]);m.node_tree.links.new(mix.outputs[0],p.inputs['Base Color'])
    M[role]=m;return m

def setup_materials():
    for role,c,r,met in [
      ('skin','#C78159',.54,0),('hair','#362019',.57,0),('hair_high','#493027',.59,0),
      ('lips','#AF5949',.62,0),('mouth','#381B23',.83,0),('tongue','#A55259',.65,0),('teeth','#F2E4CD',.33,0),
      ('top','#287E91',.85,0),('top_trim','#216776',.9,0),('lining','#194E60',.92,0),('tee','#DDD0B8',.87,0),
      ('bottom','#34333D',.83,0),('bottom_trim','#24242D',.87,0),('shoe','#51362B',.55,0),
      ('sole','#222027',.85,0),('lace','#AE936C',.8,0),('metal','#B3894E',.33,.75),
      ('pack','#49362D',.61,0),('pack_edge','#251E1C',.6,0),('stitch','#9D7750',.89,0),
      ('string','#B2A080',.85,0),('badge','#CBA953',.64,.15),('frames','#34282A',.4,.3),
      ('gadget','#28272D',.52,.15),('gadget_soft','#46414B',.9,0),('hair_tie','#C37955',.7,0)]:
        material(role,c,r,met,skin=role=='skin')
    # A repeatable woven normal map survives GLB export; its scale is set by mesh UVs.
    n=256; yy,xx=np.mgrid[0:n,0:n];h=.32*np.sin(xx*math.pi/8)*np.cos(yy*math.pi/8)+.12*np.sin((xx+yy)*math.pi/16)
    gy,gx=np.gradient(h);norm=np.stack((-gx*.45,-gy*.45,np.ones_like(h)),axis=-1);norm/=np.linalg.norm(norm,axis=-1)[...,None]
    rgba=np.concatenate([norm*.5+.5,np.ones((n,n,1))],axis=-1).astype(np.float32)
    im=bpy.data.images.new('T_Character_WovenNormal',n,n);im.colorspace_settings.name='Non-Color';im.pixels.foreach_set(rgba.ravel());im.pack()
    for role in ['top','top_trim','lining','bottom','bottom_trim','tee']:
        m=M[role];nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im
        normal=nt.nodes.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.12
        nt.links.new(tex.outputs['Color'],normal.inputs['Color']);nt.links.new(normal.outputs['Normal'],p.inputs['Normal'])

def mesh(name,verts,faces,role,uv=None):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(PREFIX+name,me);bpy.context.collection.objects.link(ob);me.materials.append(M[role])
    for p in me.polygons:p.use_smooth=True
    if uv:
        layer=me.uv_layers.new(name='UVMap')
        for loop in me.loops:layer.data[loop.index].uv=uv[loop.vertex_index]
    else:
        layer=me.uv_layers.new(name='UVMap')
        for loop in me.loops:
            co=me.vertices[loop.vertex_index].co;layer.data[loop.index].uv=(co.x*8,co.z*8)
    if role=='skin':complexion(ob)
    return ob

def complexion(ob):
    layer=ob.data.color_attributes.new(name='Complexion',type='FLOAT_COLOR',domain='POINT')
    for i,v in enumerate(ob.data.vertices):
        x,y,z=v.co;blush=math.exp(-((abs(x)-.066)/.04)**2-((z+ .04)/.04)**2) if z<.3 else 0
        layer.data[i].color=(1,.97-.14*blush,.94-.18*blush,1)

def smooth(ob,iterations=2,factor=.25):
    mod=ob.modifiers.new('Sculpt relaxation','SMOOTH');mod.factor=factor;mod.iterations=iterations
    bpy.context.view_layer.objects.active=ob;bpy.ops.object.modifier_apply(modifier=mod.name)
    return ob

def sphere(name,c,scale,role,segments=32,rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,radius=1,location=c)
    ob=bpy.context.object;ob.name=PREFIX+name;ob.scale=scale;ob.data.materials.append(M[role])
    for p in ob.data.polygons:p.use_smooth=True
    if role=='skin':
        layer=ob.data.color_attributes.new(name='Complexion',type='FLOAT_COLOR',domain='POINT')
        for v in layer.data:v.color=(1,.97,.94,1)
    return ob

def box(name,c,size,role,bevel=.01):
    bpy.ops.mesh.primitive_cube_add(size=1,location=c);o=bpy.context.object;o.name=PREFIX+name;o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(M[role])
    if bevel:
        b=o.modifiers.new('Rounded edges','BEVEL');b.width=bevel;b.segments=3
        bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=b.name)
        n=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');n.keep_sharp=True
        bpy.ops.object.modifier_apply(modifier=n.name)
    return o

def spline(points,steps=6):
    p=[Vector(v) for v in points];out=[]
    for i in range(len(p)-1):
        a=p[max(0,i-1)];b=p[i];c=p[i+1];d=p[min(i+2,len(p)-1)]
        for j in range(steps):
            t=j/steps
            out.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t))
    out.append(p[-1]);return out

def tube(name,points,radius,role,sides=8,steps=5,radii=None,flatten=1,groove=0,ref=(0,-1,0)):
    pts=spline(points,steps);verts=[];uv=[];n=len(pts);previous=None
    for i,p in enumerate(pts):
        t=i/(n-1);axis=(pts[min(i+1,n-1)]-pts[max(0,i-1)]).normalized();up=Vector(ref)
        if abs(axis.dot(up))>.95:up=Vector((1,0,0))
        a=axis.cross(up).normalized() if previous is None else (previous-axis*previous.dot(axis)).normalized()
        if a.length<.001:a=axis.cross(up).normalized()
        previous=a;b=axis.cross(a).normalized()
        r=radius if radii is None else float(np.interp(t,np.linspace(0,1,len(radii)),radii))
        for j in range(sides):
            theta=j*math.tau/sides;wave=1+groove*math.cos(theta*6+t*1.7)
            verts.append(tuple(p+r*wave*(a*math.cos(theta)+b*math.sin(theta)*flatten)));uv.append((j/sides*2,t*5))
    faces=[(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j) for i in range(n-1) for j in range(sides)]
    faces.extend([tuple(reversed(range(sides))),tuple((n-1)*sides+j for j in range(sides))])
    return mesh(name,verts,faces,role,uv)

def loft(name,stations,role,n=48,steps=5,fold=.0,phase=0):
    # Stations: centre xyz, half-width and half-depth. An explicit cloth envelope.
    arr=np.asarray(stations,float);verts=[];uv=[];rows=(len(stations)-1)*steps+1
    for i in range(rows):
        u=i/(rows-1);idx=u*(len(stations)-1);j=min(int(idx),len(stations)-2);t=idx-j
        a=arr[max(j-1,0)];b=arr[j];c=arr[j+1];d=arr[min(j+2,len(arr)-1)]
        values=.5*(2*b+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)
        x,y,z,rx,ry=values
        for k in range(n):
            theta=k*math.tau/n
            wrinkles=fold*(.55*math.sin(theta*7+u*7+phase)+.28*math.sin(theta*13-u*11))
            local=1+wrinkles*(.25+.75*math.sin(u*math.pi)**2)
            verts.append((x+rx*local*math.sin(theta),y-ry*local*math.cos(theta),z));uv.append((k/n*6,u*7))
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(rows-1) for j in range(n)]
    faces += [tuple(reversed(range(n))),tuple((rows-1)*n+j for j in range(n))]
    return mesh(name,verts,faces,role,uv)

def join_by_role(objects,category,option):
    groups={}
    for o in objects:
        if o.type!='MESH':continue
        key=o.data.materials[0].name
        groups.setdefault(key,[]).append(o)
    output=[]
    for role,items in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for o in items:o.select_set(True)
        bpy.context.view_layer.objects.active=items[0]
        if len(items)>1:bpy.ops.object.join()
        o=items[0]
        o.name=f'{category}:{option}:{role.split(":")[-1]}'
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);output.append(o)
    return output


def fuse(name,objects,voxel=.003):
    """Resolve intersecting cloth volumes to a single continuous sculpt surface."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.join();o=objects[0];o.name=name
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    o.data.remesh_voxel_size=voxel;o.data.remesh_voxel_adaptivity=0
    bpy.ops.object.voxel_remesh()
    smooth(o,5,.42)
    # Rebuild UVs for the woven material after volume fusion.
    uv=o.data.uv_layers.new(name='UVMap')
    for loop in o.data.loops:
        p=o.data.vertices[loop.vertex_index].co;uv.data[loop.index].uv=(p.x*8,p.z*8)
    for polygon in o.data.polygons:polygon.use_smooth=True
    return o
