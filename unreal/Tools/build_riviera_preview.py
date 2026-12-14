"""Generate an editor-only visual tour of Riviera from the original Godot export.

This targets the preview level only, never Pavillon or the menu/cook list.
Run import_riviera_preview.py first. Unreal Python, preferably rendered.
"""
import os
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_showcase as sc
from riviera_preview import LEVEL, PACKAGE, material_family, material_key, preflight, texture_set

MATERIALS = f"{PACKAGE}/Materials"
OWNER = "BrecheRivieraPreview"
assets = sc.assets
actors = sc.actors


def asset(path, cls=None):
    value = assets.load_asset(path)
    if value is None or (cls is not None and not isinstance(value, cls)):
        raise RuntimeError(f"Riviera preview requires {path}")
    return value


def slot_bindings(shell, source_keys):
    keys = []
    for slot in shell.get_editor_property("static_materials"):
        key = material_key(slot.get_editor_property("material_slot_name"))
        if key is None:
            key = material_key(slot.get_editor_property("imported_material_slot_name"))
        if key not in source_keys:
            raise RuntimeError(f"Unmatched shell slot: {slot.get_editor_property('material_slot_name')}")
        keys.append(key)
    # Strict rather than silently painting the wrong material or leaving grey surfaces.
    if set(keys) != source_keys:
        raise RuntimeError(f"Missing imported surface slots: {sorted(source_keys - set(keys))}")
    return keys


