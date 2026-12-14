"""Import Pavillon's showcase inputs or a new map's raw geometry (Unreal Python).

With BRECHE_MAP unset this is the normal Pavillon importer. Set BRECHE_MAP to
riviera, depot, meridien or canopee to import only the validated shell and
multimeshes into /Game/Breche/MapSources/<id>. That pass does not create a
playable level or modify shared Pavillon geometry, textures, or decor.
"""
import builtins
import os
import sys
from pathlib import Path

import unreal

sys.path.append(str(Path(__file__).resolve().parent))
builtins.BRECHE_LIB = True
import import_assets as ia  # noqa: E402
from map_export import read_export  # noqa: E402

ROOT = ia.ROOT
EXPORTS = ROOT / "build" / "ue_src"
BASE = ia.BASE
assets = ia.assets


def res_path(res):
	return ROOT / res.replace("res://", "")


def model_id(src):
	return Path(src).stem


def model_jobs(dump):
	jobs = []
	for src in sorted({m["src"] for m in dump["models"]}):
		mid = model_id(src)
		dest = f"{BASE}/Decor/{mid}"

		def post(dest=dest, mid=mid):
			mesh = ia.static_mesh(dest, f"SM_{mid}")
			ia.log(f"decor {mid} bounds {ia.bounds_text(mesh)}")
			ia.save_folder(dest)
		jobs.append((dest, ia.gltf_task(res_path(src), dest, ia.pipeline(nanite=True)), post))
	return jobs


def shell_job(folder, package, asset_name):
	dest = f"{package}/Shell"

	def post():
		mesh = ia.static_mesh(dest, asset_name)
		body = mesh.get_editor_property("body_setup")
		body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
		slots = mesh.get_editor_property("static_materials")
		ia.log(f"shell bounds {ia.bounds_text(mesh)}, {len(slots)} slots")
		ia.save_folder(dest)
	return dest, ia.gltf_task(folder / "shell.glb", dest, ia.pipeline(materials=False, collision=None, nanite=False)), post


def tuft_jobs(folder, package, dump):
	jobs = []
	for name in sorted({m["name"] for m in dump["multimesh"]}):
		dest = f"{package}/Grass_{name}"

		def post(dest=dest, name=name):
			mesh = ia.static_mesh(dest, f"SM_Grass_{name}")
			ia.save_folder(dest)
		jobs.append((dest, ia.gltf_task(folder / f"{name}.glb", dest, ia.pipeline(materials=False, collision=None)), post))
	return jobs


KINDS = {"diff": "diff", "nor_gl": "nor", "arm": "arm"}


def texture_sets(dump):
	sets = set()
	for m in dump["materials"].values():
		values = list((m.get("params") or {}).values()) + list(m.values())
		for v in values:
			if isinstance(v, str) and "/polyhaven/textures/" in v:
				sets.add(v.split("/")[-2])
	return sorted(sets)


def textures_job(sets):
	dest = f"{BASE}/Textures"
	tasks = []
	for s in sets:
		for kind, short in KINDS.items():
			src = ROOT / "assets" / "polyhaven" / "textures" / s / f"{s}_{kind}_2k.jpg"
			tasks.append(ia.file_task(src, f"{dest}/{s}", f"T_{s}_{short}"))

	def post():
		for s in sets:
			for short in KINDS.values():
				t = assets.load_asset(f"{dest}/{s}/T_{s}_{short}")
				if t is None:
					ia.log(f"texture missing {s} {short}")
					continue
				if short == "nor":
					# OpenGL normals: the materials flip green themselves (world-projected, like Godot).
					t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
					t.set_editor_property("srgb", False)
				elif short == "arm":
					t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
					t.set_editor_property("srgb", False)
		ia.save_folder(dest)
		ia.log(f"textures {len(sets)} sets")
	return dest, tasks, post


def main():
	map_id = os.environ.get("BRECHE_MAP", "pavillon").strip().lower()
	folder, dump = read_export(EXPORTS, map_id, allow_legacy_pavillon=True)
	legacy = map_id == "pavillon"
	package = f"{BASE}/Pavillon" if legacy else f"{BASE}/MapSources/{map_id}"
	shell_name = "SM_PavillonShell" if legacy else "SM_shell"
	jobs = [shell_job(folder, package, shell_name)] + tuft_jobs(folder, package, dump)
	only = os.environ.get("BRECHE_ONLY")
	if only == "shell":
		jobs = jobs[:1]
	elif legacy:
		jobs += model_jobs(dump) + [textures_job(texture_sets(dump))]
	if legacy:
		for dest, _, _ in jobs:
			if not dest.endswith("/Textures"):
				ia.clear(dest)
	# Interchange requires one batch. Never clear a map-source folder on reimport.
	tasks = []
	for _, task, _ in jobs:
		tasks += task if isinstance(task, list) else [task]
	ia.run_tasks(tasks)
	for _, _, post in jobs:
		post()
	ia.log(f"showcase import done: {map_id}{'' if legacy else ' (raw geometry only)'}")


if __name__ == "__main__":
	main()
