"""Reference-led face surfaces, orbital lids, smiling mouths and layered hair."""
import bpy,math,random
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sdf
from sdf import v3,sd_ellipsoid as ell,sd_capsule as cap,smax
import sculpt_mesh as g

EYE_Z=1.62

def face_shape(female,key):
    # Landmarks are deliberately adjusted per design; they are not exact recovered anatomy.
    wide={'M1':1,'M2':1.04,'M3':1.06,'M4':.96,'M5':.98,'F1':1,'F2':.96,'F3':1.04,'F4':.97,'F5':1.04}[key]
    width=(.105 if female else .115)*wide;eyes=.045 if female else .049
    p=sdf.Part('Face')
    p.add(lambda P:ell(P,v3(0,.018,.035),(width,.105,.145)))
    p.add(lambda P:ell(P,v3(0,-.012,-.052),(.080*wide if female else .092*wide,.078,.089)),k=.022)
    for side in [-1,1]:
        p.add(lambda P,s=side:ell(P,v3(s*.059,-.047,-.030),(.044,.042,.042)),k=.032)
        p.add(lambda P,s=side:ell(P,v3(s*.058,-.052,.031),(.041,.031,.023)),k=.025)
    p.add(lambda P:ell(P,v3(0,-.024,-.112),(.054 if female else .067,.056,.034)),k=.022)
    p.add(lambda P:ell(P,v3(0,-.062,-.070),(.060,.044,.042)),k=.014)
    p.add(lambda P:cap(P,v3(0,.026,-.105),v3(0,.022,-.237),.048 if female else .056),k=.018)
    nr=.021 if female else .026
    p.add(lambda P:ell(P,v3(0,-.097,-.009),(.017,.027,.043)),k=.012)
    p.add(lambda P:ell(P,v3(0,-.125,-.032),(nr,.027,.023)),k=.010)
    for side in [-1,1]:
        p.add(lambda P,s=side:ell(P,v3(s*.022,-.112,-.041),(.013,.018,.013)),k=.008)
        p.cut(lambda P,s=side:ell(P,v3(s*.016,-.127,-.049),(.007,.008,.004)),k=.002)
        p.add(lambda P,s=side:ell(P,v3(s*(width+.002),.006,-.010),(.019,.019,.034)),k=.009)
        p.cut(lambda P,s=side:ell(P,v3(s*(width+.012),-.009,-.010),(.010,.009,.022)),k=.003)
        p.cut(lambda P,s=side:ell(P,v3(s*eyes,-.108,.005),(.027,.035,.014)),k=.004)
    mouthw=.042 if female else .047
    def opening(P):
        x=P[:,0]/mouthw
        top=-.075+.010*x*x;bottom=-.099+.034*x*x
        return smax(smax(ell(P,v3(0,-.105,-.085),(mouthw*1.08,.039,.039)),P[:,2]-top,.0015),bottom-P[:,2],.0015)
    p.cut(opening,k=.0012)
    return p,width,eyes,mouthw

def make_eye_texture(key,iris):
    n,m=256,256;u,v=np.meshgrid((np.arange(n)+.5)/n,(np.arange(m)+.5)/m)
    radial=np.sqrt((u-.5)**2+(v-.5)**2)*2
    angle=np.degrees(np.arcsin(np.clip(radial,0,1)));rho=np.clip(angle/26,0,1)
    azimuth=np.arctan2(v-.5,u-.5)
    rgb=np.ones((m,n,3))*np.asarray(g.linear('#ECE4D9'))
    fibers=.80+.15*np.sin(azimuth*47+rho*8)+.08*np.sin(azimuth*83-rho*6)
    col=np.asarray(g.linear(iris))*(.75+.8*np.sin(rho*math.pi))[...,None]*fibers[...,None]
    col*= (1-.6*np.clip((angle-22)/4,0,1))[...,None]
    rgb[angle<26]=col[angle<26];rgb[angle<10]=g.linear('#110C0C')
    im=bpy.data.images.new('T_Iris_'+key,n,m);im.pixels.foreach_set(np.concatenate([rgb,np.ones((m,n,1))],axis=-1).astype(np.float32).ravel());im.pack()
    mat=bpy.data.materials.new('eye:'+key);mat.use_nodes=True
    nt=mat.node_tree;p=nt.nodes.get('Principled BSDF');p.inputs['Roughness'].default_value=.12;p.inputs['IOR'].default_value=1.4
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im;nt.links.new(tex.outputs['Color'],p.inputs['Base Color'])
    return mat

