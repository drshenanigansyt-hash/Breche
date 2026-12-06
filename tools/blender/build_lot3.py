"""Rebuild the worn kit, sculpt a dense rest-space source, project through a cage."""
import json
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).parent))
import build_operator as op
import op_body
import lot3_equipment as eq
import gunkit

dest=Path(op.BUILD)/'lot3'
dest.mkdir(exist_ok=True)
arm,bodies,actions=op.load_saved_operator(str(Path(op.BUILD)/'operator.blend'))
arm.data.pose_position='REST'
scene=bpy.context.scene
scene.render.engine='CYCLES'
gunkit.use_gpu(scene)
scene.cycles.samples=4
scene.cycles.use_denoising=False
old=bpy.data.objects['Gear']
bpy.data.objects.remove(old,do_unlink=True)
for mat in list(bpy.data.materials):
    if mat.name in ('Tint_Main','Tint_Accent','OperatorGear_Baked','G_Visor'):
        mat.name+=' Previous'
op_body.bmod.make_materials()
for module,names in ((op_body.bmod,('vest','pouch','backpack','kneepad','boot')),(op_body,('belt','thigh_pocket','holster'))):
    for name in names:
        setattr(module,name,getattr(eq,name))
old_helmet=op_body.bmod.helmet
def helmet(c,r):
    old_helmet(c,r)
    eq.finish_helmet(c,r)
op_body.bmod.helmet=helmet
old_glove=op_body.glove
def glove(c,r,side):
    old_glove(c,r,side)
    eq.finish_glove(c,r)
