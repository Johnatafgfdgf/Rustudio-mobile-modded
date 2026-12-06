import bpy, math, random, os, sys, json, urllib.request, pathlib
from mathutils import Vector
from math import sin,cos,pi,sqrt
ROOT=pathlib.Path(os.environ.get("ASSET_OUT","expansion_v21")).resolve()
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


# Expansion 06–10; all dimensions in meters, export at 3 Roblox studs/m.
from mathutils import Matrix
import bmesh, collections
wood=mat("Dark scanned hardwood",(.12,.06,.03),asset="dark_wood")
topwood=mat("Dark satin hardwood",(.15,.08,.04),asset="wood_table_worn")
trim=mat("Dark endgrain",(.08,.04,.02),asset="fine_grained_wood")
brass.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.24,.12,.039,1)
brass.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=.42
stone=mat("Weathered warm limestone",(.26,.22,.18),.89)
soot=mat("Soot darkened firebrick",(.055,.04,.029),.93)
bark=mat("Dark rough bark",(.11,.047,.018),asset="dark_wood")
endwood=mat("Split timber endgrain",(.32,.19,.083),asset="fine_grained_wood")
ivory=mat("Antique dial enamel",(.63,.49,.29),.43)
ink=mat("Dark oxidized clock paint",(.025,.018,.013),.6)
# Bake deterministic stone albedo and roughness using multiscale noise into actual images.
import numpy as np
from PIL import Image, ImageFilter
gen=np.random.default_rng(86)
field=np.zeros((512,512),np.float32)
for n,a in [(8,.5),(32,.28),(128,.16),(512,.06)]:
    p=Image.fromarray(gen.integers(0,256,(n,n),dtype=np.uint8)).resize((512,512),Image.Resampling.BICUBIC)
    field+=a*np.asarray(p)/255
rgb=np.stack([np.clip((.58+field*.55)*x,0,1) for x in (.53,.46,.37)],axis=2)
for name,arr in [("stone_color",(rgb*255).astype("uint8")),("stone_rough",((.77+field*.18)*255).astype("uint8"))]:
    Image.fromarray(arr).save(TEX/(name+".png"))
nodes=stone.node_tree.nodes;links=stone.node_tree.links;bs=nodes.get("Principled BSDF")
for name,sock in [("stone_color","Base Color"),("stone_rough","Roughness")]:
    tex=nodes.new("ShaderNodeTexImage");tex.image=bpy.data.images.load(str(TEX/(name+".png")))
    if sock=="Roughness":tex.image.colorspace_settings.name="Non-Color"
    links.new(tex.outputs["Color"],bs.inputs[sock])
def grp(g,fn,*args,**kwargs):
    o=fn(g+"__"+args[0],*args[1:],**kwargs);o["group"]=g;return o
def bx(g,n,p,s,m=wood,b=.012):return grp(g,box,n,p,s,m,b)
def tb(g,n,pts,r,m=trim,cyc=False):return grp(g,tube,n,pts,r,m,cyc)
def ex(g,n,outline,y,t,m=wood,b=.008):return grp(g,extrude_xz,n,outline,y,t,m,b)
def ball(g,n,p,s,m):return grp(g,orb,n,p,s,m)
def turn(g,n,p,profile,m=wood,N=36):return grp(g,lathe,n,p,profile,m,N)
def rose(g,n,x,y,z,r,m=brass):
    pts=[(x+r*(.78+.22*cos(8*t))*cos(t),y,z+r*(.78+.22*cos(8*t))*sin(t)) for t in [i*2*pi/48 for i in range(48)]]
    tb(g,n,pts,r*.065,m,True);ball(g,n+"Boss",(x,y-.007,z),(r*.18,.01,r*.18),m)
def beam(g,n,a,b,r,m):
    return tb(g,n,[a,b],r,m)
def rail(g,n,p,s,m=wood):
    return bx(g,n,p,s,m,.01)
def panel(g,x,y,z,w,h,m=wood):
    bx(g,"Panel",(x,y,z),(w,.035,h),m,.018)
    tb(g,"Moulding",[(x-w*.44,y-.025,z-h*.44),(x+w*.44,y-.025,z-h*.44),(x+w*.44,y-.025,z+h*.44),(x-w*.44,y-.025,z+h*.44)],.008,trim,True)
