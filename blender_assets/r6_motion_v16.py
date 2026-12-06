import bpy,math,json,pathlib
from mathutils import Vector,Matrix,Quaternion
from math import radians,sin,cos,pi
OUT=pathlib.Path("motion_v16");OUT.mkdir(exist_ok=True)
# Canonical block R6, measured in Roblox studs. Parent-part axes converted to Blender.
B=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
def bv(x):return B@Vector(x)
def br(x,y,z):return B@Matrix.Rotation(radians(z),3,'Z')@Matrix.Rotation(radians(y),3,'Y')@Matrix.Rotation(radians(x),3,'X')@B.transposed()
# phase, body pitch (forward negative), yaw, roll, neck pitch, right arm pitch, left arm pitch,
# right hip pitch, left hip pitch, right arm roll, left arm roll, drop, gripR, gripL.
def row(t,b=0,y=0,r=0,n=0,ar=0,al=0,hr=0,hl=0,rr=0,rl=0,d=0,g=0,h=0):
    return [t,b,y,r,n,ar,al,hr,hl,rr,rl,d,g,h]
idle=row(0)
end=row(1)
clips={
"door_push":[idle,row(.10,-3,-3,2,2,18,6,-3,-5,3,-3,.015,.2),row(.23,-7,-5,1,4,72,9,4,-5,4,-4,.03,1),row(.43,-11,-4,1,5,80,12,8,-10,4,-4,.045,1),row(.65,-8,2,-1,5,75,8,-6,8,4,-4,.02,1),row(.80,-4,0,0,2,65,4,3,-3,3,-3,.015,1),row(.91,1,1,0,-1,24,-4,0,0,2,-2,0,.35),end],
"door_pull":[idle,row(.11,-5,-3,1,3,20,4,-3,-5,3,-3,.02,.25),row(.24,-7,-4,1,4,73,7,4,-4,4,-4,.03,1),row(.43,5,4,-1,-2,78,-8,-6,10,4,-4,.025,1),row(.65,8,5,-1,-3,75,8,10,-8,4,-4,.035,1),row(.80,2,1,0,-1,68,4,0,0,4,-4,.01,1),row(.92,-2,-1,0,1,20,2,0,0,2,-2,0,.3),end],
"drawer_open":[idle,row(.12,-8,-3,1,4,18,6,3,3,3,-3,.04,.3),row(.26,-13,-3,1,7,50,8,8,6,4,-4,.09,1),row(.47,-8,0,0,4,50,5,2,-4,4,-4,.05,1),row(.68,3,1,-1,-1,46,-4,-4,4,4,-4,.02,1),row(.80,0,0,0,0,45,0,0,0,4,-4,.01,1),row(.92,0,0,0,0,16,0,0,0,1,-1,0,.3),end],
"drawer_close":[idle,row(.12,-4,-2,1,2,16,3,2,2,3,-3,.02,.3),row(.26,-8,-2,1,5,47,6,5,3,4,-4,.045,1),row(.47,-12,0,0,5,50,8,7,-4,4,-4,.07,1),row(.68,-7,1,-1,3,48,4,-4,5,4,-4,.04,1),row(.80,-3,0,0,1,43,0,0,0,3,-3,.02,1),row(.92,0,0,0,0,12,0,0,0,1,-1,0,.3),end],
"sit":[idle,row(.12,-8,-3,1,5,10,8,3,2,4,-4,.03),row(.28,-24,-2,2,12,27,22,22,18,6,-6,.20,.3,.3),row(.46,-36,0,0,15,36,32,47,42,8,-8,.50,.8,.8),row(.64,-25,0,0,9,40,36,70,67,8,-8,.80,1,1),row(.82,-5,0,0,3,32,32,88,88,5,-5,1.04,.8,.8),row(1,0,0,0,0,8,8,90,90,2,-2,1.08)],
"stand":[row(0,0,0,0,0,8,8,90,90,2,-2,1.08),row(.17,-15,0,0,8,27,27,82,82,7,-7,.99,.7,.7),row(.34,-35,0,0,15,42,42,58,58,8,-8,.69,1,1),row(.54,-30,0,0,13,32,30,33,31,6,-6,.35,.6,.6),row(.76,-12,0,0,5,12,10,8,8,3,-3,.07,.2,.2),end],
"blow":[idle,row(.12,-6,0,0,3,15,13,4,4,5,-5,.015,.25,.25),row(.25,-17,0,0,7,43,43,14,14,7,-7,.05,1,1),row(.43,-39,0,0,10,55,55,36,36,5,-5,.14,1,1),row(.51,-48,0,0,9,58,58,44,44,5,-5,.21,1,1),row(.60,-50,0,0,5,57,57,46,46,5,-5,.23,1,1),row(.68,-43,0,0,8,56,56,40,40,5,-5,.18,1,1),row(.83,-17,0,0,6,43,43,14,14,5,-5,.05,1,1),row(.93,-4,0,0,2,13,13,3,3,3,-3,.01,.28,.28),end],
"book":[idle,row(.12,-3,-3,1,3,17,3,0,0,3,-3,.01,.25),row(.28,-6,-5,1,5,63,7,4,4,4,-4,.02,1),row(.49,-4,-2,0,3,69,8,1,1,4,-4,.015,1),row(.68,2,0,0,-1,58,10,0,0,4,-4,0,1),row(.86,0,0,0,0,36,0,0,0,4,-3,0,.7),row(1,0,0,0,0,28,0,0,0,4,-3,0,.5)],
"book_return":[row(0,0,0,0,0,28,0,0,0,4,-3,0,.5),row(.28,-5,-3,1,3,62,4,2,2,4,-4,.02,1),row(.56,-7,-2,0,4,69,5,4,4,4,-4,.03,1),row(.75,-4,0,0,2,58,3,2,2,3,-3,.01,.8),end],
"candle":[idle,row(.25,-5,-2,1,3,51,3,3,3,4,-4,.03,1),row(.55,-7,-1,0,4,57,3,4,4,4,-4,.04,1),row(.79,-3,0,0,2,30,2,1,1,2,-2,.01,.5),end],
"walk_back":[row(0,-1,0,-1,0,0,0,-18,18,2,-2,.025),row(.25,1,0,1,-1,0,0,0,0,2,-2,0),row(.5,-1,0,1,0,0,0,18,-18,2,-2,.025),row(.75,1,0,-1,-1,0,0,0,0,2,-2,0),row(1,-1,0,-1,0,0,0,-18,18,2,-2,.025)]
}
# V14: six-joint motion curves, authored with contact/down/passing/up poses.
# Angles in parent part coordinates; rigid R6 limbs, no invented knees/elbows.
clips.update({
"idle":[row(0,-1,0,0,1,3,2,0,0,3,-3,0),row(.25,-2,0,.6,1,4,2,0,0,3,-3,.013),row(.5,-1,0,0,0,3,3,0,0,3,-3,.025),row(.75,0,0,-.6,0,2,4,0,0,3,-3,.012),row(1,-1,0,0,1,3,2,0,0,3,-3,0)],
"walk":[row(0,-3,-4,-2,2,-22,23,25,-22,5,-5,.025),row(.125,-4,-2,-2,2,-13,17,13,-16,5,-5,.065),row(.25,-3,0,0,2,-2,4,-2,4,5,-5,.018),row(.375,-2,2,2,1,14,-13,-18,15,5,-5,-.025),row(.5,-3,4,2,2,23,-22,-22,25,5,-5,.025),row(.625,-4,2,2,2,17,-13,-16,13,5,-5,.065),row(.75,-3,0,0,2,4,-2,4,-2,5,-5,.018),row(.875,-2,-2,-2,1,-13,14,15,-18,5,-5,-.025),row(1,-3,-4,-2,2,-22,23,25,-22,5,-5,.025)],
"run":[row(0,-13,-7,-3,8,-40,48,44,-35,9,-9,.035),row(.125,-16,-3,-3,9,-20,34,23,-22,8,-8,.14),row(.25,-13,0,0,8,4,8,-9,10,8,-8,.015),row(.375,-10,3,3,7,36,-26,-37,32,9,-9,-.10),row(.5,-13,7,3,8,48,-40,-35,44,9,-9,.035),row(.625,-16,3,3,9,34,-20,-22,23,8,-8,.14),row(.75,-13,0,0,8,8,4,10,-9,8,-8,.015),row(.875,-10,-3,-3,7,-26,36,32,-37,9,-9,-.10),row(1,-13,-7,-3,8,-40,48,44,-35,9,-9,.035)],
"crouch_idle":[row(0,-29,0,0,18,22,20,-23,-23,8,-8,.37),row(.5,-27,0,1,17,24,21,-25,-24,8,-8,.40),row(1,-29,0,0,18,22,20,-23,-23,8,-8,.37)],
"crouch_walk":[row(0,-30,-3,-2,18,12,27,13,-36,8,-8,.39),row(.125,-33,-2,-2,19,15,25,-2,-34,8,-8,.43),row(.25,-30,0,0,18,20,20,-24,-24,8,-8,.37),row(.375,-28,2,2,17,26,13,-37,5,8,-8,.35),row(.5,-30,3,2,18,27,12,-36,13,8,-8,.39),row(.625,-33,2,2,19,25,15,-34,-2,8,-8,.43),row(.75,-30,0,0,18,20,20,-24,-24,8,-8,.37),row(.875,-28,-2,-2,17,13,26,5,-37,8,-8,.35),row(1,-30,-3,-2,18,12,27,13,-36,8,-8,.39)],
"jump":[row(0,-8,0,0,4,-8,-8,-8,-8,5,-5,.07),row(.18,-18,0,0,9,-18,-15,-22,-20,6,-6,.24),row(.38,-7,0,0,5,32,28,16,-10,9,-9,-.02),row(.63,-3,-2,1,3,58,48,34,-24,10,-10,0),row(1,-4,0,0,4,37,33,18,-15,13,-13,0)],
"fall":[row(0,-4,0,0,4,37,33,18,-15,13,-13,0),row(.5,-6,0,0,6,28,27,15,-10,20,-20,0),row(1,-9,0,0,8,18,18,7,5,23,-23,0)],
"land":[row(0,-9,0,0,8,18,18,7,5,23,-23,0),row(.25,-24,0,0,12,35,31,-21,-25,10,-10,.31),row(.55,-15,0,0,8,20,18,-11,-12,8,-8,.16),row(.82,-4,0,0,3,5,5,0,0,4,-4,.025),row(1,-1,0,0,1,3,2,0,0,3,-3,0)],
"door_rush":[row(0,-12,-4,-2,7,-12,12,12,-12,7,-7,.04),row(.13,-15,-7,2,8,48,14,14,-12,5,-5,.055,.65),row(.25,-18,-5,2,9,79,15,15,-12,5,-5,.07,1),row(.43,-15,-3,1,8,84,-12,-16,19,5,-5,.05,1),row(.65,-8,1,-1,5,74,14,18,-18,5,-5,.02,1),row(.8,-4,0,0,3,60,-7,-9,8,4,-4,.015,1),row(.92,-2,0,0,2,19,5,0,0,3,-3,0,.30),row(1,-1,0,0,1,3,2,0,0,3,-3,0)],
})
# Preserve contact windows while improving the silhouette and preparatory weight shifts.
for nm in ['door_push','door_pull','drawer_open','drawer_close','book','book_return','candle']:
    for i,r in enumerate(clips[nm]):
        t=r[0];w=sin(pi*t)**2
        r[1]*=.88;r[2]*=.82;r[3]+=1.5*w*(1 if nm in ['door_push','drawer_close'] else -1)
        if nm not in ['book','book_return']:r[6]+=5*w
