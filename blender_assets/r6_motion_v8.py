import bpy, json, math, pathlib
from mathutils import Vector
OUT=pathlib.Path("motion_output");OUT.mkdir(exist_ok=True)
# channels: phase, forward torso lean degrees, pelvis drop studs, hip flex degrees, neck compensation degrees, reach R, reach L, body yaw degrees, weight shift studs.
# Keyed anticipation/contact/follow-through; R6 rigid limb constraints.
clips={
"door_push":[[0,0,0,0,0,0,0,0,0],[.12,5,.02,3,-3,.25,0,-4,.02],[.25,9,.04,5,-5,1,0,-8,.06],[.50,12,.06,6,-7,1,0,-11,.09],[.76,6,.02,3,-4,.96,0,-5,.03],[.9,2,0,0,-1,.45,0,-2,0],[1,0,0,0,0,0,0,0,0]],
"door_pull":[[0,0,0,0,0,0,0,0,0],[.15,7,.03,4,-4,.45,0,-5,.03],[.27,9,.04,5,-5,1,0,-7,.06],[.53,-5,.04,4,3,1,0,8,-.04],[.79,-3,.02,2,2,.95,0,4,-.02],[.91,0,0,0,0,.38,0,0,0],[1,0,0,0,0,0,0,0,0]],
"drawer_open":[[0,0,0,0,0,0,0,0,0],[.16,10,.06,5,-5,.5,0,-5,.03],[.27,15,.11,7,-8,1,0,-6,.05],[.57,5,.05,4,-3,1,0,-2,.02],[.78,-4,.02,2,2,.98,0,2,0],[.91,0,0,0,0,.4,0,0,0],[1,0,0,0,0,0,0,0,0]],
"drawer_close":[[0,0,0,0,0,0,0,0,0],[.16,6,.04,4,-3,.55,0,-4,.02],[.27,9,.08,5,-5,1,0,-5,.04],[.60,17,.13,8,-9,1,0,-6,.05],[.78,12,.08,5,-6,.95,0,-3,.02],[.92,2,.01,1,-1,.35,0,0,0],[1,0,0,0,0,0,0,0,0]],
"sit":[[0,0,0,0,0,0,0,0,0],[.16,9,.06,8,-5,.15,.15,0,0],[.33,24,.24,29,-12,.5,.5,0,0],[.55,30,.57,56,-15,.8,.8,0,0],[.76,12,.85,82,-6,.7,.7,0,0],[.9,3,.96,88,-2,.3,.3,0,0],[1,0,1,90,0,0,0,0,0]],
"stand":[[0,0,1,90,0,0,0,0,0],[.17,14,.95,84,-7,.6,.6,0,0],[.34,31,.77,67,-15,.85,.85,0,0],[.56,24,.43,36,-12,.65,.65,0,0],[.78,8,.12,10,-4,.25,.25,0,0],[1,0,0,0,0,0,0,0,0]],
"blow":[[0,0,0,0,0,0,0,0,0],[.12,9,.04,3,-4,.36,.32,0,0],[.27,25,.14,9,-10,1,1,0,0],[.43,48,.30,16,-18,1,1,0,0],[.52,54,.36,18,-20,1,1,0,0],[.60,57,.39,19,-22,1,1,0,0],[.70,47,.29,15,-17,1,1,0,0],[.84,20,.10,7,-8,.72,.72,0,0],[1,0,0,0,0,0,0,0,0]],
"book":[[0,0,0,0,0,0,0,0,0],[.17,5,.02,3,-3,.4,0,-4,.02],[.35,10,.04,5,-5,1,0,-7,.04],[.58,7,.03,3,-3,1,0,-4,.02],[.82,1,0,0,0,.55,0,0,0],[1,0,0,0,0,0,0,0,0]],
"candle":[[0,0,0,0,0,0,0,0,0],[.25,8,.04,4,-4,1,0,-4,.02],[.55,9,.05,5,-5,1,0,-5,.03],[.8,4,.02,2,-2,.6,0,-2,0],[1,0,0,0,0,0,0,0,0]]}
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
arm=bpy.data.armatures.new("R6 Skeleton");rig=bpy.data.objects.new("R6 Motion Rig",arm);bpy.context.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
def bone(name,head,tail,parent=None):
    b=arm.edit_bones.new(name);b.head=head;b.tail=tail
    if parent:b.parent=arm.edit_bones[parent]
