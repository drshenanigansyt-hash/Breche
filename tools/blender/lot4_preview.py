"""Game-coloured character review, strictly from the staged rest scene."""
import bpy,numpy as np,sys,json
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
import build_operator as op
import gunkit
from lot4_faces import IDS
dst=Path.cwd()/'build/blender/lot4'
arm,bodies,actions=op.load_saved_operator(str(dst/'operator.blend'))
sc=bpy.context.scene
sc.render.engine='CYCLES'; gunkit.use_gpu(sc)
sc.cycles.samples=10; sc.cycles.use_denoising=True
sc.render.resolution_percentage=100
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.25
sc.world=bpy.data.worlds.new('Studio'); sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.23,.26,.29,1)
for name,pos,energy,size in [('Principal',(-2,3,3.8),245,2),('Contour',(2,-2,3),390,1.9),('Diffuse',(2,2,2),90,2)]:
    data=bpy.data.lights.new(name,'AREA'); data.energy=energy; data.size=size
    o=bpy.data.objects.new(name,data); sc.collection.objects.link(o); o.location=pos; o.rotation_euler=(Vector((0,0,1.3))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(); cam=sc.camera=bpy.context.object
def linear(x): return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
means=json.loads((dst/'verification.json').read_text(encoding='utf8'))['tints']
mixes={}
for name in ('Tint_Suit','Tint_Main','Tint_Accent'):
    m=bpy.data.materials[name]; nt=m.node_tree; bs=nt.nodes.get('Principled BSDF'); base=bs.inputs['Base Color']
    src=base.links[0].from_socket; mix=nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=1
    nt.links.new(src,mix.inputs[1]); nt.links.new(mix.outputs[0],base); mixes[name]=mix
    rough=bs.inputs['Roughness']
    if rough.links: nt.links.remove(rough.links[0])
    rough.default_value={'Tint_Suit':.9,'Tint_Main':.8,'Tint_Accent':.6}[name]
colors=[(.95,.45,.1),(.2,.8,.95),(.85,.75,.2),(.85,.25,.3),(.6,.65,.7),(.6,.65,.7)]
views=[('face',(0,3,.04),(0,0,.92),2.02),('profil',(2.8,-1.1,.08),(0,0,.92),2.02),('dos',(0,-3,.03),(0,0,.92),2.02),('portrait',(.66,2.4,.11),(0,.015,1.633),.34),('nu',(-.62,2.4,.06),(0,.013,1.628),.31),('distance',(0,15,.10),(0,0,.91),0)]
clips=[('Sprint',(1.8,1.5,.4),(.02,0,.91),2.04),('Crouch_Idle',(-1.6,2.4,.42),(0,.05,.74),1.68),('Kneel_Work',(1.6,-2.1,.4),(0,.05,.65),1.60),('Aim_C_M',(1.5,2.6,.25),(0,.06,.91),2.02)]
mode=sys.argv[-1]
for i,id in enumerate(IDS):
    female=i in (1,3,5); gear='Gear_'+id.split('_')[0]
    for name,mix in mixes.items():
        camp=np.array((.45,.42,.32) if i in (0,1,4) else (.2,.25,.34))
        desired={'Tint_Suit':camp,'Tint_Main':camp*.55,'Tint_Accent':colors[i]}[name]
        mean=means[('Body_F/' if female else 'Body_M/')+name if name=='Tint_Suit' else gear+'/'+name]['rgb']
        mix.inputs[2].default_value=(*list(linear(np.array(desired))/linear(np.array(mean))),1)
    for o in arm.children: o.hide_render=o.name not in (gear,'Head_'+id,'Body_F' if female else 'Body_M')
    for name,offset,target,scale in (clips if mode=='poses' else views):
        arm.data.pose_position='POSE' if mode=='poses' else 'REST'
        if mode=='poses':
            _,act,duration,_,slot=next(a for a in actions if a[0]==name)
            op.set_clip(arm,act,slot,round(duration*(.30 if name=='Sprint' else 0)))
        bpy.data.objects[gear].hide_render=name=='nu'
        if name=='portrait' and i in (1,3): offset=(1.34,2.4,.11)
        if name=='nu' and i in (1,3,5): offset=(2.0,2.0,.07)
        cam.location=Vector(target)+Vector(offset)
        cam.rotation_euler=(-Vector(offset)).to_track_quat('-Z','Y').to_euler()
        cam.data.type='ORTHO' if scale else 'PERSP'
        if scale:
            cam.data.ortho_scale=scale+(.085 if name=='portrait' and i in (0,2) else 0)
            if name in ('portrait','nu') and i in (1,3,5): cam.data.ortho_scale+=.055
        if name=='portrait' and i in (0,2): cam.location.z+=.029
        else: cam.data.lens=25
        sc.render.resolution_x,sc.render.resolution_y=(400,440) if name in ('portrait','nu') else ((960,540) if not scale else (300,380))
        sc.render.film_transparent=True
        sc.render.filepath=str(dst/(id+'_'+name+'.png')); bpy.ops.render.render(write_still=True)


