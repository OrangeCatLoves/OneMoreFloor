"""Continuous reference-character surfaces, authored in metres, face -Y, Z up.

Round 3 replaces the earlier overlapping primitive face with a shaped facial
surface. Its profile, facial planes, apertures and expression share landmarks.
"""
import math
import bpy
import numpy as np
from mathutils import Vector
import sculpt_mesh as g
from sculpt_faces import make_eye_texture

PROFILE=np.array([
 [-.123,.002,.035,.015],[-.116,.035,.085,.038],[-.101,.059,.108,.061],
 [-.075,.078,.113,.079],[-.035,.101,.112,.090],[.008,.108,.113,.100],
 [.050,.107,.112,.106],[.089,.097,.100,.098],[.117,.074,.080,.075],
 [.138,.032,.036,.033],[.145,.001,.002,.002]])

def profile(z):
    i=int(np.clip(np.searchsorted(PROFILE[:,0],z)-1,0,len(PROFILE)-2))
    a,b=PROFILE[i],PROFILE[i+1];h=b[0]-a[0];t=np.clip((z-a[0])/h,0,1)
    left=PROFILE[max(0,i-1)];right=PROFILE[min(len(PROFILE)-1,i+2)]
    da=(b[1:]-left[1:])/(b[0]-left[0]);db=(right[1:]-a[1:])/(right[0]-a[0])
    return (2*t**3-3*t*t+1)*a[1:]+(t**3-2*t*t+t)*h*da+(-2*t**3+3*t*t)*b[1:]+(t**3-t*t)*h*db

def gaussian(x,z,cx,cz,sx,sz):return math.exp(-.5*((x-cx)/sx)**2-.5*((z-cz)/sz)**2)

def facial_depth(x,z):
    f=.016*gaussian(x,z,0,.004,.012,.028)
    f+=.036*gaussian(x,z,0,-.025,.018,.014)
    f+=.007*gaussian(x,z,0,-.061,.046,.019)
    f+=.007*gaussian(x,z,0,-.105,.032,.012)
    for s in [-1,1]:
        f+=.009*gaussian(x,z,s*.019,-.033,.008,.008)
        f+=.014*gaussian(x,z,s*.064,-.018,.023,.021)
        f-=.006*gaussian(x,z,s*.048,.005,.027,.015)
        f+=.003*gaussian(x,z,s*.047,.032,.027,.012)
        f-=.0018*gaussian(x,z,s*(.027+max(0,-z-.04)*.7),-.059,.003,.018)
    return f

def front_y(x,z):
    w,df,db=profile(z);q=max(.001,1-(x/max(.001,w))**2)
    return .024-df*q**.275-facial_depth(x,z)*q**3

def surface_mesh():
    n=192;rows=170;v=[];f=[]
    for i in range(rows):
        z=PROFILE[0,0]+(PROFILE[-1,0]-PROFILE[0,0])*i/(rows-1)
        w,df,db=profile(z)
        for j in range(n):
            a=j*math.tau/n;c=math.cos(a);x=w*math.sin(a)
            y=.024-df*max(0,c)**.55-facial_depth(x,z)*max(0,c)**6 if c>=0 else .024-db*c
            v.append((x,y,z))
    for i in range(rows-1):
        for j in range(n):f.append((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j))
    f.extend([tuple(reversed(range(n))),tuple((rows-1)*n+j for j in range(n))])
    face=g.mesh('SK_Hero_Face',v,f,'skin')
    colors=face.data.color_attributes['Complexion']
    for i,vertex in enumerate(face.data.vertices):
        x,y,z=vertex.co;cheek=gaussian(abs(x),z,.062,-.026,.021,.019)*max(0,min(1,-y/.05))
        nose=gaussian(x,z,0,-.027,.022,.018)
        colors.data[i].color=(1,.98-.24*cheek-.09*nose,.95-.24*cheek-.08*nose,1)
    return face

def aperture(name,outline):
    n=len(outline);v=[(x,y,z) for y in [-.28,-.035] for x,z in outline]
    f=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    f += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    o=g.mesh(name,v,f,'mouth')
    # Recalculate the cutter as an outward closed volume before Boolean use.
    import bmesh
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free()
    return o

def cut(ob,cutter):
    mod=ob.modifiers.new('Anatomical opening','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
    bpy.context.view_layer.objects.active=ob;bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)