def arch(g,n,x,y,z,w,h,r,m):
    pts=[(x-w/2,y,z),(x-w/2,y,z+h-w/2)]+[(x+w/2*cos(pi-i*pi/32),y,z+h-w/2+w/2*sin(pi-i*pi/32)) for i in range(1,33)]+[(x+w/2,y,z)]
    return tb(g,n,pts,r,m)
def desk():
    for x in [-.68,.68]:
        for y in [-.29,.29]:
            turn("Static","TurnedLeg",(x,y,0),[(.053,0),(.065,.018),(.065,.040),(.047,.065),(.038,.10),(.048,.145),(.041,.20),(.052,.54),(.073,.62),(.064,.71),(.054,.76)],wood)
            turn("Static","FootRing",(x,y,.045),[(.047,0),(.054,.006),(.054,.014),(.046,.022)],trim,32)
    for y in [-.30,.30]:
        bx("Static","Apron",(0,y,.70),(1.43,.10,.18),wood,.014)
        bx("Static","ApronTrim",(0,y,.62),(1.44,.11,.035),trim,.007)
        for x in [-.47,0,.47]:rose("Static","Rosette",x,y-.056 if y<0 else y+.056,.71,.034,brass)
        for side in [-1,1]:
            tb("Static","ApronBead",[(-.65,y+side*.053,.756),(.65,y+side*.053,.756)],.006,trim)
    for x in [-.68,.68]:
        bx("Static","SideApron",(x,0,.70),(.10,.61,.18),wood,.012)
        bx("Static","SideStretcher",(x,0,.24),(.055,.61,.06),trim,.009)
    bx("Static","RearStretcher",(0,.29,.24),(1.36,.065,.07),wood,.012)
    bx("Static","Top",(0,0,.83),(1.62,.82,.10),topwood,.035)
    bx("Static","TopLip",(0,0,.776),(1.58,.78,.035),trim,.009)
    for x in [-.68,.68]:
        for y in [-.29,.29]:
            bx("Static","LegSocket",(x,y,.735),(.13,.13,.10),wood,.012)
    # Desk book: pages, spine, and a separate hinged cover. Closed cover opens toward left.
    bx("Static","BookPages",(0,-.035,.905),(.33,.255,.045),paper,.004)
    for i in range(5):
        bx("Static","PageLayer",(0,-.035,.889+i*.007),(.331,.256,.0018),ivory,.0004)
    bx("Static","BookBottom",(0,-.035,.882),(.355,.276,.014),leather,.003)
    bx("Static","BookSpine",(-.168,-.035,.91),(.025,.27,.055),brown,.008)
    bx("Cover","BookCover",(0,-.035,.936),(.355,.276,.015),leather,.003)
    bx("Cover","TitlePlaque",(0,-.035,.945),(.13,.07,.004),brass,.003)
    bx("Cover","TitleInset",(0,-.035,.9475),(.115,.055,.0015),brown,.001)
    for x in [-.151,.151]:
        for y in [-.151,.081]:bx("Cover","CornerFitting",(x,y,.945),(.027,.027,.005),brass,.003)
    for x in [-.14,.14]:
        bx("Cover","GiltBorder",(x,-.035,.945),(.003,.22,.002),brass,.0005)
    for y in [-.145,.075]:bx("Cover","GiltBorder",(0,y,.945),(.28,.003,.002),brass,.0005)
    for i in range(7):bx("Static","PrintedLine",(.008,-.12+i*.027,.928),(.24-(i%3)*.025,.003,.001),ink,0)
