"""Verify the review exports against their pre-review counterparts."""
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from check_glb import ROOT, parse, verify


HERE = Path(__file__).parent
REFERENCE = json.loads((HERE / "relecture_reference.json").read_text(encoding="utf-8"))
BASELINE = json.loads((HERE / "baseline_glb.json").read_text(encoding="utf-8"))
TINTS = {"Tint_Main", "Tint_Accent"}
GADGETS = {"armband", "backpack", "helmet", "kneepad", "pouch", "vest", "vm_sleeve"}
GUNS = {"w_" + name for name in ("fa9", "k21", "pm45", "cal12", "v762", "p9", "m44")}
FLARES = {"fx_muzzle_pistol", "fx_muzzle_rifle", "fx_muzzle_shotgun"}


def accessor(data, binary, index):
    a = data["accessors"][index]
    b = data["bufferViews"][a["bufferView"]]
    unpack = struct.Struct("<" + {"VEC2": 2, "SCALAR": 1}[a["type"]] * {
        5121: "B", 5123: "H", 5125: "I", 5126: "f",
    }[a["componentType"]])
    start = b.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = b.get("byteStride", unpack.size)
    return np.array([unpack.unpack_from(binary, start + k * stride) for k in range(a["count"])])


def texture(data, binary, texture_index):
    image = data["images"][data["textures"][texture_index]["source"]]
    b = data["bufferViews"][image["bufferView"]]
    offset = b.get("byteOffset", 0)
    return np.asarray(Image.open(io.BytesIO(binary[offset:offset + b["byteLength"]])).convert("RGBA"))


def verify_tints(data, binary, asset):
    for i, mat in enumerate(data["materials"]):
        if mat["name"] not in TINTS:
            continue
        props = mat["pbrMetallicRoughness"]
        info = props["baseColorTexture"]
        assert props.get("baseColorFactor", [1, 1, 1, 1]) == [1, 1, 1, 1], mat["name"]
        image = texture(data, binary, info["index"])
        h, w, _ = image.shape
        chunks = []
        for mesh in data["meshes"]:
            for primitive in mesh["primitives"]:
                if primitive["material"] != i:
                    continue
                uv = accessor(data, binary, primitive["attributes"][f"TEXCOORD_{info.get('texCoord', 0)}"])
                indices = accessor(data, binary, primitive["indices"]).reshape(-1, 3)
                centers = uv[indices].mean(axis=1)
                coords = np.floor(centers * (w, h)).astype(int)
                chunks.append(image[np.clip(coords[:, 1], 0, h - 1), np.clip(coords[:, 0], 0, w - 1), :3])
        colors = np.concatenate(chunks).astype(float) / 255.0
        chroma = np.ptp(colors, axis=1)
        linear = np.where(colors <= 0.04045, colors / 12.92, ((colors + .055) / 1.055) ** 2.4)
        print(f"{asset} {mat['name']}  albédo linéaire médian {np.median(linear):.3f}, "
              f"95e percentile du chroma {np.quantile(chroma, .95):.3f}")
        assert np.quantile(chroma, .95) <= .012
        assert .52 < np.median(linear) < .96


def by_name(nodes):
    result = {}
    for node in nodes:
        properties = {k: v for k, v in node.items() if k != "mesh"}
        properties["children"] = sorted(nodes[i]["name"] for i in node.get("children", []))
        result[node["name"]] = properties
    return result


def main(stage):
    at_stage = {"teintes": GADGETS, "armes": GADGETS | GUNS, "effets": GADGETS | GUNS | FLARES}
    changed = set()
    for key, old in REFERENCE.items():
        path = ROOT / "assets" / "breche" / f"{key}.glb"
        if hashlib.sha256(path.read_bytes()).hexdigest() != old["sha256"]:
            changed.add(key)
    assert changed == at_stage[stage], (sorted(changed - at_stage[stage]), sorted(at_stage[stage] - changed))
    for asset in sorted(changed):
        data, binary = parse(ROOT / "assets" / "breche" / f"{asset}.glb")
        previous = REFERENCE[asset]
        earlier, now = by_name(previous["nodes"]), by_name(data["nodes"])
        if asset in GADGETS:
            assert earlier == now, f"{asset} nœuds ou repères"
            verify(asset, "equipment", BASELINE)
            verify_tints(data, binary, asset)
        elif asset in GUNS:
            anchors = {n["name"] for n in previous["nodes"] if "mesh" not in n}
            assert set(now) >= anchors
            for name in anchors:
                # The joined mesh node below a moving part may be regenerated.
                for prop in ("translation", "rotation", "scale", "matrix"):
                    assert earlier[name].get(prop) == now[name].get(prop), (asset, name, prop)
                assert {n for n in earlier[name]["children"] if n in anchors} == {
                    n for n in now[name]["children"] if n in anchors
                }
            assert {m["name"]: m for m in data["materials"] if m["name"] == "W_Lens"} == previous["materials"]
            verify(asset, "guns", BASELINE)
        else:
            assert earlier == now, f"{asset} nœuds ou repères"
            verify(asset, "fx", BASELINE)
            mat = next(m for m in data["materials"] if "emissiveTexture" in m)
            pixels = texture(data, binary, mat["emissiveTexture"]["index"])
            colored = pixels[(pixels[:, :, 3] > 45) & (pixels[:, :, 0] > 190)].astype(float)
            edge = colored[colored[:, 3] < 130]
            hot = colored[colored[:, 3] > 170]
            assert len(edge) and len(hot)
            assert np.median(edge[:, 1] - edge[:, 2]) > 45, f"bord insuffisamment orangé {asset}"
            assert np.quantile(hot[:, 1], .75) > 227, f"cœur insuffisamment blanc-jaune {asset}"
    print("GLB modifiés :", ", ".join(sorted(changed)))
    print("fp_arms.glb et operator.glb identiques octet pour octet")


if __name__ == "__main__":
    main(sys.argv[1])