# Sitting and blowing must stay compatible with the runtime contact and seat height.
# Do not change the final sit drop or hip angle.
for r in clips['sit']:
    t=r[0];r[2]*=.5;r[3]*=.6
    if .1<t<.8:r[1]*=.9
for r in clips['blow']:
    r[1]*=.9;r[2]=0;r[3]=0;r[9]=5;r[10]=-5

# V16: independently staged contact, weight, passing and recovery poses.
# The walk uses the user's stylised upright reference; the sprint is a forward
# driving action with a brief flight, rear extension and fast recovery.
def mirror(r,t):
    q=r.copy();q[0]=t;q[2]=-r[2];q[3]=-r[3]
    q[5],q[6]=r[6],r[5];q[7],q[8]=r[8],r[7]
    q[9],q[10]=-r[10],-r[9];q[12],q[13]=r[13],r[12]
    return q
def cycle(half):
    return half+[mirror(r,r[0]+.5) for r in half[1:]]
# walk: arms have a delayed, open swing, body stays tall, the planted leg travels back.
clips["walk"]=cycle([
    row(0,-3,-10,-3,2,-31,38,35,-27,14,-12,.055),
    row(.067,-4,-8,-4,3,-36,40,24,-34,15,-13,.11),
    row(.15,-5,-3,-3,3,-28,29,7,-24,13,-11,.06),
    row(.217,-2,1,-1,1,-12,13,-9,-6,11,-10,-.015),
    row(.283,-1,5,2,0,14,-12,-22,21,12,-13,-.035),
    row(.367,-2,9,3,1,34,-27,-33,32,12,-14,0),
    row(.433,-3,10,4,2,40,-34,-33,38,12,-15,.025),
    row(.5,-3,10,3,2,38,-31,-27,35,12,-14,.055)])
