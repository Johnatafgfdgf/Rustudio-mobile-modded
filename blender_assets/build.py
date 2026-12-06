import bpy, math, random, os, sys, json, urllib.request, pathlib
from mathutils import Vector
from math import sin,cos,pi,sqrt
ROOT=pathlib.Path(os.environ.get("ASSET_OUT","output")).resolve()
ROOT.mkdir(parents=True,exist_ok=True)
TEX=ROOT/"textures"; TEX.mkdir(exist_ok=True)
random.seed(41)
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"OpenArtBlenderBuild/1.0 (asset creation)"})
    with urllib.request.urlopen(req,timeout=45) as f: return f.read()
def maps(asset):
    info=json.loads(fetch("https://api.polyhaven.com/files/"+asset))
    out={}
    for kind,keys in {"color":["Diffuse","diffuse","coll1"],"normal":["nor_gl"],"rough":["Rough","roughness"]}.items():
        key=next((k for k in info if k.lower() in [x.lower() for x in keys]),None)
        if not key: raise RuntimeError("Missing map "+asset+" "+kind)
        sizes=info[key]; fmt=sizes.get("2k") or sizes.get("1k")
        entry=fmt.get("jpg") or fmt.get("png")
        url=entry["url"]; ext=url.rsplit(".",1)[-1]; path=TEX/(asset+"_"+kind+"."+ext)
        if not path.exists(): path.write_bytes(fetch(url))
        out[kind]=str(path)
    return out
sources={a:maps(a) for a in ["fine_grained_wood","wood_table_worn","brown_leather","leather_red_02","dark_wood"]}
# Artistic grading of real scanned color maps, keeping the originals untouched.
from PIL import Image
for a, factors in {"fine_grained_wood":(.67,.56,.47),"wood_table_worn":(.73,.62,.52),"brown_leather":(.76,.65,.53),"leather_red_02":(.74,.37,.43),"dark_wood":(.56,.51,.43)}.items():
    p=pathlib.Path(sources[a]["color"]); im=Image.open(p).convert("RGB")
    bands=[b.point([round(i*k) for i in range(256)]) for b,k in zip(im.split(),factors)]
    q=p.with_name(p.stem+"_graded.jpg"); Image.merge("RGB",bands).save(q,quality=95)
    sources[a]["color"]=str(q)
(ROOT/"TEXTURE_SOURCES.txt").write_text("\n".join("https://polyhaven.com/a/"+a+" | CC0" for a in sources))
def mat(name,color,rough=.5,metal=0,asset=None):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    n=m.node_tree.nodes;l=m.node_tree.links;p=n.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal
    if asset:
        for kind,path in sources[asset].items():
            t=n.new("ShaderNodeTexImage");t.image=bpy.data.images.load(path,check_existing=True)
            if kind=="color":l.new(t.outputs["Color"],p.inputs["Base Color"])
            elif kind=="rough":
                t.image.colorspace_settings.name="Non-Color";l.new(t.outputs["Color"],p.inputs["Roughness"])
            else:
                t.image.colorspace_settings.name="Non-Color";normal=n.new("ShaderNodeNormalMap");normal.inputs["Strength"].default_value=.65;l.new(t.outputs["Color"],normal.inputs["Color"]);l.new(normal.outputs["Normal"],p.inputs["Normal"])
    return m
wood=mat("Aged walnut",(.13,.065,.025),asset="fine_grained_wood")
topwood=mat("Worn timber",(.24,.13,.06),asset="wood_table_worn")
leather=mat("Oxblood leather",(.24,.04,.025),asset="leather_red_02")
brown=mat("Brown leather",(.16,.08,.035),asset="brown_leather")
iron=mat("Forged dark iron",(.055,.06,.065),.36,.8)
brass=mat("Antique brass",(.31,.16,.045),.39,.78)
paper=mat("Aged ivory paper",(.62,.44,.24),.86)
wax=mat("Beeswax",(.82,.56,.25),.38)
wick=mat("Charred wick",(.024,.017,.012),.9)
green=mat("Forest cloth",(.048,.105,.069),.83)
blue=mat("Indigo cloth",(.055,.072,.13),.78)
floor=mat("Preview backdrop",(.045,.042,.038),.75)
def reset():
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
def active(o):
    bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
def setmat(o,m):
    o.data.materials.append(m);return o
def bevel(o,w=.02,segments=3):
    if w:
        b=o.modifiers.new("Rounded edges","BEVEL");b.width=w;b.segments=segments
        b.limit_method="ANGLE"
        active(o);bpy.ops.object.modifier_apply(modifier=b.name)
    try:
        n=o.modifiers.new("Weighted corner normals","WEIGHTED_NORMAL");n.keep_sharp=True
    except: pass
    return o
def uv(o):
    if o.type!="MESH":return
    if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
    layer=o.data.uv_layers.active.data
    # Planar projections with consistent real-world texel scale; long wood grain follows Z on upright faces.
    for poly in o.data.polygons:
        d=max(range(3),key=lambda a:abs(poly.normal[a]))
        for i in poly.loop_indices:
            v=o.data.vertices[o.data.loops[i].vertex_index].co
            a,b=((v.x,v.z) if d==1 else ((v.y,v.z) if d==0 else (v.x,v.y)))
            layer[i].uv=(a/.65,b/.65)
def box(n,p,s,m,w=.02):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.name=n;o.dimensions=s
    active(o);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);setmat(o,m);bevel(o,w);uv(o);return o
def mesh(n,verts,faces,m,soft=False):
    d=bpy.data.meshes.new(n);d.from_pydata(verts,[],faces);d.update();o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);setmat(o,m)
    if soft:
        for p in d.polygons:p.use_smooth=True
    uv(o);return o
def orb(n,p,s,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12,location=p);o=bpy.context.object;o.name=n;o.scale=s;setmat(o,m)
    for q in o.data.polygons:q.use_smooth=True
    return o
def tube(n,pts,r,m,cyclic=False):
    d=bpy.data.curves.new(n,"CURVE");d.dimensions="3D";d.resolution_u=12;d.bevel_depth=r;d.bevel_resolution=(1 if r<.006 else 3);d.use_fill_caps=True
    sp=d.splines.new("POLY");sp.points.add(len(pts)-1)
    for v,p in zip(sp.points,pts):v.co=(*p,1)
    sp.use_cyclic_u=cyclic
    o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);setmat(o,m);active(o);bpy.ops.object.convert(target="MESH");uv(o);return o
