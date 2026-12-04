"""Layered character clothing and equipment, with shaped cloth and fitted details."""
import bpy,math,random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sculpt_mesh as g

def circle(name,center,rx,ry,role,r=.0015,zaxis=True):
    x,y,z=center
    pts=[(x+rx*math.cos(i*math.tau/48),y+ry*math.sin(i*math.tau/48),z) if zaxis else (x+rx*math.cos(i*math.tau/48),y,z+ry*math.sin(i*math.tau/48)) for i in range(49)]
    return g.tube(name,pts,r,role,6,1)

def stitched_path(name,pts,role='stitch',spacing=.008):
    curve=g.spline(pts,8);distance=0;last=curve[0]
    for p in curve[1:]:
        distance+=(p-last).length
        if distance>spacing:
            d=(p-last).normalized();g.tube(name,[p-d*.0018,p+d*.0018],.0006,role,4,1);distance=0
        last=p

def build_body():
    for side in [-1,1]:
        # An articulated relaxed hand: palm, knuckles, four separated digits and thumb.
        x=side*.305;y=-.052;z=.982
        palm=g.sphere('Palm',(x,y,z-.045),(.034,.023,.055),'skin')
        for i in range(4):
            fx=x+side*((i-1.5)*.015);length=[.071,.080,.075,.058][i]
            pts=[(fx,y-.002,z-.075),(fx+side*.003,y-.008,z-.095),
                 (fx+side*.004,y-.024,z-.075-length*.72),(fx+side*.002,y-.030,z-.075-length)]
            g.tube('Finger',pts,.008,'skin',12,5,radii=[.009,.0084,.0068,.0055])
            nail=g.sphere('Nail',(fx+side*.002,y-.035,z-.078-length),(.0043,.0017,.006),'tee',16,10)
        g.tube('Thumb',[(x-side*.023,y-.011,z-.037),(x-side*.041,y-.034,z-.066),(x-side*.041,y-.041,z-.091)],.0105,'skin',12,6,radii=[.014,.011,.008])

def hood(female):
    # An open, doubled cloth shell: the lining is visible along the actual opening.
    n=70;rings=14;verts=[];faces=[];uv=[]
    for j in range(rings):
        t=j/(rings-1)
        for i in range(n):
            phi=-2.32+4.64*i/(n-1)
            rx=.078+.051*math.sin(t*math.pi/2);ry=.065+.069*math.sin(t*math.pi/2)
            z=1.470-.080*t+.015*math.cos(phi)+.004*math.sin(phi*9)*math.sin(t*math.pi)
            verts.append((rx*math.sin(phi),.017+ry*math.cos(phi),z));uv.append((i/n*4,t*2))
    for j in range(rings-1):
        for i in range(n-1):faces.append((j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i))
    shell=g.mesh('HoodOuter',verts,faces,'top',uv)
    solid=shell.modifiers.new('Cloth thickness','SOLIDIFY');solid.thickness=.006;solid.offset=0
    bpy.context.view_layer.objects.active=shell;bpy.ops.object.modifier_apply(modifier=solid.name)
    liningverts=[(x,y-.001,z-.0025) for x,y,z in verts[:n*5]]
    g.mesh('HoodLining',liningverts,[f for f in faces if max(f)<len(liningverts)],'lining',uv[:len(liningverts)])
    rim=verts[:n];g.tube('HoodBoundEdge',rim,.0055,'top_trim',12,1)
    for side in [-1,1]:
        pts=[(side*.056,-.035,1.46),(side*.065,-.093,1.38),(side*.055,-.116,1.27)]
        g.tube('DrawCord',pts,.002,'string',8,8)
        g.tube('CordAglet',[pts[-1],(pts[-1][0],pts[-1][1],pts[-1][2]-.014)],.0024,'metal',8,1)
        g.sphere('CordEyelet',(side*.061,-.080,1.407),(.0045,.002,.0045),'metal',16,10)