bone("Torso",(0,0,3),(0,0,4));bone("Head",(0,0,4),(0,0,5),"Torso")
for side,x in [("Right",1.5),("Left",-1.5)]:
    bone(side+" Arm",(x,0,3.8),(x,0,1.8),"Torso")
    x*=.34;bone(side+" Leg",(x,0,2),(x,0,0),"Torso")
bpy.ops.object.mode_set(mode='OBJECT')
# A rigid R6 preview mesh for each joint, bound with bone parenting.
for name,center,size in [("Torso",(0,0,3),(2,1,2)),("Head",(0,0,4.5),(1.25,1,1)),("Right Arm",(1.5,0,2.8),(1,1,2)),("Left Arm",(-1.5,0,2.8),(1,1,2)),("Right Leg",(.5,0,1),(1,1,2)),("Left Leg",(-.5,0,1),(1,1,2))]:
    bpy.ops.mesh.primitive_cube_add(size=1,location=center);o=bpy.context.object;o.name="Preview "+name;o.dimensions=size
    world=o.matrix_world.copy();o.parent=rig;o.parent_type='BONE';o.parent_bone=name;o.matrix_world=world
    m=bpy.data.materials.new(name);m.diffuse_color=(.30,.32,.36,1) if name=="Torso" else (.55,.57,.60,1);o.data.materials.append(m)
scene=bpy.context.scene;scene.render.fps=30;scene.frame_start=1;scene.frame_end=61
channels=["lean","drop","hip","head","right","left","yaw","shift"]
baked={};actions=[]
for name,keys in clips.items():
    rig.animation_data_clear()
    for k in channels:rig[k]=0.0
    for p in rig.pose.bones:p.rotation_mode='XYZ';p.rotation_euler=(0,0,0);p.location=(0,0,0)
    for row in keys:
        t,lean,drop,hip,head,r,l,yaw,shift=row;frame=1+round(t*60)
        for key,val in zip(channels,row[1:]):
            rig[key]=float(val);rig.keyframe_insert(data_path='["'+key+'"]',frame=frame,group="Runtime channels")
        tor=rig.pose.bones["Torso"];tor.rotation_euler=(math.radians(lean),0,math.radians(yaw));tor.location=(shift, -drop,0)
        rig.pose.bones["Head"].rotation_euler=(math.radians(head),0,0)
        for side,w in [("Right",r),("Left",l)]:
            rig.pose.bones[side+" Arm"].rotation_euler=(math.radians(-75*w),0,0)
            rig.pose.bones[side+" Leg"].rotation_euler=(math.radians(-hip),0,0)
        for p in rig.pose.bones:
            p.keyframe_insert(data_path="rotation_euler",frame=frame,group=p.name)
            p.keyframe_insert(data_path="location",frame=frame,group=p.name)
    action=rig.animation_data.action;action.name=name;action.use_fake_user=True;actions.append(action)
    # auto-clamped Bezier handles, including channel curves
    try:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for k in fc.keyframe_points:k.interpolation='BEZIER';k.handle_left_type='AUTO_CLAMPED';k.handle_right_type='AUTO_CLAMPED'
    except AttributeError:pass
    rows=[]
    for frame in range(1,62):
        scene.frame_set(frame);bpy.context.view_layer.update()
        rows.append([round(float(rig[k]),6) for k in channels])
    assert max(abs(rows[0][i]-keys[0][i+1]) for i in range(8))<.001
    assert max(abs(rows[-1][i]-keys[-1][i+1]) for i in range(8))<.001
    baked[name]=rows
rig.animation_data.action=next(a for a in actions if a.name=="blow");scene.frame_set(32)
bpy.ops.wm.save_as_mainfile(filepath=str((OUT/"R6_Interactions.blend").resolve()))
(OUT/"motion.json").write_text(json.dumps({"fps":30,"normalized_samples":61,"channels":channels,"clips":baked},indent=2))
(OUT/"keyframes.json").write_text(json.dumps(clips,indent=2))
print("BAKED",len(baked),"clips")