def extrude_xz(n,outline,y,t,m,w=.012):
    a=[(x,y-t/2,z) for x,z in outline];b=[(x,y+t/2,z) for x,z in outline];N=len(a)
    faces=[tuple(range(N)),tuple(range(2*N-1,N-1,-1))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    o=mesh(n,a+b,faces,m)
    active(o);bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT");bpy.ops.mesh.normals_make_consistent(inside=False);bpy.ops.object.mode_set(mode="OBJECT");bevel(o,w);uv(o);return o
def lathe(n,p,profile,m,N=40,drips=False):
    v=[];f=[]
    for j,(r,z) in enumerate(profile):
        for i in range(N):
            t=2*pi*i/N
            z1=z
            if drips and j>0:z1+=.0035*sin(t*5+j*.5)+.0015*cos(t*11)
            v.append((p[0]+r*cos(t),p[1]+r*sin(t),p[2]+z1))
    for j in range(len(profile)-1):
        for i in range(N):a=j*N+i;b=j*N+(i+1)%N;f.append((a,b,b+N,a+N))
    f.extend([tuple(reversed(range(N))),tuple(range((len(profile)-1)*N,len(profile)*N))])
    return mesh(n,v,f,m,True)
def rosette(n,x,y,z,r,m=brass):
    pts=[(x+r*(.78+.22*cos(8*t))*cos(t),y,z+r*(.78+.22*cos(8*t))*sin(t)) for t in [i*2*pi/80 for i in range(80)]]
    tube(n,pts,r*.08,m,True);orb(n+" boss",(x,y-.012,z),(r*.19,.016,r*.19),m)
def moulding(n,x,y,z,w,h,m=wood,r=.012):
    pts=[(x-w/2,y,z-h/2),(x+w/2,y,z-h/2),(x+w/2,y,z+h/2),(x-w/2,y,z+h/2)]
    tube(n,pts,r,m,True)
def marker(n,p):
    o=bpy.data.objects.new(n,None);bpy.context.collection.objects.link(o);o.location=p;o.empty_display_size=.06;return o
def door():
    spring=1.75; r=.57
    outline=[(-r,.04),(r,.04),(r,spring)]+[(r*cos(i*pi/48),spring+r*sin(i*pi/48)) for i in range(1,49)]
    # one solid core behind the individual boards, no through gaps.
    extrude_xz("DoorLeaf_Core",outline,0,.075,wood)
    for i in range(8):
        a=-r+.005+i*(2*r-.01)/8;b=a+(2*r-.01)/8-.004
        xs=[b-(b-a)*j/8 for j in range(9)]
        shape=[(a,.055),(b,.055)]+[(x,spring+sqrt(max(0,r*r-x*x))-.006) for x in xs]
        extrude_xz("DoorLeaf_Plank_%02d"%i,shape,-.051,.04,topwood,.004)
    for x in [-.64,.64]:
        box("Frame_Jamb",(x,0,.89),(.14,.25,1.78),wood,.025)
        box("Frame_Plinth",(x,-.012,.12),(.19,.29,.24),wood,.018)
    for radius,depth in [(.64,.074),(.72,.025),(.58,.016)]:
        pts=[(radius*cos(i*pi/64),0,spring+radius*sin(i*pi/64)) for i in range(65)]
        tube("Frame_Arch",pts,depth,wood)
    for z in [.38,1.46]:
        pts=[(-.52,-.083,z-.06),(.43,-.083,z-.035),(.54,-.083,z),(.43,-.083,z+.035),(-.52,-.083,z+.06)]
        extrude_xz("Leaf_ForgedStrap",[(p[0],p[2]) for p in pts],-.084,.025,iron,.009)
        for x in [-.46,-.22,.04,.3,.43]:orb("Leaf_Rivet",(x,-.104,z),(.025,.013,.025),iron)
        lathe("Hinge",(-.57,-.025,z-.11),[(.034,0),(.043,.02),(.043,.19),(.034,.22)],iron,24)
    orb("Handle_Backplate",(.35,-.09,1.03),(.067,.025,.115),brass)
    tube("Handle_Lever",[(.35,-.1,1.06),(.35,-.17,1.06),(.24,-.19,1.06),(.20,-.185,1.04)],.022,brass)
    orb("Keyhole",(.35,-.118,.99),(.012,.004,.022),iron)
    marker("PIVOT_HINGE",(-.57,0,0));marker("GRIP_HANDLE",(.28,-.19,1.06));marker("PLAYER_APPROACH",(.26,-.75,0))
def book(x,y,z,w,h,d,k,matl):
    box("Book_%03d_Pages"%k,(x,y,z+h*.5),(w*.80,d*.88,h*.95),paper,.003)
    for q in [-1,1]:box("Book_%03d_Cover"%k,(x+q*w*.46,y,z+h*.5),(w*.1,d,h),matl,.006)
    box("Book_%03d_RoundedSpine"%k,(x,y-d*.47,z+h*.5),(w,d*.10,h),matl,min(.012,w*.2))
    for zz in [.12,.82]:
        box("Book_%03d_SpineBand"%k,(x,y-d*.53,z+h*zz),(w*.92,.008,.012),brass,.002)
def shelf():
    W=1.38;D=.38;H=2.13
    box("Solid_Back",(0,.17,1.08),(W,.045,H-.13),wood,.014)
    for x in [-.67,.67]:
        box("Side_Stile",(x,0,1.07),(.105,D,H),wood,.02)
        box("Pilaster",(x,-.21,1.08),(.075,.07,1.89),wood,.012)
        for z in [.15,1.98]:
            box("Pilaster_Capital",(x,-.21,z),(.13,.11,.08),wood,.015)
    for z in [.11,.55,.99,1.43,1.87]:
        box("Shelf_Plank",(0,-.005,z),(W,D,.065),topwood,.012)
        box("Shelf_Nosing",(0,-.205,z),(W,.04,.075),wood,.012)
    for z,w,d,h in [(2.0,1.38,.44,.1),(2.075,1.48,.5,.06),(2.13,1.53,.53,.06),(.06,1.46,.45,.12)]:
        box("Cornice",(0,0,z),(w,d,h),wood,.016)
    for x in [-.56,.56]:rosette("Crown_flower",x,-.253,2.02,.038,wood)
    k=0
    for z in [.146,.586,1.026,1.466]:
        x=-.59
        while x<.53:
            w=random.uniform(.047,.096);h=random.uniform(.22,.37);d=random.uniform(.18,.29)
            if x+w>.61:break
            book(x+w/2,-.19+d/2,z,w,h,d,k,random.choice([leather,brown,green,blue]));k+=1;x+=w+random.uniform(.004,.014)
        marker("BOOK_ROW", (0,-.24,z))
def padded_back():
    N=40;M=48;verts=[];faces=[]
    # Continuous contoured back cushion, pinched at each diamond-tuft anchor.
    anchors=[(x,z) for j,z in enumerate([.66,.82,.98,1.14]) for x in ([-.22,0,.22] if j%2==0 else [-.11,.11])]
    for side in [0,1]:
        for j in range(M+1):
            t=j/M
            half=.34+.055*sin(pi*t)-.045*t*t
            for i in range(N+1):
                u=i/N*2-1;x=u*half;z=.50+t*(.80-.085*abs(u)**3)
                base=.24+.045*t+.042*u*u
                puff=.085*(max(0,1-u*u)*max(0,sin(pi*t)))**.45
                dip=sum(.037*math.exp(-((x-a)**2+(z-b)**2)/.0014) for a,b in anchors)
                y=base+(.055 if side else -puff+dip)
                verts.append((x,y,z))
    K=(N+1)*(M+1)
    for s in range(2):
        for j in range(M):
            for i in range(N):
                a=s*K+j*(N+1)+i;f=(a,a+1,a+N+2,a+N+1);faces.append(f if s else tuple(reversed(f)))
    edge=list(range(N+1))+[j*(N+1)+N for j in range(1,M+1)]+[M*(N+1)+i for i in range(N-1,-1,-1)]+[j*(N+1) for j in range(M-1,0,-1)]
    for i,a in enumerate(edge):
        b=edge[(i+1)%len(edge)];faces.append((a,b,b+K,a+K))
    o=mesh("Tufted_Back_Continuous",verts,faces,leather,True)
    for x,z in anchors:
        t=(z-.50)/.8;u=x/.37;base=.24+.045*t+.042*u*u;puff=.085*(max(0,1-u*u)*max(0,sin(pi*t)))**.45
        orb("Inset_Button",(x,base-puff+.026,z),(.012,.008,.012),brown)
    return o
def chair():
    for x in [-.30,.30]:
        for y in [-.29,.29]:
            lathe("Turned_Foot",(x,y,0),[(.039,0),(.047,.025),(.026,.07),(.039,.12),(.048,.17)],wood)
    box("Seat_Joinery",(0,0,.24),(.76,.75,.17),wood,.055)
    box("Seat_Cushion",(0,-.055,.40),(.64,.66,.19),leather,.085)
    pts=[]
    for cx,cy,start in [(.24,.195,0),(-.24,.195,90),(-.24,-.305,180),(.24,-.305,270)]:
        pts.extend([(cx+.068*cos(math.radians(start+i*90/12)),cy+.068*sin(math.radians(start+i*90/12)),.417) for i in range(13)])
    tube("Seat_Piping",pts,.008,brown,True)
    padded_back()
    for x in [-.38,.38]:
        box("Arm_Base",(x,0,.505),(.16,.68,.32),leather,.065)
        # upholstered rolled arms, smoothly tapered through a custom sweep
        vs=[];fs=[];N=28;M=24
        for j in range(M+1):
            t=j/M;y=-.35+.69*t;z=.68+.065*t+.018*cos(t*pi)
            r=.078+.025*sin(pi*t)+.027*math.exp(-((t-.12)/.15)**2)
            for i in range(N):
                a=2*pi*i/N;vs.append((x+r*cos(a),y,z+r*.88*sin(a)))
        for j in range(M):
            for i in range(N):a=j*N+i;b=j*N+(i+1)%N;fs.append((a,b,b+N,a+N))
        fs.extend([tuple(reversed(range(N))),tuple(range(M*N,(M+1)*N))])
        mesh("Rolled_Arm",vs,fs,leather,True)
        for j in range(13):
            y=-.3+j*.047;orb("Upholstery_Stud",(x+(.066 if x>0 else -.066),y,.47),(.009,.009,.009),brass)
    marker("SEAT",(0,-.04,.49));marker("PLAYER_APPROACH",(0,-.8,0))
def candle():
    lathe("Brass_Drip_Tray",(0,0,0),[(.105,0),(.12,.012),(.13,.023),(.13,.034),(.11,.043),(.09,.038),(.065,.034)],brass,64)
    lathe("Holder_Socket",(0,0,.035),[(.066,0),(.066,.028),(.055,.034)],brass)
    lathe("Wax_Continuous",(0,0,.064),[(.049,0),(.052,.02),(.048,.11),(.051,.19),(.049,.225),(.046,.232),(.032,.225),(.018,.217),(.004,.215)],wax,64,True)
    for j in range(5):
        a=j*2.399;r=.048;length=random.uniform(.03,.11)
        tube("Wax_Drip",[(r*cos(a),r*sin(a),.27),(r*1.06*cos(a+.03),r*1.06*sin(a+.03),.25-length)],.005,wax)
    tube("Wick",[(0,0,.281),(.002,0,.305),(.005,.001,.314)],.003,wick)
    marker("FLAME_VFX",(.005,.001,.316));marker("SMOKE_VFX",(.005,.001,.34))
def counter():
    W=1.78;D=.67
    for x in [-.83,.83]:
        box("End_Panel",(x,0,.50),(.10,D,.96),wood,.025)
        box("End_Foot",(x,0,.085),(.15,D+.04,.14),wood,.018)
    box("Solid_Front",(0,-.30,.5),(W,.07,.96),wood,.02)
    box("Countertop",(0,0,1.03),(W+.16,D+.14,.11),topwood,.045)
    box("Base_Moulding",(0,-.32,.095),(W+.06,.12,.14),wood,.022)
    box("Upper_Apron",(0,-.32,.91),(W+.04,.105,.13),wood,.022)
    for x in [-.56,0,.56]:
        box("Raised_Panel",(x,-.35,.49),(.49,.075,.60),wood,.035)
        moulding("Panel_Outer",x,-.394,.49,.44,.53,brass,.005)
        # curved gothic lancet moulding inside raised panel
        pts=[(x-.16,-.402,.27),(x-.16,-.402,.53)]+[(x-.16+.16*(1-cos(t*pi/2)),-.402,.53+.17*sin(t*pi/2)) for t in [i/20 for i in range(1,21)]]+[(x+.16*sin(t*pi/2),-.402,.70-.17*(1-cos(t*pi/2))) for t in [i/20 for i in range(1,21)]]+[(x+.16,-.402,.27)]
        tube("Lancet_Carving",pts,.013,wood,True);rosette("Medallion",x,-.412,.45,.075,brass)
    for x in [-.45,.45]:
        box("Drawer_Box",(x,.04,.79),(.78,.47,.14),wood,.012)
        box("Drawer_Front",(x,.32,.79),(.8,.045,.18),topwood,.014)
        for k in [-1,1]:orb("Handle_mount",(x+k*.075,.354,.79),(.018,.012,.025),brass)
        tube("Drawer_Pull",[(x-.075,.35,.79),(x-.075,.39,.79),(x+.075,.39,.79),(x+.075,.35,.79)],.012,brass)
    box("Rear_Shelf",(0,.01,.34),(1.62,.56,.045),wood,.012)
    marker("DRAWER_LEFT_GRIP",(-.45,.39,.79));marker("DRAWER_RIGHT_GRIP",(.45,.39,.79))

# V3 geometry pass: closed continuous surfaces, joinery, intentional moving gaps.
wood=mat("Dark scanned hardwood",(.12,.06,.03),asset="dark_wood")
topwood=mat("Dark satin hardwood",(.12,.06,.03),asset="dark_wood")
trim=mat("Dark endgrain",(.09,.04,.015),asset="fine_grained_wood")
burgundy=leather
green.diffuse_color=(.026,.06,.04,1)
blue.diffuse_color=(.028,.045,.08,1)
for m in (green,blue):
    m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=m.diffuse_color
brass.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.23,.115,.037,1)
brass.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=.5
wax.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.77,.52,.27,1)
wax.node_tree.nodes.get("Principled BSDF").inputs["Subsurface Weight"].default_value=.055
wax.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=.39
def sg(a,e): return math.copysign(abs(a)**e,a)
def ringmesh(n,rings,m,soft=True):
    N=len(rings[0]); M=len(rings)
    faces=[tuple(reversed(range(N)))]
    for j in range(M-1):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N
            faces.append((a,b,b+N,a+N))
    faces.append(tuple(range((M-1)*N,M*N)))
    o=mesh(n,[v for ring in rings for v in ring],faces,m,soft)
    # Non-overlapping, continuous circumferential UVs on the side.
    uvdata=o.data.uv_layers.active.data
    for p in o.data.polygons:
        if p.index==0 or p.index==len(o.data.polygons)-1: continue
        j,i=divmod(p.index-1,N)
        for li,xy in zip(p.loop_indices,[(i/N,j/(M-1)),((i+1)/N,j/(M-1)),((i+1)/N,(j+1)/(M-1)),(i/N,(j+1)/(M-1))]):
            uvdata[li].uv=xy
    return o