def ladder():
    # Compact library bay; rail is supported by frame, ladder carriage can slide left/right.
    for x in [-.87,.87]:
        bx("Static","Post",(x,.17,1.25),(.14,.34,2.50),wood,.015)
        bx("Static","Capital",(x,.16,2.39),(.21,.42,.13),trim,.016)
        bx("Static","Base",(x,.16,.085),(.21,.43,.17),trim,.016)
    bx("Static","Back",(0,.30,1.25),(1.68,.06,2.44),wood,.008)
    for x in [-.69,.69]:bx("Static","RearStile",(x,.333,1.25),(.10,.045,2.39),trim,.007)
    for z in [.16,1.23,2.34]:
        bx("Static","RearRail",(0,.333,z),(1.48,.045,.085),trim,.005)
        for x in [-.69,.69]:bx("Static","RearJoineryBlock",(x,.347,z),(.11,.027,.095),trim,.004)
    for i in range(8):bx("Static","BackBoard",(i*.20-.70,.318,1.25),(.198,.018,2.34),wood,.0015)
    for z in [.14,.68,1.22,1.76,2.30]:
        bx("Static","Shelf",(0,.13,z),(1.69,.38,.08),topwood,.012)
        bx("Static","ShelfLip",(0,-.074,z),(1.70,.045,.10),trim,.012)
    bx("Static","Crown",(0,.13,2.50),(1.98,.48,.12),wood,.02)
    for z in [.18,.72,1.26,1.80]:
        x=-.76
        while x<.70:
            w=random.uniform(.055,.12);h=random.uniform(.23,.43)
            if x+w>.78:break
            m=random.choice([leather,brown,green,blue])
            bx("Static","Book",(x+w/2,.07,z+h/2),(w,.23,h),m,.006)
            bx("Static","Pages",(x+w/2,.078,z+h-.008),(w*.83,.18,.014),paper,.002)
            for t in [.17,.82]:bx("Static","SpineBand",(x+w/2,-.049,z+h*t),(w,.007,.012),brass,.001)
            x+=w+.007
    beam("Static","Rail",(-.91,-.21,2.25),(.91,-.21,2.25),.025,iron)
    for x in [-.90,.90]:ball("Static","RailStop",(x,-.21,2.25),(.032,.044,.044),brass)
    for x in [-.78,.78]:
        bx("Static","RailMount",(x,-.075,2.25),(.09,.035,.13),iron,.005)
        beam("Static","RailBracket",(x,-.06,2.25),(x,-.21,2.25),.024,iron)
        beam("Static","DiagonalBracket",(x,-.075,2.18),(x,-.21,2.25),.012,iron)
    def yy(z):return -.77+.56*z/2.25
    for x in [-.23,.23]:
        beam("Ladder","Stile",(x,yy(.08),.08),(x,yy(2.27),2.27),.048,wood)
        beam("Ladder","BrassInlay",(x,yy(.1)-.039,.1),(x,yy(2.23)-.039,2.23),.005,brass)
        # Wheel hubs, retained guide hooks and axles connect the ladder to the rail.
        for label,y,z,r in [("Roller",-.21,2.313,.040),("FootWheel",yy(.055),.055,.055)]:
            bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=.044,location=(x,y,z),rotation=((pi/2,0,0) if label=="Roller" else (0,pi/2,0)))
            o=bpy.context.object;o.name="Ladder__"+label;o["group"]="Ladder";setmat(o,iron);bevel(o,.004);uv(o)
            ball("Ladder","Axle",(x,y-.029,z),(.019,.012,.019),brass) if label=="Roller" else ball("Ladder","Axle",(x+.029,y,z),(.012,.019,.019),brass)
        tb("Ladder","RailHook",[(x,yy(2.13),2.13),(x,-.268,2.24),(x,-.255,2.30),(x,-.21,2.318),(x,-.159,2.29)],.012,iron)
        bx("Ladder","WheelFork",(x,yy(.10),.108),(.075,.08,.082),iron,.005)
    for i in range(9):
        z=.20+i*.22;bx("Ladder","Rung",(0,yy(z),z),(.50,.115,.052),topwood,.009)
        for x in [-.23,.23]:ball("Ladder","RungPeg",(x,yy(z)-.04,z),(.013,.007,.013),brass)
