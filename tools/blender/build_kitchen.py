"""Model and bake the fitted kitchen and room clutter: base units, sink unit, wall cabinets, tiled
splashback, fridge, counter clutter, rug and a row of books. Metres, +Z up and +Y front.
Run: blender --background --factory-startup --python tools/blender/build_kitchen.py -- [ids] [--no-preview]"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_decor as bd
import build_models as bm
import gunkit as gk
from asset_preview import sheet
from gunkit import K

TEX = os.path.join(bm.BUILD, "kitchen_textures")
add = bd.add

# Base units: worktop top at 0.9 m, fronts 20 mm thick with their face at y = 0.28.
FRONT_Y = 0.28
NOSE = [(-0.31, 0.86), (0.305, 0.86), (0.316, 0.864), (0.32, 0.875), (0.32, 0.886), (0.316, 0.896),
		(0.305, 0.9), (-0.31, 0.9)]


def materials():
	bd.materials()
	looks = {
		"CabinetPaint": ((0.60, 0.60, 0.56), 0.0, 0.42, "cast", 0.035),
		"Worktop": ((0.05, 0.05, 0.048), 0.0, 0.28, "cast", 0.05),
		"Plinth": ((0.07, 0.07, 0.07), 0.0, 0.55, "matte", 0.05),
		"Enamel": ((0.78, 0.78, 0.76), 0.0, 0.2, "matte", 0.02),
		"Glaze": ((0.80, 0.80, 0.77), 0.0, 0.09, "matte", 0.015),
		"Grout": ((0.40, 0.39, 0.36), 0.0, 0.85, "cast", 0.2),
		"RugField": ((0.21, 0.045, 0.036), 0.0, 0.92, "cloth", 0.45),
		"RugNavy": ((0.035, 0.05, 0.10), 0.0, 0.92, "cloth", 0.45),
		"AppleRed": ((0.33, 0.03, 0.02), 0.0, 0.33, "matte", 0.03),
		"Orange": ((0.62, 0.21, 0.02), 0.0, 0.5, "matte", 0.14),
		"Pages": ((0.70, 0.66, 0.55), 0.0, 0.8, "matte", 0.2),
		"BookRed": ((0.30, 0.04, 0.035), 0.0, 0.6, "cloth", 0.12),
		"BookBlue": ((0.04, 0.07, 0.17), 0.0, 0.6, "cloth", 0.12),
		"BookGreen": ((0.05, 0.13, 0.07), 0.0, 0.6, "cloth", 0.12),
		"BookOchre": ((0.46, 0.30, 0.10), 0.0, 0.55, "matte", 0.1),
		"BookBlack": ((0.03, 0.03, 0.03), 0.0, 0.5, "matte", 0.1),
	}
	for name, (color, metal, rough, grain, bump) in looks.items():
		wear = tuple(min(0.9, v * 1.12 + 0.015) for v in color)
		gk.look(name, color, metal, rough, wear, metal, rough * 0.85, 0.3, grain,
				grain_scale=0.56, bump=bump, dirt=0.14, rough_var=0.06, tone_var=0.1)


def bar(pulls, x, z, length, vertical=False, y=FRONT_Y):
	"""A round bar pull on two standoffs, on the front face at depth y."""
	if vertical:
		pulls.cyl(0.006, length, (x, y + 0.03, z), segs=12)
		for d in (-1, 1):
			pulls.cyl(0.0045, 0.03, (x, y + 0.015, z + d * (length / 2 - 0.02)), (90, 0, 0), segs=10)
	else:
		pulls.cyl(0.006, length, (x, y + 0.03, z), (0, 90, 0), segs=12)
		for d in (-1, 1):
			pulls.cyl(0.0045, 0.03, (x + d * (length / 2 - 0.02), y + 0.015, z), (90, 0, 0), segs=10)


def fronts(c, root, name, panels, y=FRONT_Y, look="CabinetPaint"):
	"""Shaker fronts [(x, z0, z1, w, pull)]: tall ones get a recessed centre panel; pull: 'top', 'mid' or ''."""
	slabs, cuts, pulls = K(), K(), K()
	for x, z0, z1, w, pull in panels:
		h = z1 - z0
		zc = (z0 + z1) / 2
		slabs.box((w, 0.02, h), (x, y - 0.01, zc))
		if h > 0.2:
			cuts.box((w - 0.12, 0.01, h - 0.12), (x, y + 0.002, zc))
		if pull == "top":
			bar(pulls, x, z1 - 0.032, min(0.16, w * 0.5), y=y)
		elif pull == "bottom":
			bar(pulls, x, z0 + 0.032, min(0.16, w * 0.5), y=y)
		elif pull == "mid":
			bar(pulls, x, zc, min(0.16, w * 0.5), y=y)
	obj = add(c, root, name + "Fronts", look, slabs, 0.0025)
	if cuts.bm.faces:
		gk.cut(obj, cuts)
	else:
		cuts.bm.free()
	if pulls.bm.faces:
		add(c, root, name + "Pulls", "BrushedSteel", pulls, 0.0015)
	return obj


def carcass(c, root, width, panels):
	add(c, root, "Plinth", "Plinth", K().box((width, 0.5, 0.1), (0, -0.07, 0.05)))
	add(c, root, "Carcass", "CabinetPaint", K().box((width, 0.56, 0.76), (0, -0.02, 0.48)), 0.002)
	fronts(c, root, "Base", panels)
	return add(c, root, "Worktop", "Worktop", K().slab(NOSE, width))


def kitchen_base(c, root):
	carcass(c, root, 0.6, [(0, 0.68, 0.854, 0.594, "mid"), (0, 0.104, 0.674, 0.594, "top")])


def kitchen_drawers(c, root):
	carcass(c, root, 0.6, [(0, 0.68, 0.854, 0.594, "mid"), (0, 0.392, 0.674, 0.594, "top"),
							(0, 0.104, 0.386, 0.594, "top")])


def kitchen_sink(c, root):
	top = carcass(c, root, 1.2, [(0, 0.68, 0.854, 1.194, ""), (-0.3, 0.104, 0.674, 0.594, "top"),
								(0.3, 0.104, 0.674, 0.594, "top")])
	sx = -0.15
	gk.cut(top, K().box((0.47, 0.39, 0.2), (sx, 0.0, 0.88)))
	bowl = [
		(0.70, 0.44, 0.36, 0.04, sx, 0.), (0.895, 0.46, 0.38, 0.04, sx, 0.), (0.896, 0.53, 0.45, 0.05, sx, 0.),
		(0.905, 0.53, 0.45, 0.05, sx, 0.), (0.906, 0.47, 0.39, 0.04, sx, 0.), (0.90, 0.45, 0.37, 0.04, sx, 0.),
		(0.716, 0.43, 0.35, 0.035, sx, 0.),
	]
	add(c, root, "SinkBowl", "BrushedSteel", bd.tiers(bowl))
	bd.drain(c, root, "SinkDrain", sx, 0.0, 0.717, 1.25)
	drainer = K().box((0.40, 0.43, 0.004), (0.33, 0.0, 0.902))
	for k in range(6):
		drainer.box((0.008, 0.33, 0.003), (0.21 + k * 0.048, 0.01, 0.9055))
	add(c, root, "Drainer", "BrushedSteel", drainer, 0.0015)
	tap = K().cyl(0.026, 0.012, (sx, -0.245, 0.906), segs=24)
	tap.cyl(0.016, 0.2, (sx, -0.245, 1.0), segs=20)
	tap.tube(bm.bezier([(sx, -0.245, 1.09), (sx, -0.235, 1.15), (sx, -0.17, 1.175), (sx, -0.08, 1.14),
						(sx, -0.06, 1.11)], 5), 0.011, 14)
	tap.box((0.07, 0.012, 0.012), (sx + 0.04, -0.245, 1.06), (0, -15, 0))
	add(c, root, "Mixer", "BrushedSteel", tap, 0.002)


def kitchen_wall(c, root):
	"""Wall cabinet 0.6 x 0.7 m, 0.32 m deep; base at its bottom edge."""
	add(c, root, "WallCarcass", "CabinetPaint", K().box((0.6, 0.32, 0.7), (0, -0.01, 0.35)), 0.002)
	fronts(c, root, "Wall", [(0, 0.003, 0.697, 0.594, "bottom")], y=0.17)


def backsplash(c, root):
	"""0.6 x 0.6 m of 10 cm glazed tiles on grout, 13 mm thick; tiles line up from one module to the next."""
	add(c, root, "Grout", "Grout", K().box((0.6, 0.006, 0.6), (0, -0.003, 0.3)))
	tiles = K()
	for i in range(6):
		for j in range(6):
			tiles.box((0.097, 0.007, 0.097), (-0.25 + i * 0.1, 0.0035, 0.05 + j * 0.1))
	add(c, root, "Tiles", "Glaze", tiles, 0.0028, 2)


def fridge(c, root):
	add(c, root, "FridgeBody", "Enamel", K().box((0.595, 0.6, 1.8), (0, -0.02, 0.92)), 0.01)
	feet = K()
	for x in (-0.25, 0.25):
		for y in (-0.26, 0.2):
			feet.cyl(0.018, 0.02, (x, y, 0.01), segs=12)
	vent = K()
	for k in range(3):
		vent.box((0.48, 0.01, 0.006), (0, 0.283, 0.028 + k * 0.011))
	vent.box((0.595, 0.012, 0.012), (0, 0.285, 0.7475))
	add(c, root, "FridgeFeet", "Plinth", feet)
	add(c, root, "FridgeVent", "Plinth", vent)
	doors = K()
	doors.box((0.595, 0.05, 0.68), (0, 0.305, 0.40))
	doors.box((0.595, 0.05, 1.065), (0, 0.305, 1.2875))
	add(c, root, "FridgeDoors", "Enamel", doors, 0.012, 3)
	pulls = K()
	bar(pulls, 0.25, 1.05, 0.34, True, y=0.33)
	bar(pulls, 0.25, 0.58, 0.24, True, y=0.33)
	add(c, root, "FridgePulls", "BrushedSteel", pulls, 0.0015)


def counter_clutter(c, root):
	"""Canisters, a kettle, a cutting board leaning on the splashback and a fruit bowl, about 0.85 x 0.35 m."""
	jars, lids = K(), K()
	for x, h in ((-0.36, 0.19), (-0.245, 0.155), (-0.135, 0.12)):
		jars.cyl(0.05, h, (x, -0.08, h / 2), segs=28)
		lids.cyl(0.052, 0.022, (x, -0.08, h + 0.011), segs=28)
		lids.cyl(0.012, 0.014, (x, -0.08, h + 0.028), segs=12)
	add(c, root, "Canisters", "Ceramic", jars, 0.004)
	add(c, root, "CanisterLids", "Oak", lids, 0.003)
	kettle = K().cyl(0.074, 0.19, (0.02, 0.0, 0.115), segs=32, r2=0.058)
	kettle.cyl(0.04, 0.015, (0.02, 0.0, 0.215), segs=24)
	kettle.cyl(0.014, 0.12, (0.02, 0.085, 0.16), (-55, 0, 0), segs=12, r2=0.008)
	add(c, root, "Kettle", "BrushedSteel", kettle, 0.004)
	dark = K().cyl(0.082, 0.02, (0.02, 0.0, 0.01), segs=32)
	dark.tube(bm.bezier([(0.02, -0.06, 0.2), (0.02, -0.11, 0.24), (0.02, -0.13, 0.17), (0.02, -0.08, 0.07)], 5), 0.012, 10)
	dark.cyl(0.012, 0.02, (0.02, 0.0, 0.228), segs=12)
	add(c, root, "KettleBase", "Plinth", dark, 0.003)
	board = K().box((0.3, 0.018, 0.40), (0.19, -0.115, 0.198), (12, 0, 0))
	board.cyl(0.012, 0.03, (0.19, -0.115, 0.35), (102, 0, 0), segs=12)
	add(c, root, "CuttingBoard", "Oak", board, 0.004)
	bowl = [
		(0.0, 0.11, 0.11, 0.055, 0.34, 0.03), (0.012, 0.13, 0.13, 0.065, 0.34, 0.03), (0.07, 0.25, 0.25, 0.125, 0.34, 0.03),
		(0.075, 0.256, 0.256, 0.128, 0.34, 0.03), (0.072, 0.244, 0.244, 0.122, 0.34, 0.03),
		(0.016, 0.115, 0.115, 0.057, 0.34, 0.03),
	]
	add(c, root, "FruitBowl", "ShellWhite", bd.tiers(bowl))
	apples, oranges = K(), K()
	for x, y, z in ((0.30, 0.0, 0.055), (0.375, 0.05, 0.058), (0.34, 0.035, 0.11)):
		apples.sphere(0.036, (x, y, z), 20, (1, 1, 0.9))
	for x, y, z in ((0.385, -0.02, 0.06), (0.30, 0.07, 0.062)):
		oranges.sphere(0.04, (x, y, z), 20)
	add(c, root, "Apples", "AppleRed", apples)
	add(c, root, "Oranges", "Orange", oranges)


def rug(c, root):
	L, W, T, B = 2.2, 1.5, 0.012, 0.11
	add(c, root, "RugField", "RugField", K().box((L - 2 * B, W - 2 * B, T), (0, 0, T / 2)))
	border = K()
	for s in (-1, 1):
		border.box((L, B, T), (0, s * (W / 2 - B / 2), T / 2))
		border.box((B, W - 2 * B, T), (s * (L / 2 - B / 2), 0, T / 2))
	add(c, root, "RugBorder", "NaturalLinen", border, 0.003)
	navy, t2, ins, s = K(), T + 0.0012, B + 0.07, 0.035
	for k in (-1, 1):
		navy.box((L - 2 * ins, s, t2), (0, k * (W / 2 - ins - s / 2), t2 / 2))
		navy.box((s, W - 2 * ins, t2), (k * (L / 2 - ins - s / 2), 0, t2 / 2))
		for m in (-1, 1):
			navy.box((0.12, 0.12, t2), (k * (L / 2 - ins - 0.16), m * (W / 2 - ins - 0.16), t2 / 2), (0, 0, 45))
	navy.box((0.46, 0.46, t2), (0, 0, t2 / 2), (0, 0, 45))
	add(c, root, "RugPattern", "RugNavy", navy)
	add(c, root, "RugHeart", "RugField", K().box((0.26, 0.26, t2 + 0.001), (0, 0, (t2 + 0.001) / 2), (0, 0, 45)))
	fringe = K()
	for e in (-1, 1):
		for k in range(56):
			fringe.box((0.06, 0.005, 0.003), (e * (L / 2 + 0.03), -W / 2 + 0.04 + k * (W - 0.08) / 55, 0.0015))
	add(c, root, "RugFringe", "NaturalLinen", fringe)


def books(c, root):
	"""A row of standing books, spines on the front (+Y) edge, then a small flat stack."""
	rng = random.Random(11)
	colors = ["BookRed", "BookBlue", "BookGreen", "BookOchre", "BookBlack"]
	covers = {k: K() for k in colors}
	pages, bands = K(), K()
	x = 0.0
	for _ in range(13):
		w, h, d = rng.uniform(0.022, 0.048), rng.uniform(0.2, 0.29), rng.uniform(0.15, 0.21)
		m = covers[rng.choice(colors)]
		cx = x + w / 2
		m.box((w, 0.004, h), (cx, -0.002, h / 2))
		for sx in (-1, 1):
			m.box((0.003, d, h), (cx + sx * (w / 2 - 0.0015), -d / 2, h / 2))
		pages.box((w - 0.006, d - 0.006, h - 0.008), (cx, -d / 2 - 0.001, h / 2))
		if rng.random() < 0.6:
			bands.box((w + 0.0006, 0.0046, 0.007), (cx, -0.0019, h * 0.86))
			bands.box((w + 0.0006, 0.0046, 0.004), (cx, -0.0019, h * 0.12))
		x += w + rng.uniform(0.0, 0.003)
	z = 0.0
	for k in range(3):
		t, L, d = rng.uniform(0.025, 0.04), 0.26 - k * 0.02, 0.19 - k * 0.01
		cx = x + 0.03 + L / 2
		m = covers[colors[(k + 2) % len(colors)]]
		m.box((L, d, 0.003), (cx, -d / 2, z + 0.0015))
		m.box((L, d, 0.003), (cx, -d / 2, z + t - 0.0015))
		m.box((L, 0.004, t), (cx, -0.002, z + t / 2))
		pages.box((L - 0.008, d - 0.006, t - 0.006), (cx, -d / 2 - 0.001, z + t / 2))
		z += t
	for look, mesh in covers.items():
		if mesh.bm.faces:
			add(c, root, "Covers" + look, look, mesh, 0.0012)
		else:
			mesh.bm.free()
	add(c, root, "Pages", "Pages", pages)
	add(c, root, "SpineBands", "BrushedBrass", bands)


MODELS = {
	"kitchen_base": kitchen_base, "kitchen_drawers": kitchen_drawers, "kitchen_sink": kitchen_sink,
	"kitchen_wall": kitchen_wall, "backsplash": backsplash, "fridge": fridge,
	"counter_clutter": counter_clutter, "rug": rug, "books": books,
}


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
		_, size, low = bm.stats(c)
		offset = low + Vector((size.x / 2, size.y / 2, 0))
		for obj in c.objects:
			if obj.type == "MESH":
				obj.location -= offset
		bpy.context.view_layer.update()
		gk.bake_gun(c, root, 1024, TEX, preserve_objects=True, samples=22)
		bpy.context.view_layer.update()
		bm.export(c)
		tris, size, low = bm.stats(c)
		built.append((c, root, size, low))
		print(f"KITCHEN {name} {tris} tris  {size.x:.3f} x {size.y:.3f} x {size.z:.3f} m  offset {offset.x:.4f} {offset.y:.4f}", flush=True)
	bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bm.BUILD, "breche_kitchen.blend"))
	if built and "--no-preview" not in argv:
		sheet(built, "breche_kitchen", columns=5)


if __name__ == "__main__":
	main()