def build_face(key,female=False,beard=False,iris='#73442C'):
    begin=set(bpy.data.objects);part,width,ex,mw=face_shape(female,key)
    verts,faces=sdf.mesh_part(part,(-.15,-.18,-.30),(.15,.15,.20),.0018)
    skin=g.mesh('Face',verts.tolist(),faces.tolist(),'skin');g.smooth(skin,2,.2)
    bv=BVHTree.FromPolygons([v.co for v in skin.data.vertices],[p.vertices[:] for p in skin.data.polygons])
    eye_mat=make_eye_texture(key,iris)
    radius=.026
    for side in [-1,1]:
        c=Vector((side*ex,-.065,.005))
        # Only the exposed almond of the globe is meshed. Lids cannot reveal an
        # entire protruding sphere below the orbital rim when viewed obliquely.
        ev=[];ef=[];eu=[]
        for r in range(14):
            t=(r+.002)/13.002
            for j in range(80):
                a=j*math.tau/80;dx=.023*t*math.cos(a);dz=(.014 if math.sin(a)>0 else .010)*t*math.sin(a)+side*dx*.04
                yy=-math.sqrt(max(.00001,radius*radius-dx*dx-dz*dz))
                ev.append(tuple(c+Vector((dx,yy,dz))))
                # Planar iris coordinates avoid polar UV derivatives selecting
                # a nearly white mip level when eyes occupy only a few pixels.
                eu.append((.5+dx/(radius*2),.5+dz/(radius*2)))
        for r in range(13):
            for j in range(80):ef.append((r*80+j,r*80+(j+1)%80,(r+1)*80+(j+1)%80,(r+1)*80+j))
        eye=g.mesh('EyeAperture',ev,[tuple(reversed(f)) for f in ef],'teeth',eu);eye.data.materials.clear();eye.data.materials.append(eye_mat)
        # The lid is the continuous sculpted socket edge. An overlapping annulus
        # creates a second orbital crease and visible corner intersections.
        upper=[]
        for j in range(25):
            a=j*math.pi/24;dx=.025*math.cos(a);dz=.014*math.sin(a)+side*dx*.04
            x=side*ex+dx;z=.005+dz
            hit=bv.ray_cast(Vector((x,-.4,z)),Vector((0,1,0)))[0]
            upper.append((x,(hit.y if hit else -.088)-.0005,z))
        g.tube('UpperLash',upper,.001,'hair',6,1,radii=[.0003,.0013,.0011,.0002])
        brow=[]
        for j in range(9):
            t=j/8;x=side*(.022+.061*t);z=.046+.014*math.sin(math.pi*t)-.012*t
            hit=bv.ray_cast(Vector((x,-.4,z)),Vector((0,1,0)))[0]
            brow.append((x,(hit.y if hit else -.085)-.003,z))
        g.tube('SculptedBrow',brow,.0045,'hair',10,3,radii=[.003,.0055,.0045,.0007],flatten=.6)
        # The internal ear ridge remains a soft skin fold, not a metal-looking ring.
        pts=[(side*(width+.014),-.013,-.028),(side*(width+.022),-.016,-.005),(side*(width+.012),-.013,.012)]
        g.tube('EarFold',pts,.003,'skin',8,6)
    g.sphere('MouthCavity',(0,-.056,-.084),(mw*.89,.035,.020),'mouth')
    g.sphere('Tongue',(0,-.090,-.095),(.025,.005,.004),'tongue')
    upper=[];lower=[]
    for j in range(21):
        x=-mw+2*mw*j/20;t=x/mw;y=-.106+.014*t*t
        upper.append((x,y,-.075+.010*t*t+.001))
        lower.append((x,y+.005,-.099+.034*t*t-.001))
    g.tube('UpperLip',upper,.0027,'lips',8,2,radii=[.0006,.0022,.0025,.0022,.0006],flatten=.65)
    g.tube('LowerLip',lower,.0035,'lips',10,2,radii=[.0005,.0032,.0040,.0032,.0005],flatten=.8)
    for i in range(8):
        x=(i-3.5)*.0085;t=x/mw
        ob=g.box('UpperTooth',(x,-.102+.014*t*t,-.080+.010*t*t),(.0084,.007,.009),'teeth',.0017)
        ob.rotation_euler.z=-x*4
    # A fitted facial-hair shell is cropped to the jaw; no extension down the neck.
    if beard:
        vv=[];ff=[];mapping={}
        for poly in skin.data.polygons:
            p=poly.center;x,y,z=p
            top=-.046+.033*(min(abs(x)/.105,1)**1.5)
            mouth=((x/(mw*1.13))**2+((z+.080)/.024)**2)<1
            if not (-.142<z<top and y<.018 and abs(x)<.110 and not mouth):continue
            if abs(x)<.034 and z>-.059:continue
            ids=[]
            for idx in poly.vertices:
                if idx not in mapping:
                    v=skin.data.vertices[idx];offset=.0012+.00008*math.sin(v.co.x*670+v.co.z*370)
                    mapping[idx]=len(vv);vv.append(tuple(v.co+v.normal*offset))
                ids.append(mapping[idx])
            ff.append(ids)
        beard_mesh=g.mesh('FittedBeard',vv,ff,'hair')
        # Relax only the trimmed boundary, then seat it back on the face.
        edges={};neighbours={}
        for polygon in ff:
            for a,b in zip(polygon,polygon[1:]+polygon[:1]):
                pair=tuple(sorted((a,b)));edges[pair]=edges.get(pair,0)+1
        for (a,b),count in edges.items():
            if count==1:neighbours.setdefault(a,[]).append(b);neighbours.setdefault(b,[]).append(a)
        for repeat in range(4):
            new={i:sum((beard_mesh.data.vertices[j].co for j in adjacent),Vector())/len(adjacent) for i,adjacent in neighbours.items()}
            for i,p in new.items():beard_mesh.data.vertices[i].co=beard_mesh.data.vertices[i].co.lerp(p,.5)
        for i in neighbours:
            p=beard_mesh.data.vertices[i].co;hit,normal,_,_=bv.find_nearest(p)
            if hit is not None:beard_mesh.data.vertices[i].co=hit+normal*.0013
        beard_mesh.data.update()
        for side in [-1,1]:
            g.tube('Moustache',[(side*.004,-.126,-.061),(side*.018,-.124,-.064),(side*.037,-.110,-.068)],.005,'hair',10,9,radii=[.003,.006,.001])
    for o in set(bpy.data.objects)-begin:o.location.z+=EYE_Z
    return list(set(bpy.data.objects)-begin)