def cabinet():
    bx("Static","Back",(0,.235,1.02),(1.32,.055,1.95),wood,.01)
    for i in range(7):bx("Static","RearBoard",(i*.18-.54,.264,1.02),(.178,.018,1.84),wood,.0015)
    for x in [-.60,.60]:bx("Static","RearStile",(x,.282,1.02),(.09,.044,1.92),trim,.008)
    for z in [.14,1.03,1.91]:
        bx("Static","RearCrossrail",(0,.282,z),(1.28,.044,.085),trim,.005)
        for x in [-.60,.60]:bx("Static","RearJoineryBlock",(x,.296,z),(.10,.028,.095),trim,.004)
    for x in [-.66,.66]:
        bx("Static","Side",(x,0,1.02),(.11,.49,1.95),wood,.017)
        bx("Static","Pilaster",(x,-.258,1.02),(.10,.06,1.84),trim,.012)
        for z in [.15,1.90]:bx("Static","Capital",(x,-.26,z),(.15,.085,.08),wood,.01)
    for z in [.12,.65,1.17,1.68,1.98]:bx("Static","Shelf",(0,0,z),(1.32,.48,.065),topwood,.009)
    for z,w,d,h in [(2.01,1.42,.55,.09),(2.08,1.48,.58,.07),(.055,1.45,.55,.11)]:
        bx("Static","Moulding",(0,0,z),(w,d,h),wood,.015)
    for side,g in [(-1,"DoorL"),(1,"DoorR")]:
        x=side*.315
        bx(g,"Core",(x,-.278,1.04),(.602,.055,1.82),wood,.009)
        for z in [.47,1.36]:panel(g,x,-.313,z,.52,.70)
        arch(g,"Lancet",x,-.343,.21,.35,.54,.009,trim)
        arch(g,"Lancet",x,-.343,1.09,.35,.56,.009,trim)
        rose(g,"Rosette",x,-.35,1.36,.053)
        hx=side*.09
        ball(g,"Backplate",(hx,-.351,1.02),(.043,.015,.077),brass)
        tb(g,"Pull",[(hx,-.364,.985),(hx,-.395,.995),(hx,-.395,1.045),(hx,-.364,1.055)],.012,brass)
        for z in [.38,1.68]:
            bx(g,"HingeLeaf",(side*.595,-.306,z),(.06,.027,.10),iron,.004)
            bx("Static","HingeMount",(side*.645,-.302,z),(.048,.025,.10),iron,.004)
            turn("Static","HingePin",(side*.610,-.302,z-.055),[(.012,0),(.018,.01),(.018,.10),(.012,.11)],iron,20)
        for z in [.47,1.36]:
            # Inner face is also framed; avoid a raw slab when opened.
            tb(g,"InnerPanel",[(x-.22,-.247,z-.30),(x+.22,-.247,z-.30),(x+.22,-.247,z+.30),(x-.22,-.247,z+.30)],.006,trim,True)
    # small removable box as a separate object inside the lower shelf
    bx("Box","Case",(0,.03,.238),(.29,.24,.17),brown,.018)
    bx("Box","Lid",(0,.03,.33),(.31,.25,.035),wood,.011)
    bx("Box","Latch",(0,-.10,.28),(.05,.018,.065),brass,.006)