def top(kind,female=False):
    sw=.186 if female else .207;waist=.142 if female else .161
    stations=[(0,.008,.989,waist-.004,.105),(0,.006,1.024,waist+.003,.111),(0,.008,1.13,waist-.004,.111),
              (0,.006,1.245,sw-.025,.116),(0,.005,1.355,sw-.005,.116),(0,.012,1.409,sw-.008,.100),
              (0,.017,1.442,.101,.073),(0,.017,1.455,.063,.056)]
    torso=g.loft('GarmentTorso',stations,'top',64,6,.022,phase=1.2);envelope=[torso]
    # Cloth gathers into separate ribbed hem and cuffs; their surfaces overlap internally.
    g.loft('WaistRib',[(0,.008,.977,waist,.108),(0,.008,.997,waist+.003,.113),(0,.008,1.016,waist+.004,.112)],'top_trim',64,3,.008)
    for j in range(74):
        a=j*math.tau/74
        g.tube('HemRib',[(math.sin(a)*(waist+.003),.008-math.cos(a)*.113,.982),(math.sin(a)*(waist+.004),.008-math.cos(a)*.113,1.01)],.0008,'top',4,1)
    for side in [-1,1]:
        pts=[(side*(sw-.085),.01,1.359),(side*(sw+.019),.006,1.319),(side*.275,.017,1.197),(side*.302,-.035,1.024)]
        radii=[.074,.074,.061,.045]
        sleeve=g.tube('Sleeve',pts,.07,'tee' if kind=='Varsity' else 'top',40,12,radii=radii,flatten=.92,groove=.018,ref=(0,1,0))
        envelope.append(sleeve)
        # Directional elbow creases are cloth ridges, with tapered ends, not repeated rings.
        for j in range(5):
            z=1.16+j*.021;y=.016-j*.003;x=side*(.277-j*.004)
            foldpts=[(x-side*.040,y-.034,z+.012),(x,y-.056,z),(x+side*.033,y-.026,z-.012)]
            g.tube('ElbowFold',foldpts,.0034,'tee' if kind=='Varsity' else 'top',8,7,radii=[.0004,.0038,.0003],flatten=.64)
        cuffpts=[(side*.304,-.037,1.04),(side*.306,-.046,1.005),(side*.306,-.050,.991)]
        g.tube('Cuff',cuffpts,.044,'top_trim',40,3,radii=[.045,.041,.039],ref=(0,1,0))
        for j in range(30):
            a=j*math.tau/30;x=side*.306+.040*math.cos(a);y=-.046+.039*math.sin(a)
            g.tube('CuffRib',[(x,y,.997),(x,y+.007,1.032)],.0009,'top',4,1)
        # Tailored shoulder seams stay attached to the garment envelope.
        g.tube('ShoulderSeam',[(side*.10,-.046,1.431),(side*.17,-.087,1.397),(side*(sw+.028),-.058,1.345)],.0013,'top_trim',6,7)
    # One continuous cloth envelope removes hard shoulder intersection caps.
    torso=g.fuse('TailoredGarment',envelope)
    # Sleeve/undershirt areas are fitted to the same continuous envelope.
    if kind in ['Varsity','ZipHoodie']:
        torso.data.materials.clear();torso.data.materials.append(g.M['top']);torso.data.materials.append(g.M['tee'])
        for poly in torso.data.polygons:
            x,y,z=poly.center
            exposed=(abs(x)>sw-.014 and z<1.4) if kind=='Varsity' else (y<0 and z>1.348+abs(x)*.105/.063)
            poly.material_index=1 if exposed else 0
    bv=BVHTree.FromPolygons([v.co for v in torso.data.vertices],[p.vertices[:] for p in torso.data.polygons])
    def front(x,z,lift=.002):
        hit=bv.ray_cast(Vector((x,-.6,z)),Vector((0,1,0)))[0]
        return (x,(hit.y if hit else -.10)-lift,z)
    circle('UndershirtCollar',(0,.017,1.454),.055,.048,'tee',.003)
    if kind in ['ZipHoodie','Pullover']:hood(female)
    else:
        circle('CrewCollar',(0,.017,1.451),.065,.058,'top_trim',.008)
    if kind in ['ZipHoodie','Varsity']:
        if kind=='ZipHoodie':
            for side in [-1,1]:
                edge=[front(side*.061*j/10,1.348+.105*j/10,.002) for j in range(11)]
                g.tube('OpenZipFacing',edge,.0035,'top_trim',10,2)
        line=[front(0,z,.0018) for z in ([1.348,1.24,1.11,.990] if kind=='ZipHoodie' else [1.431,1.36,1.24,1.11,.990])]
        g.tube('ZipperTape',line,.0048,'top_trim',8,6,flatten=.48)
        if kind=='ZipHoodie':
            for j in range(73):
                z=1.0+j*.0048;y=front(0,z,.002)[1]
                g.box('ZipTooth',((-.0017 if j%2 else .0017),y-.003,z),(.0028,.0024,.0021),'metal',.0005)
            y=front(0,1.346,.005)[1]
            g.box('ZipSlider',(0,y,1.346),(.010,.006,.016),'metal',.002)
            g.tube('ZipPull',[(0,y-.004,1.345),(0,y-.008,1.327),(0,y-.003,1.327),(0,y-.001,1.345)],.0014,'metal',6,3)
        else:
            for j in range(6):g.sphere('JacketSnap',front(0,1.04+j*.06),(.0045,.002,.0045),'metal',16,10)
    # Front pocket panels have sewn edges and a sloping mouth.
    if kind in ['ZipHoodie','Pullover']:
        for side in [-1,1]:
            # Pockets are fitted welts with a visible lip rather than floating panels.
            points=[front(side*(.08+j*.005),1.07+j*.008,.002) for j in range(11)]
            g.tube('PocketOpening',points,.0028,'top_trim',8,2,flatten=.65)
            stitched_path('PocketStitch',[front(x,z-.004,.002) for x,y,z in points])
            # Chest flap and tiny metal label, visible in the original outfits.
            g.tube('ChestPocket',[front(side*x,1.304) for x in [.044,.067,.09]],.002,'top_trim',6,3)
            g.box('ChestLabel',front(side*.067,1.298,.003),(.013,.003,.005),'metal',.001)
    for side in [-1,1]:
        # A sewn oval patch, with no invented textual logo.
        badge=g.sphere('SleeveBadge',(side*(sw+.068),-.013,1.31),(.003,.023,.027),'badge',24,16)
        pts=[(side*(sw+.071),-.013+.019*math.cos(i*math.tau/40),1.31+.023*math.sin(i*math.tau/40)) for i in range(41)]
        g.tube('BadgeBinding',pts,.0012,'top_trim',6,1)
    return torso

