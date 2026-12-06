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
sources={a:maps(a) for a in ["fine_grained_wood","wood_table_worn","brown_leather","leather_red_02"]}
# Artistic grading of real scanned color maps, keeping the originals untouched.
from PIL import Image
for a, factors in {"fine_grained_wood":(.67,.56,.47),"wood_table_worn":(.73,.62,.52),"brown_leather":(.76,.65,.53),"leather_red_02":(.75,.39,.43)}.items():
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
    d=bpy.data.curves.new(n,"CURVE");d.dimensions="3D";d.resolution_u=12;d.bevel_depth=r;d.bevel_resolution=3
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
def camera_at(p,target):
    bpy.ops.object.camera_add(location=p);o=bpy.context.object;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler();o.data.type="ORTHO";bpy.context.scene.camera=o;return o
def light(p,target,power,size,color):
    bpy.ops.object.light_add(type="AREA",location=p);o=bpy.context.object;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler();o.data.energy=power;o.data.shape="DISK";o.data.size=size;o.data.color=color
def export(name,fn):
    reset();fn();objects=list(bpy.context.scene.objects);d=ROOT/name;d.mkdir(exist_ok=True)
    meshobjs=[o for o in objects if o.type=="MESH"]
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
    (d/"manifest.json").write_text(json.dumps(stats,indent=2))
    box("Studio_Floor",(center.x,center.y,lo.z-.055),(s*5,s*5,.1),floor,.01)
    cam=camera_at(center+Vector((s*1.45,-s*2.6,s*.9)),center);cam.data.ortho_scale=s*1.45
    light(center+Vector((s,-s*2,s*2.1)),center,350*s*s,s*1.6,(1,.80,.60))
    light(center+Vector((-s*1.6,-s*.7,s)),center,220*s*s,s*1.1,(.76,.85,1))
    light(center+Vector((s*.8,s*1.5,s*1.6)),center,380*s*s,s,(1,.67,.42))
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=16;scene.cycles.use_denoising=True
    scene.world.color=(.085,.085,.085);scene.render.resolution_x=720;scene.render.resolution_y=720;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.filepath=str(d/"front.png");bpy.ops.render.render(write_still=True)
    cam.location=center+Vector((-s*1.45,s*2.6,s*.9));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(d/"back.png");bpy.ops.render.render(write_still=True)
for name,fn in [("01_Door",door),("02_Bookcase",shelf),("03_Armchair",chair),("04_Candle",candle),("05_Counter",counter)]:
    export(name,fn)
print("FIVE_ASSETS_COMPLETE",flush=True)
