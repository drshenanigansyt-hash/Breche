"""Preserve original body triangles below the collar cut and verify the delivered GLB."""
from pathlib import Path
import copy,json,struct,subprocess,sys,hashlib
import numpy as np
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'build/codex'))
import lot3_verify as base
out=root/'build/blender/lot4'
base.stage=out
doc,raw=base.parse((out/'operator.glb').read_bytes())
buf=bytearray(raw)
ref=base.parse(subprocess.check_output(['git','show','e9582e0:assets/breche/operator.glb'],cwd=root))
expected={}
def fresh(src,arr,target):
    buf.extend(bytes(-len(buf)%4)); pos=len(buf); binary=arr.tobytes(); buf.extend(binary)
    view=len(doc['bufferViews']); doc['bufferViews'].append(dict(buffer=0,byteOffset=pos,byteLength=len(binary),target=target))
    a={k:src[k] for k in ('componentType','type','normalized') if k in src}
    a.update(bufferView=view,count=len(arr))
    if 'min' in src: a['min']=arr.min(axis=0).tolist(); a['max']=arr.max(axis=0).tolist()
    doc['accessors'].append(a); return len(doc['accessors'])-1
for mesh in doc['meshes']:
    if mesh['name'] not in ('Body_F','Body_M'):continue
    original=next(m for m in ref[0]['meshes'] if m['name']==mesh['name'])
    newprims=[]
    for p in original['primitives']:
        name=ref[0]['materials'][p['material']]['name']
        attrs=p['attributes']
        pos=base.accessor(ref,attrs['POSITION'])
        tri=base.accessor(ref,p['indices']).reshape(-1,3)
        keep=tri[(pos[tri,1]<=1.536).all(axis=1)]
        if len(keep)==0: continue
        verts,reindexed=np.unique(keep,return_inverse=True)
        dst={'attributes':{},'material':next(j for j,m in enumerate(doc['materials']) if m['name']==name)}
        dst['indices']=fresh(ref[0]['accessors'][p['indices']],reindexed.astype(tri.dtype).reshape(-1,1),34963)
        for k,idx in attrs.items():
            samples=base.accessor(ref,idx)[verts]
            dst['attributes'][k]=fresh(ref[0]['accessors'][idx],samples,34962)
        expected[mesh['name'],name]=(keep,attrs)
        newprims.append(dst)
    mesh['primitives']=newprims
for m in doc['materials']:
    orm=m['pbrMetallicRoughness'].get('metallicRoughnessTexture')
    if orm and m['name'] in ('Tint_Main','Tint_Suit','Tint_Accent','OperatorGear_Baked','G_Visor','G_Balaclava'): m['occlusionTexture']=dict(orm)
# Drop obsolete body accessors and coalesce byte-identical slices shared by the kits.
refs=[]
for mesh in doc['meshes']:
    for p in mesh['primitives']:
        refs.append((p,'indices')); refs.extend((p['attributes'],k) for k in p['attributes'])
refs.extend((s,'inverseBindMatrices') for s in doc['skins'])
for anim in doc['animations']:
    for sampler in anim['samplers']: refs.extend([(sampler,'input'),(sampler,'output')])
used=sorted({d[k] for d,k in refs}); mapping={old:new for new,old in enumerate(used)}
for d,k in refs: d[k]=mapping[d[k]]
doc['accessors']=[doc['accessors'][idx] for idx in used]
views=[]; packed=bytearray(); known={}
for entry in doc['accessors']+doc['images']:
    v=doc['bufferViews'][entry['bufferView']].copy()
    offset=v.pop('byteOffset',0); data=bytes(buf[offset:offset+v['byteLength']])
    key=(tuple(sorted(v.items())),hashlib.sha256(data).digest())
    if key not in known:
        packed.extend(bytes(-len(packed)%4)); v['byteOffset']=len(packed)
        packed.extend(data); known[key]=len(views); views.append(v)
    entry['bufferView']=known[key]
buf=packed; doc['bufferViews']=views
buf.extend(bytes(-len(buf)%4)); doc['buffers'][0]['byteLength']=len(buf)
enc=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode(); enc+=b' '*(-len(enc)%4)
blob=struct.pack('<4sIIII',b'glTF',2,28+len(buf)+len(enc),len(enc),0x4e4f534a)+enc+struct.pack('<I4s',len(buf),b'BIN\0')+buf
asset=base.parse(blob); new=base.signature(asset); old=base.signature(ref)
assert new['skin']==old['skin'] and new['clips']==old['clips']
bones=old['skin'][0][0]
for bone in bones:
    assert new['rest'][bone]==old['rest'][bone] and new['hierarchy'][bone]==old['hierarchy'][bone]
assert len(bones)==22 and len(new['clips'])==42
counts={m['name']:sum(doc['accessors'][p['indices']]['count']//3 for p in m['primitives']) for m in doc['meshes']}
catalog=json.loads((root/'build/codex/operators.json').read_text(encoding='utf8'))
assert set(counts)==({'Body_M','Body_F','Head_recrue_m','Head_recrue_f'}
                    | {'Gear_'+k for k in catalog} | {'Head_'+k for k in catalog if k!='recrue'})
assert {prefix+'_'+channel for prefix in ('Uniforme','Equipement') for channel in ('albedo','normal','orm')} <= {im['name'] for im in doc['images']}
print('TRIANGLES',counts,'BYTES',len(blob),flush=True)
for m in doc['meshes']:
    n=m['name']
    node=next(o for o in doc['nodes'] if o['name']==n)
    assert node['skin']==0
    for p in m['primitives']:
        a=p['attributes']; idx=base.accessor(asset,p['indices']).ravel()
        if n.startswith('Body_'):
            keep,attrs=expected[n,doc['materials'][p['material']]['name']]
            for k in attrs:
                assert np.array_equal(base.accessor(asset,a[k])[idx],base.accessor(ref,attrs[k])[keep.ravel()]),(n,k)
        w=base.accessor(asset,a['WEIGHTS_0'])
        assert np.all(w>=0) and np.allclose(w.sum(axis=1),1,atol=.0002),n
        if n.startswith('Head_'):
            joints=base.accessor(asset,a['JOINTS_0'])
            assert {bones[j] for j in np.unique(joints[w>0])} <= {'head','neck'},n
    if n.startswith('Gear_'): assert counts[n]<=35000,(n,counts[n])
    if n.startswith('Head_'): assert counts[n]<=8000,(n,counts[n])
assert len(counts)==13 and len(blob)<45_000_000
means=base.game_means(asset); assert max(v['chroma'] for v in means.values())<=.06
report=dict(bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest(),triangles=counts,bones=len(bones),clips=len(new['clips']),reference='e9582e0',body_cut_m=1.536,body_attributes_and_weights='identiques pour chaque coin des triangles conservés',tints=means)
for path in (out/'verification.json',root/'build/codex/lot4_verification.json'):
    path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
(out/'operator_verified.glb').write_bytes(blob)


