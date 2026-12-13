"""Imports Brèche's models and sounds into /Game/Breche (Unreal editor Python, rerunnable).

Run unreal/Tools/prepare_sources.py first (trimmed operator), then:

	UnrealEditor-Cmd.exe unreal/Breche.uproject -run=pythonscript -script=unreal/Tools/import_assets.py
		-unattended -nosplash -nullrhi -nosound

Optional: set BRECHE_ONLY=operator,arms,weapons,models,sounds,sky to import a subset.
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "assets" / "breche"
CACHE = ROOT / "build" / "ue_src"
BASE = "/Game/Breche"
WEAPONS = ["cal12", "fa9", "k21", "m44", "p9", "pm45", "v762"]
# Gadgets and props the C++ names by Godot id (BrecheAssets::Model). The decor waits for phase 2.
PROPS = ["door", "smoke", "frag", "impact", "breach_pack", "breach_strip", "breach_detonator", "lance",
	"sonar", "shield", "wire", "tripwire_emitter", "drone", "bomb", "defuser", "fx_casing", "fx_shell"]
ONLY = set(filter(None, os.environ.get("BRECHE_ONLY", "").split(",")))

assets = unreal.EditorAssetLibrary
manager = unreal.InterchangeManager.get_interchange_manager_scripted()
KEEP = []


def log(msg):
	unreal.log(f"BRECHE {msg}")


def wanted(part):
	return not ONLY or part in ONLY


# ------------------------------------------------------------------ glTF helpers

def gltf_json(path):
	data = Path(path).read_bytes()
	n = struct.unpack("<I", data[12:16])[0]
	return json.loads(data[20:20 + n])


def mat_mul(a, b):
	return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def node_matrix(node):
	if "matrix" in node:
		m = node["matrix"]
		return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
	t = node.get("translation", [0, 0, 0])
	x, y, z, w = node.get("rotation", [0, 0, 0, 1])
	s = node.get("scale", [1, 1, 1])
	r = [
		[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
		[2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
		[2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
	]
	return [[r[i][0] * s[0], r[i][1] * s[1], r[i][2] * s[2], t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def world_matrices(doc):
	"""Node name -> 4x4 world matrix in glTF space."""
	nodes = doc["nodes"]
	parent = {}
	for i, n in enumerate(nodes):
		for c in n.get("children", []):
			parent[c] = i
	out = {}
	for i, n in enumerate(nodes):
		m = node_matrix(n)
		p = parent.get(i)
		while p is not None:
			m = mat_mul(node_matrix(nodes[p]), m)
			p = parent.get(p)
		out[n.get("name", str(i))] = m
	return out


def to_unreal(v, yaw90=False):
	"""glTF (metres, +Y up) to Unreal (cm, +Z up) as Interchange converts it: X stays, Y and Z swap. The
	Blender models face +Y Blender = -Z glTF = -Y Unreal; with yaw90 the point is turned like the meshes
	imported with FACE_X (their front and barrels on +X)."""
	x, y, z = v[0] * 100.0, v[2] * 100.0, v[1] * 100.0
	if yaw90:
		x, y = -y, x
	return unreal.Vector(x, y, z)


# Meshes turned by +90 degrees of yaw at import, so that their front (barrel, face, view) is +X.
FACE_X = unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0)


# ------------------------------------------------------------------ import

def pipeline(static=True, skeletal=False, animations=False, materials=True, collision="BOX", nanite=False,
		skeleton=None, rotation=None):
	p = unreal.InterchangeGenericAssetsPipeline()
	if rotation is not None:
		p.set_editor_property("import_offset_rotation", rotation)
	mesh = p.mesh_pipeline
	mesh.set_editor_property("import_static_meshes", static)
	mesh.set_editor_property("import_skeletal_meshes", skeletal)
	mesh.set_editor_property("build_nanite", nanite)
	mesh.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
	mesh.set_editor_property("collision", collision is not None)
	if collision:
		mesh.set_editor_property("fallback_collision_type", getattr(unreal.InterchangeMeshCollision, collision))
	mesh.set_editor_property("create_physics_asset", False)
	mesh.set_editor_property("combine_skeletal_meshes_behavior", unreal.InterchangeCombineSkeletalMeshesBehavior.BY_SKELETON)
	common = p.common_meshes_properties
	common.set_editor_property("import_sockets", True)
	common.set_editor_property("recompute_normals", False)
	common.set_editor_property("recompute_tangents", False)
	if not skeletal:
		common.set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
	anim = p.animation_pipeline
	anim.set_editor_property("import_animations", animations)
	skel = p.common_skeletal_meshes_and_animations_properties
	if skeleton:
		skel.set_editor_property("skeleton", skeleton)
	mat = p.material_pipeline
	mat.set_editor_property("import_materials", materials)
	mat.texture_pipeline.set_editor_property("import_textures", materials)
	mat.texture_pipeline.set_editor_property("allow_non_power_of_two", True)
	return p


def gltf_task(source, dest, pipe):
	"""An import of one glTF file with our pipeline, then the engine's glTF one (material instances of
	the glTF masters). The pipelines go in an InterchangePipelineStackOverride: a bare pipeline as the
	task's options is ignored."""
	t = unreal.AssetImportTask()
	t.filename = str(source)
	t.destination_path = dest
	t.automated = True
	t.replace_existing = True
	t.save = False
	stack = unreal.InterchangePipelineStackOverride()
	KEEP.append(pipe)  # the stack only holds a path: the pipeline must stay referenced until the import
	stack.add_pipeline(pipe)
	gltf = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFPipeline")
	if gltf:
		stack.add_pipeline(gltf)
	t.set_editor_property("options", stack)
	return t


