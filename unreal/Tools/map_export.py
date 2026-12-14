"""Read and validate Godot map exports before an Unreal import touches any assets."""
import argparse
import json
import math
import re
import struct
from pathlib import Path, PurePosixPath

MAPS = ("pavillon", "riviera", "depot", "meridien", "canopee")
PROJECT = Path(__file__).resolve().parents[2]


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def vector(value, n):
    return isinstance(value, list) and len(value) == n and all(number(v) for v in value)


def rect(value):
    return vector(value, 4) and value[2] > 0 and value[3] > 0


def require(ok, message):
    if not ok:
        raise ValueError(message)


def glb_ok(path):
    try:
        with path.open("rb") as file:
            header = file.read(12)
            if len(header) != 12:
                return False
            magic, version, length = struct.unpack("<4sII", header)
            return magic == b"glTF" and version == 2 and length >= 20 and length == path.stat().st_size
    except OSError:
        return False


def read_export(root, map_id, *, allow_legacy_pavillon=False):
    """Return (export directory, manifest); raise on bad metadata or missing GLBs.

    allow_legacy_pavillon keeps already-produced Pavillon dumps usable. Every new
    map requires typed layout information, never Pavillon's hard-coded defaults.
    """
    require(map_id in MAPS, f"unknown map: {map_id}")
    folder = Path(root) / map_id
    manifest = json.loads((folder / f"{map_id}.json").read_text(encoding="utf-8"))
    require(isinstance(manifest, dict), "manifest must be an object")
    require(glb_ok(folder / "shell.glb"), "shell.glb missing, truncated, or not GLB v2")
    for group in ("walls", "models", "doors", "lights", "decals", "multimesh"):
        require(isinstance(manifest.get(group), list), f"missing group: {group}")
    materials = manifest.get("materials")
    require(isinstance(materials, dict) and materials and manifest["walls"], "empty material or wall data")
    for wall in manifest["walls"]:
        require(isinstance(wall, dict) and vector(wall.get("xf"), 12)
                and isinstance(wall.get("material"), str) and wall["material"] in materials, "invalid wall")
    for model in manifest["models"]:
        require(isinstance(model, dict) and vector(model.get("xf"), 12), "invalid model transform")
        src = model.get("src")
        require(isinstance(src, str) and src.startswith("res://"), "invalid model source")
        rel = PurePosixPath(src[6:])
        require(not rel.is_absolute() and ".." not in rel.parts and rel.suffix.lower() in {".glb", ".gltf"},
                f"invalid model source: {src}")
    for multi in manifest["multimesh"]:
        name = multi.get("name") if isinstance(multi, dict) else None
        require(isinstance(name, str) and re.fullmatch(r"mm[0-9]+", name), "invalid multimesh name")
        require(glb_ok(folder / f"{name}.glb"), f"{name}.glb missing or truncated")
        instances = multi.get("instances")
        require(isinstance(instances, list) and all(vector(xf, 12) for xf in instances),
                f"invalid transform in {name}")
    layout = manifest.get("layout")
    if layout is None and allow_legacy_pavillon and map_id == "pavillon":
        return folder, manifest
    require(isinstance(layout, dict) and layout.get("id") == map_id and layout.get("version") == 1
            and layout.get("index") == MAPS.index(map_id), "wrong or unsupported map layout header")
    require(rect(layout.get("bounds")), "invalid map bounds")
    heights = layout.get("floor_y")
    require(isinstance(heights, list) and len(heights) >= 1 and all(number(y) for y in heights)
            and all(a < b for a, b in zip(heights, heights[1:])), "invalid floor heights")
    require(number(layout.get("wall_height")) and layout["wall_height"] > 0, "invalid wall height")
    rooms = layout.get("rooms")
    require(isinstance(rooms, list) and rooms, "no rooms")
    room_names = set()
    for room in rooms:
        require(isinstance(room, dict) and isinstance(room.get("name"), str) and room["name"]
                and type(room.get("floor")) is int and 0 <= room["floor"] < len(heights)
                and rect(room.get("rect")) and room["name"] not in room_names, "invalid or duplicate room")
        room_names.add(room["name"])
    for group in ("attack_spawns", "cameras"):
        records = layout.get(group)
        require(isinstance(records, list) and (records or group == "cameras"), f"missing {group}")
        for record in records:
            require(isinstance(record, dict) and isinstance(record.get("name"), str)
                    and vector(record.get("pos"), 3) and vector(record.get("look"), 3), f"invalid {group} entry")
    sites = layout.get("sites")
    require(isinstance(sites, list) and sites, "no sites")
    for site in sites:
        require(isinstance(site, dict) and isinstance(site.get("name"), str), "invalid site")
        for group in ("a", "b"):
            require(isinstance(site.get(group), str) and site[group] in room_names
                    and vector(site.get(group + "_pos"), 3), f"invalid {group} room or position in {site['name']}")
    voids = layout.get("upper_floor_voids")
    require(isinstance(voids, list) and all(rect(r) for r in voids), "invalid upper-floor voids")
    return folder, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("maps", choices=MAPS, nargs="+")
    parser.add_argument("--root", type=Path, default=PROJECT / "build" / "ue_src")
    args = parser.parse_args()
    for map_id in args.maps:
        try:
            _, data = read_export(args.root, map_id)
        except (OSError, ValueError) as error:
            parser.exit(1, f"{map_id}: {error}\n")
        layout = data["layout"]
        print(f"{map_id}: {len(layout['rooms'])} rooms, {len(layout['sites'])} sites, "
              f"{len(data['walls'])} walls, {len(data['models'])} model placements")


if __name__ == "__main__":
    main()