def smoothbox(n,p,s,m,w=.015):
    o=box(n,p,s,m,min(w,min(s)*.28))
    for f in o.data.polygons:f.use_smooth=True
    return o
def rounded_profile(n,center,levels,m,power=.38,N=64):
    return ringmesh(n,[[(center[0]+a*sg(cos(2*pi*i/N),power),center[1]+b*sg(sin(2*pi*i/N),power),z) for i in range(N)] for z,a,b in levels],m)
def arch_path(r,spring,base):
    return [(-r,base),(-r,spring)]+[(r*cos(pi-i*pi/80),spring+r*sin(pi-i*pi/80)) for i in range(1,81)]+[(r,base)]
def arch_frame(n,r,profile,m,spring=1.75):
    pts=arch_path(r,spring,.035);rings=[]
    for i,(x,z) in enumerate(pts):
        if i==0 or i==len(pts)-1 or z<=spring+1e-8:
            nx=(-1 if x<0 else 1);nz=0
        else: nx=x/r;nz=(z-spring)/r
        rings.append([(x+nx*a,b,z+nz*a) for a,b in profile])
    return ringmesh(n,rings,m,False)
def door():
    spring=1.75;r=.57
    outline=[(-r,.025),(r,.025),(r,spring)]+[(r*cos(i*pi/64),spring+r*sin(i*pi/64)) for i in range(1,65)]
    extrude_xz("DoorLeaf_Core",outline,0,.086,wood,.004)
    for side in [-1,1]:
        for i in range(8):
            a=-r+.006+i*(2*r-.012)/8;b=a+(2*r-.012)/8-.0015
            xs=[b-(b-a)*j/12 for j in range(13)]
            shape=[(a,.03),(b,.03)]+[(x,spring+sqrt(max(0,r*r-x*x))-.005) for x in xs]
            extrude_xz("DoorLeaf_Plank_%s_%02d"%(side,i),shape,side*.050,.019,wood,.002)
        for z in [.39,1.45]:
            if side<0:
                shape=[(-.55,z-.045),(.39,z-.04),(.52,z),(.39,z+.04),(-.55,z+.045)]
                extrude_xz("Leaf_ForgedStrap",shape,side*.073,.024,iron,.004)
                for x in [-.49,-.25,0,.25,.42]:orb("Leaf_Rivet",(x,side*.086,z),(.014,.009,.014),iron)
            else:
                smoothbox("DoorLeaf_RearBrace",(0,.075,z),(1.09,.05,.115),trim,.012)
                for x in [-.47,.47]:orb("Leaf_RearPeg",(x,.103,z),(.013,.006,.013),iron)
        # Handles exist on both faces, with a common shaft.
        orb("Handle_Backplate",(.36,side*.077,1.025),(.049,.014,.095),brass)
        tube("Handle_Lever",[(.36,side*.087,1.057),(.36,side*.13,1.057),(.31,side*.154,1.056),(.23,side*.157,1.051),(.205,side*.151,1.04)],.017,brass)
        orb("Keyhole",(.36,side*.091,.984),(.009,.004,.015),iron)
    # A single swept U-shaped frame instead of separate curved and straight pieces.
    prof=[(-.075,-.115),(-.075,.115),(-.053,.132),(.049,.132),(.075,.105),(.075,-.105),(.049,-.132),(-.053,-.132)]
    o=arch_frame("Frame_Continuous",.652,prof,wood)
    bevel(o,.006,3)
    for sy in [-1,1]:
        for rr,rad in [(.588,.009),(.688,.014),(.719,.007)]:
            tube("Frame_Profile",[(x,sy*.13,z) for x,z in arch_path(rr,spring,.08)],rad,trim)
    for x in [-.65,.65]:smoothbox("Frame_Foot",(x,0,.076),(.17,.28,.152),wood,.009)
    for z in [.39,1.45]:
        # hinge pin centered on the moving edge; frame leaf meets jamb.
        lathe("Hinge_Pin",(-.575,0,z-.074),[(.025,0),(.029,.012),(.029,.135),(.025,.148)],iron,32)
        smoothbox("Frame_HingePlate",(-.616,-.073,z),(.073,.026,.10),iron,.006)
        smoothbox("Leaf_HingeKnuckle",(-.551,-.026,z),(.047,.055,.10),iron,.008)
    marker("PIVOT_HINGE",(-.575,0,0));marker("GRIP_HANDLE",(.26,-.157,1.055));marker("GRIP_HANDLE_REAR",(.26,.157,1.055));marker("PLAYER_APPROACH",(.26,-.75,0))