# sprint: not a mirrored walk with a frequency multiplier. Different support/flight timing,
# different torso silhouette and a marked backward arm drive followed by a quick recovery.
clips["run"]=cycle([
    row(0,-27,-13,-5,17,-64,68,80,-33,19,-13,.08),
    row(.05,-33,-12,-6,22,-75,63,49,-49,22,-12,.16),
    row(.117,-36,-6,-4,24,-67,40,15,-66,20,-10,.10),
    row(.183,-31,1,-1,20,-39,13,-28,-37,17,-14,.015),
    row(.233,-25,8,3,17,12,-33,-57,28,13,-20,-.07),
    row(.283,-21,12,5,14,54,-66,-66,72,12,-22,-.10),
    row(.35,-22,15,6,14,79,-73,-57,91,13,-21,-.075),
    row(.417,-24,15,5,16,76,-68,-45,86,13,-20,-.015),
    row(.5,-27,13,5,17,68,-64,-33,80,13,-19,.08)])
# R6 cannot bend its knees; use a genuinely lowered wide split stance with
# legs diverging around the lowered pelvis, hands held clear of the thighs.
clips["crouch_idle"]=[
    row(0,-36,-3,-1,24,33,28,63,11,12,-12,.49),
    row(.5,-34,-3,0,23,35,30,63,10,12,-12,.50),
    row(1,-36,-3,-1,24,33,28,63,11,12,-12,.49)]
