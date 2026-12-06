import bpy,math,json,pathlib
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from math import sin,cos,pi
O=pathlib.Path("contact_v14");O.mkdir(exist_ok=True)
M=json.loads(pathlib.Path("motion/motion.json").read_text())["clips"]
B=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
V=Vector; up=V((0,1,0))
def trans(p):return Matrix.Translation(p)
def mat(r,i):return Matrix([r[3+i*9+j:3+i*9+j+3] for j in (0,3,6)]).to_4x4()
def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
def rx(a):return Matrix.Rotation(a,4,'X')
def yaw(a):return Matrix.Rotation(a,4,'Y')
def stance(grip,out,d,lat):
    f=-out.normalized();right=f.cross(up).normalized()
    p=grip+out*d-right*lat;p.y=3
    return trans(p)@Matrix((right,up,-f)).transposed().to_4x4()
def toB(m):
    b=B.to_4x4();return b@m@b.inverted()
def pnt(m,v):return m@V(v)
def orient(v,u,axis):
    x=axis-v*axis.dot(v)
    if x.length<1e-5:x=up-v*up.dot(v)
    x.normalize();return Matrix((x,v,x.cross(v))).transposed()
def aim(torso,joint,localpivot,grip,base,w,limit=.15):
    if w<=0:return base
    shoulder=pnt(torso,joint);d=grip-shoulder
    if d.length<1e-5:return base
    v=V((0,-1,0))-V(localpivot);u=d.normalized()
    lr=orient(v.normalized(),None,V((1,0,0)));wr=orient(u,None,torso.to_3x3()@V((1,0,0)))
    rr=wr@lr.inverted();slide=max(-limit,min(limit,d.length-v.length))
    pos=shoulder+u*slide-rr@V(localpivot)
    q=base.to_quaternion().slerp(rr.to_quaternion(),max(0,min(1,w)));p=base.translation.lerp(pos,max(0,min(1,w)))
    return trans(p)@q.to_matrix().to_4x4()
parts={'Torso':(2,2,1),'Head':(1.25,1,1),'Right Arm':(1,2,1),'Left Arm':(1,2,1),'Right Leg':(1,2,1),'Left Leg':(1,2,1)}
def pose(r,root,hr=None,hl=None,drop=None,bend=None,ds=1):
    torso=root@trans((0,-r[0]*ds if drop is None else -drop,0))@(mat(r,0) if bend is None else rx(-bend))
    head=torso@trans((0,1,0))@mat(r,1)@trans((0,.5,0))
    p={'Torso':torso,'Head':head}
    for n,i,side,target,grip in [('Right Arm',2,1,hr,r[1]),('Left Arm',3,-1,hl,r[2])]:
        j=V((side,.5,0));pv=V((-side*.5,.5,0))
        base=torso@trans(j)@mat(r,i)@trans(-pv)
        p[n]=aim(torso,j,pv,target,base,grip,.20) if target is not None else base
    for n,i,side in [('Right Leg',4,1),('Left Leg',5,-1)]:
        j=V((side,-1,0));pv=V((side*.5,1,0));p[n]=torso@trans(j)@mat(r,i)@trans(-pv)
    return p
def reset():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def imported(key):
    f=next(pathlib.Path("furniture").rglob(key+".glb"))
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(f.resolve()));obs=set(bpy.data.objects)-before
    mesh=[o for o in obs if o.type=='MESH']
    worlds={o:Matrix.Scale(3,4)@o.matrix_world.copy() for o in mesh}
    for o in mesh:o.parent=None;o.matrix_world=worlds[o]
    for o in obs:
        if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
    bpy.context.view_layer.update();return mesh
def bvh(objects):
    vs=[];fs=[]
    for o in objects:
        o.data.calc_loop_triangles();start=len(vs);vs.extend(o.matrix_world@v.co for v in o.data.vertices)
        fs.extend(tuple(start+i for i in tri.vertices) for tri in o.data.loop_triangles)
    return BVHTree.FromPolygons(vs,fs,all_triangles=True)
faces=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
def body_bvh(name,cf):
    sx,sy,sz=parts[name];sx*=.87;sz*=.85
    low=-sy*.42;high=sy*.42
    if 'Arm' in name:low=-sy*.30 # exclude palm/hand contact region
    verts=[B@(cf@V((x*sx*.5,y,z*sz*.5))) for x in (-1,1) for y in (low,high) for z in (-1,1)]
    return BVHTree.FromPolygons(verts,faces)
def charmesh(p):
    obs=[]
    for name,m in p.items():
        bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.object;o.name=name
        o.matrix_world=toB(m)@Matrix.Diagonal((parts[name][0],parts[name][2],parts[name][1],1))
        col=(.34,.42,.55,1) if name=='Torso' else ((.28,.32,.24,1) if 'Leg' in name else (.8,.67,.42,1))
        material=bpy.data.materials.new(name);material.diffuse_color=col;material.use_nodes=True;material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=col;o.data.materials.append(material);obs.append(o)
    return obs