def bottom(kind,female=False):
    w=.157 if female else .170
    envelope=[g.loft('TrouserSeat',[(0,.008,.785,.020,.045),(0,.006,.825,w*.64,.088),(0,.006,.89,w,.118),(0,.004,.97,w*.96,.111),(0,.003,1.02,w*.92,.102)],'bottom',64,6,.016)]
    for side in [-1,1]:
        x=side*.093
        taper=.060 if kind=='Joggers' else .069
        stations=[(x,-.005,.15,taper,.069),(x,-.007,.20,taper+.005,.075),(x,.002,.235,taper+.002,.076),
                  (x,.014,.34,.071,.073),(x,-.009,.48,.079,.083),(x,-.016,.55,.084,.085),
                  (x,.003,.64,.086,.092),(x,.007,.75,.088,.100),(x*.90,.008,.88,.083,.099),(x*.70,.008,.98,.060,.065)]
        envelope.append(g.loft('TrouserLeg',stations,'bottom',56,6,.026,phase=side*1.4))
        for j in range(6):
            z=.175+j*.019;xx=x+.009*math.sin(j*2);yy=-.066
            points=[(xx-.049,yy+.017,z+.012),(xx,yy-.010,z),(xx+.045,yy+.015,z-.012)]
            g.tube('AnkleFold',points,.0035,'bottom',8,6,radii=[.0005,.0045,.001],flatten=.55)
        for j in range(3):
            z=.49+j*.030;points=[(x-.048,-.068,z+.020),(x,-.096,z),(x+.049,-.071,z+.011)]
            g.tube('KneeFold',points,.003,'bottom',8,6,radii=[.0005,.004,.0005],flatten=.55)
        # Actual side seam, with a topstitch following its curve.
        pts=[(x+side*.078,.014,.23),(x+side*.080,.017,.49),(x+side*.094,.020,.80)]
        g.tube('LegSeam',pts,.0012,'bottom_trim',6,5)
        if kind=='Cargo':
            pocket=g.box('CargoPocket',(x+side*.085,.005,.70),(.020,.115,.142),'bottom',.014)
            flap=g.box('CargoFlap',(x+side*.097,.001,.765),(.012,.121,.041),'bottom_trim',.008)
            for y in [-.034,.034]:g.sphere('CargoSnap',(x+side*.104,y,.76),(.0028,.004,.004),'metal',16,10)
            g.tube('CargoPleat',[(x+side*.097,.002,.64),(x+side*.099,.002,.733)],.0016,'bottom_trim',6,3)
        if kind=='Jeans':
            pts=[(x-.05,-.091,.91),(x-.025,-.105,.87),(x+.032,-.104,.87),(x+.055,-.092,.91)]
            g.tube('DenimPocketStitch',pts,.0012,'stitch',6,5)
        if kind=='Joggers':circle('AnkleCuff',(x,-.003,.165),.061,.07,'bottom_trim',.008)
    g.fuse('ContinuousTrousers',envelope,.003)

