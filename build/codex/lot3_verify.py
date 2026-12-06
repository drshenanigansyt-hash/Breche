"""Verify the staged GLB against e9582e0 and bind the packed AO channel."""
import hashlib
import json
import struct
import subprocess
from pathlib import Path
import bpy
import numpy as np

root=Path(__file__).resolve().parents[2]
stage=root/'build/blender/lot3'
def parse(blob):
    n=struct.unpack_from('<I',blob,12)[0]
    return json.loads(blob[20:20+n]),blob[28+n:]
def accessor(asset,index):
    doc,buf=asset
    a=doc['accessors'][index]
    v=doc['bufferViews'][a['bufferView']]
    dtype=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
    width={'VEC4':4,'VEC3':3,'VEC2':2,'SCALAR':1,'MAT4':16}[a['type']]
    return np.ndarray((a['count'],width),dtype,buf,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',width*dtype.itemsize),dtype.itemsize))
def signature(asset):
    doc,_=asset
    def digest(index):
        return hashlib.sha256(accessor(asset,index).tobytes()).hexdigest()
    nodes=doc['nodes']
    rest={n['name']:{k:n[k] for k in ('rotation','translation','scale','matrix') if k in n} for n in nodes}
    hierarchy={n['name']:[nodes[i]['name'] for i in n.get('children',[])] for n in nodes}
    skin=[([nodes[i]['name'] for i in s['joints']],digest(s['inverseBindMatrices'])) for s in doc['skins']]
    clips={}
    for a in doc['animations']:
        channels={}
        for ch in a['channels']:
            s=a['samplers'][ch['sampler']]
            channels[nodes[ch['target']['node']]['name'],ch['target']['path']]=(digest(s['input']),digest(s['output']),s.get('interpolation','LINEAR'))
        clips[a['name']]=channels
    bodies={m['name']:[(digest(p['indices']),{a:digest(i) for a,i in p['attributes'].items()}) for p in m['primitives']] for m in doc['meshes'] if m['name'].startswith('Body_')}
    return dict(rest=rest,hierarchy=hierarchy,skin=skin,clips=clips,bodies=bodies)
def game_means(asset):
    doc,buf=asset
    decoded={}
    means={}
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            mat=doc['materials'][p['material']]
            if not mat['name'].startswith('Tint_'): continue
            tex=mat['pbrMetallicRoughness']['baseColorTexture']['index']
            if tex not in decoded:
                im=doc['images'][doc['textures'][tex]['source']]
                view=doc['bufferViews'][im['bufferView']]
                pos=view.get('byteOffset',0)
                path=stage/'sampled_texture.png'
                path.write_bytes(buf[pos:pos+view['byteLength']])
                image=bpy.data.images.load(str(path),check_existing=False)
                image.colorspace_settings.name='Non-Color'
                w,h=image.size
                pix=np.empty(w*h*4,'f'); image.pixels.foreach_get(pix)
                # Downsample the encoded map before sampling wrapping Godot UVs.
                decoded[tex]=pix.reshape(256,h//256,256,w//256,4).mean(axis=(1,3))[::-1,:,:3]
                bpy.data.images.remove(image)
                path.unlink()
            uv=accessor(asset,p['attributes']['TEXCOORD_0'])
            xy=((uv[::max(1,len(uv)//4000)]%1)*256).astype(int)
            mean=decoded[tex][xy[:,1],xy[:,0]].mean(axis=0)
            means[mesh['name']+'/'+mat['name']]={'rgb':mean.tolist(),'chroma':float(np.ptp(mean))}
    return means
def main():
    old=parse(subprocess.check_output(['git','show','e9582e0:assets/breche/operator.glb'],cwd=root))
    path=stage/'operator.glb'
    current=parse(path.read_bytes())
    doc,buf=current
    first,second=signature(old),signature(current)
    for k in first:
        assert first[k]==second[k],k
    assert len(doc['skins'][0]['joints'])==22 and len(doc['animations'])==42
    assert sorted(m['name'] for m in doc['materials'])==sorted(m['name'] for m in old[0]['materials'])
    counts={m['name']:sum(doc['accessors'][p['indices']]['count']//3 for p in m['primitives']) for m in doc['meshes']}
    assert counts['Gear']==sum(n for _,n in json.loads((stage/'parts.json').read_text()))<=35000
    for m in doc['materials']:
        m['occlusionTexture']=dict(m['pbrMetallicRoughness']['metallicRoughnessTexture'])
    encoded=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode()
    encoded+=b' '*(-len(encoded)%4)
    blob=struct.pack('<4sIIII',b'glTF',2,28+len(buf)+len(encoded),len(encoded),0x4e4f534a)+encoded+struct.pack('<I4s',len(buf),b'BIN\0')+buf
    assert len(blob)<=35_000_000
    means=game_means(current)
    assert max(r['chroma'] for r in means.values())<=.06
    result=dict(triangles=counts,bytes=len(blob),bones=22,clips=42,identical=list(first),tints=means)
    print(json.dumps(result,indent=2))
    (stage/'verification.json').write_text(json.dumps(result,indent=2))
    (stage/'operator_verified.glb').write_bytes(blob)
    for version,asset in [('avant',old),('apres',current)]:
        (stage/(version+'_means.json')).write_text(json.dumps(game_means(asset)))

if __name__=='__main__':
    main()