def clock():
    bx("Static","Back",(0,.125,1.06),(.55,.045,2.05),wood,.012)
    for x in [-.22,.22]:bx("Static","RearFrame",(x,.154,1.10),(.065,.025,1.85),trim,.006)
    for z in [.30,1.46,1.95]:bx("Static","RearRail",(0,.154,z),(.50,.025,.06),trim,.006)
    for x in [-.275,.275]:
        bx("Static","Side",(x,0,1.07),(.075,.30,2.06),wood,.012)
        for y in [-.10,.10]:turn("Static","Foot",(x*.84,y,0),[(.058,0),(.074,.019),(.068,.045),(.052,.065),(.070,.105),(.065,.145)],wood,28)
        bx("Static","FlutedColumn",(x,-.165,1.10),(.055,.055,1.78),trim,.012)
    for z,w,d,h in [(.18,.65,.38,.12),(.27,.60,.34,.07),(1.49,.60,.34,.08),(1.95,.65,.38,.10),(2.06,.71,.42,.07)]:
        bx("Static","Rail",(0,0,z),(w,d,h),wood,.013)
    # architectural crown and dial panel
    ex("Static","Crown",[(-.32,2.09),(.32,2.09),(.32,2.13)]+[(.32*cos(i*pi/24),2.13+.20*sin(i*pi/24)) for i in range(1,25)],0,.30,wood,.012)
    tb("Static","CrownTrim",[(.297*cos(pi*i/48),-.159,2.13+.185*sin(pi*i/48)) for i in range(49)],.011,trim)
    tb("Static","CrownRearTrim",[(.297*cos(pi*i/48),.159,2.13+.185*sin(pi*i/48)) for i in range(49)],.011,trim)
    bx("Static","DialPanel",(0,-.115,1.73),(.49,.08,.45),wood,.012)
    def disk(g,n,x,y,z,r,d,m):
        # cylinder rotates from Blender Z to Y.
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=d,location=(x,y,z),rotation=(pi/2,0,0))
        o=bpy.context.object;o.name=g+"__"+n;o["group"]=g;setmat(o,m);active(o);bpy.ops.object.transform_apply(location=False,rotation=True,scale=True);bevel(o,.002);uv(o);return o
    disk("Static","Dial",0,-.166,1.73,.215,.023,ivory)
    disk("Static","DialHub",0,-.185,1.73,.025,.012,brass)
    tb("Static","DialRim",[(.228*cos(t),-.184,1.73+.228*sin(t)) for t in [i*2*pi/96 for i in range(96)]],.012,brass,True)
    for i in range(60):
        a=i*2*pi/60;r1=.177 if i%5==0 else .191;r2=.203
        beam("Static","Tick",(r1*sin(a),-.181,1.73+r1*cos(a)),(r2*sin(a),-.181,1.73+r2*cos(a)),.0028 if i%5==0 else .0013,ink)
    # Engraved-looking raised Roman indices and two meshing wheels in the movement chamber.
    for i,label in enumerate(["XII","I","II","III","IV","V","VI","VII","VIII","IX","X","XI"]):
        a=i*pi/6;d=bpy.data.curves.new("Numeral","FONT");d.body=label;d.align_x="CENTER";d.align_y="CENTER";d.size=.031;d.extrude=.0006
        o=bpy.data.objects.new("Static__Numeral",d);bpy.context.collection.objects.link(o);o.location=(.147*sin(a),-.183,1.73+.147*cos(a));o.rotation_euler=(pi/2,0,0);o["group"]="Static";setmat(o,ink);active(o);bpy.ops.object.convert(target="MESH")
    for g,x,z,r in [("GearA",-.090,1.35,.082),("GearB",.077,1.35,.073)]:
        outline=[]
        for i in range(48):
            a=i*2*pi/48;rr=r*(1 if i%4 in [1,2] else .80)
            outline.append((x+rr*cos(a),z+rr*sin(a)))
        ex(g,"Gear",outline,-.097,.015,brass,.0015)
        disk(g,"Hub",x,-.109,z,.022,.012,iron)
        disk("Static","AxleSupport",x,-.055,z,.025,.07,iron)
    for g,L,W,y in [("Hour",.116,.014,-.194),("Minute",.171,.010,-.205)]:
        ex(g,"Hand",[(-W,-.035+1.73),(W,-.035+1.73),(W*.7,1.73+L*.72),(0,1.73+L),(-W*.7,1.73+L*.72)],y,.006,iron,.001)
        ball(g,"Hub",(0,y-.005,1.73),(.018,.009,.018),brass)
    # Open-front pendulum chamber with decorative hinged lower frame (no transparent glass dependency).
    for x in [-.222,.222]:bx("Hatch","Stile",(x,-.169,.86),(.045,.045,1.14),wood,.009)
    for z in [.30,1.43]:bx("Hatch","Rail",(0,-.169,z),(.49,.045,.052),wood,.009)
    ball("Hatch","Latch",(.202,-.198,.88),(.015,.01,.026),brass)
    for z in [.43,1.29]:
        bx("Static","HatchHingeMount",(-.248,-.165,z),(.045,.035,.066),iron,.004)
        bx("Hatch","HatchHingeLeaf",(-.22,-.19,z),(.045,.022,.066),iron,.004)
    bx("Static","PendulumBearing",(0,-.04,1.45),(.12,.12,.065),iron,.008)
    beam("Pendulum","Rod",(0,-.04,1.43),(0,-.04,.52),.012,brass)
    disk("Pendulum","Bob",0,-.055,.55,.112,.045,brass)
    disk("Pendulum","BobInset",0,-.083,.55,.080,.012,brass)
    # exposed winding weights and a pair of gears in upper chamber
    for x,z in [(-.15,.91),(.15,.81)]:
        beam("Static","WeightChain",(x,.04,1.47),(x,.04,z+.12),.004,iron)
        turn("Static","Weight",(x,.04,z-.08),[(.036,0),(.048,.025),(.048,.20),(.036,.22)],brass,24)
