"""Lot 5, Blender en arrière-plan depuis la racine.

Entrées : les neuf GLB d'origine de la révision 0c275f9 dans
build/blender/lot5/source (operator, fp_arms et w_*).
Une invocation par mode après -- : operator, arms, guns, props,
verify, faces, poses, fpview, gunboard. Aucune copie dans assets.
"""
import bpy,sys,struct,json,zlib,math
from pathlib import Path
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
import lot4_faces as f
D=Path('build/blender/lot5').resolve()
D.mkdir(parents=True,exist_ok=True)
# Keep the lot 4 source independent of the installed output on subsequent runs.
A=D/'source'
if not A.is_dir() and sys.argv[-1]!='props':
    raise FileNotFoundError(f"Placer les GLB du lot 4 dans {A} avant la génération")
mode=sys.argv[-1]
def read(path):
    global j,b
    data=path.read_bytes()
    n=struct.unpack_from('<I',data,12)[0]
    j=json.loads(data[20:20+n])
    b=bytearray(data[28+n:])
def arr(k):
    a=j['accessors'][k]; v=j['bufferViews'][a['bufferView']]
    return np.frombuffer(b,{5121:'u1',5123:'u2',5125:'u4',5126:'f4'}[a['componentType']],count=a['count']*dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)[a['type']],offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a['count'],-1)
def prim():
    for m in j['meshes']:
        for p in m['primitives']:
            yield m['name'],j['materials'][p['material']]['name'],p
if mode=='info':
    for file in ('operator','w_p9','fp_arms','frag'):
        read((Path('assets/breche') if file=='frag' else A)/(file+'.glb'))
        print(file,[m['name'] for m in j['meshes']][:22],[m['name'] for m in j['materials']][:40])
        for im in j.get('images',[]):
            v=j['bufferViews'][im['bufferView']]
            print(im['name'],v['byteLength'],struct.unpack_from('>II',b,v['byteOffset']+16))
        for m,t,p in prim():
            if file=='operator' and ('torche' in t or t=='Tint_Suit') or file=='frag':
                x=arr(p['attributes']['POSITION'])
                print(m,t,x.min(0),x.max(0),p['attributes'])
        print(j['materials'][0])
    for name in ['lot4_faces','lot4_lineup']:
        im=bpy.data.images.load(str(D.parent/(name+'.png')))
        im.scale(720,int(720*im.size[1]/im.size[0])); im.filepath_raw=str(D/(name+'.png')); im.save()
if mode=='inspect':
    for name in ('operator','fp_arms'):
        read(A/(name+'.glb'))
        print([j['nodes'][k]['name'] for k in j['skins'][0]['joints']][:28])
        for m,t,p in prim():
            if name=='fp_arms' or t in ('G_Balaclava','Skin_recrue_f','Eyes_recrue_f'):
                x=arr(p['attributes']['POSITION'])
                print(m,t,len(x),x.min(0),x.max(0),p['attributes'],j['materials'][p['material']])
                if t=='G_Balaclava':
                    for h in np.arange(1.43,1.54,.01):
                        q=x[abs(x[:,1]-h)<.005]
                        if len(q):print(round(h,2),q.min(0),q.max(0))
        print([a['name'] for a in j['animations']][:45])
def png(rgb):
    rgb=np.uint8(np.clip(rgb,0,255))
    h,w,_=rgb.shape
    def chunk(t,d):
        return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
    diff=rgb.copy(); diff[:,1:]-=rgb[:,:-1]
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\1'+r.tobytes() for r in diff),5))+chunk(b'IEND',b'')
def pixels(path):
    im=bpy.data.images.load(str(path)); im.colorspace_settings.name='Non-Color'
    w,h=im.size; data=np.empty(h*w*4,'f'); im.pixels.foreach_get(data)
    bpy.data.images.remove(im)
    return np.round(data.reshape(h,w,4)[::-1,:,:3]*255).copy()
def img(name):
    v=j['bufferViews'][next(i['bufferView'] for i in j['images'] if i['name'].split('.')[0]==name)]
    path=D/(name+'.png'); o=v['byteOffset']; path.write_bytes(b[o:o+v['byteLength']])
    return pixels(path)
def append(seq,item):
    seq.append(item);return len(seq)-1
def view(data):
    b.extend(bytes(-len(b)%4))
    k=append(j['bufferViews'],dict(buffer=0,byteOffset=len(b),byteLength=len(data)))
    b.extend(data);return k
def texture(name,rgb):
    i=append(j.setdefault('images',[]),dict(name=name,mimeType='image/png',bufferView=view(png(rgb))))
    return {'index':append(j.setdefault('textures',[]),dict(source=i))}
def save(file,replace):
    out=bytearray()
    for k,v in enumerate(j['bufferViews']):
        s=v.get('byteOffset',0)
        data=replace.get(k,b[s:s+v['byteLength']])
        out.extend(bytes(-len(out)%4))
        v.update(byteOffset=len(out),byteLength=len(data))
        out.extend(data)
    out.extend(bytes(-len(out)%4));j['buffers'][0]['byteLength']=len(out)
    meta=json.dumps(j,separators=(',',':')).encode();meta+=b' '*(-len(meta)%4)
    data=struct.pack('<4sIII4s',b'glTF',2,len(meta)+len(out)+28,len(meta),b'JSON')+meta+struct.pack('<I4s',len(out),b'BIN')+out
    print(file,len(data),flush=True); (D/file).write_bytes(data)