def lock(name,pts,width,role='hair',seed=0):
    return g.tube(name,pts,width,role,20,9,radii=[width*.35,width,width*.82,width*.46,.0003],flatten=.40,groove=.018,ref=(0,-1,.3))

def scalp(female,style):
    v=[];f=[];N=256;R=96
    for i in range(R):
        for j in range(N):
            phi=j*math.tau/N;front=(1+math.cos(phi))/2
            limit=1.96-.65*front+.038*math.sin(phi*5)+.055*math.sin(phi*2)
            if style in ['crop','curly']:limit+=.08
            t=.015+(limit-.015)*i/(R-1)
            rx=.111 if female else .12
            flow=phi+1.8*t
            ripple=.00045*math.sin(flow*61)+.0016*math.cos(flow*17)+.0020*math.sin(flow*7)
            lift=(.022 if style=='quiff' else .008)*front*math.sin(t)**1.3
            v.append(((rx+ripple)*math.sin(t)*math.sin(phi),.020-(.111+ripple+lift*.35)*math.sin(t)*math.cos(phi),.036+(.151+ripple)*math.cos(t)+lift))
    for i in range(R-1):
        for j in range(N):f.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
    f.append(tuple(range(N)))
    return g.mesh('Scalp',v,[tuple(reversed(poly)) for poly in f],'hair')