def file_task(source, dest, name):
	t = unreal.AssetImportTask()
	t.filename = str(source)
	t.destination_path = dest
	t.destination_name = name
	t.automated = True
	t.replace_existing = True
	t.save = False
	return t


def run_tasks(tasks):
	"""Every import in one call. Interchange runs the first import of a session to the end, but queues
	the next ones when they come from separate calls in a commandlet (they never finish); one batch of
	tasks runs them all synchronously."""
	unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
	manager.wait_until_all_tasks_done(True)


def summary(dest):
	paths = sorted(assets.list_assets(dest, recursive=True, include_folder=False))
	log(f"{dest}: {len(paths)} assets (" + ", ".join(sorted({assets.load_asset(p).get_class().get_name() for p in paths})) + ")")
	return paths


def first_of(paths, cls):
	for p in paths:
		a = assets.load_asset(p)
		if isinstance(a, cls):
			return a
	return None


def clear(path):
	"""A clean import: what an earlier run left (renamed meshes, old clips) goes first."""
	if assets.does_directory_exist(path):
		assets.delete_directory(path)


def save_folder(path):
	assets.save_directory(path, only_if_is_dirty=False, recursive=True)


def merge_duplicate_textures(dest):
	"""Interchange makes a texture per material that uses an image (Foo, Foo1, Foo2...): keep Foo only."""
	import re
	textures = {}
	for p in assets.list_assets(dest, recursive=True, include_folder=False):
		a = assets.load_asset(p)
		if isinstance(a, unreal.Texture):
			textures[a.get_name()] = a
	merged = 0
	for name, tex in textures.items():
		dupes = [t for n, t in textures.items() if n != name and re.fullmatch(re.escape(name) + r"\d+", n)]
		if dupes:
			assets.consolidate_assets(tex, dupes)
			merged += len(dupes)
	if merged:
		log(f"  {merged} duplicate textures merged in {dest}")


def cap_textures(paths, size=2048):
	for p in paths:
		a = assets.load_asset(p)
		if isinstance(a, unreal.Texture2D):
			a.set_editor_property("max_texture_size", size)


def file_anims(dest, prefix):
	"""Moves the imported clips (named <file stem><clip>) to <dest>/Anims/<clip>."""
	for p in sorted(assets.list_assets(dest, recursive=False, include_folder=False)):
		a = assets.load_asset(p)
		if isinstance(a, unreal.AnimSequence):
			name = a.get_name()
			clip = name[len(prefix):].lstrip("_") if name.startswith(prefix) else name
			assets.rename_asset(p.split(".")[0], f"{dest}/Anims/{clip}")


def tidy(dest, mesh_name, skel_name):
	paths = assets.list_assets(dest, recursive=False, include_folder=False)
	mesh = first_of(paths, unreal.SkeletalMesh)
	if mesh is None:
		raise RuntimeError(f"{dest}: no skeletal mesh imported")
	if mesh.get_name() != mesh_name:
		assets.rename_asset(mesh.get_path_name().split(".")[0], f"{dest}/{mesh_name}")
		mesh = assets.load_asset(f"{dest}/{mesh_name}")
	skeleton = mesh.get_editor_property("skeleton")
	if skeleton.get_name() != skel_name:
		assets.rename_asset(skeleton.get_path_name().split(".")[0], f"{dest}/{skel_name}")
	return mesh


# ------------------------------------------------------------------ jobs: (task, post-process)

def skeletal_job(src, dest, mesh_name, skel_name, cap=True):
	def post():
		summary(dest)
		merge_duplicate_textures(dest)
		if cap:
			cap_textures(assets.list_assets(dest, recursive=True, include_folder=False))
		file_anims(dest, src.stem)
		tidy(dest, mesh_name, skel_name)
		save_folder(dest)
	return dest, gltf_task(src, dest, pipeline(static=False, skeletal=True, animations=True, collision=None, rotation=FACE_X)), post


