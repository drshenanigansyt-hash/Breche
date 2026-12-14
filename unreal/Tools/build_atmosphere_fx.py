"""Author the small, soft room dust material used by Brèche's runtime."""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_showcase as sc


def main():
    folder = "/Game/Breche/VisualFX"
    name = "M_RoomMote"
    path = f"{folder}/{name}"
    if sc.assets.does_asset_exist(path):
        material = sc.assets.load_asset(path)
        sc.mel.delete_all_material_expressions(material)
    else:
        material = sc.tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {path}")

    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    sc.mel.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    uv = sc.expr(material, unreal.MaterialExpressionTextureCoordinate, -700, 0)
    soft = sc.custom(material, "return (1.0 - smoothstep(0.06, 0.49, length(UV - 0.5))) * 0.32;",
                     ["UV"], [], -380, 0)
    soft.set_editor_property("output_type", sc.F1)
    sc.mel.connect_material_expressions(uv, "", soft, "UV")
    sc.mel.connect_material_property(soft, "", unreal.MaterialProperty.MP_OPACITY)

    sc.mel.connect_material_property(sc.vector(material, "MoteColor", unreal.LinearColor(0.48, 0.42, 0.34, 1),
                                                -360, 250), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    time = sc.expr(material, unreal.MaterialExpressionTime, -740, 410)
    wp = sc.expr(material, unreal.MaterialExpressionWorldPosition, -740, 560)
    drift = sc.custom(material,
        "float p = dot(WP, float3(0.017, 0.031, 0.021)); "
        "return 4.0 * float3(sin(T * 0.61 + p), sin(T * 0.43 + p * 1.3), cos(T * 0.54 + p * 0.77));",
        ["T", "WP"], [], -380, 410)
    sc.mel.connect_material_expressions(time, "", drift, "T")
    sc.mel.connect_material_expressions(wp, "", drift, "WP")
    sc.mel.connect_material_property(drift, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    sc.compile_material(material)
    if not sc.assets.save_loaded_asset(material, False):
        raise RuntimeError(f"Could not save {path}")
    unreal.log(f"BRECHE_VISUAL saved {path}")


if __name__ == "__main__":
    main()
