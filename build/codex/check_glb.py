"""Compares Brèche's generated GLBs with the pre-build manifest without opening Godot."""

import argparse
import json
import math
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).with_name("baseline_glb.json")
LIMITS = {"guns": (5000, 20000), "models": (1000, 8000), "decor": (500, 10000)}
ANCHORS = ("Muzzle_", "Sight_", "Eject_", "Mag_", "Action_")


def parse(path):
    with path.open("rb") as stream:
        magic, version, byte_length, json_length, chunk_type = struct.unpack("<4sIII4s", stream.read(20))
        assert (magic, version, chunk_type) == (b"glTF", 2, b"JSON")
        assert byte_length == path.stat().st_size
        data = json.loads(stream.read(json_length))
        binary = b""
        binary_header = stream.read(8)
        if binary_header:
            length, kind = struct.unpack("<I4s", binary_header)
            assert kind == b"BIN\0"
            binary = stream.read(length)
    return data, binary


def measure(data):
    accessors = data["accessors"]
    nodes = data["nodes"]
    tris = sum(
        accessors[p.get("indices", p["attributes"]["POSITION"])]["count"] // 3
        for mesh in data["meshes"]
        for p in mesh["primitives"]
    )
    animations = {
        anim["name"]: max(accessors[sampler["input"]]["max"][0] for sampler in anim["samplers"])
        for anim in data.get("animations", [])
    }
    skins = [[nodes[i]["name"] for i in skin["joints"]] for skin in data.get("skins", [])]
    return tris, animations, skins


def image_sizes(data, binary):
    sizes = []
    for image in data.get("images", []):
        assert "uri" not in image, "texture externe"
        view = data["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        if image["mimeType"] == "image/png":
            sizes.append(struct.unpack_from(">II", binary, start + 16))
    return sizes


def transform(p, node):
    a, b, c = (p[i] * node.get("scale", (1, 1, 1))[i] for i in range(3))
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    u, v, t = y * c - z * b, z * a - x * c, x * b - y * a
    dx, dy, dz = node.get("translation", (0, 0, 0))
    return (
        dx + a + 2 * (w * u + y * t - z * v),
        dy + b + 2 * (w * v + z * u - x * t),
        dz + c + 2 * (w * t + x * v - y * u),
    )


def bounds(data, binary):
    low, high = [math.inf] * 3, [-math.inf] * 3
    vertices = {}

    def visit(index, parents):
        node = data["nodes"][index]
        branch = [node, *parents]
        if "mesh" in node:
            for primitive in data["meshes"][node["mesh"]]["primitives"]:
                position = primitive["attributes"]["POSITION"]
                if position not in vertices:
                    accessor = data["accessors"][position]
                    view = data["bufferViews"][accessor["bufferView"]]
                    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
                    step = view.get("byteStride", 12)
                    vertices[position] = [
                        struct.unpack_from("<fff", binary, start + k * step)
                        for k in range(accessor["count"])
                    ]
                for local in vertices[position]:
                    p = local
                    for part in branch:
                        p = transform(p, part)
                    for axis in range(3):
                        low[axis] = min(low[axis], p[axis])
                        high[axis] = max(high[axis], p[axis])
        for child in node.get("children", []):
            visit(child, branch)

    for root in data["scenes"][data.get("scene", 0)]["nodes"]:
        visit(root, [])
    return low, high


def verify(asset, group, baseline):
    data, binary = parse(ROOT / "assets" / "breche" / f"{asset}.glb")
    triangles, animations, skins = measure(data)
    sizes = image_sizes(data, binary)
    previous = baseline.get(asset)
    nodes = {node["name"]: node for node in data["nodes"]}
    materials = {mat["name"] for mat in data.get("materials", [])}
    print(f"{asset:22} {triangles:6} tris  {len(nodes):2} noeuds  "
          f"{len(animations):2} animations  {sizes}")
    if group in LIMITS:
        minimum, maximum = LIMITS[group]
        assert minimum <= triangles <= maximum, f"budget hors plage [{minimum}, {maximum}]"
    if previous:
        old_nodes = previous["nodes"]
        assert skins == previous["skins"], "os de skin modifiés"
        assert animations.keys() == previous["animations"].keys(), "clips modifiés"
        for name, duration in animations.items():
            assert math.isclose(duration, previous["animations"][name], abs_tol=0.00001), name
        for old in old_nodes:
            name = old["name"]
            if group == "guns" and not name.startswith(ANCHORS):
                continue
            assert name in nodes, f"noeud manquant {name}"
            for key in ("translation", "rotation", "scale"):
                assert old.get(key) == nodes[name].get(key), f"repère modifié {name}.{key}"
            old_children = {old_nodes[i]["name"] for i in old.get("children", [])}
            new_children = {data["nodes"][i]["name"] for i in nodes[name].get("children", [])}
            assert old_children <= new_children, f"hiérarchie modifiée {name}"
        old_tints = {mat for mat in previous["materials"] if mat.startswith("Tint_")}
        assert old_tints <= materials, f"matières de teinte manquantes {old_tints - materials}"
        if "bounds" in previous:
            for old, new in zip(previous["bounds"], bounds(data, binary)):
                assert all(abs(a - b) <= 0.003 for a, b in zip(old, new)), f"enveloppe modifiée {old} -> {new}"
    if group == "guns":
        resolution = 1024 if asset in {"w_p9", "w_m44"} else 2048
        assert sizes.count((resolution, resolution)) >= 3, "jeu de textures absent"
    if group in {"models", "equipment", "decor"}:
        assert sizes.count((1024, 1024)) >= 3, "jeu de textures absent"
    if asset == "operator":
        assert sizes.count((2048, 2048)) >= 3, "jeu de textures du corps absent"
    if group in {*LIMITS, "equipment"} or asset == "operator":
        for mesh in data["meshes"]:
            for primitive in mesh["primitives"]:
                mat = data["materials"][primitive["material"]]
                if "normalTexture" in mat:
                    assert "TANGENT" in primitive["attributes"], f"tangentes manquantes {mesh['name']}"
    if asset.startswith("fx_muzzle_") or asset == "fx_spark":
        mat = next(mat for mat in data["materials"] if mat.get("emissiveTexture"))
        assert mat.get("alphaMode") == "BLEND" and mat.get("doubleSided")
        low, high = bounds(data, binary)
        assert abs(high[2]) < 0.0001 and low[2] < 0, "flamme hors de l'axe avant"
    if asset.startswith("fx_debris_"):
        assert 3 <= sum("mesh" in node for node in nodes.values()) <= 5
    if group == "decor":
        low, high = bounds(data, binary)
        assert abs(low[1]) < 0.0001, f"base au-dessus ou sous le sol {low[1]}"
        assert abs(low[0] + high[0]) < 0.01 and abs(low[2] + high[2]) < 0.01, "base décentrée"
    if asset == "ceiling_light":
        assert any(mat["name"] == "Emit" and mat.get("emissiveFactor") for mat in data["materials"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=[*LIMITS, "equipment", "fx", "skin"])
    parser.add_argument("assets", nargs="+")
    args = parser.parse_args()
    baseline = json.loads(BASELINE.read_text())
    failures = []
    for asset in args.assets:
        try:
            verify(asset, args.group, baseline)
        except (AssertionError, KeyError) as error:
            failures.append(f"{asset}: {error}")
    if failures:
        raise SystemExit("\n".join(failures))