def book(x,y,z,w,h,d,k,matl):
    pre="Book_%03d_"%k
    smoothbox(pre+"Pages",(x,y+.007,z+h*.5),(w*.83,d*.91,h*.95),paper,.002)
    for q in [-1,1]:smoothbox(pre+"Cover",(x+q*w*.455,y,z+h*.5),(w*.09,d,h),matl,.003)
    N=16
    # single convex rounded spine, with the ends fitted to the leather covers.
    rings=[]
    for j in range(2):
        zz=z+.002+(h-.004)*j
        rings.append([(x+w*.50*cos(2*pi*i/N),y-d*.48+w*.24*sin(2*pi*i/N),zz) for i in range(N)])
    ringmesh(pre+"Spine",rings,matl)
    for f in ([.18,.78] if k%3 else [.12,.3,.7,.88]):
        zz=z+h*f
        tube(pre+"Spine_RaisedBand",[(x+w*.48*cos(pi+i*pi/10),y-d*.48+w*.25*sin(pi+i*pi/10),zz) for i in range(11)],.0025,brass if k%4!=1 else matl)
    if k%3!=1:
        smoothbox(pre+"Title_Label",(x,y-d*.48-w*.245-.001,z+h*.61),(w*.62,.002,h*.15),brown if matl==leather else leather,.001)
        for i in range(2+(k%2)):
            smoothbox(pre+"Gilt_TitleLine",(x,y-d*.48-w*.245-.0025,z+h*(.57+i*.03)),(w*(.40-.06*(i%2)),.0015,.0017),brass,.0004)
    # fine raised sheet edges, not thousands of independent pages
    for i in range(3):
        xx=x+w*(i-1)*.18
        smoothbox(pre+"PageEdge",(xx,y+.007,z+h*.977),(max(.0007,w*.016),d*.81,.001),paper,0)
