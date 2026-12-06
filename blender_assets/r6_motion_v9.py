import bpy,math,json,pathlib
from mathutils import Vector,Matrix,Quaternion
from math import radians,sin,cos,pi
OUT=pathlib.Path("motion_v9");OUT.mkdir(exist_ok=True)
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
        for k,val in zip(channels,(d,g,h)):rig[k]=float(val);rig.keyframe_insert(data_path='["'+k+'"]',frame=frame)
        rots={"Body":(b,y,r),"Neck":(n,0,0),"R":(ar,0,rr),"L":(al,0,rl),"RHip":(hr,0,0),"LHip":(hl,0,0)}
        for k,xyz in rots.items():
            p=rig.pose.bones[k];p.rotation_quaternion=br(*xyz).to_quaternion();p.location=bv((0,-d,0)) if k=="Body" else Vector((0,0,0))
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
scene.render.engine='CYCLES';scene.cycles.samples=6;scene.cycles.use_denoising=True;scene.world.color=(.3,.3,.3)
for loc,power,col in [((4,-4,7),700,(1,.87,.72)),((-4,4,6),650,(.78,.88,1))]:
    bpy.ops.object.light_add(type='AREA',location=loc);l=bpy.context.object;l.rotation_euler=(Vector((0,0,2.5))-l.location).to_track_quat('-Z','Y').to_euler();l.data.energy=power;l.data.size=5;l.data.color=col
for o in bpy.context.scene.objects:
    if o.type=='MESH' and o.data.materials:
        m=o.data.materials[0];m.use_nodes=True;m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=m.diffuse_color

scene.render.resolution_x=320;scene.render.resolution_y=320;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
for name in ["door_pull","drawer_open","sit","stand","blow","book"]:
    rig.animation_data.action=acts[name]
    for f in [1,15,31,49,61]:
        scene.frame_set(f);bpy.context.view_layer.update();scene.render.filepath=str((OUT/(name+"_%02d.png"%f)).resolve());bpy.ops.render.render(write_still=True)
print("V9_COMPLETE",flush=True)