def material_instances(dump, parents, tex):
    def make(key, parent):
        return sc.instance(key, parent, MATERIALS, "MI_Riviera")

    def get(source, fallback="plastered_wall_04", kind=None):
        name = texture_set(source) or fallback
        if kind is None:
            kind = "nor" if "_nor_gl_" in str(source) else "arm" if "_arm_" in str(source) else "diff"
        return tex[name, kind]

    def emissive(key, info):
        name = f"M_Riviera_{key}_Glow"
        path = f"{MATERIALS}/{name}"
        mat = assets.load_asset(path) if assets.does_asset_exist(path) else sc.tools.create_asset(
            name, MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
        if mat is None:
            raise RuntimeError(f"Could not create {path}")
        sc.mel.delete_all_material_expressions(mat)
        base = sc.lin(info.get("albedo_color"))
        color = sc.lin(info.get("emission"))
        energy = float(info.get("emission_energy_multiplier") or 1.0)
        glow = unreal.LinearColor(color.r * energy, color.g * energy, color.b * energy, 1)
        for label, value, prop, y in (
            ("Color", base, unreal.MaterialProperty.MP_BASE_COLOR, 0),
            ("Emission", glow, unreal.MaterialProperty.MP_EMISSIVE_COLOR, 150),
        ):
            sc.mel.connect_material_property(sc.vector(mat, label, value, -200, y), "", prop)
        sc.compile_material(mat)
        if not assets.save_loaded_asset(mat, False):
            raise RuntimeError(f"Could not save {path}")
        return mat

    result = {}
    create = {"wall": sc.wall_instance, "slab": sc.slab_instance, "std": sc.std_instance}
    for key, info in dump["materials"].items():
        family = material_family(info)
        if family == "emissive":
            result[key] = emissive(key, info)
            continue
        mi = create[family](key, info if family == "std" else info["params"], parents[family], make, get)
        sc.mel.update_material_instance(mi)
        if not assets.save_loaded_asset(mi, False):
            raise RuntimeError(f"Could not save Riviera material {key}")
        result[key] = mi
    return result


def spawn_door(cls, i, data):
    xf = sc.ue_transform(data["xf"])
    a = actors.spawn_actor_from_class(cls, xf.translation, xf.rotation.rotator())
    a.set_actor_label(f"Porte_{i}")
    a.set_folder_path("Portes")
    for prop, value in (("width", data["width"] * 100), ("height", data["height"] * 100),
                        ("swing", float(data["swing"])), ("start_open", data["open"])):
        a.set_editor_property(prop, value)


def place_cameras(layout):
    def view(record, height=0.0):
        pos = unreal.Vector(*[v * 100 for v in sc.conv(record["pos"])])
        pos.z += height
        look = unreal.Vector(*[v * 100 for v in sc.conv(record["look"])])
        return pos, unreal.MathLibrary.find_look_at_rotation(pos, look)

    # A director can pilot any of the original views from the level outliner.
    for i, record in enumerate(layout["cameras"]):
        pos, rot = view(record)
        a = actors.spawn_actor_from_class(unreal.CameraActor, pos, rot)
        a.set_actor_label(f"Vue_{i:02d}_{record['name']}")
        a.set_folder_path("Vues_Godot")
        a.tags = ["BrechePreviewView", f"BrechePreviewIndex_{i:02d}"]
    start = layout["attack_spawns"][0]
    pos, rot = view(start, 150)
    a = actors.spawn_actor_from_class(unreal.PlayerStart, pos, rot)
    a.set_actor_label("Départ_Visite")
    a.set_folder_path("Vues_Godot")


def main():
    _, dump, sources, sets, keys = preflight()
    exists = assets.does_asset_exist(LEVEL)
    if exists and os.environ.get("BRECHE_REBUILD_PREVIEW") != "1":
        raise RuntimeError(f"{LEVEL} already exists; set BRECHE_REBUILD_PREVIEW=1 for a generated-actor refresh")
    shell = asset(f"{PACKAGE}/Shell/SM_shell", unreal.StaticMesh)
    slots = slot_bindings(shell, keys)
    models = {n: asset(f"{PACKAGE}/Decor/{n}/SM_{n}", unreal.StaticMesh) for n in sources}
    textures = {(n, k): asset(f"{PACKAGE}/Textures/{n}/T_{n}_{k}", unreal.Texture2D)
                for n in sets for k in ("diff", "nor", "arm")}
    parents = {k: asset(f"{sc.MAT}/M_Pav{suffix}", unreal.Material)
               for k, suffix in (("wall", "Wall"), ("slab", "Slab"), ("std", "Std"))}
    for path in (f"{sc.MAT}/M_PavGrime", f"{sc.BASE}/Materials/M_Sky",
                 f"{sc.BASE}/Environment/HDR_FarmlandOvercast", "/Engine/BasicShapes/Sphere"):
        asset(path)
    door = unreal.load_class(None, "/Script/Breche.BrecheDoor")
    wall = unreal.load_class(None, "/Script/Breche.BrecheWall")
    game_mode = unreal.load_class(None, "/Script/Breche.BrechePreviewMode")
    if not (door and wall and game_mode):
        raise RuntimeError("Compile BrecheEditor before building Riviera")
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not (levels.load_level(LEVEL) if exists else levels.new_level(LEVEL)):
        raise RuntimeError(f"Could not open {LEVEL}")
    existing = {a.get_path_name(): a for a in actors.get_all_level_actors()}
    generated = [a for a in existing.values() if OWNER in [str(tag) for tag in a.tags]]
    if exists and not generated:
        raise RuntimeError("This level has no Riviera ownership tags; refusing to alter it")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    settings = unreal.GameplayStatics.get_actor_of_class(world, unreal.WorldSettings)
    if settings is None:
        raise RuntimeError("No preview world settings found")
    mis = material_instances(dump, parents, textures)
    a = sc.mesh_actor(shell, unreal.Transform(), "Riviera_Coque", "Coque")
    a.static_mesh_component.set_collision_profile_name("BlockAll")
    for i, k in enumerate(slots):
        a.static_mesh_component.set_material(i, mis[k])
    for i, model in enumerate(dump["models"]):
        name = Path(model["src"]).stem
        a = sc.mesh_actor(models[name], sc.ue_transform(model["xf"]), f"{name}_{i}", "Decor")
        a.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        # Interchange's broad prop boxes can block stairs and doorways. Visual preview only.
        a.static_mesh_component.set_collision_profile_name("NoCollision")
    sc.place_walls(mis, dump)
    for i, d in enumerate(dump["doors"]):
        spawn_door(door, i, d)
    sc.place_lights(dump)
    sc.place_decals(dump)
    layout = dump["layout"]
    bx, bz, w, d = layout["bounds"]
    sc.lighting(dump, ((bx + w / 2) * 100, (bz + d / 2) * 100), preview=True)
    place_cameras(layout)
    fresh = [a for a in actors.get_all_level_actors() if a.get_path_name() not in existing]
    for actor in fresh:
        actor.tags = [*actor.tags, OWNER]
    for actor in generated:
        if not actors.destroy_actor(actor):
            raise RuntimeError(f"Could not replace generated actor {actor.get_actor_label()}")
    settings.set_editor_property("default_game_mode", game_mode)
    unreal.log(f"BRECHE Riviera actors ready for noninteractive package save: {len(fresh)}")
    if not unreal.BrechePreviewMode.save_riviera_preview(world):
        raise RuntimeError(f"Could not save {LEVEL}")
    unreal.log(f"BRECHE Riviera preview saved {LEVEL}: {len(fresh)} generated actors")


if __name__ == "__main__":
    main()
