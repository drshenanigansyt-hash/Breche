"""Imports what the Pavillon showcase needs (Unreal editor Python, after the Godot dump):

	Godot_..._console.exe --headless --path . res://unreal/Tools/godot/dump_pavillon.tscn
	UnrealEditor-Cmd.exe unreal/Breche.uproject -run=pythonscript -script=unreal/Tools/import_showcase.py ...

- build/ue_src/pavillon/shell.glb -> /Game/Breche/Pavillon/SM_PavillonShell (walls, floors, roofs, trims,
  stairs, fences as Godot builds them; one material slot per Godot material, M<n>), Nanite, collision
  from the triangles;
- build/ue_src/pavillon/mm0.glb -> /Game/Breche/Pavillon/SM_GrassTuft;
- every model the dump places (assets/breche/*.glb, assets/polyhaven/models/*/*.gltf) ->
  /Game/Breche/Decor/<id>/SM_<id>, Nanite, box collision;
- the Poly Haven texture sets the materials use -> /Game/Breche/Textures/<set>/T_<set>_<diff|nor|arm>.
"""
import builtins
import json
import os
import sys
from pathlib import Path

import unreal

sys.path.append(str(Path(__file__).resolve().parent))
builtins.BRECHE_LIB = True
import import_assets as ia  # noqa: E402

ROOT = ia.ROOT
DUMP = ROOT / "build" / "ue_src" / "pavillon"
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


def shell_job():
	dest = f"{BASE}/Pavillon/Shell"

	def post():
		mesh = ia.static_mesh(dest, "SM_PavillonShell")
		body = mesh.get_editor_property("body_setup")
		body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
		slots = mesh.get_editor_property("static_materials")
		ia.log(f"shell bounds {ia.bounds_text(mesh)}, {len(slots)} slots")
		ia.save_folder(dest)
	return dest, ia.gltf_task(DUMP / "shell.glb", dest, ia.pipeline(materials=False, collision=None, nanite=False)), post


def tuft_jobs(dump):
	jobs = []
	for name in sorted({m["name"] for m in dump["multimesh"]}):
		dest = f"{BASE}/Pavillon/Grass_{name}"

		def post(dest=dest, name=name):
			mesh = ia.static_mesh(dest, f"SM_Grass_{name}")
			ia.save_folder(dest)
		jobs.append((dest, ia.gltf_task(DUMP / f"{name}.glb", dest, ia.pipeline(materials=False, collision=None)), post))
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
	dump = json.loads((DUMP / "pavillon.json").read_text(encoding="utf-8"))
	jobs = [shell_job()] + tuft_jobs(dump) + model_jobs(dump) + [textures_job(texture_sets(dump))]
	only = os.environ.get("BRECHE_ONLY")  # "shell": only the Godot shell, after a new dump
	if only == "shell":
		jobs = jobs[:1]
	for dest, _, _ in jobs:
		if dest.endswith("/Textures"):
			continue
		ia.clear(dest)
	tasks = []
	for _, task, _ in jobs:
		tasks += task if isinstance(task, list) else [task]
	ia.run_tasks(tasks)
	for _, _, post in jobs:
		post()
	ia.log("showcase import done")


main()