def swap(repl,name,rgb):
    repl[next(i['bufferView'] for i in j['images'] if i['name'].split('.')[0]==name)]=png(rgb)
def bounds(p):
    k=p['attributes']['POSITION'];x=arr(k)
    j['accessors'][k].update(min=x.min(0).tolist(),max=x.max(0).tolist())
def reshape(i,t,p):
    a=p['attributes']; P=arr(a['POSITION']); N=arr(a['NORMAL'])
    x,h,d=P.T.copy()*1000; z=h-1494; y=-d; u=abs(x)
    woman=i%2; eye=f.TRAITS[i][3]
    g=lambda cx,cz,w,l:f.gaussian(u,z,cx,cz,w,l)*np.clip(y/48,0,1)
    if t.endswith(('oreilles','conque')):
        # Ear lobes descend alongside the neck. Separate by connected component.
        neck=h<1520
        triangles=arr(p['indices']).reshape(-1,3)
        while True:
            size=neck.sum()
            neck[triangles[neck[triangles].any(1)]]=True
            if size==neck.sum():break
        ear=~neck
        P[ear,1]+=(z[ear]-112)*[.10,-.1,.15,.02,-.06,-.13][i]*.001
        P[ear,2]+=(z[ear]-112)*.00014
        P[ear,0]+=np.sign(x[ear])*[1,-1,2,-2,1,-1][i]*.001
        # Cover the unchanged Body_* undersuit even at its widest collar ring.
        taper=np.exp(-((z-12)/17)**2)
        P[neck,0]*=1.025-[.046,.058,.022,.052,.045,.059][i]*taper[neck]
        P[neck,2]*=1.035-.04*taper[neck]
        ridge=33+z*.48
        P[neck,2]-=.001*((7 if not woman else 1)*g(0,10,14,10)+4*g(ridge,10,10,31))[neck]
        N[neck,0]+=(.30*np.sin(x*.13)*g(0,10,20,14)+.25*np.sign(x)*np.sin((u-ridge)*.13)*g(ridge,10,14,31))[neck]
        N[neck,1]-=(.25*taper-.24*g(0,22,18,12))[neck]
    elif t.startswith('Jersey'):
        P[:,1]-=.004*np.clip((h-1430)/50,0,1)
        P[:,0]*=1.02;P[:,2]*=1.035
    elif t.startswith('Meches'):
        if i==5:
            P[:,0]*=1.06; P[:,1]+=.008*np.clip(d/70,0,1)
    else:
        # Keep all material boundaries continuous in object space.
        cheek=g(43,82,28,30); jaw=np.exp(-((z-39)/38)**2)
        P[:,0]*=1+jaw*[-.035,.035,-.028,.051,.035,-.095][i]+cheek*[.032,-.02,.04,.055,0,.045][i]
        P[:,0]+=.001*([1.5,-1,2,-1.3,1,-.8][i]*g(0,85,16,24)+1.4*g(0,31,34,27))
        P[:,1]+=.001*(np.sign(x)*g(23,51,13,9)*[1.4,-1.2,.6,1.7,-.6,1][i]+[0,2,-2,0,-1,4][i]*g(0,30,35,27))
        P[:,2]-=.001*([1,-3,3,-4,-1,-9][i]*g(0,88,16,18)+[2,-2,1,3,-2,-4][i]*g(0,112,10,26)+[0,2,-2,4,2,4][i]*g(0,49,22,10)+[1,3,1,2,2,5][i]*cheek)
        P[:,2]+=.001*([2,4,2,3,1,6][i]*g(eye,140,21,10)+[1,1,3,1,0,2][i]*g(0,20,20,12))
        orbit=g(eye,125,14,6)
        P[:,2]-=.0018*orbit
        P[:,1]+=.001*(z-125)*orbit*(.18+.08*woman)
        crown=np.clip((z-181)/32,0,1); theta=np.arctan2(x,y)
        wave=[np.sin(theta*13+z*.09),np.sin(theta*7-z*.08),0,np.sin(theta*19),np.cos(theta*24+z),np.sin(theta*5+z*.053)][i]
        P[:,1]+=.001*crown*([2,1,-2,1,3,3][i]+wave*[1.8,1,.1,1.1,1,2][i])
        P[:,0]+=.001*crown*[-2,1,0,2,0,5][i]
        if t.startswith('Eyes'):
            N[:]=np.stack(((x-np.sign(x)*(eye-.8))/16,(z-125)/14,-np.ones_like(x)),1)
        else:
            soft=g(42,80,24,24)+.7*g(0,53,28,21)+g(eye,143,24,12)
            N[:,0]=N[:,0]*(1-.38*soft)+.38*soft*x/93
            N[:,1]*=1-.39*soft
            N[:,0]+=.18*(u-eye)/14*np.sign(x)*orbit
            N[:,1]+=.15*(z-125)/6*orbit
    N[:]/=np.maximum(.001,np.linalg.norm(N,axis=1,keepdims=True))
    T=arr(a['TANGENT'])[:,:3];T[:]-=N*np.sum(T*N,axis=1,keepdims=True);T[:]/=np.maximum(.001,np.linalg.norm(T,axis=1,keepdims=True))
    bounds(p)