def eye_outline(side,ex=.047,expand=0):
    points=[]
    for j in range(96):
        a=j*math.tau/96;dx=(.0255+expand)*math.cos(a);dz=((.016 if math.sin(a)>0 else .0105)+expand)*math.sin(a)
        points.append((side*ex+dx,.003+dz+side*dx*.065))
    return points

def eyes(face,key):
    mat=make_eye_texture(key,'#72442A');ex=.047;radius=.028
    for side in [-1,1]:
        outline=eye_outline(side);cut(face,aperture('EyeOpening',eye_outline(side,expand=.004)))
        ev=[];ef=[];uv=[];n=96
        for ring in range(17):
            r=(ring+.001)/16.001
            for xx,zz in outline:
                x=side*ex+(xx-side*ex)*r;z=.003+(zz-.003)*r
                ev.append((x,front_y(x,z)-.0008-.004*(1-r*r),z))
                uv.append((.5+(x-side*ex+.005)/(radius*2),.5+(z-.003)/(radius*2)-.105))
        for ring in range(16):
            for j in range(n):ef.append((ring*n+j,(ring+1)*n+j,(ring+1)*n+(j+1)%n,ring*n+(j+1)%n))
        eye=g.mesh('SK_Hero_Eye',ev,ef,'teeth',uv);eye.data.materials.clear();eye.data.materials.append(mat)
        upper=[];lower=[]
        for j in range(33):
            a=j*math.pi/32;dx=.0255*math.cos(a);x=side*ex+dx
            z=.003+.016*math.sin(a)+side*dx*.065
            upper.append((x,front_y(x,z)-.0008,z))
            z=.003-.0105*math.sin(a)+side*dx*.065
            lower.append((x,front_y(x,z)-.0005,z))
        lv=[];lf=[];outer=eye_outline(side,expand=.009)
        for row in range(9):
            t=row/8
            for j,((x,z),(xx,zz)) in enumerate(zip(outline,outer)):
                px=x*(1-t)+xx*t;pz=z*(1-t)+zz*t
                lv.append((px,front_y(px,pz)-.00025-.0014*math.sin(math.pi*(.2+.8*t)),pz))
        for row in range(8):
            for j in range(96):lf.append((row*96+j,(row+1)*96+j,(row+1)*96+(j+1)%96,row*96+(j+1)%96))
        lid=g.mesh('SculptedEyelid',lv,lf,'skin');normals=[]
        for i,v in enumerate(lid.data.vertices):
            t=(i//96)/8;x,y,z=v.co;eps=.0001
            skin_normal=Vector(((front_y(x+eps,z)-front_y(x-eps,z))/(2*eps),-1,(front_y(x,z+eps)-front_y(x,z-eps))/(2*eps))).normalized()
            normals.append(tuple(v.normal.lerp(skin_normal,max(0,(t-.50)*2)).normalized()))
        lid.data.normals_split_custom_set_from_vertices(normals)
        g.tube('Lash',[(x,y-.0009,z+.0001) for x,y,z in upper],.00038,'hair',8,2,radii=[.00008,.0003,.00055,.0003,.00008])
        brow=[]
        for j in range(13):
            t=j/12;x=side*(.022+.062*t);z=.031+.008*math.sin(math.pi*t)-.009*t
            brow.append((x,front_y(x,z)-.0015,z))
        g.tube('ShapedBrow',brow,.0032,'hair',12,3,radii=[.0012,.0035,.0025,.0001],flatten=.45)

def mouth(face):
    width=.0435;outline=[]
    for j in range(96):
        a=j*math.tau/96;x=width*math.cos(a);q=x/width
        z=-.060+.006*q*q if math.sin(a)>=0 else -.085+.031*q*q
        outline.append((x,z))
    cut(face,aperture('SmileOpening',outline))
    mv=[];mf=[];n=len(outline)
    for ring in range(13):
        r=(ring+.001)/12.001
        for xx,zz in outline:
            x=xx*r;z=-.071+(zz+.071)*r
            mv.append((x,front_y(x,z)+.003+.018*(1-r),z))
    for ring in range(12):
        for j in range(n):mf.append((ring*n+j,(ring+1)*n+j,(ring+1)*n+(j+1)%n,ring*n+(j+1)%n))
    g.mesh('MouthInterior',mv,mf,'mouth')
    g.sphere('Tongue',(0,front_y(0,-.081)+.005,-.081),(.022,.003,.002),'tongue',40,24)
    upper=[];lower=[]
    for j in range(33):
        x=-width+2*width*j/32;q=x/width
        zu=-.060+.006*q*q;zl=-.085+.031*q*q
        upper.append((x,front_y(x,zu)-.0010,zu))
        lower.append((x,front_y(x,zl)-.0008,zl))
    for upperlip,line in [(True,upper),(False,lower)]:
        v=[];f=[]
        for row in range(7):
            t=row/6
            for j,(x,y,z) in enumerate(line):
                taper=math.sin(math.pi*j/(len(line)-1))**.5
                zz=z+(1 if upperlip else -1)*(.003 if upperlip else .004)*t*taper
                yy=front_y(x,zz)-.00015-(.0013 if upperlip else .0020)*math.sin(math.pi*(.2+.8*t))*taper
                v.append((x,yy,zz))
        for row in range(6):
            for j in range(len(line)-1):
                k=row*len(line)+j;f.append((k,k+1,k+1+len(line),k+len(line)))
        if upperlip:f=[tuple(reversed(p)) for p in f]
        g.mesh('UpperLip' if upperlip else 'LowerLip',v,f,'lips')
    for i in range(10):
        x=(i-4.5)*.0070;q=x/width;z=-.064+.006*q*q
        y=front_y(x,z)+.004
        edge=i in [0,9]
        tooth=g.box('UpperTooth',(x,y,z),(.0058 if edge else .00705,.007,.0065 if edge else .008),'teeth',.0007)
        tooth.rotation_euler.z=-x*4

def ear(side):
    begin=set(bpy.data.objects)
    g.sphere('Ear',(side*.108,.016,-.017),(.019,.012,.028),'skin',48,32)
    g.sphere('EarConcha',(side*.114,.004,-.017),(.009,.003,.017),'lips',32,24)
    pts=[(side*.116,.000,-.035),(side*.124,-.001,-.014),(side*.115,.001,.005),(side*.108,-.001,-.003)]
    g.tube('Helix',pts,.0028,'skin',10,8,radii=[.0018,.003,.0026,.0015])
    g.sphere('Tragus',(side*.106,-.002,-.019),(.005,.004,.006),'skin',24,16)
    return list(set(bpy.data.objects)-begin)

def build_head(key='F1'):
    start=set(bpy.data.objects);face=surface_mesh();eyes(face,key);mouth(face)
    for side in [-1,1]:
        ear(side)
        x=side*.014;z=-.039;y=front_y(x,z)
        hole=g.sphere('NostrilCut',(x,y,z),(.004,.004,.002),'skin',32,20)
        bpy.context.view_layer.objects.active=hole;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);cut(face,hole)
        g.sphere('NostrilInterior',(x,y+.003,z),(.0035,.001,.0016),'mouth',24,16)
    # Neck roots under the jaw, set back from the face and visible above the hood.
    g.loft('Neck',[(0,.033,-.225,.043,.044),(0,.027,-.16,.039,.041),(0,.030,-.10,.046,.044)],'skin',64,8)
    objects=list(set(bpy.data.objects)-start)
    for ob in objects:
        if ob.type!='MESH' or ob.data.materials[0]!=g.M['skin']:continue
        colors=ob.data.color_attributes.get('Complexion')
        if not colors:continue
        for i,vertex in enumerate(ob.data.vertices):
            x,y,z=ob.matrix_world@vertex.co;cheek=gaussian(abs(x),z,.062,-.026,.024,.021)*max(0,min(1,-y/.05));nose=gaussian(x,z,0,-.027,.022,.018)
            colors.data[i].color=(1,.98-.24*cheek-.09*nose,.95-.24*cheek-.08*nose,1)
    return objects