def build_hair(style,female=False):
    begin=set(bpy.data.objects);rng=random.Random(73+len(style));scalp(female,style)
    if style in ['quiff','sidepart','waves','crop','bob']:
        for i in range(4 if style!='crop' else 2):
            pts=[(-.090+i*.009,-.019,.143+i*.005),(-.058+i*.012,-.063,.177+i*.004),
                 (.005+i*.013,-.092,.158+i*.003),(.059+i*.011,-.092,.112+i*.001),
                 (.095+i*.004,-.042,.060-i*.004)]
            lock('SweptLock',pts,.019-i*.0015,'hair')
        for side in [-1,1]:
            for i in range(14 if style in ['waves','bob'] else 0):
                a=i/13*1.85
                pts=[(side*.075,.035,.160),(side*.113,-.035+a*.02,.090),(side*.113,.010+a*.032,.025),(side*.075,.100,.004)]
                if style=='bob':pts=[(side*.075,-.015,.15),(side*.118,-.025,.06),(side*.128,.005,-.055),(side*.092,-.015,-.11)]
                elif style=='waves':pts=[(side*.072,.01,.17),(side*.12,-.027,.10),(side*.129,-.02,.03),(side*.10,.01,-.035)]
                shift=(i-6.5)*.007
                pts=[(x,y+shift,z-i*.0018) for x,y,z in pts]
                lock('SideLock',pts,.009+rng.random()*.003)
    elif style in ['curly','puff']:
        # Individual coiled groups with a broken silhouette, never an embossed cap.
        count=110 if style=='puff' else 96
        for i in range(count):
            phi=i*2.399963;theta=math.acos(1-(i+.5)/count*.87)
            rx=.119 if style=='curly' else .14
            c=Vector((rx*math.sin(theta)*math.sin(phi),.018-rx*math.sin(theta)*math.cos(phi),.055+.154*math.cos(theta)))
            normal=Vector((c.x,c.y-.018,c.z-.055)).normalized();a=normal.cross(Vector((0,0,1))).normalized()
            if a.length<.1:a=Vector((1,0,0))
            b=normal.cross(a);pts=[];rr=.007+rng.random()*.005
            for j in range(9):
                angle=j/8*math.pi*1.85;pts.append(c+rr*(a*math.cos(angle)+b*math.sin(angle))+normal*(.009*math.sin(j/8*math.pi)))
            g.tube('Curl',pts,.008+rng.random()*.002,'hair_high' if i%9==0 else 'hair',12,3,radii=[.005,.009,.008,.003],flatten=.9)
    else:
        # Bun, ponytail and long waves share an explicitly swept crown.
        for i in range(3):
            pts=[(-.077+i*.012,-.036,.136+i*.005),(-.032+i*.015,-.084,.148+i*.010),
                 (.029+i*.015,-.097,.128+i*.007),(.082+i*.008,-.070,.066+i*.004),(.102,-.028,.022)]
            lock('CrownSweep',pts,.014-i*.002,'hair')
        if style=='bun':
            g.sphere('BunCore',(.014,.113,.152),(.064,.058,.062),'hair')
            for i in range(13):
                theta=i*math.tau/13;pts=[]
                for j in range(9):
                    a=j/8*math.pi*1.7
                    pts.append((.014+.065*math.cos(a)*math.cos(theta),.113+.059*math.sin(a),.152+.064*math.cos(a)*math.sin(theta)))
                lock('BunLoop',pts,.014,'hair_high' if i%5==0 else 'hair')
        elif style=='ponytail':
            for i in range(14):
                d=(i-6.5)*.004
                pts=[(d,.111,.155),(d+.022,.18,.14),(d+.04,.205,.035),(d+.012,.22,-.06),(d-.024,.20,-.12)]
                lock('PonytailLock',pts,.016,'hair_high' if i%5==0 else 'hair')
            pts=[(.035*math.cos(i*math.tau/32),.114,.153+.034*math.sin(i*math.tau/32)) for i in range(33)]
            g.tube('PonyTie',pts,.005,'hair_tie',8,1)
        elif style=='long':
            for side in [-1,1]:
                for i in range(15):
                    d=i*.006
                    pts=[(side*.085,.01+d,.14),(side*.13,.02+d,.015),(side*.126,.04+d,-.10),(side*.15,.035+d,-.22),(side*.12,.02+d,-.28)]
                    lock('LongWave',pts,.018,'hair_high' if i%5==0 else 'hair')
        for side in [-1,1]:
            lock('TempleFlyaway',[(side*.087,-.058,.102),(side*.104,-.073,.045),(side*.096,-.061,-.018),(side*.108,-.043,-.042)],.006)
    # Fine strands follow the same large-scale flow without obscuring the silhouette.
    for o in set(bpy.data.objects)-begin:o.location.z+=EYE_Z
    return list(set(bpy.data.objects)-begin)