op_body.glove=glove
original_piece=op_body.bake_piece
counts=[]
shell_count=0
def record(fn,frame):
    global shell_count
    meshes=original_piece(fn,frame)
    total=0
    for mesh in meshes:
        mesh.calc_loop_triangles()
        total+=len(mesh.loop_triangles)
        # Local cutting-pattern coordinates survive joining and subdivision.
        inv=frame.inverted()
        coords=np.array([inv@v.co for v in mesh.vertices])
        bounds=np.maximum(np.ptp(coords,axis=0),.0001)
        pattern=(coords-coords.min(axis=0))/bounds
        attr=mesh.attributes.new('CutPattern','FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',pattern.astype('f').ravel())
        shell_count+=1
        offset=(shell_count%13,shell_count//13,0)
        attr=mesh.attributes.new('ProjectionOffset','FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',np.tile(offset,(len(coords),1)).astype('f').ravel())
    counts.append((fn.__name__,total))
    return meshes
op_body.bake_piece=record
gear=op_body.build_gear(arm,bodies[0],None)
gear.data.calc_loop_triangles()
print('PARTS',counts,'TOTAL',len(gear.data.loop_triangles),flush=True)
assert len(gear.data.loop_triangles)<=35000
(dest/'parts.json').write_text(json.dumps(counts))

def select(obj):
    bpy.context.view_layer.update()
    gunkit._select_only([obj])

def proxy(obj):
    ob=bpy.data.objects.new(obj.name+' Target',obj.data.copy())
    scene.collection.objects.link(ob)
    return ob

def high_source(low,cloth):
    high=proxy(low)
    select(high)
    sub=high.modifiers.new('Sculpt grid','SUBSURF')
    sub.subdivision_type='SIMPLE'
    sub.levels=3
    if not cloth:
        # Round the dense textile surface within the reach of the projection cage.
        sub.subdivision_type='CATMULL_CLARK'
        dg=bpy.context.evaluated_depsgraph_get()
        smooth=high.evaluated_get(dg).data
        rounded=np.empty((len(smooth.vertices),3),'f')
        smooth.vertices.foreach_get('co',rounded.ravel())
        sub.subdivision_type='SIMPLE'
    bpy.ops.object.modifier_apply(modifier=sub.name)
    me=high.data
    n=len(me.vertices)
    points=np.empty((n,3),'f')
    normals=np.empty_like(points)
    me.vertices.foreach_get('co',points.ravel())
    me.vertices.foreach_get('normal',normals.ravel())
    x,y,z=points.T
    if cloth:
        # Second body is translated only on the bake proxy.
        a=np.abs(np.where(x>.75,x-1.6,x))
        knee=np.exp(-((z-.53)/.073)**2)
        hip=np.exp(-((z-.82)/.082)**2)
        elbow=np.exp(-((a-.38)/.09)**2-((z-1.2)/.14)**2)
        phase=131*z+6*np.sin(9*a+4*y)+23*y+1.6*np.sin(17*z+9*x)
        pinch=.30+.70*np.sin(10*x-13*y+8*z)**2
        fold=(.0020*knee+.00125*hip+.0018*elbow)*pinch*(np.sin(phase)+.23*np.sin(1.7*phase+.3))
        # Raised double-needle outseam and knee panel, with individual stitch breaks.
        outer=np.clip((a-.108)/.045,0,1)*np.exp(-((z-.58)/.32)**6)
        seam=outer*np.exp(-((np.abs(y+.004*np.sin(z*12))-.004)/.0025)**2)
        seam+=.65*np.exp(-((np.abs(z-.49-.22*y)-.065)/.0035)**2)*np.clip(normals[:,1],0,1)
        stitch=.0008*seam*(.4+.6*np.maximum(0,np.cos(850*z+37*a)))
        height=fold+.0011*seam+stitch
        textile=np.ones(n,'f')
    else:
        pat=np.empty_like(points)
        me.attributes['CutPattern'].data.foreach_get('vector',pat.ravel())
        u,v,t=pat.T
        cloth_names=('Tint_Main','Tint_Accent','G_Webbing','G_Glove','G_Leather')
        material=np.zeros(n,'i')
        for poly in me.polygons:
            material[list(poly.vertices)]=poly.material_index
        textile=np.isin(material,[i for i,m in enumerate(me.materials) if m.name in cloth_names])
        delta=rounded-points
        limit=np.minimum(.92,.006/np.maximum(np.linalg.norm(delta,axis=1),1e-8))
        points+=delta*(limit*textile)[:,None]
        seam=np.exp(-((np.minimum(t,1-t)-.135)/.026)**2)
        seam+=np.exp(-((np.minimum(u,1-u)-.10)/.021)**2)*np.maximum(0,1-abs(t-.5)*2)
        # A twin-needle seam runs around the gusset. Thread rises in short
        # stitches on either side of the recessed fold of the fabric.
        around=np.arctan2(v-.5,u-.5)
        edge=.23+.042*np.cos(2*around+.7)
        hem=np.exp(-((t-edge)/.023)**2)
        rails=np.exp(-((abs(t-edge)-.037)/.018)**2)
        thread=rails*np.clip((np.cos(around*54)+.34)*1.5,0,1)*textile
        gather=np.exp(-((t-.18)/.21)**2)+.55*np.exp(-((t-.82)/.16)**2)
        fold=.00095*gather*np.sin(22*u+5*np.sin(6*v)+9*t)
        stitch=seam*(.00045+.00045*np.maximum(0,np.cos(2*np.pi*(x*205+y*192+z*181))))
        height=textile*(fold+stitch-.00065*hem+.00055*thread)
    points+=normals*height[:,None]
    me.vertices.foreach_set('co',points.ravel())
    wear=me.attributes.new('SeamWear','FLOAT','POINT')
    wear.data.foreach_set('value',np.asarray(np.clip(seam*textile,0,1),'f'))
    if not cloth:
        detail=me.attributes.new('StitchTone','FLOAT','POINT')
        detail.data.foreach_set('value',np.asarray((.14*thread-.12*hem)*textile,'f'))
    me.update()
    print('HIGH',low.name,n,'vertices',flush=True)
    return high

def source_shader(source,cloth):
    """Cycles' pointiness and short-distance ray AO are sampled on the sculpt."""
    m=bpy.data.materials.new('Sculpt '+source.name)
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    out=nt.nodes.get('Material Output')
    node=nt.nodes.new
    def link(a,b): nt.links.new(a,b)
    def calc(op,a,b):
        n=node('ShaderNodeMath'); n.operation=op
        for socket,value in zip(n.inputs,(a,b)):
            if isinstance(value,(int,float)): socket.default_value=value
            else: link(value,socket)
        return n.outputs[0]
    src=source.node_tree.nodes.get('Principled BSDF')
    tint=source.name.startswith('Tint')
    color=(.80,)*3 if tint else tuple(source.diffuse_color[:3])
    if source.name=='G_Balaclava': color=(.025,.030,.028)
    if source.name=='G_Webbing': color=(.055,.052,.044)
    rough={'Tint_Main':.8,'Tint_Suit':.9,'Tint_Accent':.6,'G_Balaclava':.92}.get(source.name,src.inputs['Roughness'].default_value if src else .77)
    metal=src.inputs['Metallic'].default_value if src else 0
    textile=tint or source.name in ('G_Balaclava','G_Glove','G_Webbing','G_Leather')
    geom=node('ShaderNodeNewGeometry')
    noise=node('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=46
    link(geom.outputs['Position'],noise.inputs['Vector'])
    axes=node('ShaderNodeSeparateXYZ'); link(geom.outputs['Position'],axes.inputs[0])
    x,y,z=axes.outputs
    # Diagonal twill, using two yarn directions plus a slow variation in tension.
    warp=calc('MULTIPLY',calc('ADD',calc('ADD',x,calc('MULTIPLY',y,.77)),calc('MULTIPLY',z,.29)),2350)
    weft=calc('MULTIPLY',calc('ADD',z,calc('MULTIPLY',x,.36)),2620)
    weave=calc('MULTIPLY',calc('SINE',warp,0),calc('SINE',weft,0))
    bump=node('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00032 if textile else .00009
    bump.inputs['Strength'].default_value=.45
    link(weave if textile else noise.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    edge=calc('SUBTRACT',geom.outputs['Pointiness'],.48)
    att=node('ShaderNodeAttribute'); att.attribute_name='SeamWear'
    relief=calc('ADD',calc('MULTIPLY',edge,1.8),calc('MULTIPLY',att.outputs['Fac'],.09))
    if textile and not cloth:
        detail=node('ShaderNodeAttribute'); detail.attribute_name='StitchTone'
        relief=calc('ADD',relief,detail.outputs['Fac'])
    value=calc('ADD',.82,calc('ADD',relief,calc('MULTIPLY',noise.outputs[0],.18)))
    if textile: value=calc('ADD',value,calc('MULTIPLY',weave,.040))
    rgb=node('ShaderNodeVectorMath'); rgb.operation='SCALE'
    rgb.inputs[0].default_value=color; link(value,rgb.inputs['Scale'])
    link(rgb.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    ao=node('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value=.045; ao.samples=8
    orm=node('ShaderNodeCombineColor')
    link(ao.outputs['AO'],orm.inputs[0])
    link(calc('ADD',rough-.06,calc('MULTIPLY',noise.outputs[0],.12)),orm.inputs[1])
    orm.inputs[2].default_value=metal
    emission=node('ShaderNodeEmission')
    return m,bs,out,emission,rgb.outputs[0],orm.outputs[0]

def bake(low,cloth):
    prefix='Uniforme' if cloth else 'Equipement'
    high=high_source(low,cloth)
    shaders=[source_shader(m,cloth) for m in high.data.materials]
    for i,shader in enumerate(shaders): high.data.materials[i]=shader[0]
    dummy=bpy.data.materials.new(prefix+' Target')
    for i in range(len(low.data.materials)): low.data.materials[i]=dummy
    target=dummy.node_tree.nodes.new('ShaderNodeTexImage')
    dummy.node_tree.nodes.active=target
    for obj in scene.objects:
        obj.hide_render=obj not in (low,high)
    size=2048
    imgs={}
    def move_shells(obj,sign):
        coords=np.empty((len(obj.data.vertices),3),'f')
        offset=np.empty_like(coords)
        obj.data.vertices.foreach_get('co',coords.ravel())
        obj.data.attributes['ProjectionOffset'].data.foreach_get('vector',offset.ravel())
        obj.data.vertices.foreach_set('co',(coords+sign*offset).ravel())
        obj.data.update()
    if not cloth:
        for obj in (high,low): move_shells(obj,1)
    passes=('normal','albedo','orm') if cloth else ('normal','albedo','roughmetal','orm')
    for kind in passes:
        if kind=='orm' and not cloth:
            for obj in (high,low): move_shells(obj,-1)
        for m,bs,out,emission,color,orm in shaders:
            nt=m.node_tree
            if kind=='normal':
                nt.links.new(bs.outputs[0],out.inputs[0])
            else:
                if kind=='roughmetal':
                    ao_socket=orm.node.inputs[0]
                    nt.links.remove(ao_socket.links[0])
                    ao_socket.default_value=1
                elif kind=='orm' and not cloth:
                    ao=next(n for n in nt.nodes if n.type=='AMBIENT_OCCLUSION')
                    nt.links.new(ao.outputs['AO'],orm.node.inputs[0])
                nt.links.new(color if kind=='albedo' else orm,emission.inputs[0])
                nt.links.new(emission.outputs[0],out.inputs[0])
        img=bpy.data.images.new(prefix+'_'+kind,size,size,alpha=False)
        img.colorspace_settings.name='sRGB' if kind=='albedo' else 'Non-Color'
        target.image=img
        gunkit._select_only([low,high])
        cage=.0038 if cloth or kind=='orm' else .008
        bpy.ops.object.bake(type='NORMAL' if kind=='normal' else 'EMIT',use_selected_to_active=True,use_cage=True,cage_extrusion=cage,max_ray_distance=2*cage+.001,margin=6)
        if kind=='roughmetal':
            roughmetal=np.empty(size*size*4,'f')
            img.pixels.foreach_get(roughmetal)
            continue
        if kind=='orm' and not cloth:
            packed=np.empty(size*size*4,'f')
            img.pixels.foreach_get(packed)
            packed.reshape(-1,4)[:,1:3]=roughmetal.reshape(-1,4)[:,1:3]
            img.pixels.foreach_set(packed)
        img.filepath_raw=str(dest/(img.name+'.png'))
        img.save()
        imgs[kind]=img
    bpy.data.objects.remove(high,do_unlink=True)
    return imgs

def result_material(name,imgs):
    existing=bpy.data.materials.get(name)
    if existing: existing.name+=' Source'
    return gunkit.baked_material(name,imgs['albedo'],imgs['orm'],imgs['normal'])

if '--sources' in sys.argv:
    # Native rest-space sculpts with shader yarn and curvature wear retained.
    archive=bpy.data.scenes.new('Lot 3 - sources de cuisson')
    for source in [gear]+bodies:
        low=proxy(source)
        hi=high_source(low,source!=gear)
        hi.name='HD '+source.name
        hi.location.x=1.6 if source.name=='Body_F' else 0
        for i,mat in enumerate(list(hi.data.materials)):
            hi.data.materials[i]=source_shader(mat,source!=gear)[0]
        archive.collection.objects.link(hi)
    bpy.data.libraries.write(str(dest/'sculptures.blend'),{archive},compress=True,fake_user=True)
    print('HD SOURCES SAVED',flush=True)
    sys.exit(0)

low=proxy(gear)
select(low)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.08,island_margin=.0025)
bpy.ops.object.mode_set(mode='OBJECT')
uv=gear.data.uv_layers.new(name='KitUV')
uvdata=np.empty(len(low.data.loops)*2,'f')
low.data.uv_layers.active.uv.foreach_get('vector',uvdata)
uv.uv.foreach_set('vector',uvdata)
uv.active_render=True
gear.data.uv_layers.active=uv
imgs=bake(low,False)
bpy.data.objects.remove(low,do_unlink=True)
names=[m.name for m in gear.data.materials]
result={n:result_material(n,imgs) for n in ('Tint_Main','Tint_Accent','OperatorGear_Baked','G_Visor')}
for i,name in enumerate(names):
    gear.data.materials[i]=result.get(name,result['OperatorGear_Baked'])
if '--reuse-cloth' in sys.argv:
    imgs={k:bpy.data.images.load(str(dest/('Uniforme_'+k+'.png'))) for k in ('albedo','orm','normal')}
    for k in ('orm','normal'): imgs[k].colorspace_settings.name='Non-Color'
else:
    copies=[proxy(b) for b in bodies]
    copies[1].location.x=1.6
    low=gunkit._join(copies)
    imgs=bake(low,True)
    bpy.data.objects.remove(low,do_unlink=True)
for i,name in enumerate(('Tint_Suit','G_Balaclava')):
    mat=result_material(name,imgs)
    for body in bodies: body.data.materials[i]=mat
for ob in scene.objects: ob.hide_render=False
arm.data.pose_position='POSE'
scene.render.bake.use_cage=False
scene.render.bake.use_selected_to_active=False
from lot3_export import export
export(arm,gear,dest)
