"""Continuous sewn garment surfaces and relaxed anatomy for the hero study."""
import math,bpy,bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sculpt_mesh as g
from sculpt_wardrobe import stitched_path,circle,shoes,backpack

def finish_surface(ob):
    bm=bmesh.new();bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00002)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(ob.data);bm.free();ob.data.update()
    return ob

def trousers():
    verts=[];faces=[];uv=[];n=48;rows=16
    # Four garment panels share their centre and side seams. The lower edge of
    # each hip panel becomes one half of a leg, with no intersecting seat cap.
    for side in [-1,1]:
        for front in [-1,1]:
            start=len(verts)
            for row in range(rows):
                t=row/(rows-1);blend=t**4
                for j in range(n+1):
                    u=j/n;a=-math.pi/2+math.pi*u
                    hipwidth=.151+.023*math.sin(math.pi*t*.8)
                    hipdepth=.097+.016*math.sin(math.pi*t*.8)
                    hx=side*hipwidth*u;hy=front*hipdepth*math.sqrt(max(0,1-u*u))
                    lx=side*(.087+.087*math.sin(a));ly=front*.096*math.cos(a)
                    x=hx*(1-blend)+lx*blend;y=hy*(1-blend)+ly*blend+.006
                    z=1.015*(1-t)+(.765+.060*(1-u)**3)*t
                    verts.append((x,y,z));uv.append((u*2,z*7))
            for row in range(rows-1):
                for j in range(n):
                    k=start+row*(n+1)+j;faces.append((k,k+1,k+n+2,k+n+1))
            start=len(verts);legrows=110
            for row in range(legrows):
                t=row/(legrows-1)
                for j in range(n+1):
                    u=j/n;a=-math.pi/2+math.pi*u
                    z=(.765+.060*(1-u)**3)*(1-t)+.155*t
                    rx=float(np.interp(z,[.155,.21,.30,.48,.60,.765],[.067,.073,.068,.077,.084,.087]))
                    ry=float(np.interp(z,[.155,.21,.30,.48,.60,.765],[.072,.078,.072,.082,.093,.096]))
                    # Fold ridges are part of the surface, tapering into cloth.
                    fold=0
                    for h,slope,amp,spread in [(.19,.025,.006,.009),(.232,-.030,.004,.012),(.278,.025,.003,.017),(.49,-.035,.004,.014),(.535,.025,.004,.016)]:
                        d=z-h-slope*math.sin(a)-side*.004
                        fold+=amp*(math.exp(-(d/spread)**2)-.40*math.exp(-((d+.015)/(spread*1.2))**2))
                    fold*=math.cos(a)**2*(1-t**18)
                    fold+=.002*math.sin(7*a+side)*math.sin(math.pi*t)**2
                    cx=side*(.087+.011*math.sin(math.pi*t));cy=.006-.015*math.sin(math.pi*t*1.3)
                    verts.append((cx+(rx+fold)*side*math.sin(a),cy+(ry+fold)*front*math.cos(a),z));uv.append((u*2,z*7))
            for row in range(legrows-1):
                for j in range(n):
                    k=start+row*(n+1)+j;faces.append((k,k+1,k+n+2,k+n+1))
    ob=finish_surface(g.mesh('SK_Hero_CargoTrousers',verts,faces,'bottom',uv))
    for side in [-1,1]:
        # Cargo gusset and flap are placed on the outer thigh, above the knee.
        g.box('CargoGusset',(side*.177,.004,.681),(.024,.115,.142),'bottom',.012)
        g.box('CargoFlap',(side*.190,.000,.749),(.012,.118,.040),'bottom_trim',.008)
        for y in [-.032,.032]:g.sphere('CargoSnap',(side*.197,y,.744),(.0018,.003,.003),'metal',16,10)
        g.tube('CargoBoxPleat',[(side*.190,.002,.622),(side*.190,.002,.728)],.0013,'bottom_trim',6,3)
    return ob