clips["crouch_walk"]=cycle([
    row(0,-37,-5,-3,25,18,37,68,5,13,-12,.46),
    row(.083,-39,-4,-3,26,21,39,55,5,13,-12,.51),
    row(.167,-38,-2,-2,25,25,35,39,20,12,-12,.53),
    row(.25,-35,0,0,24,30,30,21,38,12,-12,.49),
    row(.333,-36,3,2,24,35,25,8,58,12,-13,.46),
    row(.417,-37,5,3,25,39,21,5,69,12,-13,.45),
    row(.5,-37,5,3,25,37,18,5,68,12,-13,.46)])
def offsets(name,t):
    a=2*pi*t
    if name not in ["walk","run","crouch_walk","crouch_idle"]:return [(0,0,0)]*6
    if name.startswith("crouch"):
        return [(0,0,0),(0,0,0),(.075,0,0),(-.075,0,0),(.08,0,0),(-.08,0,0)]
    passing=abs(sin(a))**4
    if name=="run":
        # transient socket separation, strongest during rapid recovery.
        return [(0,0,0),(0,0,0),(.08+.13*passing,-.03*passing,.025*sin(a)),(-.08-.13*passing,-.03*passing,-.025*sin(a)),(.035+.075*passing,0,0),(-.035-.075*passing,0,0)]
    return [(0,0,0),(0,0,0),(.06+.06*passing,0,.025*sin(a)),(-.06-.06*passing,0,-.025*sin(a)),(.025*passing,0,0),(-.025*passing,0,0)]

