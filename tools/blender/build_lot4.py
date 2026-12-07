"""Build the six characters from the baked lot 3 rest mesh."""
from pathlib import Path
import sys
import bpy,bmesh
import numpy as np
from math import sin,cos,pi,tau
sys.path.insert(0,str(Path(__file__).parent))
import lot4_faces as faces
from lot4_portrait_mesh import head as portrait, hair_details
from lot4_tailoring import Cutter,material
from lot4_costumes import palette,costume
import build_operator as op
import op_body

stage=Path.cwd()/'build/blender/lot4'
arm,bodies,actions=op.load_saved_operator(str(stage.parent/'lot3/operator.blend'))
arm.data.pose_position='REST'
source=bpy.data.objects['Gear']
def join(target,addition):
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True); addition.select_set(True)
    bpy.context.view_layer.objects.active=target
    bpy.ops.object.join()

def islands(bm):
    seen=set()
    for v in bm.verts:
        if v in seen: continue
        queue=[v]; seen.add(v); group=[]
        while queue:
            p=queue.pop(); group.append(p)
            for e in p.link_edges:
                k=e.other_vert(p)
                if k not in seen: queue.append(k); seen.add(k)
        yield group

def crop(body):
    bm=bmesh.new(); bm.from_mesh(body.data)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z>1.536],context='VERTS')
    bm.to_mesh(body.data); bm.free()

def tailored(id):
    o=source.copy(); o.data=source.data.copy(); bpy.context.collection.objects.link(o)
    o.name=o.data.name='Gear_'+id
    bm=bmesh.new(); bm.from_mesh(o.data); discard=[]
    for group in islands(bm):
        xyz=np.array([v.co[:] for v in group]); x,y,z=xyz.mean(axis=0)
        if z>1.53:
            # Remove goggles and their elastic to expose eyes. Keep original recruit dome.
            remove=id in ('radar','grelot') or (z<1.665 and (y>.085 or np.ptp(xyz[:,0])>.17))
        else:
            remove=(id in ('torche','radar','grelot') and y<-.152 and z>1.0)
            if id=='torche' and y>.10 and 1.052<z<1.265: remove=True
            if id in ('torche','rempart') and z>1.675 and y>.103: remove=True
            if id=='radar':
                remove|=1.054<z<1.455 and abs(x)<.199 and z<1.44 and (abs(y)>.035 or abs(x)>.08)
                remove|=.58<z<.82 and abs(x)<.23
            if id=='rempart' and y<-.152 and z>1.0: remove=True
            if id=='rempart':
                remove|=.60<z<.80 and abs(x)<.23
            if id in ('torche','grelot'):
                remove|=.91<z<1.005 and abs(x)>.13
        if id in ('torche','rempart') and z>1.675 and y>.102: remove=True
        if remove: discard.extend(group)
    bmesh.ops.delete(bm,geom=discard,context='VERTS')
    bm.to_mesh(o.data); bm.free()
    return o

P=palette()
from lot4_surfaces import finish
finish(P,stage)
accent=bpy.data.materials['Tint_Accent']
# Borrow a patch from the armband's neutral weave, away from island gutters.
uv=source.data.uv_layers.active.data
quads=[p for p in source.data.polygons if p.loop_total==4 and source.data.materials[p.material_index]==accent]
def uvpoints(p): return np.array([uv[j].uv[:] for j in p.loop_indices])
quad=max(quads,key=lambda p:np.linalg.norm(uvpoints(p)[0]-uvpoints(p)[2])*np.linalg.norm(uvpoints(p)[1]-uvpoints(p)[3]))
a,b,_,d=uvpoints(quad)
swatch=(a+.09*(b+d-2*a),.82*(b-a),.82*(d-a))
for id in ('torche','radar','rempart','grelot','recrue'):
    gear=tailored(id); c=Cutter(); costume(c,id,P,accent)
    add=c.object('Nouveaux panneaux',arm,swatch)
    if id=='torche':
        # The apron bridges sternum, waist and upper legs. Its hem follows each thigh.
        sampler=op_body.body_sampler(bodies[0])
        for v in add.data.vertices:
            z=v.co.z
            if not (.68<z<1.265 and v.co.y>.07): continue
            existing=add.vertex_groups[v.groups[0].group]
            if existing.name=='chest':
                w=max(0,min(1,(1.25-z)/.20))
            elif existing.name.startswith('thigh'):
                ws=op_body.sample_weights(sampler,v.co)
                side=existing.name
                pelvis={k:w for k,w in ws.items() if k in ('hips','spine',side)}
                total=sum(pelvis.values())
                if total:
                    existing.remove([v.index])
                    for k,w in pelvis.items():
                        g=add.vertex_groups.get(k) or add.vertex_groups.new(name=k)
                        g.add([v.index],w/total,'REPLACE')
                continue
            else: continue
            if w:
                existing.add([v.index],1-w,'REPLACE')
                (add.vertex_groups.get('hips') or add.vertex_groups.new(name='hips')).add([v.index],w,'REPLACE')
    join(gear,add)
