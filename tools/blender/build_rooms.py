"""Model and bake more room furniture: wardrobe, bathroom mirror with shelf, towel rail with towel,
office chair, monitor with keyboard and mouse, floor lamp. Metres, +Z up and +Y front.
Run: blender --background --factory-startup --python tools/blender/build_rooms.py -- [ids] [--no-preview]"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_decor as bd
import build_kitchen as bk
import build_models as bm
import gunkit as gk
from asset_preview import sheet
from gunkit import K

TEX = os.path.join(bm.BUILD, "rooms_textures")
add = bd.add


def materials():
	bk.materials()
	looks = {
		"Mirror": ((0.62, 0.64, 0.64), 1.0, 0.04, "matte", 0.0),
		"Towel": ((0.55, 0.60, 0.62), 0.0, 0.95, "cloth", 0.9),
		"ChairFabric": ((0.045, 0.045, 0.05), 0.0, 0.9, "cloth", 0.5),
		"PlasticBlack": ((0.03, 0.03, 0.032), 0.0, 0.42, "matte", 0.03),
		"Screen": ((0.008, 0.009, 0.011), 0.0, 0.12, "matte", 0.0),
		"KeyGrey": ((0.2, 0.2, 0.21), 0.0, 0.5, "matte", 0.03),
	}
	for name, (color, metal, rough, grain, bump) in looks.items():
		wear = tuple(min(0.9, v * 1.12 + 0.015) for v in color)
		gk.look(name, color, metal, rough, wear, metal, rough * 0.9, 0.2, grain,
				grain_scale=0.8, bump=bump, dirt=0.12, rough_var=0.05, tone_var=0.08)


def wardrobe(c, root):
	"""1.0 x 0.58 x 2.0 m, two doors over a long drawer."""
	add(c, root, "Plinth", "OakDark", K().box((0.96, 0.5, 0.08), (0, -0.04, 0.04)))
	add(c, root, "Carcass", "Oak", K().box((1.0, 0.56, 1.9), (0, -0.01, 1.03)), 0.004)
	add(c, root, "Cornice", "Oak", K().box((1.04, 0.6, 0.04), (0, -0.01, 2.0)), 0.006)
	front = 0.29
	bk.fronts(c, root, "Wardrobe", [(0, 0.085, 0.36, 0.994, "mid"), (-0.249, 0.366, 1.974, 0.494, ""),
									(0.249, 0.366, 1.974, 0.494, "")], y=front, look="Oak")
	pulls = K()
	for x in (-0.04, 0.04):
		bk.bar(pulls, x, 1.1, 0.3, True, y=front)
	add(c, root, "DoorPulls", "BrushedSteel", pulls, 0.0015)


def mirror(c, root):
	"""A framed mirror over a narrow glass-and-steel shelf; base at the shelf bottom."""
	add(c, root, "Shelf", "ShellWhite", K().box((0.6, 0.12, 0.016), (0, 0.06, 0.008)), 0.004)
	brackets = K()
	for x in (-0.24, 0.24):
		brackets.box((0.012, 0.1, 0.03), (x, 0.05, -0.01))
	add(c, root, "Brackets", "BrushedSteel", brackets, 0.002)
	cup = K().cyl(0.032, 0.09, (0.18, 0.07, 0.061), segs=24, r2=0.036)
	add(c, root, "Cup", "Ceramic", cup, 0.003)
	brush = K().cyl(0.005, 0.17, (0.185, 0.07, 0.12), (8, 0, 0), segs=8)
	add(c, root, "Brush", "BlueLinen", brush)
	add(c, root, "Frame", "WhitePaint", K().box((0.62, 0.025, 0.82), (0, 0.0125, 0.5)), 0.006)
	add(c, root, "Glass", "Mirror", K().box((0.56, 0.004, 0.76), (0, 0.026, 0.5)))


def towel_rail(c, root):
	"""A steel bar on two brackets with a towel folded over it; base at the towel's lower edge."""
	rail = K().cyl(0.009, 0.62, (0, 0.06, 0.5), (0, 90, 0), segs=14)
	for x in (-0.3, 0.3):
		rail.cyl(0.008, 0.06, (x, 0.03, 0.5), (90, 0, 0), segs=12)
		rail.cyl(0.022, 0.008, (x, 0.004, 0.5), (90, 0, 0), segs=20)
	add(c, root, "Rail", "BrushedSteel", rail, 0.002)
	towel = K()
	towel.box((0.5, 0.012, 0.48), (0, 0.078, 0.255))
	towel.box((0.5, 0.012, 0.34), (0, 0.043, 0.325))
	towel.cyl(0.02, 0.5, (0, 0.06, 0.508), (0, 90, 0), segs=16)
	add(c, root, "Towel", "Towel", towel, 0.005)