# V16.1 ground-aware crouch: reposition the actual R6 side pivot so the
# upper centre of each leg stays attached to the pelvis as the rigid leg folds.
def crouch_fk(name,t,body):
    T=br(*body).transposed() if False else Matrix.Rotation(radians(body[2]),3,'Z')@Matrix.Rotation(radians(body[1]),3,'Y')@Matrix.Rotation(radians(body[0]),3,'X')
    out=[];low=100
    for side in [1,-1]:
        a=cos(2*pi*t)*side if name=="crouch_walk" else .32*side
        pitch=53+14*a
        Q=Matrix.Rotation(radians(side*(13+3*(1-a))),3,'Z')@Matrix.Rotation(radians(pitch),3,'X')
        R=T.transposed()@Q
        off=Vector((side*.5,-1,.04))-Vector((side,-1,0))+R@Vector((side*.5,0,0))
        center=Vector((0,3,0))+T@(Vector((side,-1,0))+off)-Q@Vector((side*.5,1,0))
        bottom=center.y-(abs(Q[1][0])*.5+abs(Q[1][1])+abs(Q[1][2])*.5)
        low=min(low,bottom);out.append((R,off))
    return low,out

bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
arm=bpy.data.armatures.new("R6 standard six Motor6D");rig=bpy.data.objects.new("R6 standard block character",arm);bpy.context.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
joints={"Body":((0,3,0),None),"Neck":((0,4,0),"Body"),"R":((1,3.5,0),"Body"),"L":((-1,3.5,0),"Body"),"RHip":((.5,2,0),"Body"),"LHip":((-.5,2,0),"Body")}
for n,(p,par) in joints.items():
    bone=arm.edit_bones.new(n);bone.head=bv(p);bone.tail=bone.head+Vector((0,.4,0))
    if par:bone.parent=arm.edit_bones[par]
bpy.ops.object.mode_set(mode='OBJECT')
parts={"Body":((0,3,0),(2,2,1),"Torso"),"Neck":((0,4.5,0),(1.25,1,1),"Head"),"R":((1.5,3,0),(1,2,1),"Right Arm"),"L":((-1.5,3,0),(1,2,1),"Left Arm"),"RHip":((.5,1,0),(1,2,1),"Right Leg"),"LHip":((-.5,1,0),(1,2,1),"Left Leg")}
def material(name,col):
    m=bpy.data.materials.new(name);m.diffuse_color=(*col,1);return m
skin=material("Classic yellow",(.85,.68,.24));shirt=material("Classic blue",(.13,.35,.64));pants=material("Classic green",(.24,.43,.22))
def cube(n,loc,size,mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=bv(loc));o=bpy.context.object;o.name=n;o.dimensions=(size[0],size[2],size[1]);o.data.materials.append(mat);return o
for n,(p,size,label) in parts.items():
    o=cube(label,p,size,shirt if n=="Body" else pants if "Hip" in n else skin)
    bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=rig;o.parent_type='BONE';o.parent_bone=n;o.matrix_world=world