def portrait(i,rgb):
    rng=np.random.default_rng(952+i)
    n=len(rgb); a,z=np.meshgrid(((np.arange(n,dtype='f')+.5)/n-.5)*2*np.pi,(1-(np.arange(n,dtype='f')+.5)/n)*248)
    x=f.surface(i,a,z)[0].astype('f');u=abs(x); eye,mouth,cant=f.TRAITS[i][3:6]
    mask=np.clip(np.cos(a)*5,0,1)
    g=lambda cx,cz,w,h:f.gaussian(u,z,cx,cz,w,h)*mask
    def mix(color,k):
        k=np.clip(k,0,1)[:,:,None];rgb[:]=rgb*(1-k)+k*color
    noise=rng.standard_normal(a.shape,dtype='f')
    cloud=np.sin(x*.41+np.sin(.37*z))*np.cos(.27*z+a*7)+.6*np.cos(x*.17+z*.14)
    line=125+cant*(u-eye)/14
    r=np.hypot(u-eye+.8,(z-125.45)*1.17)
    arch=np.clip(1-((u-eye)/14.2)**2,0,1)
    lid=line+(3.6+.6*(i%2))*arch
    opening=f.sigmoid((lid-z)*4)*f.sigmoid((z-line+3.1*arch)*4)*mask*(arch>0)
    mix([101,53,48],g(eye,115,17,5)*.32+g(eye,135,19,6)*.24)
    mix([186,67,52],(.115+.04*cloud)*(g(49,95,24,16)+g(0,84,17,11)))
    mix([78,42,38],(.14+.035*cloud)*g(16+.45*(80-z),61,2.1,17))
    if i%2==0:
        mix([38,33,32],(.21+.16*noise)*f.sigmoid((38+.48*u-z)/3)*mask*(1-g(0,47,26,10)))
    else:
        mix([149,56,51],g(0,46,mouth*.83,4.7)*.52+g(0,52,16,3)*.38)
    for k in range([4,1,5,2,2,1][i]):
        rgb*=1-(.16*g(eye+20,123-k*2+(u-eye-14)*(.31-.13*k),7,.6)+.09*g(0,153+k*4+2*np.sin(x/12+i),39,.59))[:,:,None]
    for k in range([60,170,75,30,40,265][i]):
        xx=rng.uniform(-64,64);zz=rng.normal(93,8); rr=rng.uniform(.25,1.1)
        ix=int(n*(.5+np.arcsin(xx/(76*f.TRAITS[i][0]))/(2*np.pi))); iy=int(n*(1-zz/248))
        sl=np.s_[iy-10:iy+10,ix-24:ix+24]
        rgb[sl]*=1-.15*np.exp(-((x[sl]-xx)**2+(z[sl]-zz)**2)/rr**2)[:,:,None]
    rgb+=(noise*2+cloud*2.7)[:,:,None]
    mix([175,155,145],opening*.76)
    color=np.array([[110,73,43],[85,54,31],[86,111,113],[131,85,42],[90,57,38],[76,113,91]][i])
    iris=f.sigmoid((5.95-r)*5)*opening
    rays=np.cos(31*np.arctan2(z-line,u-eye+.8)+r*.45)
    mix(color*(.86+.16*rays-.32*np.tanh((z-line)/2))[:,:,None],iris)
    mix([21,17,18],iris*(f.sigmoid((2.55-r)*6)+.86*f.sigmoid((r-4.9)*5)))
    mix([68,36,32],g(eye,lid-1,15,1.8)*.39)
    mix([40,24,21],g(eye,lid,13,.9+.35*(i%2))*.93)
    mix([110,61,51],g(eye,line-3.1*arch-.55,12,.72)*.53)
    mix([245,246,250],opening*np.exp(-((x-np.sign(x)*(eye-.8)+1.55)/.91)**2-((z-line-1.42)/.92)**2))
    roots=f.sigmoid((z-f.hairline(i,a)+noise*.65)*2)
    if i==5:
        fringe=f.sigmoid((z-182+13*np.sin(3*a+.6)+noise)*1.2)*mask
        mix([72,40,27],fringe);roots=np.maximum(roots,fringe)
    comb=np.sin(155*a+[.33,-.18,.05,.22,.02,-.47][i]*z+9*np.sin(3*a+z*.021+i))
    rgb+=roots[:,:,None]*(comb*7+noise*5+cloud*2)[:,:,None]
    if i==2:mix([164,154,146],roots*(.36+.19*noise))
    if i==4:mix([25,20,19],roots*(.65+.27*noise))
    if i==5:mix([116,57,28],roots*(.45+.21*comb))
    return np.uint8(np.clip(rgb,0,255))
def joints_mask():
    mask=np.zeros((2048,2048),'f')
    for m,t,p in prim():
        if t!='Tint_Suit':continue
        pos=arr(p['attributes']['POSITION']); uv=arr(p['attributes']['TEXCOORD_0'])*2048
        x,h,d=pos.T
        strength=np.maximum.reduce([np.exp(-((h-.51)/.105)**2),.65*np.exp(-((h-.91)/.11)**2),
                np.exp(-((abs(x)-.365)/.085)**2),.85*np.exp(-((abs(x)-.515)/.048)**2)])
        for tri in arr(p['indices']).reshape(-1,3):
            s=strength[tri]
            if max(s)<.015: continue
            q=uv[tri]; (a,c),(e,g),(l,r)=q
            den=(g-r)*(a-l)+(l-e)*(c-r)
            if abs(den)<.001: continue
            x0,y0=np.maximum(0,q.min(0).astype(int)-2);x1,y1=np.minimum(2048,q.max(0).astype(int)+3)
            y,x=np.ogrid[y0:y1,x0:x1]; x=x+.5-l;y=y+.5-r
            u=((g-r)*x+(l-e)*y)/den;v=((r-c)*x+(a-l)*y)/den
            patch=mask[y0:y1,x0:x1]
            np.maximum(patch,(u*s[0]+v*s[1]+(1-u-v)*s[2])*(u>-.04)*(v>-.04)*(u+v<1.04),out=patch)
    return mask