def fireplace():
    # Complete masonry opening: sides, lintel, hearth and rear brick wall, no solid block across opening.
    bx("Static","Hearth",(0,-.12,.09),(1.93,.92,.18),stone,.035)
    bx("Static","Back",(0,.28,.90),(1.88,.18,1.52),stone,.008)
    bx("Static","FireboxLiner",(0,.177,.82),(1.18,.027,1.25),soot,.004)
    for x in [-.575,.575]:bx("Static","SideLiner",(x,.02,.68),(.028,.31,.98),soot,.003)
    bx("Static","RearUpperFill",(0,.28,1.57),(1.91,.19,.22),stone,.006)
    for z in [.38,.67,.96,1.25,1.54]:
        bx("Static","RearMortarJoint",(0,.372,z),(1.85,.005,.008),soot,.001)
        for x in [-.46,.46]:bx("Static","RearVerticalJoint",(x,.372,z-.14),(.008,.005,.27),soot,.001)
    for x in [-.77,.77]:
        bx("Static","Jamb",(x,.04,.76),(.37,.55,1.38),stone,.024)
        bx("Static","Plinth",(x,-.03,.24),(.43,.62,.20),stone,.008)
        bx("Static","ColumnBase",(x,-.28,.31),(.25,.15,.15),stone,.007)
        turn("Static","CarvedColumn",(x,-.28,.36),[(.082,0),(.09,.03),(.062,.10),(.062,.71),(.095,.76),(.10,.82),(.10,.86)],stone)
        for z in [.48,.76,1.04]:bx("Static","MasonryJoint",(x,-.245,z),(.35,.011,.009),soot,.001)
    # Arch of wedge stones surrounds a genuinely open firebox.
    R=.60;th=.22;spring=.81
    for i in range(13):
        a=i*pi/13+.009;b=(i+1)*pi/13-.009
        outline=[(R*cos(a),spring+R*sin(a)),((R+th)*cos(a),spring+(R+th)*sin(a)),((R+th)*cos(b),spring+(R+th)*sin(b)),(R*cos(b),spring+R*sin(b))]
        ex("Static","Voussoir",outline,-.19,.36,stone,.008)
    # Shaped continuous spandrel behind the visible arch; never fill the fireplace opening.
    inner=.594
    for sign in [-1,1]:
        pts=[(0,1.60),(.96,1.60),(.96,.81),(.60,.81)]
        pts += [(inner*cos(i*pi/48),.81+inner*sin(i*pi/48)) for i in range(1,25)]
        ex("Static","SpandrelFill",[(sign*x,z) for x,z in pts],.005,.35,stone,.003)
    for x in [-.77,.77]:
        bx("Static","UpperSideClosure",(x,.055,1.535),(.38,.55,.19),stone,.006)
        bx("Static","ColumnCapital",(x,-.28,1.23),(.25,.19,.11),stone,.008)
    bx("Static","MantelBeam",(0,.01,1.68),(1.98,.66,.17),stone,.024)
    bx("Static","MantelShelf",(0,-.02,1.80),(2.12,.78,.12),stone,.035)
    for x in [-.55,0,.55]:rose("Static","MantelRosette",x,-.33,1.68,.045,stone)
    for j in range(6):
        z=.23+j*.18
        for x in [-.45,-.15,.15,.45]:
            xx=x+(.075 if j%2 else 0)
            if abs(xx)<.54:bx("Static","FireBrick",(xx,.157,z),(.292,.035,.173),soot,.003)
    # iron grate, separate logs with irregular closed bark profiles, exposed end grain.
    for x in [-.48,.48]:bx("Static","Andiron",(x,-.035,.25),(.055,.52,.10),iron,.008)
    for y in [-.23,-.04,.15]:beam("Static","GrateBar",(-.49,y,.28),(.49,y,.28),.019,iron)
    for idx,(x,y,z,ang) in enumerate([(-.14,-.08,.36,.25),(.13,.06,.38,-.30),(0,-.01,.48,.13)]):
        N=18;L=.70;R=.083;verts=[];faces=[]
        for j in range(5):
            xx=-L/2+j*L/4
            for i in range(N):
                a=i*2*pi/N;r=R*(1+.11*sin(i*2.1+idx)+.08*cos(j*1.6+i))
                verts.append((xx,r*cos(a),r*sin(a)))
        for j in range(4):
            for i in range(N):
                k=j*N+i;l=j*N+(i+1)%N;faces.append((k,l,l+N,k+N))
        faces.extend([tuple(reversed(range(N))),tuple(range(4*N,5*N))])
        o=mesh("Logs__Log",verts,faces,bark,True);o["group"]="Logs";o.location=(x,y,z);o.rotation_euler[2]=ang
        # Thin closed cross-section pieces: retain closed bark shell after material batching.
        for sign in [-1,1]:
            bpy.ops.mesh.primitive_cylinder_add(vertices=18,radius=R*.87,depth=.004,location=(x+sign*(L*.5+.001)*cos(ang),y+sign*(L*.5+.001)*sin(ang),z),rotation=(0,pi/2,ang))
            cap=bpy.context.object;cap.name="Logs__Endgrain";cap["group"]="Logs";setmat(cap,endwood);uv(cap)
    # front wrought-iron guard in its own hinged group.
    for x in [-.53,.53]:bx("Guard","Post",(x,-.42,.49),(.025,.028,.58),iron,.004)
    for z in [.22,.77]:beam("Guard","Rail",(-.54,-.42,z),(.54,-.42,z),.015,iron)
    for x in [-.40,-.20,0,.20,.40]:
        beam("Guard","Bar",(x,-.42,.24),(x,-.42,.75),.009,iron)
        tb("Guard","Scroll",[(x+.065*cos(t),-.42,.51+.09*sin(t)) for t in [i*2*pi/32 for i in range(32)]],.008,iron,True)
    ball("Guard","Handle",(.49,-.45,.52),(.026,.018,.026),brass)
    for z in [.30,.69]:
        bx("Static","GuardHingeSupport",(-.568,-.397,z),(.105,.075,.065),iron,.006)
        turn("Guard","GuardHinge",(-.53,-.42,z-.035),[(.017,0),(.022,.008),(.022,.062),(.017,.07)],iron,20)