scene=bpy.context.scene;scene.render.fps=30;scene.frame_start=1;scene.frame_end=61
channels=["drop","gripR","gripL"]
baked={};acts={}
for name,keys in clips.items():
    rig.animation_data_clear()
    for p in rig.pose.bones:p.rotation_mode='QUATERNION';p.rotation_quaternion=(1,0,0,0);p.location=(0,0,0)
    for vals in keys:
        t,b,y,r,n,ar,al,hr,hl,rr,rl,d,g,h=vals;frame=1+round(t*60)
        if name.startswith('crouch'):d,crouch=crouch_fk(name,t,(b,y,r))
        for k,val in zip(channels,(d,g,h)):rig[k]=float(val);rig.keyframe_insert(data_path='["'+k+'"]',frame=frame)
        rots={"Body":(b,y,r),"Neck":(n,0,0),"R":(ar,0,rr),"L":(al,0,rl),"RHip":(hr,0,25 if name.startswith("crouch") else 3 if name=="run" else 1.5 if name=="walk" else 0),"LHip":(hl,0,-25 if name.startswith("crouch") else -3 if name=="run" else -1.5 if name=="walk" else 0)}
        for k,xyz in rots.items():
            p=rig.pose.bones[k];p.rotation_quaternion=br(*xyz).to_quaternion();p.location=bv((0,-d,0)) if k=="Body" else bv(offsets(name,t)[list(joints).index(k)])
            if name.startswith("crouch") and k in ["RHip","LHip"]:
                ix=0 if k=="RHip" else 1;R,off=crouch[ix]
                p.rotation_quaternion=(B@R@B.transposed()).to_quaternion()
                p.location=bv(off)
            p.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=k);p.keyframe_insert(data_path="location",frame=frame,group=k)
    act=rig.animation_data.action;act.name=name;act.use_fake_user=True;acts[name]=act
    try:
        for layer in act.layers:
            for st in layer.strips:
                for bag in st.channelbags:
                    for fc in bag.fcurves:
                        for k in fc.keyframe_points:k.interpolation='BEZIER';k.handle_left_type='AUTO_CLAMPED';k.handle_right_type='AUTO_CLAMPED'
    except AttributeError:pass
    frames=[]
    for frame in range(1,62):
        scene.frame_set(frame);bpy.context.view_layer.update()
        result=[round(float(rig[k]),7) for k in channels]
        for key in joints:
            m=B.transposed()@rig.pose.bones[key].matrix_basis.to_3x3().normalized()@B
            result.extend(round(x,7) for row in m for x in row)
            assert abs(m.determinant()-1)<1e-4
        if name.startswith("crouch"):
            off=[B.transposed()@rig.pose.bones[k].location if k!="Body" else Vector((0,0,0)) for k in joints]
            result.extend(round(v,7) for xyz in off for v in xyz)
            # Recompute exact support from the baked rotations rather than the sparse authored keys.
            T=Matrix([result[3+i:6+i] for i in [0,3,6]])
            low=100
            for k,side in [(4,1),(5,-1)]:
                R=Matrix([result[3+9*k+i:6+9*k+i] for i in [0,3,6]])
                Q=T@R;off=Vector(result[57+3*k:60+3*k])
                center=Vector((0,3,0))+T@(Vector((side,-1,0))+off)-Q@Vector((side*.5,1,0))
                low=min(low,center.y-(abs(Q[1][0])*.5+abs(Q[1][1])+abs(Q[1][2])*.5))
            result[0]=round(low,7)
        else:result.extend(round(v,7) for xyz in offsets(name,(frame-1)/60) for v in xyz)
        assert all(math.isfinite(x) for x in result)
        frames.append(result)
    baked[name]=frames
    print("BAKED",name,len(frames),flush=True)
(OUT/"motion.json").write_text(json.dumps({"fps":30,"samples":61,"channels":channels,"joints":list(joints),"clips":baked},separators=(',',':')))
(OUT/"keyframes.json").write_text(json.dumps(clips,indent=2))
rig.animation_data.action=acts["blow"];scene.frame_set(32)
bpy.context.view_layer.update()
for n,(p,size,label) in parts.items():
    o=bpy.data.objects[label]
    assert max(abs(o.matrix_world.to_scale()[i]-(size[0],size[2],size[1])[i]) for i in range(3))<.001,(label,o.matrix_world.to_scale()[:])
bpy.ops.wm.save_as_mainfile(filepath=str((OUT/"R6_Motor6D_Motion.blend").resolve()))
# Render the actual keyed standard R6 poses in Blender (without the runtime contact correction).
# Contact targets and furniture are represented separately in the runtime geometry tests.
bpy.ops.object.camera_add(location=(9,12,7));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,2.5))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=6.5;scene.camera=cam
scene.render.engine='CYCLES';scene.cycles.samples=4;scene.cycles.use_denoising=True;scene.world.color=(.3,.3,.3)
for loc,power,col in [((4,-4,7),700,(1,.87,.72)),((-4,4,6),650,(.78,.88,1))]:
    bpy.ops.object.light_add(type='AREA',location=loc);l=bpy.context.object;l.rotation_euler=(Vector((0,0,2.5))-l.location).to_track_quat('-Z','Y').to_euler();l.data.energy=power;l.data.size=5;l.data.color=col