def shoes(kind):
    for side in [-1,1]:
        x=side*.093
        height=.167 if kind=='Boots' else .115 if kind=='Sneakers' else .18
        g.loft('Outsole',[(x,-.045,.013,.070,.139),(x,-.045,.033,.076,.144),(x,-.044,.051,.075,.141)],'sole',56,4,.0)
        if kind!='Boots':
            g.loft('RubberMidsole',[(x,-.045,.032,.076,.144),(x,-.045,.052,.075,.141)],'tee',56,3)
        upper=g.loft('ShoeUpper',[(x,-.045,.05,.073,.139),(x,-.049,.079,.070,.135),(x,-.041,.111,.066,.110),(x,.006,height,.052,.067)],'shoe',56,5,.005)
        bv=BVHTree.FromPolygons([v.co for v in upper.data.vertices],[p.vertices[:] for p in upper.data.polygons])
        def fit(xx,z,lift=.002):
            hit=bv.ray_cast(Vector((xx,-.6,z)),Vector((0,1,0)))[0]
            return (xx,(hit.y if hit else -.09)-lift,z)
        circle('WeltStitch',(x,-.045,.052),.071,.137,'stitch',.0012)
        circle('AnkleBinding',(x,.006,height),.053,.068,'shoe',.004)
        # Rounded tongue supports a ladder of eyelets and crossed laces.
        tv=[];tf=[]
        for row in range(12):
            z=.071+row/11*(height-.075)
            for col in range(9):tv.append(fit(x-.029+col/8*.058,z,.0015))
        for row in range(11):
            for col in range(8):tf.append((row*9+col,row*9+col+1,(row+1)*9+col+1,(row+1)*9+col))
        g.mesh('FittedShoeTongue',tv,tf,'shoe')
        for j in range(5):
            step=.007 if kind=='Sneakers' else .013;z=.077+j*step
            for s in [-1,1]:g.sphere('Eyelet',fit(x+s*.027,z,.003),(.004,.0025,.004),'metal',14,8)
            g.tube('CrossLace',[fit(x-.025,z,.005),fit(x,z+step*.45,.005),fit(x+.025,z+step,.005)],.0019,'lace',6,4)
            g.tube('CrossLace',[fit(x+.025,z,.006),fit(x,z+step*.55,.006),fit(x-.025,z+step,.006)],.0019,'lace',6,4)
        for j in range(9):
            yy=-.16+j*.029
            for s in [-1,1]:g.box('TreadBlock',(x+s*.065,yy,.019),(.020,.018,.021),'sole',.003)
        g.tube('HeelSeam',[(x,.085,.055),(x,.073,.11),(x,.059,height)],.0015,'stitch',6,5)

