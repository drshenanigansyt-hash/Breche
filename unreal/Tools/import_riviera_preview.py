"""Import original Riviera artwork under its own folder (Unreal Python)."""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_showcase as src
from riviera_preview import PACKAGE, TEXTURE_KINDS, preflight

assets = src.assets


def main():
    folder, _, models, sets, _ = preflight()
    jobs = []
    if not assets.does_asset_exist(f"{PACKAGE}/Shell/SM_shell"):
        jobs.append(src.shell_job(folder, PACKAGE, "SM_shell"))
    for name, file in models.items():
        dest = f"{PACKAGE}/Decor/{name}"
        if assets.does_asset_exist(f"{dest}/SM_{name}"):
            continue

        def post(dest=dest, name=name):
            src.ia.static_mesh(dest, f"SM_{name}")
            src.ia.save_folder(dest)

        # Keep alpha and glass paths available; do not enable Nanite indiscriminately.
        jobs.append((dest, src.ia.gltf_task(file, dest, src.ia.pipeline(nanite=False)), post))

    texture_root = f"{PACKAGE}/Textures"
    textures = []
    for name in sets:
        dest = f"{texture_root}/{name}"
        for kind, short in TEXTURE_KINDS.items():
            asset_name = f"T_{name}_{short}"
            path = f"{dest}/{asset_name}"
            if not assets.does_asset_exist(path):
                file = src.ROOT / "assets" / "polyhaven" / "textures" / name / f"{name}_{kind}_2k.jpg"
                textures.append((src.ia.file_task(file, dest, asset_name), path, short))
    tasks = [task for _, task, _ in jobs] + [t for t, _, _ in textures]
    if tasks:
        src.ia.run_tasks(tasks)
    for _, _, post in jobs:
        post()
    for _, path, short in textures:
        obj = assets.load_asset(path)
        if not isinstance(obj, unreal.Texture2D):
            raise RuntimeError(f"Riviera texture import failed: {path}")
        if short != "diff":
            obj.set_editor_property("srgb", False)
            compression = {"nor": unreal.TextureCompressionSettings.TC_NORMALMAP,
                           "arm": unreal.TextureCompressionSettings.TC_MASKS}
            obj.set_editor_property("compression_settings", compression[short])
        if not assets.save_loaded_asset(obj, False):
            raise RuntimeError(f"Could not save Riviera texture: {path}")
    unreal.log(f"BRECHE Riviera import complete: {len(jobs)} mesh imports, {len(textures)} texture imports")


if __name__ == "__main__":
    main()