def detail(name,repl,body=False,gear=False):
    col=img(name+'_albedo'); orm=img(name+'_orm'); norm=img(name+'_normal')
    h,w=orm.shape[:2];y,x=np.ogrid[:h,:w];x=x.astype('f');y=y.astype('f')
    rng=np.random.default_rng(42)
    noise=rng.standard_normal((h,w),dtype='f')
    cloud=np.sin(x*.087+y*.04)*np.cos(y*.15-x*.015)+np.sin(y*.049+x*.023)*.65
    ao=orm[:,:,0]/255; metal=orm[:,:,2]/255
    slope=np.linalg.norm(norm[:,:,:2]-128,axis=2)/128
    rim=np.clip((slope-.14)*1.8,0,1)*np.clip((ao-.64)*4,0,1)
    if body:
        joint=joints_mask()
        phase=.27*y+.11*x+2*np.sin(.048*x+.026*y)+.6*cloud
        crease=np.sin(phase)*joint
        col[:]=col.mean(2,keepdims=True)
        col*=np.clip(1+joint*(-.13+.055*cloud)+.094*crease-.17*(1-ao),.55,1.1)[:,:,None]
        norm[:,:,:2]=128+(norm[:,:,:2]-128)*(1.23+.46*joint[:,:,None])
        norm[:,:,1]+=joint*19*np.cos(phase)
        orm[:,:,1]+=joint*(9+cloud*6)
    else:
        scratches=np.zeros((h,w),'f')
        for k in range(w*2):
            r,c=rng.integers(0,h-40,2); length=rng.integers(3,38);a=rng.uniform(-1,1)
            u=np.arange(length);scratches[r+np.int32(u*a),c+u]=np.sin(u*np.pi/length)
        wear=np.clip((rim*(.7+.3*cloud+.35*noise)+scratches*.55)*(.28+.72*metal),0,1)
        if gear:
            wear*=.6
            col+=((.35+.25*cloud)*rim*38-13*(1-ao))[:,:,None]
        else:
            col*=np.clip(.95+.065*cloud*(1-metal)+.018*noise,.72,1.14)[:,:,None]
            col+=(np.clip(1-ao,0,1)*(.68+.24*cloud))[:,:,None]*[43,36,25]
            orm[:,:,2]+=wear*52
        col+=(193-col)*wear[:,:,None]*.72
        orm[:,:,1]+=np.clip(12*cloud+4*noise,-28,28)-wear*60+17*(1-ao)
        norm[:,:,:2]=128+(norm[:,:,:2]-128)*1.15
    norm[:,:,2]=128+np.sqrt(np.maximum(0,127**2-np.sum((norm[:,:,:2]-128)**2,axis=2)))
    for suffix,data in [('normal',norm),('orm',orm),('albedo',col)]:
        step=4 if body or gear else 2
        swap(repl,name+'_'+suffix,np.round(data/step)*step)