def hoodie():
    torso=g.loft('Torso',[(0,.008,.976,.161,.107),(0,.008,1.02,.168,.117),(0,.007,1.13,.162,.117),
                         (0,.006,1.25,.177,.117),(0,.009,1.36,.192,.112),(0,.014,1.410,.172,.094),
                         (0,.025,1.454,.066,.054)],'top',80,8)
    parts=[torso]
    for side in [-1,1]:
        pts=[(side*.090,.012,1.354),(side*.199,.012,1.332),(side*.255,.004,1.24),(side*.275,-.008,1.15),(side*.270,-.060,1.012)]
        sleeve=g.tube('RelaxedSleeve',pts,.07,'top',48,14,radii=[.080,.078,.068,.061,.044],ref=(0,1,0));parts.append(sleeve)
    torso=g.fuse('SK_Hero_Hoodie',parts,.0025)
    # Physically located creases: diagonal compression at each bent elbow,
    # gathers above cuffs, and short drape folds above the elastic waistband.
    for v in torso.data.vertices:
        x,y,z=v.co
        if abs(x)>.20 and 1.025<z<1.29:
            fold=0
            for h,slope,amp in [(1.06,.20,.004),(1.095,-.35,.0045),(1.16,.30,.0045),(1.205,-.20,.003)]:
                d=z-h-slope*(abs(x)-.265)
                fold+=amp*(math.exp(-(d/.012)**2)-.45*math.exp(-((d+.016)/.015)**2))
            centre=Vector((math.copysign(.268,x),-.026,z));rad=Vector((x-centre.x,y-centre.y,0)).normalized()
            v.co+=rad*fold
        elif z<1.13:
            angle=math.atan2(x,y-.008);amount=.0035*math.sin(angle*9+z*20)*math.exp(-((z-1.035)/.055)**2)*max(0,min(1,(z-1.01)/.035))
            v.co+=Vector((x,y-.008,0)).normalized()*amount
    torso.data.update();torso.data.materials.append(g.M['tee'])
    for p in torso.data.polygons:
        x,y,z=p.center
        if (y<0 and z>1.395+abs(x)*.95) or z>1.447:p.material_index=1
    bv=BVHTree.FromPolygons([v.co for v in torso.data.vertices],[p.vertices[:] for p in torso.data.polygons])
    def front(x,z,lift=.001):
        hit=bv.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)))[0]
        return (x,hit.y-lift if hit else -.1,z)
    g.loft('ElasticHem',[(0,.008,.969,.158,.107),(0,.008,.986,.163,.113),(0,.008,1.016,.170,.119)],'top_trim',80,4)
    for side in [-1,1]:
        g.tube('ElasticCuff',[(side*.270,-.057,1.033),(side*.269,-.066,.996),(side*.268,-.068,.987)],.042,'top_trim',40,4,radii=[.046,.041,.039],ref=(0,1,0))
        opening=[front(side*(.078+.068*t),1.055+.077*t,.002) for t in np.linspace(0,1,19)]
        g.tube('PocketWelt',opening,.0025,'top_trim',10,2)
        stitched_path('PocketStitch',[(x,y-.0008,z-.004) for x,y,z in opening],spacing=.004)
        g.tube('ChestWelt',[front(side*x,1.31,.002) for x in [.046,.067,.089]],.0016,'top_trim',8,3)
        g.box('ChestFastener',front(side*.068,1.305,.003),(.011,.002,.004),'metal',.0008)
        edge=[front(side*.062*t,1.395+.060*t,.002) for t in np.linspace(0,1,16)]
        g.tube('OpenZipFacing',edge,.0035,'top_trim',10,3)
        cordstart=front(side*.071,1.405,.006)
        g.sphere('CordEyelet',cordstart,(.0035,.0015,.0035),'metal',20,12)
        g.tube('DrawCord',[cordstart,front(side*.065,1.34,.007),front(side*.052,1.26,.006)],.0018,'string',10,9)
        x,y,z=front(side*.052,1.26,.006);g.tube('Aglet',[(x,y,z),(x,y,z-.013)],.0022,'metal',8,2)
    zippts=[front(0,z,.002) for z in np.linspace(.986,1.395,24)]
    g.tube('ZipperTape',zippts,.0041,'top_trim',10,2,flatten=.5)
    for i,z in enumerate(np.linspace(.990,1.39,91)):
        x,y,z=front((1 if i%2 else -1)*.0015,float(z),.004);g.box('ZipTooth',(x,y,z),(.0023,.0018,.0017),'metal',.0004)
    x,y,z=front(0,1.391,.006);g.box('Slider',(x,y,z),(.008,.005,.013),'metal',.0015)
    g.tube('PullTab',[(0,y-.003,z),(0,y-.007,z-.019),(0,y-.001,z-.019),(0,y-.001,z)],.0012,'metal',8,3)
    if 'patch' not in g.M:g.material('patch','#8A557C',.85)
    for side in [-1,1]:
        hit=bv.ray_cast(Vector((side*.6,.004,1.31)),Vector((-side,0,0)))[0]
        if hit:
            v=[];f=[];pts=[]
            for row in range(9):
                r=(row+.001)/8.001
                for j in range(64):
                    a=j*math.tau/64;y=.004+.021*r*math.cos(a);z=1.31+.024*r*math.sin(a)
                    surface=bv.ray_cast(Vector((side*.6,y,z)),Vector((-side,0,0)))[0]
                    v.append((surface.x+side*.0012,y,z))
            for row in range(8):
                for j in range(64):f.append((row*64+j,(row+1)*64+j,(row+1)*64+(j+1)%64,row*64+(j+1)%64))
            patch=g.mesh('FittedSleevePatch',v,f,'patch');finish_surface(patch)
            for x,y,z in v[-64:]:pts.append((x+side*.0005,y,z))
            pts.append(pts[0])
            g.tube('PatchBinding',pts,.001,'badge',8,1)
    hood();return torso