def render(key,p):
    obs=charmesh(p)
    center=B@p['Torso'].translation
    bpy.ops.object.camera_add(location=center+V((7,-9,4.1)));cam=bpy.context.object;cam.rotation_euler=(center+V((0,1,0))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=10
    sc=bpy.context.scene;sc.camera=cam;sc.render.engine='CYCLES';sc.cycles.samples=8;sc.cycles.use_denoising=True;sc.world.color=(.22,.22,.22)
    for loc,power in [(center+V((3,-5,7)),1100),(center+V((-5,4,6)),900)]:
        bpy.ops.object.light_add(type='AREA',location=loc);l=bpy.context.object;l.rotation_euler=(center-l.location).to_track_quat('-Z','Y').to_euler();l.data.energy=power;l.data.size=5
    sc.render.resolution_x=640;sc.render.resolution_y=640;sc.render.resolution_percentage=100;sc.render.filepath=str((O/(key+".png")).resolve());bpy.ops.render.render(write_still=True)
    for o in obs:bpy.data.objects.remove(o,do_unlink=True)
report={}
for scenario,clip,asset in [('door_normal','door_push','01_Door'),('door_running','door_rush','01_Door'),('drawer','drawer_open','05_Counter'),('shelf','book','02_Bookcase'),('chair','sit','03_Armchair'),('candle','blow','05_Counter')]:
    reset();objects=imported(asset)
    if scenario=='candle':
        candles=imported('04_Candle')
        for o in candles:o.matrix_world=Matrix.Translation((0,0,3.27))@o.matrix_world
        objects+=candles
    originals={o:o.matrix_world.copy() for o in objects}
    moving=[o for o in objects if (scenario.startswith('door') and (o.name.startswith(('DoorLeaf','Leaf_','Handle_','Keyhole')))) or (scenario=='drawer' and o.name.startswith('Drawer_1_'))]
    tests=[];preview=None
    for i in range(0,61,5):
        t=i/60;r=M[clip][i];hr=hl=None;ds=1;drop=None;bend=None
        for o in moving:o.matrix_world=originals[o]
        if scenario.startswith('door'):
            ang=math.radians(95)*smooth((t-.25)/.55);pivot=V((-1.725,0,0));D=trans(pivot)@yaw(ang)@trans(-pivot)
            for o in moving:o.matrix_world=toB(D)@originals[o]
            hr=D@V((.78,3.165,.471));out=yaw(ang).to_3x3()@V((0,0,1));root=stance(hr,out,1.78,1.12)
        elif scenario=='drawer':
            d=1.03*smooth((t-.26)/.54)
            for o in moving:o.matrix_world=Matrix.Translation((0,d,0))@originals[o]
            hr=V((-1.266,2.451,-1.269-d));root=stance(hr,V((0,0,-1)),1.5,.84)
        elif scenario=='shelf':
            hr=V((-.35,3.55,.82));root=stance(hr,V((0,0,1)),1.48,.88)
            pull=.52*smooth((t-.30)/.32);root.translation+=V((0,0,pull*.85));hr+=V((0,0,pull))
            if t>.62:hr=None
        elif scenario=='chair':
            # The runtime first turns, then backs toward this seat; this samples only the final descent.
            root=trans((0,3,.68+1.22*(1-smooth((t-.20)/.80))))@yaw(pi)
            hr=V((-1.04,2.10,.70));hl=V((1.04,2.10,.70));ds=(3-(1.60+1.48))/1.08
        else:
            edge=V((0,3.27,1.245));root=stance(edge,V((0,0,1)),1.62,0)
            hr=V((1.04,3.31,1.22));hl=V((-1.04,3.31,1.22))
            b=smooth((t-.22)/.26)*(1-smooth((t-.64)/.24));bend=math.radians(38)*b;drop=.12*b
        bpy.context.view_layer.update();P=pose(r,root,hr,hl,drop,bend,ds)
        mesh=bvh(objects);hits=[n for n,m in P.items() if mesh.overlap(body_bvh(n,m))]
        tests.append({"frame":i+1,"intersections_excluding_palms":hits})
        if i==30:preview=(P,{o:o.matrix_world.copy() for o in moving})
    # Render representative frame using precisely the sampled configuration.
    if preview:
        P,frames=preview
        for o,cf in frames.items():o.matrix_world=cf
        bpy.context.view_layer.update();render(scenario,P)
    report[scenario]={"samples":len(tests),"potential_intersections":sum(bool(x['intersections_excluding_palms']) for x in tests),"details":tests,"mesh_count":len(objects)}
    print(scenario,report[scenario]["potential_intersections"],"/",len(tests),flush=True)
(O/'contact_report.json').write_text(json.dumps({"method":"BVH triangle overlap against shrunken R6 blocks, palm tips excluded. Fixed representative stances, approximate runtime IK, not actual engine trajectories. Intended seated contact may be flagged; absence of overlap is not proof of no penetration.","scenarios":report},indent=2))
