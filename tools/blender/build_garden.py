"""Model and bake garden greenery: two deciduous trees, a hedge module and a bush. Foliage is made of
noise-displaced clumps (no alpha cards). Metres, +Z up and +Y front.
Run: blender --background --factory-startup --python tools/blender/build_garden.py -- [ids] [--no-preview]"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_decor as bd
import build_models as bm
import gunkit as gk
from asset_preview import sheet
from gunkit import K

TEX = os.path.join(bm.BUILD, "garden_textures")
add = bd.add


def materials():
	looks = {
		"Leaves": ((0.045, 0.10, 0.028), 0.0, 0.78, "cloth", 0.7),
		"LeavesLight": ((0.075, 0.14, 0.035), 0.0, 0.74, "cloth", 0.7),
		"HedgeLeaves": ((0.035, 0.085, 0.03), 0.0, 0.8, "cloth", 0.8),
		"Bark": ((0.085, 0.068, 0.052), 0.0, 0.88, "wood", 0.6),
	}
	for name, (color, metal, rough, grain, bump) in looks.items():
		wear = tuple(min(0.9, v * 1.35 + 0.01) for v in color)
		gk.look(name, color, metal, rough, wear, metal, rough, 0.35, grain,
				grain_scale=1.6, bump=bump, dirt=0.3, rough_var=0.08, tone_var=0.3)


def clump(mesh, center, r, seed, squash=0.85, rough=0.32, floor=None):
	"""A displaced sphere: big lumps plus small leafy bumps, flattened at `floor` if given."""
	before = len(mesh.bm.verts)
	mesh.sphere(r, center, 24, (1, 1, squash))
	mesh.bm.verts.ensure_lookup_table()
	c = Vector(center)
	off = Vector((seed * 7.1, seed * 3.3, seed * 1.7))
	for v in mesh.bm.verts[before:]:
		d = v.co - c
		n = d.normalized()
		big = noise.noise(n * 1.6 + off)
		small = noise.noise(v.co * 4.5 + off)
		leafy = noise.noise(v.co * 11.0 - off)
		v.co = c + d * (1.0 + rough * big + 0.2 * small + 0.07 * leafy)
		if floor is not None and v.co.z < floor:
			v.co.z = floor


def leaves(c, root, name, look, mesh):
	"""Foliage shaded fully smooth: the baked normal map carries the leafy detail."""
	return gk.part(mesh, name, look, c, root, 0.0, 1, True, 180.0)


def tree(c, root, seed, height):
	rng = random.Random(seed)
	bark = K()
	trunk_top = Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), height * 0.45))
	pts = bm.bezier([(0, 0, 0), (0.05, -0.04, height * 0.2), trunk_top.to_tuple()], 5)
	# Tapered trunk: overlapping tube sections, wider at the root flare.
	for i in range(len(pts) - 1):
		t = i / (len(pts) - 1)
		bark.tube([pts[i], pts[i + 1]], 0.27 * (1.0 - 0.4 * t) + (0.09 if i == 0 else 0.0), 12)
	tips = []
	for k in range(5):
		a = k / 5 * math.tau + rng.uniform(-0.4, 0.4)
		reach = rng.uniform(1.4, 2.2)
		rise = rng.uniform(1.6, 2.6)
		tip = trunk_top + Vector((math.cos(a) * reach, math.sin(a) * reach, rise))
		mid = trunk_top.lerp(tip, 0.5) + Vector((0, 0, 0.35))
		path = bm.bezier([trunk_top.to_tuple(), mid.to_tuple(), tip.to_tuple()], 4)
		for i in range(len(path) - 1):
			bark.tube([path[i], path[i + 1]], 0.13 * (1.0 - 0.55 * i / (len(path) - 1)), 8)
		tips.append(tip)
	add(c, root, "Bark", "Bark", bark, 0.0, 1)
	dark, light = K(), K()
	crown = trunk_top + Vector((0, 0, 2.6))
	for k in range(34):
		if k < len(tips):
			p = tips[k] + Vector((0, 0, 0.3))
		else:
			u, v = rng.uniform(0, math.tau), rng.uniform(-0.3, 1.0)
			rad = rng.uniform(1.2, 2.4) * math.sqrt(max(0.05, 1.0 - v * v * 0.6))
			p = crown + Vector((math.cos(u) * rad, math.sin(u) * rad, v * 1.7))
		mesh = light if (p.z > crown.z + 0.6 and rng.random() < 0.7) else dark
		clump(mesh, p.to_tuple(), rng.uniform(0.7, 1.1), seed * 31 + k)
	leaves(c, root, "Foliage", "Leaves", dark)
	leaves(c, root, "FoliageTop", "LeavesLight", light)


def tree_a(c, root):
	tree(c, root, 3, 7.0)


def tree_b(c, root):
	tree(c, root, 8, 6.0)


def hedge(c, root):
	"""A 2 m hedge module, 0.8 m deep and 1.9 m tall: lumpy rows of clumps, flat bottom, tileable ends."""
	rng = random.Random(5)
	mesh = K()
	k = 0
	for z, r in ((0.4, 0.42), (0.85, 0.44), (1.3, 0.44), (1.62, 0.36)):
		for i in range(7):
			x = -0.9 + i * 0.3 + rng.uniform(-0.06, 0.06)
			clump(mesh, (x, rng.uniform(-0.06, 0.06), z + rng.uniform(-0.06, 0.06)), r, 50 + k, 0.95, 0.18, 0.0)
			k += 1
	leaves(c, root, "Hedge", "HedgeLeaves", mesh)


def bush(c, root):
	rng = random.Random(9)
	mesh = K()
	for k in range(7):
		a = k / 7 * math.tau
		rad = 0.0 if k == 0 else 0.3
		clump(mesh, (math.cos(a) * rad, math.sin(a) * rad, 0.38 + (0.12 if k == 0 else 0.0)),
			  rng.uniform(0.3, 0.42), 90 + k, 0.85, 0.3, 0.0)
	leaves(c, root, "Bush", "Leaves", mesh)


MODELS = {"tree_a": tree_a, "tree_b": tree_b, "hedge": hedge, "bush": bush}


def main():
	argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	want = {a for a in argv if not a.startswith("--")}
	os.makedirs(TEX, exist_ok=True)
	os.makedirs(bm.OUT, exist_ok=True)
	scene = bpy.context.scene
	for obj in list(bpy.data.objects):
		bpy.data.objects.remove(obj, do_unlink=True)
	materials()
	built = []
	for name, build in MODELS.items():
		if want and name not in want:
			continue
		c = bpy.data.collections.new(name)
		scene.collection.children.link(c)
		root = bpy.data.objects.new(name + "_root", None)
		c.objects.link(root)
		build(c, root)
		bpy.context.view_layer.update()
		gk.bake_gun(c, root, 1024, TEX, preserve_objects=True, samples=16)
		bpy.context.view_layer.update()
		bm.export(c)
		tris, size, low = bm.stats(c)
		built.append((c, root, size, low))
		print(f"GARDEN {name} {tris} tris  {size.x:.3f} x {size.y:.3f} x {size.z:.3f} m  low {low.x:.2f} {low.y:.2f} {low.z:.2f}", flush=True)
	bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bm.BUILD, "breche_garden.blend"))
	if built and "--no-preview" not in argv:
		sheet(built, "breche_garden", columns=4)


if __name__ == "__main__":
	main()