def backpack(female=False):
    # Layered dark leather, raised piping, separate handles, straps and working buckles.
    g.box('PackBody',(0,.164,1.214),(.255,.125,.286),'pack',.043)
    g.box('PackFlap',(0,.227,1.315),(.260,.035,.124),'pack',.025)
    g.box('PackFrontPocket',(0,.233,1.155),(.173,.051,.123),'pack',.020)
    for side in [-1,1]:
        x=side*.075
        g.box('FlapStrap',(x,.249,1.235),(.022,.009,.190),'pack_edge',.003)
        # Rectangle buckle has a real aperture and centre pin.
        points=[(x-.012,.260,1.222),(x+.012,.260,1.222),(x+.012,.260,1.248),(x-.012,.260,1.248),(x-.012,.260,1.222)]
        g.tube('BrassBuckle',points,.0022,'metal',8,2)
        g.tube('BucklePin',[(x,.263,1.223),(x,.263,1.247)],.0012,'metal',6,1)
        for z in [1.271,1.285,1.301]:g.sphere('StrapStud',(x,.256,z),(.002,.001,.002),'metal',12,8)
        # Strap route hugs the chest, crosses the shoulder and anchors on the pack.
        factor=.91 if female else 1
        def fit(x,z,rx,ry):return .008-ry*math.sqrt(max(.01,1-(x/rx)**2))-.006
        cx=side*.136*factor;mx=side*.139*factor;lx=side*.137*factor
        points=[(side*.091,.19,1.349),(side*.119*factor,.087,1.427),(side*.120*factor,.014,1.451),(side*.133*factor,-.045,1.433),
                (cx,fit(cx,1.34,.181 if female else .202,.116),1.340),
                (mx,fit(mx,1.20,.155 if female else .176,.114),1.20),
                (lx,fit(lx,1.105,.139 if female else .158,.111),1.105),(side*.110,.151,1.088)]
        g.tube('ShoulderStrap',points,.017,'pack',14,8,flatten=.20,ref=(0,1,0))
        g.tube('StrapTopstitch',[(x,y-.004,z) for x,y,z in points],.001,'stitch',5,6)
        ax=side*.137*factor;ay=fit(ax,1.288,.171 if female else .192,.116)-.004
        frame=[(ax-.010,ay,1.275),(ax+.010,ay,1.275),(ax+.010,ay,1.302),(ax-.010,ay,1.302),(ax-.010,ay,1.275)]
        g.tube('StrapAdjuster',frame,.0018,'metal',8,2)
        g.tube('AdjusterPin',[(ax-.010,ay-.001,1.289),(ax+.010,ay-.001,1.289)],.0015,'metal',8,1)
        g.box('SidePocket',(side*.132,.171,1.155),(.034,.075,.114),'pack',.013)
    g.tube('PackHandle',[(-.035,.178,1.359),(-.031,.180,1.401),(.028,.180,1.401),(.036,.178,1.359)],.006,'pack_edge',10,8)
    for z,w in [(1.371,.107),(1.268,.12),(1.101,.067)]:
        g.tube('PackPiping',[(-w,.251,z),(0,.257,z-.005),(w,.251,z)],.002,'pack_edge',6,6)
        stitched_path('PackStitch',[(-w,.256,z-.006),(0,.260,z-.010),(w,.256,z-.006)])

def accessory(kind,female=False):
    if kind=='Backpack':backpack(female)
    elif kind=='Glasses':
        for s in [-1,1]:
            circle('GlassesRim',(s*.048,-.126,1.626),.034,.026,'frames',.0022,False)
            g.tube('GlassesArm',[(s*.080,-.127,1.634),(s*.112,-.05,1.641),(s*.113,.012,1.621)],.002,'frames',8,6)
        g.tube('GlassesBridge',[(-.013,-.127,1.629),(0,-.132,1.634),(.013,-.127,1.629)],.002,'metal',8,5)
    elif kind=='Earrings':
        for s in [-1,1]:circle('EarHoop',(s*.117,-.010,1.569),.010,.015,'metal',.0018,False)
    elif kind=='Watch':
        circle('WatchStrap',(-.307,-.047,1.01),.043,.040,'pack_edge',.005)
        g.box('WatchFace',(-.307,-.091,1.009),(.026,.009,.027),'frames',.006)
        g.box('WatchGlass',(-.307,-.097,1.009),(.020,.002,.020),'gadget',.003)
        g.tube('WatchHand',[(-.307,-.099,1.009),(-.302,-.099,1.016)],.0008,'metal',5,1)
    elif kind=='Headphones':
        points=[(.099,-.003,1.435),(.10,-.12,1.44),(0,-.143,1.405),(-.10,-.12,1.44),(-.099,-.003,1.435)]
        g.tube('HeadphoneBand',points,.010,'gadget',12,7,flatten=.55)
        for s in [-1,1]:
            g.sphere('HeadphonePad',(s*.10,-.017,1.433),(.024,.033,.040),'gadget_soft',32,20)
            g.sphere('HeadphoneCup',(s*.115,-.018,1.433),(.018,.036,.043),'gadget',32,20)