def shelf():
    W=1.38; D=.40;H=2.16
    # rear frame, solid support and individual fitted boards visible from behind
    smoothbox("Solid_Back",(0,.177,1.08),(1.30,.045,2.01),wood,.006)
    for i in range(7):
        x=-.57+i*.19
        smoothbox("Rear_FittedBoard",(x,.204,1.08),(.189,.015,1.99),wood,.0015)
    for x in [-.65,.65]:
        smoothbox("Side_Stile",(x,0,1.08),(.115,D,2.12),wood,.012)
        smoothbox("Pilaster",(x,-.219,1.08),(.105,.064,1.92),trim,.013)
        for q in [-.026,0,.026]:
            tube("Pilaster_Flute",[(x+q,-.251,.26),(x+q,-.251,1.87)],.004,wood)
        for z in [.18,1.96]:smoothbox("Pilaster_Capital",(x,-.218,z),(.145,.082,.09),wood,.009)
        moulding("Side_Inset",x+(.06 if x>0 else -.06),0,1.06,.20,1.84,trim,.003) if False else None
    for z in [.115,.57,1.025,1.48,1.935]:
        smoothbox("Shelf_Plank",(0,0,z),(1.30,D,.07),wood,.007)
        smoothbox("Shelf_Nosing",(0,-.215,z),(1.32,.052,.080),trim,.009)
    for z,w,d,h in [(2.005,1.40,.445,.09),(2.075,1.46,.48,.07),(2.13,1.51,.52,.05),(.052,1.45,.46,.104)]:
        smoothbox("Cornice",(0,0,z),(w,d,h),wood,.009)
    for x in [-.55,-.28,0,.28,.55]:
        rosette("Crown_Carving",x,-.249,2.01,.030,trim)
    for x in [-.52,.52]:
        smoothbox("Rear_Brace",(x,.224,1.08),(.075,.035,1.98),trim,.006)
    for z in [.21,1.93]:smoothbox("Rear_CrossRail",(0,.224,z),(1.25,.035,.08),trim,.006)
    k=0
    for row,z in enumerate([.15,.605,1.06,1.515]):
        x=-.585
        limit=.59 if row%2==0 else .34
        while x<limit-.045:
            w=random.uniform(.044,.092);h=random.uniform(.215,.365);d=random.uniform(.18,.28)
            if x+w>limit:break
            y=-.178+d/2+random.uniform(0,.025)
            book(x+w/2,y,z,w,h,d,k,random.choice([leather,brown,green,blue]));k+=1
            x+=w+random.uniform(.003,.009)
        if row%2:
            # three stacked books: rotate their complete groups about their bases.
            for j in range(3):
                w=.047+j*.005;h=.20;d=.19
                ox=.47;oy=-.055;oz=z+j*.062
                before=set(bpy.context.scene.objects)
                book(0,0,0,w,h,d,k,[brown,leather,green][j]);k+=1
                from mathutils import Matrix
                tf=Matrix.Translation((ox-h/2,oy,oz+w/2))@Matrix.Rotation(-pi/2,4,"Y")
                # x in original width transforms to positive z; original height to negative x.
                tf=Matrix.Translation((ox+h/2,oy,oz+w/2))@Matrix.Rotation(-pi/2,4,"Y")
                for o in set(bpy.context.scene.objects)-before:o.matrix_world=tf@o.matrix_world
        marker("BOOK_ROW",(0,-.24,z))
