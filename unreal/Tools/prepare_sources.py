"""Prepares the glTF sources the Unreal import needs (run with the system Python, before import_assets.py).

operator.glb holds every body, head and outfit on one skeleton; Godot shows one of each per operator.
Phase 1 uses a single operator mesh, so this writes build/ue_src/operator_<look>.glb with only
Body_<body>, Head_<face> and Gear_<look>, and the materials, textures and images they use.
Every other model the import uses is copied there too, with glTF textures that point at the same image
merged (import_assets.py also merges the duplicate texture assets Interchange makes per material).

	python unreal/Tools/prepare_sources.py [look] [body] [face]
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "breche" / "operator.glb"
OUT = ROOT / "build" / "ue_src"


def read_glb(path):
	data = path.read_bytes()
	json_len = struct.unpack("<I", data[12:16])[0]
	doc = json.loads(data[20:20 + json_len])
	rest = data[20 + json_len:]
	bin_len = struct.unpack("<I", rest[:4])[0]
	return doc, rest[8:8 + bin_len]


def write_glb(path, doc, binary):
	text = json.dumps(doc, separators=(",", ":")).encode("utf-8")
	text += b" " * ((4 - len(text) % 4) % 4)
	binary += b"\0" * ((4 - len(binary) % 4) % 4)
	total = 12 + 8 + len(text) + 8 + len(binary)
	out = struct.pack("<III", 0x46546C67, 2, total)
	out += struct.pack("<II", len(text), 0x4E4F534A) + text
	out += struct.pack("<II", len(binary), 0x004E4942) + binary
	path.write_bytes(out)


def remap(items, used):
	"""Keeps the used entries of a list; returns the new list and old -> new indices."""
	order = sorted(used)
	return [items[i] for i in order], {old: new for new, old in enumerate(order)}


def texture_refs(obj):
	if isinstance(obj, dict):
		if "index" in obj and set(obj) <= {"index", "texCoord", "scale", "strength", "extensions"}:
			yield obj
		for v in obj.values():
			yield from texture_refs(v)
	elif isinstance(obj, list):
		for v in obj:
			yield from texture_refs(v)


def dedupe_textures(doc):
	"""One glTF texture per image: references to duplicates go to the first texture of that image."""
	textures = doc.get("textures", [])
	first = {}
	alias = {}
	for i, t in enumerate(textures):
		key = t.get("source")
		alias[i] = first.setdefault(key, i)
	refs = list(texture_refs(doc.get("materials", [])))
	for r in refs:
		r["index"] = alias[r["index"]]
	doc["textures"], tex_map = remap(textures, {r["index"] for r in refs})
	for r in refs:
		r["index"] = tex_map[r["index"]]
	return len(textures) - len(doc["textures"])


def copy_deduped(name):
	doc, binary = read_glb(SRC.parent / f"{name}.glb")
	merged = dedupe_textures(doc)
	OUT.mkdir(parents=True, exist_ok=True)
	write_glb(OUT / f"{name}.glb", doc, binary)
	return merged


MODELS = ["fp_arms", "w_cal12", "w_fa9", "w_k21", "w_m44", "w_p9", "w_pm45", "w_v762", "door", "smoke",
	"frag", "impact", "breach_pack", "breach_strip", "breach_detonator", "lance", "sonar", "shield", "wire",
	"tripwire_emitter", "drone", "bomb", "defuser", "fx_casing", "fx_shell"]


def trim_operator(look="recrue", body="M", face=None):
	face = face or (f"recrue_{body.lower()}" if look == "recrue" else look)
	keep = {f"Body_{body}", f"Head_{face}", f"Gear_{look}"}
	doc, binary = read_glb(SRC)
	names = {m.get("name") for m in doc["meshes"]}
	missing = keep - names
	if missing:
		raise SystemExit(f"operator.glb has no mesh {sorted(missing)}")
	for node in doc["nodes"]:
		if "mesh" in node and doc["meshes"][node["mesh"]].get("name") not in keep:
			del node["mesh"]
			node.pop("skin", None)
	used_meshes = {n["mesh"] for n in doc["nodes"] if "mesh" in n}
	doc["meshes"], mesh_map = remap(doc["meshes"], used_meshes)
	for node in doc["nodes"]:
		if "mesh" in node:
			node["mesh"] = mesh_map[node["mesh"]]

	used_mats = {p["material"] for m in doc["meshes"] for p in m["primitives"] if "material" in p}
	doc["materials"], mat_map = remap(doc["materials"], used_mats)
	for m in doc["meshes"]:
		for p in m["primitives"]:
			if "material" in p:
				p["material"] = mat_map[p["material"]]

	refs = list(texture_refs(doc["materials"]))
	doc["textures"], tex_map = remap(doc.get("textures", []), {r["index"] for r in refs})
	for r in refs:
		r["index"] = tex_map[r["index"]]
	used_images = {t["source"] for t in doc["textures"] if "source" in t}
	doc["images"], img_map = remap(doc.get("images", []), used_images)
	for t in doc["textures"]:
		if "source" in t:
			t["source"] = img_map[t["source"]]

	dedupe_textures(doc)
	OUT.mkdir(parents=True, exist_ok=True)
	path = OUT / f"operator_{look}.glb"
	write_glb(path, doc, binary)
	print(f"{path.name}: meshes {[m['name'] for m in doc['meshes']]}, "
		f"{len(doc['materials'])} materials, images {[i.get('name') for i in doc['images']]}")
	return path


if __name__ == "__main__":
	trim_operator(*sys.argv[1:4])
	for m in MODELS:
		n = copy_deduped(m)
		if n:
			print(f"{m}.glb: {n} duplicate textures merged")
