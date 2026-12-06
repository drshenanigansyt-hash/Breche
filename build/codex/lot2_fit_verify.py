import hashlib, json, struct, subprocess
from pathlib import Path
import lot2_verify as verify

def reference(name):
    data = subprocess.check_output(["git", "show", "a49e92f:assets/breche/"+name+".glb"])
    size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20+size]), data[28+size:]

def tint_albedos(asset):
    doc, data = asset
    tints = {}
    for material in doc["materials"]:
        if material["name"] not in ("Tint_Main","Tint_Accent","Tint_Suit"):
            continue
        pbr = material["pbrMetallicRoughness"]
        texture = doc["textures"][pbr["baseColorTexture"]["index"]]
        view = doc["bufferViews"][doc["images"][texture["source"]]["bufferView"]]
        start = view.get("byteOffset",0)
        tints[material["name"]] = (pbr.get("baseColorFactor"), hashlib.sha256(data[start:start+view["byteLength"]]).digest())
    return tints

for name in ("operator","boot"):
    old = reference(name)
    current = verify.read(Path("assets/breche",name+".glb"))
    doc = current[0]
    counts = {mesh["name"]:sum(doc["accessors"][p["indices"]]["count"]//3 for p in mesh["primitives"]) for mesh in doc["meshes"]}
    print(name, sum(counts.values()), counts)
    assert [n["name"] for n in old[0]["nodes"]] == [n["name"] for n in doc["nodes"]]
    if name == "operator":
        assert verify.signature(old) == verify.signature(current)
        assert tint_albedos(old) == tint_albedos(current)
        print(len(doc["skins"][0]["joints"]), "joints,", len(doc["animations"]), "animations, Tint albedos identical")