def hair_lock(name,points,width,depth=.008):
    pts=g.spline(points,10);v=[];f=[];uv=[];sides=24
    for i,p in enumerate(pts):
        t=i/(len(pts)-1);tangent=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        normal=Vector((p.x/.115**2,(p.y-.025)/.115**2,(p.z-.025)/.145**2)).normalized()
        axis=tangent.cross(normal).normalized();normal=axis.cross(tangent).normalized()
        shape=max(.009,math.sin(math.pi*t)**.55)
        for j in range(sides):
            a=j*math.tau/sides;groove=1+.035*math.cos(a*8+.3*math.sin(t*4))
            v.append(tuple(p+axis*(width*shape*math.cos(a))+normal*(depth*shape*math.sin(a)*groove)))
            uv.append((j/sides,t))
    for i in range(len(pts)-1):
        for j in range(sides):f.append((i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j))
    f.extend([tuple(reversed(range(sides))),tuple((len(pts)-1)*sides+j for j in range(sides))])
    return g.mesh(name,v,[tuple(reversed(poly)) for poly in f],'hair',uv)

def hair_finish():
    # Fine longitudinal fibre normal, shared by scalp, locks and the bun.
    n=512;yy,xx=np.mgrid[0:n,0:n];u=xx/n;v=yy/n
    waves=.012*np.sin(math.tau*(u*92+.10*np.sin(v*8)))+.007*np.sin(math.tau*(u*173+v*.2))
    gy,gx=np.gradient(waves);normal=np.stack((-gx*20,-gy*20,np.ones_like(u)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1)[...,None]
    rgba=np.concatenate([normal*.5+.5,np.ones((n,n,1))],axis=-1).astype(np.float32)
    im=bpy.data.images.new('T_Hero_HairFlow',n,n);im.colorspace_settings.name='Non-Color';im.pixels.foreach_set(rgba.ravel());im.pack()
    mat=g.M['hair'];nt=mat.node_tree;p=nt.nodes.get('Principled BSDF');p.inputs['Roughness'].default_value=.43
    p.inputs['Anisotropic'].default_value=.35
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im
    nm=nt.nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.6
    nt.links.new(tex.outputs['Color'],nm.inputs['Color']);nt.links.new(nm.outputs['Normal'],p.inputs['Normal'])

def scalp(theta,phi,offset=0):
    wave=.00022*math.sin(phi*55+theta*18)+.00010*math.sin(phi*103-theta*12)
    r=offset+wave
    c=math.cos(phi)
    y=.026-(.132+r)*math.sin(theta)*(math.copysign(abs(c)**.55,c) if c>0 else c)
    return Vector(((.121+r)*math.sin(theta)*math.sin(phi),y,.023+(.147+r)*math.cos(theta)))

def hairline(phi):return 1.80-.53*math.cos(phi)-.13*math.cos(2*phi)+.035*math.sin(phi*3)

def bun_hair():
    start=set(bpy.data.objects);hair_finish();v=[];f=[];uv=[];n=192;rows=85
    for i in range(rows):
        t=i/(rows-1)
        for j in range(n):
            phi=j*math.tau/n;theta=.002+t*hairline(phi)
            v.append(tuple(scalp(theta,phi)));uv.append((j/n+theta*.06,t))
    for i in range(rows-1):
        for j in range(n):f.append((i*n+j,(i+1)*n+j,(i+1)*n+(j+1)%n,i*n+(j+1)%n))
    f.append(tuple(range(n)));g.mesh('SweptCrown',v,f,'hair',uv)
    for side,count in [(1,7),(-1,6)]:
        for i in range(count):
            if side==1:
                angles=[(.68+i*.065,-.20-i*.035),(.66+i*.07,.47),(1.03+i*.072,1.12),(1.40+i*.025,1.95),(.90,2.90)]
            else:
                angles=[(.69+i*.063,-.24-i*.04),(.94+i*.065,-.67),(1.39+i*.05,-1.25),(1.45+i*.02,-2.04),(.90,-2.9)]
            pts=[scalp(th,ph,.001) for th,ph in angles]
            hair_lock('SweptLock',pts,.019,.005)
    g.sphere('BunCore',(.006,.116,.132),(.052,.046,.048),'hair',48,32)
    for i in range(9):
        a=i*math.tau/9+.17*math.sin(i*1.8);pts=[]
        for j in range(11):
            b=-1.35+j*.30;aa=a+b*(.45+.15*math.sin(i));bulge=1+.10*math.sin(i*2.4+b)
            pts.append((.006+.052*bulge*math.cos(b)*math.cos(aa),.116+.047*math.sin(b),.132+.048*bulge*math.cos(b)*math.sin(aa)))
        hair_lock('BunFold',pts,.010+.002*math.sin(i),.005)
    tie=[(.006+.036*math.cos(a),.097,.119+.038*math.sin(a)) for a in np.linspace(0,math.tau,65)]
    g.tube('BunTie',tie,.0035,'badge',12,2)
    hair_lock('FaceFramingLock',[(-.025,-.097,.128),(-.070,-.101,.090),(-.091,-.089,.037),(-.084,-.076,-.005),(-.100,-.064,-.045),(-.102,-.042,-.065)],.006,.003)
    hair_lock('FaceFramingWisp',[(.058,-.091,.108),(.089,-.088,.051),(.093,-.070,.005),(.106,-.052,-.025),(.104,-.039,-.054)],.004,.002)
    return list(set(bpy.data.objects)-start)