def chair():
    # Joined upholstered base and cushion; every upholstered component is a closed mesh.
    for x in [-.31,.31]:
        for y in [-.285,.27]:
            lathe("Turned_Foot",(x,y,0),[(.044,0),(.047,.014),(.035,.033),(.030,.071),(.045,.112),(.049,.15),(.042,.20)],wood,40)
    rounded_profile("Seat_Joinery",(0,0),[(.16,.35,.32),(.18,.39,.36),(.205,.42,.38),(.265,.42,.38),(.29,.39,.35)],wood,.34)
    rounded_profile("Upholstered_Base",(0,-.012),[(.255,.37,.33),(.28,.42,.37),(.31,.425,.375),(.385,.425,.375),(.41,.40,.35)],burgundy,.32)
    rounded_profile("Seat_Cushion",(0,-.075),[(.376,.295,.29),(.39,.325,.32),(.424,.338,.326),(.48,.335,.322),(.515,.31,.302),(.534,.27,.265)],burgundy,.38)
    pts=[(.338*sg(cos(2*pi*i/128),.38),-.075+.326*sg(sin(2*pi*i/128),.38),.427) for i in range(128)]
    tube("Seat_Piping",pts,.005,brown,True)
    # Thick sculpted back. Front and rear are parts of the same watertight surface.
    N=96;M=76
    anchors=[(x,z) for j,z in enumerate([.59,.76,.93,1.10]) for x in ([-.205,0,.205] if j%2==0 else [-.10,.10])]
    def backshape(t):
        w=.35+.065*sin(pi*t)-.035*t
        if t>.87:w*=1-.34*((t-.87)/.13)**1.6
        c=.24+.085*t
        dep=.115-.018*t
        if t>.93:dep*=1-.35*((t-.93)/.07)**1.3
        return w,c,dep
    def frontdepth(x,z):
        t=max(0,min(1,(z-.28)/.97));w,c,dep=backshape(t)
        u=max(-.999,min(.999,x/w));angcos=sg(u,1/.52)
        base=c-dep*(max(0,1-angcos*angcos)**(.5*.72))
        dip=sum(.038*math.exp(-((x-a)**2+(z-b)**2)/.00068) for a,b in anchors)
        # soft shallow diagonal tuft folds blending into button indentations
        fold=0
        for a,b in anchors:
            dx=x-a;dz=z-b
            if abs(dx)<.13 and abs(dz)<.13:
                fold+=.005*math.exp(-((abs(dx)-abs(dz)*1.12)/.012)**2)*math.exp(-(dx*dx+dz*dz)/.012)
        return base+dip+fold
    rings=[]
    for j in range(M+1):
        t=j/M;z=.28+.97*t;w,c,dep=backshape(t)
        row=[]
        for i in range(N):
            a=2*pi*i/N;x=w*sg(cos(a),.52)
            y=c+dep*sg(sin(a),.72)
            if sin(a)<0:y=frontdepth(x,z)
            if j==M:z1=z-.03*abs(x/w)**2
            else:z1=z
            row.append((x,y,z1))
        rings.append(row)
    ringmesh("Back_Complete_Tufted",rings,burgundy)
    for x,z in anchors:
        orb("Inset_Button",(x,frontdepth(x,z)-.003,z),(.010,.006,.010),brown)
    # seam follows the actual surface around the rear upholstered panel, no exposed gap
    seam=[]
    for q in range(50):
        t=.08+.86*q/49;w,c,d=backshape(t);seam.append((-w*.84,c+d*.69,.28+.97*t))
    for q in range(40):
        a=pi-pi*q/39;w,c,d=backshape(.94);seam.append((w*.84*cos(a),c+d*.69,.28+.97*.94+.025*sin(a)))
    for q in range(49,-1,-1):
        t=.08+.86*q/49;w,c,d=backshape(t);seam.append((w*.84,c+d*.69,.28+.97*t))
    w,c,d=backshape(.08)
    for q in range(25):
        a=pi*q/24;seam.append((w*.84*cos(a),c+d*.69,.28+.97*.08-.016*sin(a)))
    tube("Rear_Leather_Seam",seam,.003,brown,True)
    for sign in [-1,1]:
        # continuous arm from base to rolled top, shaped in a single sweep
        rings=[];N=64;M=56
        for j in range(M+1):
            t=j/M;y=-.377+.69*t
            taper=(.30+.70*min(1,t/.085,(1-t)/.075))
            forcap=[]
            for i in range(N):
                a=2*pi*i/N
                z=.535+.20*sg(sin(a),.62)*taper+.042*t
                # fuller rounded top and narrowed lower side
                w=(.082+.033*max(0,sin(a))+.013*math.exp(-((t-.13)/.19)**2))*taper
                x=sign*(.345+.027*(t-.5))+w*sg(cos(a),.57)
                forcap.append((x,y,z))
            rings.append(forcap)
        ringmesh("Arm_Continuous",rings,burgundy)
        # front rolled rim is integrated in mesh; piping at the contact surface
        for j in range(3):
            zz=.505+j*.025
            orb("Front_Nailhead",(sign*.3315,-.378,zz),(.004,.003,.004),brass)
    marker("SEAT",(0,-.04,.535));marker("PLAYER_APPROACH",(0,-.85,0))