def group_export(key,name,fn,placement):
    reset();fn();objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    for o in objs:
        active(o);bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
        fix_mesh(o)
    bpy.ops.file.pack_all();d=ROOT/(key+"_"+name);d.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(d/(name+".blend")))
    # Split by material before grouping, so Roblox MeshPart imports are predictable.
    for o in list(objs):
        if len(o.data.materials)>1:
            g=o["group"];active(o);bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT");bpy.ops.mesh.separate(type="MATERIAL");bpy.ops.object.mode_set(mode="OBJECT")
            for q in bpy.context.selected_objects:q["group"]=g
    objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    buckets=collections.defaultdict(list)
    for o in objs:buckets[(o["group"],o.data.materials[0].name)].append(o)
    manifest=[];serial=0;final=[]
    for (g,m),items in sorted(buckets.items()):
        batch=[];count=0
        def finish(batch):
            nonlocal serial
            if not batch:return
            bpy.ops.object.select_all(action="DESELECT")
            for o in batch:o.select_set(True)
            bpy.context.view_layer.objects.active=batch[0];bpy.ops.object.join();o=bpy.context.object
            bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
            vs=[v.co.copy() for v in o.data.vertices]
            lo=Vector(tuple(min(v[i] for v in vs) for i in range(3)));hi=Vector(tuple(max(v[i] for v in vs) for i in range(3)));c=(lo+hi)*.5
            for v in o.data.vertices:v.co-=c
            o.location=c;serial+=1;o.name="LL_"+key+"_"+g+"_%03d"%serial;o.data.name=o.name
            o.data.calc_loop_triangles();bm=bmesh.new();bm.from_mesh(o.data)
            manifest.append({"name":o.name,"group":g,"center":[3*c.x,3*c.z,-3*c.y],"size":[3*(hi.x-lo.x),3*(hi.z-lo.z),3*(hi.y-lo.y)],"triangles":len(o.data.loop_triangles),"open_edges":sum(e.is_boundary for e in bm.edges),"nonmanifold_edges":sum(not e.is_manifold for e in bm.edges),"zero_faces":sum(f.calc_area()<1e-12 for f in bm.faces)})
            bm.free();final.append(o)
        for o in items:
            o.data.calc_loop_triangles();n=len(o.data.loop_triangles)
            if batch and count+n>8500:finish(batch);batch=[];count=0
            batch.append(o);count+=n
        finish(batch)
    # Preview original local coordinates (front and reverse).
    bounds=[o.matrix_world@Vector(v) for o in final for v in o.bound_box];lo=Vector(tuple(min(v[i] for v in bounds) for i in range(3)));hi=Vector(tuple(max(v[i] for v in bounds) for i in range(3)));center=(lo+hi)*.5;s=max(hi-lo)
    bpy.ops.object.select_all(action="DESELECT")
    for o in final:o.select_set(True)
    # Export local asset in game scale, with named pieces centered at the mesh origin.
    for o in final:
        for v in o.data.vertices:v.co*=3
        o.location*=3
    bpy.ops.export_scene.gltf(filepath=str(d/(name+".glb")),export_format="GLB",use_selection=True,export_yup=True)
    for o in final:
        for v in o.data.vertices:v.co/=3
        o.location/=3
    floorObj=box("StudioFloor",(0,0,-.06),(100,100,.10),floor,.004)
    cam=camera_at(center+Vector((s*1.5,-s*2.7,s*.9)),center);cam.data.ortho_scale=s*1.40
    light(center+Vector((s,-s*2,s*2)),center,380*s*s,s*1.5,(1,.86,.7))
    light(center+Vector((-s*1.5,-s*.5,s)),center,250*s*s,s*1.2,(.78,.87,1))
    light(center+Vector((s*.6,s*1.5,s*1.6)),center,350*s*s,s,(1,.71,.45))
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=20;scene.cycles.use_denoising=True;scene.world.color=(.08,.08,.08)
    scene.render.resolution_x=720;scene.render.resolution_y=720;scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
    scene.render.filepath=str(d/"front.png");bpy.ops.render.render(write_still=True)
    cam.location=center+Vector((-s*1.5,s*2.7,s*.9));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();scene.render.filepath=str(d/"back.png");bpy.ops.render.render(write_still=True)
    cam.location=center+Vector((s*1.7,-s*.6,s*.7));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();scene.render.filepath=str(d/"side.png");bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.update()
    old={o:o.matrix_world.copy() for o in final}
    def move(group,pivot,axis,angle):
        d=Matrix.Translation(Vector(pivot))@Matrix.Rotation(angle,4,axis)@Matrix.Translation(-Vector(pivot))
        for o in final:
            if o.get("group")==group:o.matrix_world=d@old[o]
    if key=="06":move("Cover",(-.53/3,-.105/3,2.81/3),'Y',-math.radians(168))
    elif key=="07":
        for o in final:
            if o.get("group")=="Ladder":o.location.x+=1.42/3
    elif key=="08":
        move("DoorL",(-.61,-.302,0),'Z',-math.radians(95));move("DoorR",(.61,-.302,0),'Z',math.radians(95))
    elif key=="09":move("Hatch",(-.22,-.17,0),'Z',-math.radians(95))
    elif key=="10":move("Guard",(-.53,-.42,0),'Z',-math.radians(95))
    cam.location=center+Vector((s*1.4,-s*2.7,s*1.1));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.ortho_scale=s*1.65
    scene.render.filepath=str(d/"open.png");bpy.ops.render.render(write_still=True)
    return {"name":name,"placement":placement,"chunks":manifest}
all_specs={}
for key,name,fn,pos in [("06","Mesa",desk,[-9,0,5]),("07","Escada",ladder,[0,0,12]),("08","Armario",cabinet,[9,0,5]),("09","Relogio",clock,[-12,0,-4]),("10","Lareira",fireplace,[10,0,12])]:
    if os.environ.get("ONLY","") and key not in os.environ["ONLY"].split(","):continue
    all_specs[key]=group_export(key,name,fn,pos)
    print("DONE",key,len(all_specs[key]["chunks"]),flush=True)
(ROOT/"manifest.json").write_text(json.dumps(all_specs,indent=2))