def hood():
    n=100;rows=24;v=[];f=[];uv=[]
    for row in range(rows):
        t=row/(rows-1)
        for j in range(n):
            end=2.58-.42*t;phi=-end+2*end*j/(n-1);c=math.cos(phi)
            rx=.104*(1-t)+.122*t+.012*math.sin(math.pi*t);ry=.101*(1-t)+.140*t+.016*math.sin(math.pi*t)
            x=rx*math.sin(phi);y=.023+ry*c
            z=(1.475+.014*c-.040*max(0,-c))*(1-t)+(1.386-.028*c)*t
            z+=.006*math.sin(phi*6+1)*math.sin(math.pi*t)
            v.append((x,y,z));uv.append((j/n*5,t*3))
    for r in range(rows-1):
        for j in range(n-1):
            k=r*n+j;f.append((k,k+1,k+n+1,k+n))
    outer=g.mesh('FoldedHood',v,f,'top',uv)
    sol=outer.modifiers.new('Fabric thickness','SOLIDIFY');sol.thickness=.006;sol.offset=0
    bpy.context.view_layer.objects.active=outer;bpy.ops.object.modifier_apply(modifier=sol.name)
    inner=[(x*.986,.023+(y-.023)*.986,z-.002) for x,y,z in v[:n*12]]
    g.mesh('VisibleHoodLining',inner,[p for p in f if max(p)<len(inner)],'lining',uv[:len(inner)])
    g.tube('HoodBoundEdge',v[:n],.004,'top_trim',12,1)

def hands():
    for side in [-1,1]:
        x=side*.267;y=-.070;z=.982;parts=[]
        parts.append(g.sphere('Palm',(x,y,z-.035),(.032,.023,.050),'skin',40,28))
        for i in range(4):
            fx=x+side*(i-1.5)*.015;length=[.064,.075,.071,.055][i]
            pts=[(fx,y,z-.064),(fx+side*.001,y-.007,z-.081),(fx+side*.002,y-.023,z-.061-length*.72),(fx,y-.028,z-.061-length)]
            parts.append(g.tube('Finger',pts,.008,'skin',16,6,radii=[.009,.0085,.007,.0058]))
            tip=pts[-1];g.sphere('NaturalNail',(tip[0],tip[1]-.0048,tip[2]+.005),(.004,.0012,.0055),'lips',20,12)
        parts.append(g.tube('Thumb',[(x-side*.022,y-.003,z-.025),(x-side*.038,y-.025,z-.045),(x-side*.036,y-.040,z-.070)],.011,'skin',16,8,radii=[.014,.011,.008]))
        palm=g.fuse('RelaxedHand',parts,.0013);g.complexion(palm)

def build():
    trousers();garment=hoodie();hands();shoes('Boots');backpack(True)
    # Rounded pack silhouette, retaining its separately modelled straps/hardware.
    ob=bpy.data.objects.get('PackBody')
    if ob:bpy.data.objects.remove(ob,do_unlink=True)
    g.loft('SoftPackBody',[(0,.170,1.072,.067,.032),(0,.171,1.10,.109,.055),(0,.170,1.18,.130,.067),(0,.164,1.29,.126,.066),(0,.160,1.35,.105,.050),(0,.157,1.38,.050,.024)],'pack',72,8)
    for ob in list(bpy.data.objects):
        if any(ob.name.startswith(n) for n in ['ShoulderStrap','StrapTopstitch','StrapAdjuster','AdjusterPin']):bpy.data.objects.remove(ob,do_unlink=True)
    bv=BVHTree.FromPolygons([v.co for v in garment.data.vertices],[p.vertices[:] for p in garment.data.polygons])
    for side in [-1,1]:
        points=[(side*.091,.19,1.349)]
        for x,y in [(side*.115,.075),(side*.132,.012),(side*.14,-.042)]:
            hit=bv.ray_cast(Vector((x,y,2)),Vector((0,0,-1)))[0];points.append((x,y,hit.z+.006))
        for x,z in [(side*.137,1.33),(side*.138,1.22),(side*.14,1.105)]:
            hit=bv.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)))[0];points.append((x,hit.y-.006,z))
        points.append((side*.11,.15,1.088))
        g.tube('FittedShoulderStrap',points,.017,'pack',16,10,flatten=.20,ref=(0,1,0))
        g.tube('StrapStitch',[(x,y-.0035,z) for x,y,z in points],.00065,'stitch',6,8)
        x=side*.138;z=1.28;hit=bv.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)))[0];y=hit.y-.011
        frame=[(x-.01,y,z-.013),(x+.01,y,z-.013),(x+.01,y,z+.013),(x-.01,y,z+.013),(x-.01,y,z-.013)]
        g.tube('StrapAdjuster',frame,.0017,'metal',8,2);g.tube('AdjusterPin',[(x-.01,y-.001,z),(x+.01,y-.001,z)],.0013,'metal',8,1)