def operator_job():
	src = CACHE / "operator_recrue.glb"
	if not src.exists():
		raise RuntimeError("run unreal/Tools/prepare_sources.py first")
	# The operator keeps its full textures (face atlas 3072 x 2048).
	return skeletal_job(src, f"{BASE}/Characters/Operator", "SK_Operator", "SKEL_Operator", cap=False)


def arms_job():
	return skeletal_job(CACHE / "fp_arms.glb", f"{BASE}/Characters/Arms", "SK_Arms", "SKEL_Arms")


def static_mesh(dest, name):
	paths = summary(dest)
	merge_duplicate_textures(dest)
	paths = assets.list_assets(dest, recursive=True, include_folder=False)
	cap_textures(paths)
	meshes = [p for p in paths if isinstance(assets.load_asset(p), unreal.StaticMesh)]
	if not meshes:
		raise RuntimeError(f"{name}: no static mesh imported")
	if len(meshes) > 1:
		log(f"{name}: {len(meshes)} meshes, the first is kept: {meshes}")
	mesh = assets.load_asset(meshes[0])
	if mesh.get_name() != name:
		assets.rename_asset(meshes[0].split(".")[0], f"{dest}/{name}")
		mesh = assets.load_asset(f"{dest}/{name}")
	return mesh


def bounds_text(mesh):
	b = mesh.get_bounding_box()
	return f"x {b.min.x:.1f}..{b.max.x:.1f}, y {b.min.y:.1f}..{b.max.y:.1f}, z {b.min.z:.1f}..{b.max.z:.1f}"


def weapon_job(wid):
	src = CACHE / f"w_{wid}.glb"
	dest = f"{BASE}/Weapons/{wid}"

	def post():
		mesh = static_mesh(dest, f"SM_W_{wid}")
		world = world_matrices(gltf_json(src))
		for kind in ("Muzzle", "Sight", "Eject"):
			old = mesh.find_socket(kind)
			if old:
				mesh.remove_socket(old)
			m = world.get(f"{kind}_{wid}")
			if m is None:
				continue
			sock = unreal.StaticMeshSocket(mesh)
			sock.set_editor_property("socket_name", kind)
			sock.set_editor_property("relative_location", to_unreal([m[0][3], m[1][3], m[2][3]], yaw90=True))
			mesh.add_socket(sock)
			loc = sock.get_editor_property("relative_location")
			log(f"socket {wid}.{kind} {loc.x:.1f} {loc.y:.1f} {loc.z:.1f}")
		log(f"weapon {wid} bounds {bounds_text(mesh)}")
		save_folder(dest)
	return dest, gltf_task(src, dest, pipeline(rotation=FACE_X)), post


def prop_job(pid):
	dest = f"{BASE}/Models/{pid}"

	def post():
		mesh = static_mesh(dest, f"SM_{pid}")
		log(f"prop {pid} bounds {bounds_text(mesh)}")
		save_folder(dest)
	return dest, gltf_task(CACHE / f"{pid}.glb", dest, pipeline()), post


def sounds_job():
	dest = f"{BASE}/Sounds"
	tasks = [file_task(w, dest, w.stem) for w in sorted((ROOT / "sounds").glob("*.wav"))]

	def post():
		summary(dest)
		save_folder(dest)
	return dest, tasks, post


def sky_job():
	dest = f"{BASE}/Environment"

	def post():
		a = assets.load_asset(f"{dest}/HDR_FarmlandOvercast")
		log(f"sky {a.get_class().get_name() if a else None}")
		save_folder(dest)
	return dest, file_task(ROOT / "assets" / "polyhaven" / "hdri" / "farmland_overcast_4k.hdr", dest, "HDR_FarmlandOvercast"), post


def main():
	jobs = []
	if wanted("operator"):
		jobs.append(operator_job())
	if wanted("arms"):
		jobs.append(arms_job())
	if wanted("weapons"):
		jobs += [weapon_job(w) for w in WEAPONS]
	if wanted("models"):
		jobs += [prop_job(p) for p in PROPS]
	if wanted("sounds"):
		jobs.append(sounds_job())
	if wanted("sky"):
		jobs.append(sky_job())
	for dest, _, _ in jobs:
		clear(dest)
	tasks = []
	for _, task, _ in jobs:
		tasks += task if isinstance(task, list) else [task]
	run_tasks(tasks)
	for _, _, post in jobs:
		post()
	log("import done")


# Other scripts import this file for its helpers (builtins.BRECHE_LIB set before the import).
import builtins
if not getattr(builtins, "BRECHE_LIB", False):
	main()
