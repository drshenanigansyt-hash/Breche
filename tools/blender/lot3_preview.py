"""Render matched views of the operator at the game's tint values."""
import sys
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import build_operator as op
import gunkit

out = Path(op.BUILD) / "lot3"
out.mkdir(exist_ok=True)
stage = sys.argv[-1]
female = stage=='apres_f'
path = Path(op.BUILD) / ("operator.blend" if stage == "avant" else "lot3/operator.blend")
arm, bodies, actions = op.load_saved_operator(str(path))
bodies[0].hide_render = female
bodies[1].hide_render = not female
op.preview_weapons(arm)
scene = bpy.context.scene
gunkit.use_gpu(scene)
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "AgX"
scene.render.resolution_percentage = 100
scene.render.resolution_x = 520
scene.render.resolution_y = 600
scene.world = bpy.data.worlds.new("Studio")
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.31,.33,.36,1)
for name, pos, watts, size in [('Key',(-2,3,3),340,2),('Edge',(2,-2,3),410,1.8),('Fill',(2,2,1.5),110,2)]:
    light = bpy.data.lights.new(name,'AREA')
    light.energy, light.shape, light.size = watts, 'DISK', size
    ob = bpy.data.objects.new(name, light)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector((0,0,1))-ob.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-.015))
floor = bpy.context.object
floor_mat = bpy.data.materials.new('StudioFloor')
floor_mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.092,.107,.118,1)
floor.data.materials.append(floor_mat)
bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.type='ORTHO'
def linear(value):
    return np.where(value <= .04045,value/12.92,((value+.055)/1.055)**2.4)

multipliers={}
sample_file=out/(('apres' if female else stage)+'_means.json')
means=json.loads(sample_file.read_text()) if sample_file.exists() else {}
for obj in (bodies[1] if female else bodies[0], bpy.data.objects['Gear']):
    mesh=obj.data
    for i, mat in enumerate(mesh.materials):
        if mat.name not in ('Tint_Main','Tint_Suit','Tint_Accent') or mat.name in multipliers:
            continue
        nt=mat.node_tree
        bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        base=bs.inputs['Base Color']
        source=base.links[0].from_node
        img=source.image
        pixels=np.empty(len(img.pixels),np.float32)
        img.pixels.foreach_get(pixels)
        pix=pixels.reshape(img.size[1],img.size[0],4)
        uv=mesh.uv_layers.active.data
        points=[np.mean([uv[j].uv[:] for j in p.loop_indices],axis=0) for p in mesh.polygons if p.material_index==i]
        pts=(np.array(points)*img.size[:]).astype(int)
        mean=np.mean(pix[pts[:,1]%img.size[1],pts[:,0]%img.size[0],:3],axis=0)
        if obj.name+'/'+mat.name in means:
            mean=linear(np.array(means[obj.name+'/'+mat.name]['rgb']))
        mix=nt.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        nt.links.new(source.outputs[0],mix.inputs[1])
        nt.links.new(mix.outputs[0],base)
        multipliers[mat.name]=(mix,mean)
        if bs.inputs['Roughness'].links:
            nt.links.remove(bs.inputs['Roughness'].links[0])
        bs.inputs['Roughness'].default_value={'Tint_Main':.8,'Tint_Suit':.9,'Tint_Accent':.6}[mat.name]
views=[
    ('Face',None,(0,3,.12),(0,0,.89),1.98),
    ('Dos',None,(0,-3,.12),(0,0,.89),1.98),
    ('Profil',None,(3,.02,.1),(0,0,.89),1.98),
    ('Sprint','Sprint',(2.4,1.1,.24),(0,.03,.89),2.02),
    ('Accroupi','Crouch_Idle',(1,2.4,.4),(0,.05,.72),1.62),
    ('Genou','Kneel_Work',(1.5,2,.48),(0,.1,.63),1.53),
    ('Visee','Aim_C_M',(1.5,2.5,.4),(0,.1,.91),1.98),
    ('Gilet',None,(.72,2.4,.46),(0,.09,1.265),.54),
    ('Sac',None,(-.95,-2.5,.53),(0,-.18,1.23),.53),
    ('Ceinture',None,(1.25,2.5,.42),(0,.015,.865),.58)]
if female:
    views=[views[i] for i in (0,1,3,4,5,6)]
    scene.render.resolution_x=390
    scene.render.resolution_y=450
    scene.cycles.samples=12
for index,(name,clip,offset,target,scale) in enumerate(views):
    defense=index in (1,3,5,8)
    camp=np.array((.2,.25,.34) if defense else (.45,.42,.32))
    for key,(mix,mean) in multipliers.items():
        rgb={'Tint_Suit':camp,'Tint_Main':camp*.55,'Tint_Accent':np.array((.2,.8,.95) if defense else (.95,.45,.1))}[key]
        mix.inputs[2].default_value=(*list(linear(rgb)/np.maximum(.02,mean)),1)
    arm.data.pose_position='POSE' if clip else 'REST'
    if clip:
        _,action,duration,_,slot=next(a for a in actions if a[0]==clip)
        op.set_clip(arm,action,slot,round(duration*(.30 if clip=='Sprint' else 0)))
    for wid in ('fa9','p9'):
        for obj in bpy.data.collections['w_'+wid].objects:
            obj.hide_render=not clip or wid=='p9'
    cam.location=Vector(target)+Vector(offset)
    cam.rotation_euler=(-Vector(offset)).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale
    scene.render.filepath=str(out/f'{stage}_{index:02}_{name}.png')
    bpy.ops.render.render(write_still=True)
