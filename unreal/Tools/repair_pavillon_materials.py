"""Audit and repair Pavillon startup material fallbacks without rebuilding the level."""
import os
import shutil
import sys
from pathlib import Path
import unreal

BASE = "/Game/Breche"
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
apply = os.environ.get("BRECHE_VISUAL_APPLY") == "1"
opaque = {unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED}

def log(s):
    unreal.log("BRECHE_VISUAL " + s)

def usage(material, name, flag):
    if not mel.has_material_usage(material, flag):
        mel.set_base_material_usage(material, flag)
        if not material.get_editor_property(name):
            raise RuntimeError(f"Unable to set {name}: {material.get_path_name()}")

def backup(obj):
    rel = obj.get_path_name().split(".", 1)[0].removeprefix("/Game/") + ".uasset"
    src = Path(__file__).resolve().parents[1] / "Content" / rel
    dst = Path(os.environ["BRECHE_VISUAL_BACKUP"]) / rel
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

def save(obj):
    if not assets.save_loaded_asset(obj, False):
        raise RuntimeError(f"Unable to save: {obj.get_path_name()}")

def blend(mat):
    while isinstance(mat, unreal.MaterialInstance):
        override = mat.get_editor_property("base_property_overrides")
        if override.get_editor_property("override_blend_mode"):
            return override.get_editor_property("blend_mode")
        mat = mat.get_editor_property("parent")
    return mat.get_editor_property("blend_mode") if isinstance(mat, unreal.Material) else None

def main():
    non_nanite = {}
    nanite_mats = {}
    nanite_instances = {}
    nanite_usage = unreal.MaterialUsage.MATUSAGE_NANITE
    seen_meshes = 0
    for p in assets.list_assets(BASE + "/Decor", recursive=True, include_folder=False):
        if not p.rsplit(".", 1)[-1].startswith("SM_"):
            continue
        mesh = assets.load_asset(p)
        if not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f"Missing static-mesh asset: {p}")
        settings = mesh.get_editor_property("nanite_settings")
        if not settings.get_editor_property("enabled"):
            continue
        seen_meshes += 1
        materials = [s.get_editor_property("material_interface") for s in mesh.get_editor_property("static_materials")]
        if not materials or any(m is None for m in materials):
            log(f"unassigned material slot: {p}")
        unsupported = [m.get_path_name() for m in materials if m and blend(m) not in opaque]
        if unsupported:
            non_nanite[p] = (mesh, settings)
            log(f"raster decor {p}: {', '.join(unsupported)}")
            continue
        for mat in materials:
            if mat:
                base = mat.get_base_material()
                if isinstance(mat, unreal.MaterialInstanceConstant) and mat.get_path_name().startswith(BASE + "/"):
                    if not mel.has_material_usage_override(mat, nanite_usage):
                        nanite_instances[mat.get_path_name()] = mat
                elif base and base.get_path_name().startswith(BASE + "/") and not mel.has_material_usage(base, nanite_usage):
                    nanite_mats[base.get_path_name()] = base
    master = assets.load_asset(BASE + "/Materials/M_Tint")
    if not isinstance(master, unreal.Material):
        raise RuntimeError("M_Tint is missing")
    for n in ("BaseColorTexture", "NormalTexture", "MetallicRoughnessTexture"):
        t = mel.get_material_default_texture_parameter_value(master, n)
        log(f"tint {n} " + (f"{t.get_path_name()} srgb={t.get_editor_property('srgb')} compression={t.get_editor_property('compression_settings')}" if t else "MISSING"))
    log(f"audit meshes={seen_meshes} materials_to_flag={len(nanite_mats)} instances_to_flag={len(nanite_instances)} meshes_to_raster={len(non_nanite)}")
    if not apply:
        return
    for p, (mesh, settings) in non_nanite.items():
        backup(mesh)
        settings.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", settings)
        if mesh.get_editor_property("nanite_settings").get_editor_property("enabled"):
            raise RuntimeError(f"Unable to disable Nanite for {p}")
        save(mesh)
    for p, material in nanite_mats.items():
        backup(material)
        usage(material, "used_with_nanite", unreal.MaterialUsage.MATUSAGE_NANITE)
        mel.recompile_material(material)
        save(material)
    for p, instance in nanite_instances.items():
        backup(instance)
        mel.set_material_usage_override(instance, nanite_usage, True, True)
        if not mel.has_material_usage_override(instance, nanite_usage):
            raise RuntimeError(f"No Nanite override on {p}")
        mel.update_material_instance(instance)
        save(instance)
    backup(master)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import setup_content
    setup_content.master_tint()
    tint = assets.load_asset(BASE + "/Materials/M_Tint")
    orm = mel.get_material_default_texture_parameter_value(tint, "MetallicRoughnessTexture")
    if not orm or orm.get_editor_property("srgb"):
        raise RuntimeError("Tint shader's packed texture is not linear")
    log(f"PASS materials={len(nanite_mats)} instances={len(nanite_instances)} raster_meshes={len(non_nanite)} tint=1")

if __name__ == "__main__":
    main()
