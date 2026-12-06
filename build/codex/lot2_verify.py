import hashlib
import json
import struct
from pathlib import Path


def read(path):
    data = Path(path).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + length]), data[28 + length:]


def signature(asset):
    doc, data = asset
    def values(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        size = {5121: 1, 5123: 2, 5125: 4, 5126: 4}[a["componentType"]]
        size *= {"MAT4": 16, "VEC4": 4, "VEC3": 3, "VEC2": 2, "SCALAR": 1}[a["type"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride", size)
        return hashlib.sha256(b"".join(data[p:p+size] for p in range(start, start+stride*a["count"], stride))).digest()
    def node(i):
        return doc["nodes"][i]["name"]
    skins = [(tuple(node(i) for i in s["joints"]), values(s["inverseBindMatrices"])) for s in doc["skins"]]
    actions = {}
    for action in doc["animations"]:
        channels = {}
        for ch in action["channels"]:
            sampler = action["samplers"][ch["sampler"]]
            channels[node(ch["target"]["node"]), ch["target"]["path"]] = (
                values(sampler["input"]), values(sampler["output"]), sampler.get("interpolation", "LINEAR"))
        actions[action["name"]] = channels
    bodies = {}
    for m in doc["meshes"]:
        if m["name"].startswith("Body_"):
            bodies[m["name"]] = [(values(p["indices"]), {k: values(v) for k,v in p["attributes"].items()}) for p in m["primitives"]]
    return skins, actions, bodies


before = read("build/codex/lot2_operator_before.glb")
after = read("assets/breche/operator.glb")
assert signature(before) == signature(after)
assert len(after[0]["animations"]) == 42
def triangles(asset):
    d = asset[0]
    node = next(n for n in d["nodes"] if n["name"] == "Gear")
    mesh = d["meshes"][node["mesh"]]
    assert mesh["name"] == "Gear"
    return sum(d["accessors"][p["indices"]]["count"] // 3 for p in mesh["primitives"])
old, new = triangles(before), triangles(after)
assert 0 < new-old <= 15000
for name in ("Tint_Main", "Tint_Accent", "Tint_Suit"):
    mat = next(m for m in after[0]["materials"] if m["name"] == name)
    assert "baseColorTexture" in mat["pbrMetallicRoughness"] and "normalTexture" in mat
print("Gear", old, "->", new, "triangles. Body attributes, skins and 42 animation channels sets verified.")