def operator():
    read(A/'operator.glb');repl={}
    for m,t,p in prim():
        if m.startswith('Head_'):
            for key in ('POSITION','NORMAL','TANGENT'):
                acc=j['accessors'][p['attributes'][key]]
                v=j['bufferViews'][acc['bufferView']];o=v['byteOffset']
                acc['bufferView']=view(bytes(b[o:o+v['byteLength']]))
            reshape(f.IDS.index(m[5:]),t,p)
    locks()
    rgb=img('Tetes_albedo')
    for i in range(6):
        x=i%3*1024;y=(1-i//3)*1024
        tile=rgb[y:y+1024,x:x+1024];tile[:]=portrait(i,tile)
    swap(repl,'Tetes_albedo',np.round(rgb/2)*2)
    rng=np.random.default_rng(123);grain=rng.normal(size=(512,512))
    normal=np.zeros((512,512,3));normal[:,:,2]=254
    for axis in (0,1):normal[:,:,axis]=128+np.round(np.gradient(grain,axis=axis)*2)*5
    orm=np.full_like(normal,255);orm[:,:,1]=np.round(151+grain*6);orm[:,:,2]=0
    pores=texture('Tetes_normal',normal);rough=texture('Tetes_orm',orm)
    for mat in j['materials']:
        t=mat['name'];pbr=mat['pbrMetallicRoughness']
        if t[5:] in f.IDS and t.startswith('Skin_'):
            mat['normalTexture']=pores;pbr.update(roughnessFactor=1,metallicRoughnessTexture=rough)
        if t.startswith('Eyes_'):
            pbr['roughnessFactor']=.17;mat.pop('extensions',None)
        if t in ('Acier_bruni','Laiton','Fil_cuivre'):pbr.update(roughnessFactor=.31,metallicFactor=.88)
    detail('Uniforme',repl,body=True);detail('Equipement',repl,gear=True)
    save('operator.glb',repl)
guns=sorted(A.glob('w_*.glb'))

if mode=='guns':
    for path in guns:
        read(path); repl={};detail(path.stem,repl);save(path.name,repl)

def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=4;s.cycles.use_denoising=True
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
    s.view_settings.look='AgX - Medium High Contrast'
    s.world=bpy.data.worlds.new('Studio');s.world.use_nodes=True
    s.world.node_tree.nodes['Background'].inputs[0].default_value=(.19,.22,.26,1)
    for pos,power,size in [((-2,3,3.8),245,2),((2,-2,3),370,1.9),((2,2,2),78,2)]:
        bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.data.energy=power;o.data.size=size
        o.rotation_euler=(Vector((0,0,1.1))-o.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add();s.camera=bpy.context.object;s.camera.data.type='ORTHO'
    return s
def load(path):
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    return [o for o in bpy.context.scene.objects if o.type=='MESH']
def shot(label,offset,target,scale,w,h):
    s=bpy.context.scene;cam=s.camera;cam.location=Vector(offset)+Vector(target)
    cam.rotation_euler=(-Vector(offset)).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
    s.render.resolution_x=w;s.render.resolution_y=h
    path=D/(label+'.png');s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    return pixels(path)
def board(name,rows):
    data=np.vstack([np.hstack(row) for row in rows]); (D.parent/('lot5_'+name+'.png')).write_bytes(png(data))
    (D/(name+'.png')).write_bytes(png(data[::2,::2]))
def people():
    poses=mode=='poses'
    rows=[[] for _ in range(4 if poses else 2)];line=[[],[]]
    for k,path in enumerate([D] if poses else [A,D]):
        s=studio();objects=load(path/'operator.glb')
        rig=next(o for o in s.objects if o.type=='ARMATURE')
        print([a.name for a in bpy.data.actions][:6],flush=True)
        rig.data.pose_position='POSE' if poses else 'REST'
        colors=[(.95,.45,.1),(.2,.8,.95),(.85,.75,.2),(.85,.25,.3),(.6,.65,.7),(.6,.65,.7)]
        mixes={}
        for name in ('Tint_Suit','Tint_Main','Tint_Accent'):
            nt=bpy.data.materials[name].node_tree;bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
            base=bs.inputs['Base Color'];src=base.links[0].from_socket
            mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
            nt.links.new(src,mix.inputs[1]);nt.links.new(mix.outputs[0],base);mixes[name]=mix
            r=bs.inputs['Roughness']
            if r.links:nt.links.remove(r.links[0])
            r.default_value={'Tint_Suit':.9,'Tint_Main':.8,'Tint_Accent':.6}[name]
        for i,id in enumerate(f.IDS):
            gear='Gear_'+id.split('_')[0];body='Body_F' if i%2 else 'Body_M'
            for o in objects:o.hide_render=o.name not in (gear,'Head_'+id,body)
            camp=np.array((.45,.42,.32) if i in (0,1,4) else (.2,.25,.34))
            for name,mix in mixes.items():
                target=np.array({'Tint_Suit':camp,'Tint_Main':camp*.55,'Tint_Accent':colors[i]}[name])
                means=json.loads((D/'verification.json').read_text())['operator.glb']['tints'] if (D/'verification.json').exists() else {}
                mean=np.array(means.get((body if name=='Tint_Suit' else gear)+'/'+name,{'rgb':[.855]*3})['rgb'])
                mix.inputs[2].default_value=(*(((target+.055)/(mean+.055))**2.4),1)
            if poses:
                for r,(clip,offset,h,scale) in enumerate([('Sprint',(1.8,1.5,.4),.91,2.1),('Crouch_Idle',(-1.6,2.4,.42),.74,1.7),('Kneel_Work',(1.6,-2.1,.4),.65,1.65),('Aim_C_M',(1.5,2.6,.25),.91,2.08)]):
                    act=next(a for a in bpy.data.actions if a.name.startswith(clip))
                    rig.animation_data_create();rig.animation_data.action=act;s.frame_set(round(act.frame_range[1]*.30) if not r else 0)
                    rows[r].append(shot(id+clip,offset,(0,.06,h),scale,235,320))
            else:
                bpy.data.objects[gear].hide_render=True
                rows[k].append(shot(id+str(k),(.78,2.5,.07),(0,.017,1.613),.316,316,370))
                if k:
                    bpy.data.objects[gear].hide_render=False
                    for r in range(2):line[r].append(shot(id+'kit'+str(r),(.22,3-6*r,.08),(0,0,.92),2,336,490))
    board(mode,rows)
    if not poses:board('lineup',line)
if mode in ('faces','poses'):people()
def gun_board():
    rows=[]
    for path in guns:
        row=[]
        for root in (A,D):
            s=studio();objects=load(root/path.name);bpy.context.view_layer.update()
            box=np.array([o.matrix_world@Vector(pt) for o in objects for pt in o.bound_box])
            center=(box.min(0)+box.max(0))/2;size=np.ptp(box,axis=0)
            row.append(shot(root.name+path.stem,(3,.78,.62),center,max(size[1]*1.12,size[2]*2.05),680,365))
        rows.append(row)
    board('guns',rows)
if mode=='gunboard':gun_board()
def material(name,color,rough=.45,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    return m
def finish(name,mat,r=0):
    o=bpy.context.object;o.name=name;o.data.materials.append(mat)
    if r:
        m=o.modifiers.new('Fillet','BEVEL');m.width=r;m.segments=2
        o.modifiers.new('Weighted','WEIGHTED_NORMAL')
    return o
def cube(name,mat,pos,dims,r=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos);o=bpy.context.object;o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(name,mat,r)
def cyl(name,mat,pos,r,h,bev=0,rot=(0,0,0),n=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=pos,rotation=rot)
    return finish(name,mat,bev)
def saveprop(name):
    bpy.ops.export_scene.gltf(filepath=str(D/(name+'.glb')),export_format='GLB',export_apply=True,export_cameras=False,export_lights=False,export_animations=False)
def door():
    studio()
    wood=material('Door_Wood',(.8,.76,.68),.58);metal=material('Door_Metal',(.38,.31,.21),.28,.92)
    y,x=np.mgrid[0:1024,0:1024]/1024
    rng=np.random.default_rng(16)
    grain=rng.normal(size=x.shape)*1.6+1.6*np.sin(x*1090+3*np.cos(y*13+x*25))+1.2*np.sin(x*305+np.cos(y*8))
    value=grain-15*np.exp(-(y/.065)**2)
    for low,high in ((.154,.871),(.997,1.886)):
        dist=np.minimum.reduce([x*.9-.112,.788-x*.9,y*2-low,high-y*2])
        for offset,amp,width in ((0,28,.004),(.015,13,.003),(.031,37,.006),(.071,9,.007)):
            value-=amp*np.exp(-((dist-offset)/width)**2)
    path=D/'Door_Wood.png';path.write_bytes(png((value[:,:,None]+[224,218,202])[::-1]))
    nt=wood.node_tree;tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(path))
    nt.links.new(tex.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    cube('Vantail',wood,(.45,0,1),(.9,.034,2),.002)
    for s in (-1,1):
        for lo,hi in ((.154,.871),(.997,1.886)):
            vs=[];fs=[]
            for k,(off,depth) in enumerate([(0,.0165),(.002,.021),(.006,.023),(.012,.023),(.015,.021),(.019,.024),(.022,.024),(.026,.019),(.031,.0174),(.05,.0174),(.071,.021),(.074,.022)]):
                a=.112+off;z=lo+off;h=hi-off
                vs.extend([(a,s*depth,z),(.9-a,s*depth,z),(.9-a,s*depth,h),(a,s*depth,h)])
                if k:
                    for l in range(4):
                        p=k*4+l;q=k*4+(l+1)%4;fs.append([p-4,q-4,q,p][::-s])
            fs.append(list(range(len(vs)-4,len(vs)))[::-s])
            mesh=bpy.data.meshes.new('Doucine');mesh.from_pydata(vs,[],fs);mesh.materials.append(wood)
            bpy.context.collection.objects.link(bpy.data.objects.new('Panneau',mesh))
        for z,r in ((1.014,.029),(.937,.022)):
            cyl('Rosace',metal,(.839,s*.022,z),r,.012,.002,(math.pi/2,0,0))
        cyl('Collet',metal,(.839,s*.045,1.014),.013,.044,.002,(math.pi/2,0,0))
        cube('Bequille',metal,(.786,s*.069,1.014),(.135,.023,.021),.007)
        cube('Condamnation',metal,(.839,s*.032,.937),(.01,.012,.027),.003)
    for o in bpy.context.scene.objects:
        if o.type=='MESH' and o.data.materials[0]==wood:
            uv=o.data.uv_layers.active or o.data.uv_layers.new()
            for l in o.data.loops:
                x,y,z=o.matrix_world@o.data.vertices[l.vertex_index].co;uv.data[l.index].uv=(x/.9,z/2)
    saveprop('door')
def smoke():
    studio()
    paint=material('Smoke_Enamel',(.135,.166,.133),.54,.34)
    trim=material('Smoke_Rim',(.19,.20,.175),.34,.83)
    rubber=material('Smoke_Cap',(.035,.044,.043),.61,.12)
    ink=material('Smoke_Ink',(.79,.76,.6),.54)
    band=material('Smoke_Band',(.81,.29,.047),.43,.2)
    cyl('Corps',paint,(0,0,-.004),.030,.119,.002,n=32)
    for z in (-.062,.054):cyl('Bord',trim,(0,0,z),.031,.004,.0009,n=24)
    for z in (-.047,-.043,.037):cyl('Filet',ink,(0,0,z),.03016,.0013,n=32)
    cyl('Bande',band,(0,0,.026),.0303,.014,n=40)
    cyl('Epaule',rubber,(0,0,.057),.024,.006,.001)
    cyl('Chapeau',trim,(0,0,.062),.016,.008,.001)
    cube('Couronne',rubber,(0,0,.069),(.024,.027,.014),.003)
    cube('Levier',trim,(0,.014,.078),(.014,.047,.005),.001)
    cube('Patte',trim,(0,.039,.028),(.014,.005,.102),.001).rotation_euler[0]=.063
    bpy.ops.mesh.primitive_torus_add(major_radius=.016,minor_radius=.00125,major_segments=24,minor_segments=5,location=(.024,-.012,.063),rotation=(math.pi/2,0,0))
    finish('Anneau',trim)
    cyl('Goupille',trim,(.011,-.01,.069),.003,.015,0,(0,math.pi/2,0),12)
    # Curved stencil following the painted shell.
    for label,z,size in [('NUE',.003,.017),('07 / C',-.018,.009)]:
        bpy.ops.object.text_add();o=bpy.context.object;o.data.body=label;o.data.align_x='CENTER';o.data.align_y='CENTER';o.data.size=size;o.data.resolution_u=2
        bpy.ops.object.convert(target='MESH');finish('Marquage',ink)
        for v in o.data.vertices:
            x,y,_=v.co;a=x/.0307;v.co=(.0308*math.sin(a),-.0308*math.cos(a),z+y)
    saveprop('smoke')
def newboard():
    studio();load(D/'smoke.glb')
    a=shot('fumee',(.9,-2.8,.74),(0,0,.01),.19,456,680)
    studio();load(D/'door.glb')
    c=shot('porte',(-1.45,3,.34),(.45,0,1),2.18,406,680)
    d=shot('detail',(.85,-2.1,.61),(.758,0,1.004),.37,424,340)
    e=shot('detail2',(-1,2.1,.75),(.151,0,1.043),.34,424,340)
    board('new',[[a,c,np.vstack((d,e))]])
if mode=='props':
    door();smoke();newboard()

def accessor(data,kind=5126):
    data=np.asarray(data,dtype={5126:'f4',5123:'u2',5121:'u1'}[kind])
    data=data.reshape(len(data),-1)
    return append(j['accessors'],dict(bufferView=view(data.tobytes()),componentType=kind,count=len(data),type=['','SCALAR','VEC2','VEC3','VEC4'][data.shape[1]]))
def locks():
    from mathutils.bvhtree import BVHTree
    for m in j['meshes']:
        if not m['name'].startswith('Head_'):continue
        i=f.IDS.index(m['name'][5:])
        if i==2:continue
        pts=[];faces=[]
        for p in m['primitives'][:3]:
            faces.extend((arr(p['indices']).reshape(-1,3)+len(pts)).tolist());pts.extend(arr(p['attributes']['POSITION']).tolist())
        tree=BVHTree.FromPolygons(pts,faces,all_triangles=True)
        verts=[];normals=[];tri=[]
        count=[15,20,0,20,24,21][i]
        for k in range(count):
            frac=k/(count-1);a=(frac-.5)*[2.15,3.8,0,3.7,3.6,2.55][i]
            start=float(f.hairline(i,a))+[3,1,0,0,1,-6][i]
            if i==5:start=min(start,182-13*math.sin(3*a+.6))
            width=[.005,.007,0,.006,.006,.008][i]
            for l,t in enumerate(np.linspace(0,1,9)):
                angle=a+.026*math.cos(k*11+t*4)+[.25,.39,0,-.52,.04,-.73][i]*t
                h=start+(242-start)*t
                if i==5:h-=8*np.sin(np.pi*t)*(1-frac)
                ray=Vector((np.sin(angle),0,-np.cos(angle)))
                center=Vector((0,1.494+h*.001,-.012))
                hit,n,_,_=tree.ray_cast(center+ray*.23,-ray)
                if hit is None:hit=center+ray*.036
                across=Vector((math.cos(angle),0,math.sin(angle)))
                up=(ray+Vector((0,max(0,(h-193)/43),0))).normalized()
                radius=width*(.08+.92*math.sin(math.pi*t)**.52)*(.96+.15*math.cos(17*k+3*t))
                for q in range(5):
                    ang=q*math.tau/5
                    norm=math.cos(ang)*across+math.sin(ang)*up
                    verts.append(tuple(hit+radius*(norm-.47*math.sin(ang)*up)-up*.00085));normals.append(tuple(norm))
                    if l:
                        v=len(verts)-1;w=v+1 if q<4 else v-4
                        tri.extend([v-5,v,w,w,w-5,v-5])
        mat=next(k for k,t in enumerate(j['materials']) if t['name']==('Meches_' if i%2 else 'Hair_')+f.IDS[i])
        if i==5:j['materials'][mat]['pbrMetallicRoughness']['baseColorFactor']=[.125,.045,.02,1]
        a=dict(POSITION=accessor(verts),NORMAL=accessor(normals),JOINTS_0=accessor([[4,0,0,0]]*len(verts),5121),WEIGHTS_0=accessor([[1,0,0,0]]*len(verts)))
        if i%2==0:a['TEXCOORD_0']=accessor([[(i%3+.5)/3,1-(i//3+.9)/2]]*len(verts))
        p=dict(material=mat,attributes=a,indices=accessor(tri[::-1],5123));bounds(p);m['primitives'].append(p)
if mode=='operator':operator()
def arms():
    read(A/'fp_arms.glb')
    for m,t,p in prim():
        if t not in ('G_Glove','Tint_Suit'): continue
        sleeve=t=='Tint_Suit'
        x,h,z=arr(p['attributes']['POSITION']).T.copy()
        uv=np.column_stack(((abs(x)+h*.38)*8,z*8))
        normal=arr(p['attributes']['NORMAL'])
        fold=np.sin(132*z+32*h+1.5*np.sin(x*63))
        if sleeve: amount=(.0028+.0025*fold+.0011*np.cos(x*104+h*65))*np.clip((-z+.14)*8,0,1)
        else:amount=(.00046*np.cos(z*340+44*x)+.00035)*np.exp(-((z+.51)/.057)**2)
        pos=arr(p['attributes']['POSITION'])
        _,idx=np.unique(np.round(pos,5),axis=0,return_inverse=True)
        shared=np.zeros_like(pos)
        np.add.at(shared,idx,normal)
        shared/=np.maximum(1,np.linalg.norm(shared,axis=1,keepdims=True))
        if sleeve: amount*=np.clip((z+.33)*30,0,1)
        pos[:]+=shared[idx]*amount[:,None];bounds(p)
        del pos
        del x,h,z,normal
        p['attributes']['TEXCOORD_0']=accessor(uv)
        v,u=np.mgrid[:512,:512]/512;wave=np.sin(2*np.pi*u)
        seam=np.abs(np.sin(np.pi*(u*2+.043*np.sin(v*math.tau))))
        stitch=(np.cos(v*math.tau*29)>-.36)*np.exp(-((seam-.071)/.031)**2)
        valley=np.exp(-(seam/.034)**2)
        weave=np.cos(2*np.pi*(u*89+v*86))*np.cos(v*math.tau*83)
        ripple=np.sin(v*math.tau*(3 if sleeve else 7)+2*wave)
        albedo=(216 if sleeve else 58)+weave*8+stitch*(29 if sleeve else 67)-valley*28+ripple*9+np.random.default_rng(39).normal(size=u.shape)*4
        height=stitch*1.1-valley*2+weave*.24+ripple*1.6
        norm=np.stack((-np.gradient(height,axis=1),np.gradient(height,axis=0),np.ones_like(u)),2)
        norm/=np.linalg.norm(norm,axis=2,keepdims=True)
        mat=j['materials'][p['material']]
        mat['pbrMetallicRoughness'].update(baseColorFactor=[1,1,1,1],baseColorTexture=texture(t+'_albedo',np.repeat(albedo[:,:,None],3,2)))
        mat['normalTexture']=texture(t+'_normal',128+127*norm)
    save('fp_arms.glb',{})
if mode=='arms':arms()

if mode=='fpview':
    rows=[]
    for root in (A,D):
        s=studio();objects=load(root/'fp_arms.glb')
        rig=next(o for o in s.objects if o.type=='ARMATURE')
        rig.data.pose_position='REST'
        bs=bpy.data.materials['Tint_Suit'].node_tree.nodes['Principled BSDF']
        if root==D:
            nt=bpy.data.materials['Tint_Suit'].node_tree
            base=bs.inputs['Base Color'];src=base.links[0].from_socket
            mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
            nt.links.new(src,mix.inputs[1]);nt.links.new(mix.outputs[0],base)
            mix.inputs[2].default_value=(.29,.29,.26,1)
        rows.append([shot(root.name+'cuff',(-1,1.4,2),(-.17,.37,-.36),.54,760,362)])
    board('arms',rows)
if mode=='verify':
    import hashlib
    sys.path.insert(0,str(D.parents[1]/'codex'))
    import lot3_verify as base
    base.stage=D
    report={}
    assert len(guns)==7
    for file in ['operator.glb','fp_arms.glb']+[g.name for g in guns]+['door.glb','smoke.glb']:
        read(D/file);blob=(D/file).read_bytes()
        counts={m['name']:sum(j['accessors'][p['indices']]['count']//3 for p in m['primitives']) for m in j['meshes']}
        total=sum(counts.values())
        r=report[file]=dict(bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest(),triangles=total,parts=counts)
        print(file,len(blob),total,flush=True)
        for m,t,p in prim():
            a=p['attributes'];pos=arr(a['POSITION']);assert np.isfinite(pos).all()
            assert arr(p['indices']).max()<len(pos)
            assert all(len(arr(k))==len(pos) for k in a.values())
            for key,fn in [('min',np.min),('max',np.max)]:assert np.allclose(j['accessors'][a['POSITION']][key],fn(pos,0)),(m,t)
            if 'WEIGHTS_0' in a:
                weights=arr(a['WEIGHTS_0']);assert np.allclose(weights.sum(1),1,atol=.0002)
                if m.startswith('Head_'):assert set(arr(a['JOINTS_0'])[weights>0])<={3,4}
        if file in ('door.glb','smoke.glb'):
            assert total<=(4000 if file=='door.glb' else 3000)
            studio();objects=load(D/file);bpy.context.view_layer.update()
            xyz=np.array([o.matrix_world@Vector(pt) for o in objects for pt in o.bound_box])
            r.update(min=xyz.min(0).tolist(),max=xyz.max(0).tolist())
            if file=='door.glb':
                assert {m['name'] for m in j['materials']}=={'Door_Wood','Door_Metal'}
                assert np.allclose(xyz.min(0)[[0,2]],[0,0],atol=.0001) and np.allclose(xyz.max(0)[[0,2]],[.9,2],atol=.0001)
            continue
        src=(A/file).read_bytes();r['original']=hashlib.sha256(src).hexdigest()
        old=base.parse(src);new=base.parse(blob)
        assert j['nodes']==old[0]['nodes']
        assert [m['name'] for m in j['materials']]==[m['name'] for m in old[0]['materials']]
        for mesh,orig in zip(j['meshes'],old[0]['meshes'],strict=True):
            assert mesh['name']==orig['name']
            assert len(mesh['primitives'])>=len(orig['primitives'])
            for p,q in zip(mesh['primitives'],orig['primitives']):
                for key,k in q['attributes'].items():
                    if (mesh['name'].startswith('Head_') and key in ('POSITION','NORMAL','TANGENT')) or (file=='fp_arms.glb' and key=='POSITION'):continue
                    assert np.array_equal(arr(p['attributes'][key]),base.accessor(old,k)),(file,mesh['name'],key)
                assert np.array_equal(arr(p['indices']),base.accessor(old,q['indices']))
        if file.startswith('w_'):
            assert j['meshes']==old[0]['meshes'];continue
        assert base.signature(new)==base.signature(old)
        r.update(bones=len(j['skins'][0]['joints']),clips=len(j['animations']))
        if file=='operator.glb':
            assert r['original']==json.loads((D.parents[1]/'codex/lot4_verification.json').read_text(encoding='utf8'))['sha256']
            assert r['bones']==22 and r['clips']==42 and len(blob)<48000000
            assert all(v<=35000 for k,v in counts.items() if k.startswith('Gear_'))
            assert all(v<=10000 for k,v in counts.items() if k.startswith('Head_'))
            r['tints']=base.game_means(new);assert max(x['chroma'] for x in r['tints'].values())<=.06
    (D/'verification.json').write_text(json.dumps(report,indent=2))
    print('VALIDATED')