def candle():
    # Single rotational shell with sculpted asymmetric drips integrated into radius field.
    N=96;M=66;z0=.061;H=.218
    drips=[(.2,.11,.010,.105),(1.62,.155,.008,.12),(3.15,.085,.014,.10),(4.55,.13,.009,.14),(5.46,.058,.007,.08)]
    def ad(a,b):return math.atan2(sin(a-b),cos(a-b))
    def rim(a):return .0035*sin(5*a)+.0025*cos(3*a+.9)+.004*sin(2*a+.3)
    rings=[]
    for j in range(M+1):
        t=j/M
        row=[]
        for i in range(N):
            a=2*pi*i/N
            z=z0+H*t+rim(a)*t**8
            r=.048+.002*sin(t*pi)+.0009*sin(4*a+2*t)+.0005*cos(11*a-4*t)
            for ca,length,amp,width in drips:
                end=1-length/H
                # droplet tapers into the wax, with a rounded hanging lower bulb
                d=t-end
                if d>-.045:
                    start=max(0,min(1,(d+.045)/.065));start=start*start*(3-2*start)
                    bulb=.55+.45*math.exp(-((d-.035)/.055)**2)
                    r+=amp*math.exp(-(ad(a,ca+.10*sin(5*t+ca))/width)**2)*start*bulb
            if j<4:r*=.96+.04*j/4
            row.append((r*cos(a),r*sin(a),z))
        rings.append(row)
    # rounded lip, sloped inner wall and melted well contiguous with the outer wall
    for r,drop,rf in [(.044,.003,.8),(.038,.008,.5),(.030,.018,.28),(.020,.023,.1),(.009,.024,0),(.002,.024,0)]:
        rings.append([(r*cos(a),r*sin(a),z0+H-drop+rim(a)*rf) for a in [i*2*pi/N for i in range(N)]])
    ringmesh("Wax_Continuous_Melted",rings,wax)
    # turned antique holder with an actual hollow drip dish profile and recessed socket
    lathe("Brass_Drip_Tray",(0,0,0),[(.073,0),(.095,.004),(.114,.010),(.127,.017),(.132,.025),(.132,.033),(.128,.038),(.122,.037),(.117,.027),(.100,.022),(.079,.023),(.060,.026),(.047,.028)],brass,96)
    lathe("Holder_Socket",(0,0,.024),[(.068,0),(.070,.006),(.056,.014),(.054,.032),(.060,.04),(.060,.047),(.050,.047),(.047,.035),(.047,.009)],brass,64)
    # Hand grip joins tray in two places.
    tube("Holder_Handle",[(.123*(1-t)+.056*t+.075*sin(pi*t),0,.027+.036*t+.043*sin(pi*t)) for t in [i/48 for i in range(49)]],.009,brass)
    for z,r in [(.032,.127),(.065,.058)]:
        tube("Holder_Incised_Rim",[(r*cos(2*pi*i/120),r*sin(2*pi*i/120),z) for i in range(120)],.0015,iron,True)
    tube("Wick",[(0,0,.255),(.002,0,.274),(.004,.002,.292),(.008,.003,.302)],.0026,wick)
    marker("FLAME_VFX",(.008,.003,.304));marker("SMOKE_VFX",(.008,.003,.33))
def counter():
    W=1.84;D=.70
    # closed front carcass, with full-width rails covering all construction seams
    smoothbox("Solid_Front",(0,-.32,.52),(1.79,.085,.91),wood,.009)
    for x in [-.875,.875]:
        smoothbox("End_Panel",(x,.006,.525),(.12,.71,.93),wood,.012)
        smoothbox("End_Foot",(x,0,.075),(.15,.75,.15),wood,.012)
        # rear-side and front-side posts are actual joinery
        for y in [-.33,.31]:smoothbox("Corner_Stile",(x,y,.51),(.13,.11,.88),wood,.011)
    smoothbox("Countertop",(0,0,1.035),(1.99,.83,.11),topwood,.024)
    smoothbox("Countertop_Edge",(0,0,.973),(1.94,.79,.045),trim,.012)
    smoothbox("Base_Moulding",(0,-.337,.075),(1.92,.125,.15),wood,.015)
    smoothbox("Upper_Apron",(0,-.332,.91),(1.86,.11,.125),wood,.010)
    for x in [-.60,0,.60]:
        smoothbox("Raised_Panel",(x,-.371,.51),(.545,.048,.62),wood,.014)
        moulding("Panel_Outer",x,-.397,.51,.50,.57,trim,.010)
        # symmetrical pointed arch with bilateral carved tracery
        pts=[(x-.165,-.409,.255),(x-.165,-.409,.54)]
        pts.extend((x-.165+.165*t,-.409,.54+.225*sin(t*pi/2)) for t in [i/24 for i in range(1,25)])
        pts.extend((x+.165*t,-.409,.54+.225*cos(t*pi/2)) for t in [i/24 for i in range(1,25)])
        pts.append((x+.165,-.409,.255))
        tube("Lancet_Carving",pts,.010,trim,True)
        rosette("Panel_Rosette",x,-.420,.49,.061,brass)
        for side in [-1,1]:
            p=[(x+side*(.035+.075*sin(pi*t)),-.421,.31+.12*t) for t in [i/32 for i in range(33)]]
            tube("Carved_Leaf",p,.005,trim)
    for x in [-.30,.30]:smoothbox("Front_Panel_Divider",(x,-.368,.51),(.055,.060,.68),wood,.008)
    # rear drawers with no unintentional open slot above them
    smoothbox("Rear_Upper_Rail",(0,.326,.931),(1.64,.08,.078),wood,.008)
    smoothbox("Rear_Lower_Rail",(0,.326,.704),(1.64,.08,.050),wood,.008)
    smoothbox("Rear_Center_Stile",(0,.326,.817),(.073,.08,.20),wood,.006)
    for n,x in enumerate([-.422,.422],1):
        p="Drawer_%d_"%n
        # drawer face fitted into actual frame; hollow interior, five structural walls
        smoothbox(p+"Front",(x,.363,.817),(.764,.052,.174),wood,.009)
        smoothbox(p+"Bottom",(x,.075,.748),(.730,.49,.025),wood,.004)
        for q in [-1,1]:smoothbox(p+"Side",(x+q*.351,.075,.806),(.027,.49,.13),wood,.004)
        smoothbox(p+"Back",(x,-.158,.806),(.705,.025,.13),wood,.004)
        for k in [-1,1]:orb(p+"HandleMount",(x+k*.076,.392,.817),(.018,.009,.018),brass)
        tube(p+"Pull",[(x-.076,.397,.817),(x-.076,.423,.817),(x+.076,.423,.817),(x+.076,.397,.817)],.010,brass)
        marker("DRAWER_%d_GRIP"%n,(x,.423,.817))
    smoothbox("Rear_Shelf",(0,.015,.365),(1.65,.62,.055),wood,.008)
    smoothbox("Shelf_Front_Edge",(0,.32,.365),(1.65,.035,.067),trim,.006)
    marker("DRAWER_LEFT_GRIP",(-.422,.423,.817));marker("DRAWER_RIGHT_GRIP",(.422,.423,.817))