bpy.data.objects.remove(source,do_unlink=True)
for b in bodies: crop(b)
image=bpy.data.images.load(str(stage/'Tetes_albedo.png')) if '--reuse-atlas' in sys.argv and (stage/'Tetes_albedo.png').exists() else faces.atlas(stage)
for i,id in enumerate(faces.IDS):
    mat=material('Skin_'+id,(.4,.22,.16),.69)
    nt=mat.node_tree; tex=nt.nodes.new('ShaderNodeTexImage'); tex.image=image
    nt.links.new(tex.outputs['Color'],nt.nodes.get('Principled BSDF').inputs['Base Color'])
    mesh=portrait(i,mat); mesh.name='Head_'+id
    head=bpy.data.objects.new(mesh.name,mesh); bpy.context.collection.objects.link(head)
    head.parent=arm; head.modifiers.new('Armature','ARMATURE').object=arm
    head.vertex_groups.new(name='head').add(list(range(len(mesh.vertices))),1,'REPLACE')
    skin=np.array(faces.TRAITS[i][6])/255
    ear=material('Skin_'+id+'_oreilles',tuple(((skin+.055)/1.055)**2.4),.76)
    concha=material('Skin_'+id+'_conque',tuple((((skin+.055)/1.055)**2.4)*[.78,.65,.66]),.78)
    hcol=np.array(faces.TRAITS[i][7])/255
    hair=material('Meches_'+id,tuple(((hcol+.055)/1.055)**2.4),.82)
    c=Cutter()
    hair_details(c,mesh,i,hair)
    # A ribbed undercollar covers the retained neck and folds inward below the jaw.
    collar=material('Jersey_'+id,(.048,.060,.062) if id=='radar' else (.04,.044,.048),.94)
    nt=collar.node_tree; weave=nt.nodes.new('ShaderNodeTexImage')
    weave.image=bpy.data.images['Etoffes_Twill_normal']
    relief=nt.nodes.new('ShaderNodeNormalMap'); relief.inputs['Strength'].default_value=.11
    nt.links.new(weave.outputs['Color'],relief.inputs['Color'])
    nt.links.new(relief.outputs[0],nt.nodes.get('Principled BSDF').inputs['Normal'])
    c.loft((0,.006,1.49),[(-.058,.083,.086),(-.050,.080,.084),(-.035,.076,.081),
           (-.025,.075,.079),(-.010,.073,.078),(-.006,.074,.079),(-.003,.070,.075)],
           collar,'neck',28,lambda j,a:(0,0,.0013*cos(3*a+j*.6)-.005*max(0,sin(a))))
    # Rise into the occiput behind the ear; the front enters under the chin.
    c.loft((0,.008,1.49),[(-.021,.067,.071),(-.002,.065,.071),(.014,.062,.070),
           (.029,.061,.071),(.043,.061,.073),(.052,.059,.071),(.062,.052,.061)],
           ear,'neck',24,lambda j,a:(.0009*cos(3*a+.16*j),.0010*sin(3*a+.16*j),
                                    max(0,j-3)**2*.006*(1-sin(a))*.5))
    wide=faces.TRAITS[i][0]
    for s in (-1,1):
        x=s*.076*wide
        c.oval((x,-.001,1.606),(.010,.019,.030),ear,'head',10)
        c.oval((x+s*.008,-.0005,1.607),(.003,.011,.018),concha,'head',10)
        c.cord([(x+s*.008,-.002+.014*cos(a),1.608+.024*sin(a)) for a in np.linspace(-.9,4.52,13)],.0029,ear,'head',6)
        c.cord([(x+s*.011,-.005,1.597),(x+s*.012,.004,1.608),(x+s*.012,-.003,1.617)],.0023,ear,'head',6)
    if id=='radar':
        c.cord([(0,-.108,1.617),(.026,-.143,1.60),(.055,-.155,1.565),(.078,-.15,1.526),(.083,-.132,1.489),(.071,-.125,1.474)],[.021,.028,.023,.019,.011,.003],hair,'head',14)
    if id in ('radar','grelot','recrue_f'):
        c.oval((0,-.085,1.62),(.044,.045,.04),hair,'head',20)
        if id=='grelot':
            for strand in range(3):
                pts=[(.012*cos(phase+strand*tau/3)+.055*t,-.108-.012*sin(phase+strand*tau/3)-.033*t,1.62-.23*t) for t,phase in zip(np.linspace(0,1,20),np.linspace(0,12,20))]
                c.cord(pts,[.014-.008*t for t in np.linspace(0,1,20)],hair,'head',6)
            c.oval((.055,-.142,1.391),(.012,.012,.008),P['Maille_cote'],'head')
        else:
            for a in np.arange(7)*tau/7:
                c.cord([(.030*cos(a+t),-.10-.030*sin(t),1.62+.031*sin(a+t)) for t in np.linspace(0,pi,9)],.004,hair,'head',6)
    add=c.object('Oreilles et coiffure',arm); add.data.uv_layers.active.name='PortraitUV'
    join(head,add)
for ob in arm.children:
    if ob.type=='MESH' and ob.name.startswith(('Head_','Gear_')):
        bm=bmesh.new(); bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(ob.data); bm.free()
arm.data.pose_position='POSE'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(stage/'operator.blend'))
op_body.export(arm,str(stage/'operator.glb'))