def office_chair(c, root):
	base, wheels = K(), K()
	for k in range(5):
		a = k / 5 * math.tau
		tip = (math.cos(a) * 0.3, math.sin(a) * 0.3, 0.07)
		base.tube([(0, 0, 0.1), tip], 0.016, 8)
		wheels.cyl(0.025, 0.022, (tip[0], tip[1], 0.03), (0, 90, math.degrees(a)), segs=14)
	base.cyl(0.03, 0.08, (0, 0, 0.1), segs=16)
	add(c, root, "Base", "PlasticBlack", base, 0.003)
	add(c, root, "Wheels", "InnerDark", wheels, 0.002)
	add(c, root, "Column", "BrushedSteel", K().cyl(0.022, 0.32, (0, 0, 0.28), segs=16), 0.002)
	add(c, root, "Seat", "ChairFabric", K().box((0.5, 0.48, 0.08), (0, 0.0, 0.47)), 0.03, 3)
	spine = K().box((0.06, 0.04, 0.32), (0, -0.25, 0.6))
	for x in (-0.24, 0.24):
		spine.box((0.03, 0.03, 0.18), (x, -0.02, 0.6))
	add(c, root, "Frame", "PlasticBlack", spine, 0.006)
	add(c, root, "Back", "ChairFabric", K().box((0.46, 0.07, 0.56), (0, -0.27, 0.88), (8, 0, 0)), 0.03, 3)
	pads = K()
	for x in (-0.24, 0.24):
		pads.box((0.06, 0.24, 0.03), (x, -0.02, 0.705))
	add(c, root, "Arms", "PlasticBlack", pads, 0.01)


def monitor(c, root):
	"""Screen on a stand, keyboard and mouse in front of it."""
	body = K().box((0.22, 0.18, 0.012), (0, -0.06, 0.006))
	body.box((0.045, 0.03, 0.26), (0, -0.1, 0.14))
	body.box((0.56, 0.035, 0.34), (0, -0.07, 0.4))
	body.box((0.44, 0.14, 0.018), (0, 0.17, 0.009))
	body.sphere(0.03, (0.3, 0.17, 0.012), 16, (0.65, 1.0, 0.45))
	add(c, root, "Body", "PlasticBlack", body, 0.004)
	add(c, root, "Screen", "Screen", K().box((0.535, 0.002, 0.305), (0, -0.0515, 0.405)))
	keys = K()
	for row in range(5):
		for col in range(15):
			keys.box((0.019, 0.019, 0.007), (-0.196 + col * 0.028, 0.115 + row * 0.026, 0.021))
	add(c, root, "Keys", "KeyGrey", keys, 0.0015)


def floor_lamp(c, root):
	stand = K().cyl(0.14, 0.025, (0, 0, 0.0125), segs=32)
	stand.cyl(0.012, 1.48, (0, 0, 0.765), segs=12)
	add(c, root, "Stand", "BrushedBrass", stand, 0.003)
	add(c, root, "Shade", "NaturalLinen", K().cyl(0.21, 0.27, (0, 0, 1.56), segs=36, r2=0.15), 0.004)
	add(c, root, "Bulb", "BulbWarm", K().sphere(0.03, (0, 0, 1.47), 12))


MODELS = {
	"wardrobe": wardrobe, "mirror": mirror, "towel_rail": towel_rail, "office_chair": office_chair,
	"monitor": monitor, "floor_lamp": floor_lamp,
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
		print(f"ROOMS {name} {tris} tris  {size.x:.3f} x {size.y:.3f} x {size.z:.3f} m  offset {offset.x:.4f} {offset.y:.4f} {offset.z:.4f}", flush=True)
	bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bm.BUILD, "breche_rooms.blend"))
	if built and "--no-preview" not in argv:
		sheet(built, "breche_rooms", columns=6)


if __name__ == "__main__":
	main()