def camera_at(p,target):
    bpy.ops.object.camera_add(location=p);o=bpy.context.object;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler();o.data.type="ORTHO";bpy.context.scene.camera=o;return o
def light(p,target,power,size,color):
    bpy.ops.object.light_add(type="AREA",location=p);o=bpy.context.object;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler();o.data.energy=power;o.data.shape="DISK";o.data.size=size;o.data.color=color

def fix_mesh(o):
    import bmesh
    bm=bmesh.new();bm.from_mesh(o.data)
    if bm.verts:
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7)
        bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=1e-7)
        boundary=[e for e in bm.edges if e.is_boundary]
        if boundary:bmesh.ops.holes_fill(bm,edges=boundary,sides=0)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(o.data);bm.free();o.data.update()
    # Real wood scan is horizontal; align grain to each actual board's longest dimension.
    if not any(m and m.name in ("Dark scanned hardwood","Dark satin hardwood","Dark endgrain") for m in o.data.materials):return
    uvdata=o.data.uv_layers.active.data if o.data.uv_layers.active else o.data.uv_layers.new(name="UVMap").data
    if o.name.startswith("Frame_Continuous"):
        for l in uvdata:
            u,v=l.uv;l.uv=(v*5.5,u*.45)
        return
    dims=[max(v.co[a] for v in o.data.vertices)-min(v.co[a] for v in o.data.vertices) for a in range(3)]
    major=max(range(3),key=lambda a:dims[a])
    offset=(sum(ord(c) for c in o.name)%79)/97
    for p in o.data.polygons:
        normal=max(range(3),key=lambda a:abs(p.normal[a]))
        axes=[a for a in range(3) if a!=normal]
        u=major if major in axes else max(axes,key=lambda a:dims[a])
        v=next(a for a in axes if a!=u)
        for li in p.loop_indices:
            co=o.data.vertices[o.data.loops[li].vertex_index].co
            uvdata[li].uv=(co[u]/.8+offset,co[v]/.38+offset*.3)

def export(name,fn):
    reset();fn();objects=list(bpy.context.scene.objects);d=ROOT/name;d.mkdir(exist_ok=True)
    meshobjs=[o for o in objects if o.type=="MESH"]
    for o in meshobjs:fix_mesh(o)
    # Normalize normals on closed custom meshes and keep components named for editing.
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshobjs:o.select_set(True)
    bpy.context.view_layer.objects.active=meshobjs[0]
    bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT");bpy.ops.mesh.normals_make_consistent(inside=False);bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.scene.unit_settings.system="METRIC"
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:o.select_set(True)
    bpy.ops.wm.obj_export(filepath=str(d/(name+".obj")),export_selected_objects=True,export_materials=True,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(d/(name+".glb")),export_format="GLB",use_selection=True)
    bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(d/(name+".blend")))
    bounds=[o.matrix_world@Vector(v) for o in meshobjs for v in o.bound_box]
    lo=Vector(tuple(min(v[i] for v in bounds) for i in range(3)));hi=Vector(tuple(max(v[i] for v in bounds) for i in range(3)));center=(lo+hi)*.5
    s=max(hi-lo);s=max(s,.35)
    stats={"objects":len(meshobjs),"triangles":sum(len(o.data.polygons) for o in meshobjs),"bounds_m":[list(lo),list(hi)],"anchors":[o.name for o in objects if o.type=="EMPTY"]}
    for o in meshobjs:o.data.calc_loop_triangles()
    stats["triangles"]=sum(len(o.data.loop_triangles) for o in meshobjs)
    import bmesh
    stats["mesh_checks"]={}
    for o in meshobjs:
        bm=bmesh.new();bm.from_mesh(o.data)
        stats["mesh_checks"][o.name]={"boundary_edges":sum(e.is_boundary for e in bm.edges),"nonmanifold_edges":sum(not e.is_manifold for e in bm.edges),"zero_area_faces":sum(f.calc_area()<1e-12 for f in bm.faces)}
        bm.free()
    stats["check_totals"]={k:sum(v[k] for v in stats["mesh_checks"].values()) for k in ("boundary_edges","nonmanifold_edges","zero_area_faces")}
    (d/"manifest.json").write_text(json.dumps(stats,indent=2))
    box("Studio_Floor",(center.x,center.y,lo.z-.055),(s*200,s*200,.1),floor,.01)
    cam=camera_at(center+Vector((s*1.45,-s*2.6,s*.9)),center);cam.data.ortho_scale=s*1.45
    light(center+Vector((s,-s*2,s*2.1)),center,350*s*s,s*1.6,(1,.80,.60))
    light(center+Vector((-s*1.6,-s*.7,s)),center,220*s*s,s*1.1,(.76,.85,1))
    light(center+Vector((s*.8,s*1.5,s*1.6)),center,380*s*s,s,(1,.67,.42))
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=32;scene.cycles.use_denoising=True
    scene.world.color=(.06,.06,.06);scene.view_settings.exposure=-.25;scene.render.resolution_x=768;scene.render.resolution_y=768;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.filepath=str(d/"front.png");bpy.ops.render.render(write_still=True)
    cam.location=center+Vector((-s*1.45,s*2.6,s*.9));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(d/"back.png");bpy.ops.render.render(write_still=True)
    cam.location=center+Vector((s*1.7,-s*.4,s*2.1));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();scene.render.filepath=str(d/"detail.png");bpy.ops.render.render(write_still=True)
for name,fn in [("01_Door",door),("02_Bookcase",shelf),("03_Armchair",chair),("04_Candle",candle),("05_Counter",counter)]:
    export(name,fn)
print("FIVE_ASSETS_COMPLETE",flush=True)
