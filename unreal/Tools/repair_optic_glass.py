"""Repair opaque optic materials without reimporting weapon meshes."""
import unreal

BASE = "/Game/Breche"
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
OPTICS = {"fa9": False, "k21": False, "pm45": False, "v762": True}


def glass(name, rgb, opacity):
    folder = f"{BASE}/Materials"
    path = f"{folder}/{name}"
    material = assets.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(
        name, folder, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Cannot create {path}")
    mel.delete_all_material_expressions(material)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    tint = mel.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -360, 0)
    tint.set_editor_property("constant", unreal.LinearColor(*rgb, 1.0))
    alpha = mel.create_material_expression(material, unreal.MaterialExpressionConstant, -360, 150)
    alpha.set_editor_property("r", opacity)
    if not mel.connect_material_property(tint, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"Cannot connect tint on {path}")
    if not mel.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY):
        raise RuntimeError(f"Cannot connect opacity on {path}")
    mel.recompile_material(material)
    if not assets.save_loaded_asset(material, False):
        raise RuntimeError(f"Cannot save {path}")
    return material


def lens_indices(mesh):
    indices = []
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        current = slot.get_editor_property("material_interface")
        labels = (str(slot.get_editor_property("material_slot_name")),
                  str(slot.get_editor_property("imported_material_slot_name")),
                  current.get_name() if current else "")
        if any("w_lens" in label.lower() or label.startswith("M_BrecheOptic") for label in labels):
            indices.append(i)
    return indices


def main():
    # Preflight all four meshes before modifying anything. Reticles and frames
    # are separate material slots and are deliberately untouched.
    meshes = {}
    for wid in OPTICS:
        path = f"{BASE}/Weapons/{wid}/SM_W_{wid}"
        mesh = assets.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f"Cannot load {path}")
        indices = lens_indices(mesh)
        if not indices:
            raise RuntimeError(f"No optic lens slot on {path}")
        meshes[wid] = mesh, indices
    clear = glass("M_BrecheOpticReflex", (0.32, 0.53, 0.63), 0.06)
    scope = glass("M_BrecheOpticScope", (0.10, 0.18, 0.24), 0.18)
    for wid, (mesh, indices) in meshes.items():
        for index in indices:
            mesh.set_material(index, scope if OPTICS[wid] else clear)
        if not assets.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Cannot save optic mesh {wid}")
        unreal.log(f"BRECHE optic {wid}: repaired {len(indices)} lens slots")


if __name__ == "__main__":
    main()
