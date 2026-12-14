"""Pure-Python preflight for the Riviera visual preview; no Unreal installation needed."""
import json
import re
import struct
from pathlib import Path, PurePosixPath

from map_export import PROJECT, number, read_export, require, vector

MAP_ID = "riviera"
BASE = "/Game/Breche"
PACKAGE = f"{BASE}/MapSources/{MAP_ID}"
LEVEL = f"{BASE}/Maps/Previews/RivieraPreview"
TEXTURE_KINDS = {"diff": "diff", "nor_gl": "nor", "arm": "arm"}
MATERIAL_KEY = re.compile(r"(M\d+)x", re.IGNORECASE)
SUPPORTED_SHADERS = {"wall.gdshader": "wall", "slab.gdshader": "slab"}


def material_key(name):
    match = MATERIAL_KEY.search(str(name))
    return match[1].upper() if match else None


def material_family(info):
    if info["kind"] == "shader":
        shader = PurePosixPath(info.get("shader", "")).name
        require(shader in SUPPORTED_SHADERS, f"unported shader: {shader}")
        return SUPPORTED_SHADERS[shader]
    require(info["kind"] == "standard", f"unported material: {info['kind']}")
    return "emissive" if info.get("emission_enabled") else "std"


def texture_set(source):
    if isinstance(source, str):
        m = re.fullmatch(r"res://assets/polyhaven/textures/([a-z0-9_]+)/[^/]+", source)
        if m:
            return m[1]
    return None


def texture_sets(materials):
    return sorted({name for m in materials.values()
                   for v in [*m.values(), *(m.get("params") or {}).values()]
                   if (name := texture_set(v))})


def shell_keys(path):
    with path.open("rb") as file:
        file.seek(12)
        length, kind = struct.unpack("<I4s", file.read(8))
        require(kind == b"JSON" and length <= path.stat().st_size - 20, "invalid shell JSON chunk")
        doc = json.loads(file.read(length))
    mats = doc.get("materials", [])
    used = {p.get("material") for mesh in doc["meshes"] for p in mesh["primitives"]}
    require(used and all(type(i) is int and 0 <= i < len(mats) for i in used), "shell has unassigned triangles")
    keys = {material_key(mats[i].get("name")) for i in used}
    require(None not in keys, "shell has an unnamed material")
    return keys


def preflight(root=PROJECT, exports=None):
    root = Path(root)
    folder, dump = read_export(exports or root / "build" / "ue_src", MAP_ID)
    mats = dump["materials"]
    keys = shell_keys(folder / "shell.glb")
    require(keys <= mats.keys(), f"missing shell materials: {sorted(keys - mats.keys())}")
    for key, info in mats.items():
        require(re.fullmatch(r"M\d+", key) and isinstance(info, dict), f"invalid material: {key}")
        family = material_family(info)
        if family in {"wall", "slab"}:
            require(isinstance(info.get("params"), dict), f"missing shader params: {key}")
        if family in {"std", "emissive"}:
            source = info.get("albedo_texture")
            require(not (isinstance(source, str) and source.startswith("res://")) or texture_set(source),
                    f"unported albedo reference: {key} {source}")
            require(not info.get("transparency"), f"unported translucent shell material: {key}")
    sources = {}
    for model in dump["models"]:
        src = model["src"]
        path = root / src[6:]
        key = path.stem
        require(re.fullmatch(r"[a-zA-Z0-9_]+", key), f"invalid decor name: {key}")
        require(key not in sources or sources[key] == path, f"ambiguous decor name: {key}")
        require(path.is_file(), f"missing original decor: {src}")
        require(not model.get("tints"), f"unported decor tint: {model['name']}")
        sources[key] = path
    sets = texture_sets(mats)
    for name in sets:
        for kind in TEXTURE_KINDS:
            path = root / "assets" / "polyhaven" / "textures" / name / f"{name}_{kind}_2k.jpg"
            require(path.is_file(), f"missing original texture: {path.name}")
    for wall in dump["walls"]:
        require(type(wall.get("kind")) is int and 0 <= wall["kind"] <= 3, "invalid wall kind")
        for field in ("width", "height", "thickness"):
            require(number(wall.get(field)) and wall[field] > 0, f"invalid wall {field}")
        require(isinstance(wall.get("openings"), list) and all(
            vector(r, 4) and r[2] > r[0] and r[3] > r[1] for r in wall["openings"]), "invalid wall openings")
    for door in dump["doors"]:
        require(vector(door.get("xf"), 12) and door.get("swing") in (-1, 1)
                and type(door.get("open")) is bool, "invalid door placement")
        require(all(number(door.get(v)) and door[v] > 0 for v in ("width", "height")), "invalid door size")
    for light in dump["lights"]:
        require(vector(light.get("xf"), 12) and vector(light.get("color"), 4)
                and number(light.get("energy")), "invalid light")
        require(light.get("type") in {"DirectionalLight3D", "SpotLight3D", "OmniLight3D"}, "unported light type")
        if light["type"] != "DirectionalLight3D":
            require(number(light.get("range")) and light["range"] > 0, "invalid light range")
        if light["type"] == "SpotLight3D":
            require(number(light.get("angle")) and 0 < light["angle"] < 180, "invalid spot angle")
    require(sum(l["type"] == "DirectionalLight3D" for l in dump["lights"]) == 1, "Riviera needs one sun")
    for decal in dump["decals"]:
        require(vector(decal.get("xf"), 12) and vector(decal.get("size"), 3)
                and all(v > 0 for v in decal["size"]), "invalid decal")
    require(not dump["multimesh"], "Riviera preview cannot yet handle multimeshes")
    require(dump["layout"]["cameras"], "no authored preview camera")
    return folder, dump, sources, sets, keys


if __name__ == "__main__":
    _, dump, sources, sets, keys = preflight()
    print(f"Riviera: {len(keys)} shell slots, {len(dump['materials'])} surfaces, "
          f"{len(sets)} texture sets, {len(sources)} decor models / {len(dump['models'])} placements, "
          f"{len(dump['walls'])} walls, {len(dump['doors'])} doors, {len(dump['layout']['cameras'])} views")