for o in bpy.context.scene.objects:
    if o.type=='MESH' and o.data.materials:
        m=o.data.materials[0];m.use_nodes=True;m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=m.diffuse_color

scene.render.resolution_x=256;scene.render.resolution_y=256;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
# Render the baked matrices through the canonical R6 Motor6D chain.
def getrot(row,i):return Matrix([row[3+9*i+j:6+9*i+j] for j in (0,3,6)])
def offset(row,i):return Vector(row[57+3*i:60+3*i])
def runtime_pose(row,name,phase):
    T=getrot(row,0);p=Vector((0,3-row[0],0));poses={"Torso":(p,T)}
    for name2,i,side in [("Right Arm",2,1),("Left Arm",3,-1),("Right Leg",4,1),("Left Leg",5,-1)]:
        arm=i<4;Q=T@getrot(row,i)
        j=Vector((side,.5 if arm else -1,0));pv=Vector((-side*.5 if arm else side*.5,.5 if arm else 1,0))
        poses[name2]=(p+T@(j+offset(row,i))-Q@pv,Q)
    Q=T@getrot(row,1);poses["Head"]=(p+T@Vector((0,1,0))+Q@Vector((0,.5,0)),Q)
    low=min(pos.y-(abs(Q[1][0])*.5+abs(Q[1][1])+abs(Q[1][2])*.5) for label,(pos,Q) in poses.items() if "Leg" in label)
    flight=.19*abs(sin(2*pi*phase))**6 if name=="run" else 0
    return {label:(pos+Vector((0,-low+flight,0)),Q) for label,(pos,Q) in poses.items()}
# Remove preview bone parenting; the editable armature is saved separately above.
objs={}
for key,(p,size,label) in parts.items():
    o=bpy.data.objects[label];o.parent=None;objs[label]=(o,size)
rig.hide_render=True
ground=cube("Ground",(0,-.06,0),(200,.12,200),material("Ground",(.12,.12,.12)))
ground.data.materials[0].use_nodes=True;ground.data.materials[0].node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.12,.12,.12,1)
cam.location=(8,11,5.5);cam.rotation_euler=(Vector((0,0,2.4))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=7.1
for name in ["walk","run","crouch_walk","crouch_idle"]:
    for f in range(1,61,3):
        scene.frame_set(f)
        for label,(p,Q) in runtime_pose(baked[name][f-1],name,(f-1)/60).items():
            o,size=objs[label]
            M=(B@Q@B.transposed()).to_4x4();M.translation=bv(p);o.matrix_world=M@Matrix.Diagonal((size[0],size[2],size[1],1))
        bpy.context.view_layer.update();scene.render.filepath=str((OUT/(name+"_%02d.png"%f)).resolve());bpy.ops.render.render(write_still=True)
# Load the actual previous furniture GLBs from the production artifact for a static geometry review.
import os
furniture=pathlib.Path("furniture")
inspection={}
for file in sorted(furniture.rglob("*.glb")):
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(file.resolve()))
    imported=set(bpy.data.objects)-before
    verts=[o.matrix_world@Vector(c) for o in imported if o.type=="MESH" for c in o.bound_box]
    if verts:
        lo=[min(v[i] for v in verts) for i in range(3)];hi=[max(v[i] for v in verts) for i in range(3)]
        inspection[file.stem]={"meshes":sum(o.type=="MESH" for o in imported),"bounds_m":[lo,hi]}
    for o in imported:bpy.data.objects.remove(o,do_unlink=True)
(OUT/"furniture_inspection.json").write_text(json.dumps(inspection,indent=2))
print("V16_COMPLETE",len(baked),"clips; imported furniture",len(inspection),flush=True)
