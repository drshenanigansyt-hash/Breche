"""Model and bake Brèche's household props. Metres, +Z up and +Y front."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm
import gunkit as gk
from asset_preview import sheet
from gunkit import K, oval, rrect

TEX = os.path.join(bm.BUILD, "decor_textures")


def materials():
	looks = {
		"Ceramic": ((0.75, 0.73, 0.67), 0.0, 0.25, "matte", 0.05),
		"Stone": ((0.42, 0.45, 0.41), 0.0, 0.40, "cast", 0.16),
		"Oak": ((0.28, 0.147, 0.067), 0.0, 0.44, "wood", 0.15),
		"OakDark": ((0.12, 0.051, 0.019), 0.0, 0.54, "wood", 0.15),
		"WhitePaint": ((0.65, 0.64, 0.57), 0.0, 0.48, "cast", 0.09),
		"ShellWhite": ((0.72, 0.74, 0.71), 0.0, 0.41, "matte", 0.06),
		"SeatPlastic": ((0.7, 0.72, 0.69), 0.0, 0.33, "matte", 0.055),
		"BrushedSteel": ((0.48, 0.50, 0.51), 0.96, 0.28, "brushed", 0.07),
		"BrushedBrass": ((0.41, 0.255, 0.093), 0.82, 0.37, "brushed", 0.07),
		"InnerDark": ((0.028, 0.026, 0.023), 0.0, 0.7, "matte", 0.12),
		"BlueLinen": ((0.103, 0.180, 0.19), 0.0, 0.83, "cloth", 0.29),
		"NaturalLinen": ((0.57, 0.46, 0.31), 0.0, 0.85, "cloth", 0.32),
		"MatBoard": ((0.69, 0.63, 0.49), 0.0, 0.84, "matte", 0.13),
	}
	for name, (color, metal, rough, grain, bump) in looks.items():
		wear = tuple(min(0.9, v * 1.15 + 0.018) for v in color)
		gk.look(name, color, metal, rough, wear, metal, rough * 0.81, 0.40, grain,
				grain_scale=0.56, bump=bump, dirt=0.16, rough_var=0.077, tone_var=0.14)
	gk.look("CeramicWater", (0.25, 0.34, 0.35), rough=0.17, bake=False)
	gk.look("Emit", (0.89, 0.83, 0.68), rough=0.37, emit=(1.0, 0.88, 0.68), strength=2.2, bake=False)
	gk.look("BulbWarm", (0.9, 0.78, 0.57), rough=0.36, emit=(1.0, 0.62, 0.29), strength=2.5, bake=False)


def add(c, root, name, look, mesh, bevel=0.0, segs=2, smooth=True):
	return gk.part(mesh, name, look, c, root, bevel, segs, smooth)


def tiers(dimensions, roundness=1.0, resolution=48):
	"""XY sections at each height, including interior sections when a rim turns in."""
	rings = []
	for z, width, depth, radius, cx, cy in dimensions:
		if roundness == 1.0:
			profile = rrect(width, depth, radius, 10, cx, cy)
		else:
			profile = oval(width, depth, resolution, cx, cy, roundness)
		rings.append([(x, y, z) for x, y in profile])
	return K().loft(rings)


def drain(c, root, name, x, y, z, scale):
	ring = K().ring([(0.0, 0.013), (0.0, 0.029), (0.003, 0.027), (0.003, 0.013)],
					loc=(x, y, z), rot=(90, 0, 0), segs=32)
	add(c, root, name + "Ring", "BrushedSteel", ring)
	add(c, root, name + "Well", "InnerDark", K().cyl(0.0128, 0.002, (x, y, z - 0.001), segs=24))
	add(c, root, name + "Cap", "BrushedSteel", K().cyl(0.0095, 0.004, (x, y, z + 0.001), segs=24))
	for obj in (c.objects[name + s] for s in ("Ring", "Well", "Cap")):
		for v in obj.data.vertices:
			v.co.x = x + (v.co.x - x) * scale
			v.co.y = y + (v.co.y - y) * scale


def bathtub(c, root):
	profile = [
		(0.0, 1.90, 0.70, .29, 0., 0.), (.042, 2.024, .79, .29, 0., 0.),
		(.21, 2.128, .84, .28, 0., 0.), (.54, 2.184, .884, .285, 0., 0.),
		(.587, 2.20, .90, .28, 0., 0.), (.60, 2.179, .88, .27, 0., 0.),
		(.599, 2.068, .765, .23, 0., 0.), (.575, 2.03, .732, .235, 0., 0.),
		(.40, 1.91, .654, .245, .039, 0.), (.23, 1.76, .525, .218, .075, 0.),
		(.167, 1.65, .465, .202, .095, 0.), (.157, 1.58, .427, .19, .095, 0.),
	]
	add(c, root, "TubBody", "Ceramic", tiers(profile))
	drain(c, root, "TubDrain", .70, 0., .158, 1.0)
	add(c, root, "TubOverflow", "BrushedSteel", K().cyl(.034, .009, (.998, 0, .468), (0, 75, 0), segs=28), .0015)
	add(c, root, "TubOverflowSlot", "InnerDark", K().box((.007, .034, .005), (1.004, 0, .467), (0, -15, 0)), .001)


def sink_vanity(c, root):
	add(c, root, "VanityPlinth", "OakDark", K().box((.875, .48, .105), (0, -.031, .0525)), .007)
	cabinet = add(c, root, "VanityCabinet", "Oak", K().box((.973, .557, .689), (0, -.015, .43)), .009)
	gk.cut(cabinet, K().box((.568, .388, .145), (0, .04, .731)))
	panels, pulls = K(), K()
	for x in (-.241, .241):
		panels.box((.47, .029, .58), (x, .274, .43))
		pulls.box((.142, .013, .013), (x, .296, .656))
		for d in (-.054, .054):
			pulls.cyl(.006, .012, (x + d, .291, .656), (90, 0, 0), segs=12)
	add(c, root, "VanityDoors", "Oak", panels, .005)
	add(c, root, "VanityPulls", "BrushedBrass", pulls, .0016)
	profile = [
		(.758, .992, .589, .032, 0., 0.), (.768, 1.0, .60, .029, 0., 0.),
		(.805, 1.0, .60, .029, 0., 0.), (.816, .987, .587, .028, 0., 0.),
		(.815, .542, .356, .10, 0., .043), (.802, .525, .34, .10, 0., .042),
		(.728, .445, .29, .113, 0., .036), (.683, .313, .19, .084, 0., .022),
		(.674, .262, .152, .070, 0., .022),
	]
	add(c, root, "VanityStoneTop", "Stone", tiers(profile))
	drain(c, root, "VanityDrain", 0., .014, .6745, .76)
	tap = K().cyl(.029, .012, (0, -.19, .822), segs=28)
	tap.cyl(.019, .064, (0, -.19, .853), segs=28)
	tap.tube(bm.bezier([(0, -.191, .87), (0, -.174, .882), (0, -.123, .88), (0, -.09, .864)], 4), .012, 16)
	add(c, root, "VanityMixer", "BrushedSteel", tap, .0018)
	add(c, root, "VanityLever", "BrushedSteel", K().box((.038, .072, .008), (0, -.19, .896)), .003)


def toilet(c, root):
	profile = [
		(0., .257, .340, 0, 0., .033), (.026, .285, .370, 0, 0., .024),
		(.147, .252, .315, 0, 0., .017), (.223, .273, .337, 0, 0., .028),
		(.304, .347, .467, 0, 0., .069), (.402, .388, .515, 0, 0., .081),
		(.420, .389, .509, 0, 0., .081), (.422, .299, .406, 0, 0., .084),
		(.387, .278, .386, 0, 0., .081), (.278, .191, .253, 0, 0., .041),
		(.235, .156, .193, 0, 0., .022),
	]
	add(c, root, "ToiletBowl", "Ceramic", tiers(profile, 2.35))
	water = K().plate(oval(.175, .226, 36, cy=.03, sq=2.1), .247, .249)
	add(c, root, "ToiletWater", "CeramicWater", water)
	add(c, root, "ToiletCistern", "Ceramic", tiers([
		(.308, .305, .139, .04, 0., -.160), (.36, .362, .165, .042, 0., -.172),
		(.714, .390, .189, .046, 0., -.184), (.743, .402, .193, .045, 0., -.184),
	]))
	add(c, root, "ToiletCisternLid", "Ceramic", K().plate(rrect(.408, .20, .045, 10, cy=-.184), .732, .762), .005)
	add(c, root, "ToiletFlushButton", "BrushedSteel", K().cyl(.024, .006, (0, -.175, .7635), segs=28), .0015)
	add(c, root, "ToiletFlushSplit", "InnerDark", K().box((.0018, .036, .001), (0, -.175, .767)), .0003)
	seat_specs = [
		(.426, .38, .50), (.439, .382, .503), (.453, .371, .493),
		(.452, .295, .394), (.431, .287, .387), (.426, .38, .50),
	]
	seat = K().loft([[(x, y, z) for x, y in oval(w, d, 48, cy=.082, sq=2.32)] for z, w, d in seat_specs], cap=False)
	add(c, root, "ToiletSeat", "SeatPlastic", seat)
	hinges = K()
	for x in (-.105, .105):
		hinges.cyl(.015, .035, (x, -.133, .44), (0, 90, 0), segs=16)
	add(c, root, "ToiletHinges", "BrushedSteel", hinges, .0017)


def ceiling_light(c, root):
	frame = K().loft([[(x, y, z) for x, y in rrect(w, w, r, 12)] for z, w, r in (
		(.011, .558, .047), (.010, .58, .049), (.019, .6, .05), (.045, .6, .05),
		(.050, .585, .046), (.05, .535, .032), (.014, .535, .032), (.011, .558, .047),
	)], cap=False)
	add(c, root, "CeilingHousing", "WhitePaint", frame)
	add(c, root, "CeilingBackplate", "WhitePaint", K().plate(rrect(.563, .563, .039, 10), .042, .049), .001)
	add(c, root, "CeilingDiffuser", "Emit", K().plate(rrect(.551, .551, .046, 12), 0., .016), .004)
	fasten = K()
	for x in (-.265, .265):
		for y in (-.214, .214):
			fasten.cyl(.006, .003, (x, y, .046), segs=12)
	add(c, root, "CeilingFasteners", "BrushedSteel", fasten, .0008)


def radiator(c, root):
	add(c, root, "RadiatorBack", "WhitePaint", K().box((1.05, .036, .509), (0, -.045, .311)), .008)
	fins = K()
	for i in range(16):
		x = -.478 + i * .0637
		fins.box((.059, .081, .492), (x, .009, .307))
	add(c, root, "RadiatorFins", "WhitePaint", fins, .011)
	vents = K()
	for i in range(15):
		vents.box((.016, .060, .005), (-.443 + i * .0637, -.005, .546))
	add(c, root, "RadiatorVentShadows", "InnerDark", vents, .0007, 1)
	pipe = K().tube(bm.bezier([(.470, -.015, .09), (.524, -.013, .09), (.555, -.011, .067), (.555, -.011, .0)], 4), .0125, 12)
	pipe.cyl(.017, .045, (.536, -.014, .486), (0, 90, 0), segs=16)
	add(c, root, "RadiatorPipe", "BrushedSteel", pipe)
	knob = K().cyl(.025, .049, (.571, -.014, .486), (0, 90, 0), segs=24)
	for i in range(10):
		a = i / 10 * math.tau
		knob.box((.042, .004, .003), (.571, -.014 + .0249 * math.cos(a), .486 + .0249 * math.sin(a)),
				 (math.degrees(a), 0, 0))
	add(c, root, "RadiatorThermostat", "ShellWhite", knob, .0016, 1)


def wall_outlet(c, root):
	add(c, root, "OutletBacking", "InnerDark", K().box((.155, .010, .083), (0, -.009, .044)), .003)
	plate = add(c, root, "OutletFaceplate", "ShellWhite", K().box((.160, .022, .086), (0, .002, .044)), .009)
	cutters = K()
	for x in (-.038, .038):
		cutters.cyl(.027, .027, (x, .010, .044), (90, 0, 0), segs=32)
	gk.cut(plate, cutters)
	recesses, holes, contacts = K(), K(), K()
	for x in (-.038, .038):
		recesses.cyl(.0268, .005, (x, -.005, .044), (90, 0, 0), segs=32)
		for dx in (-.009, .009):
			holes.cyl(.0043, .003, (x + dx, -.0015, .043), (90, 0, 0), segs=12)
		for z in (.023, .065):
			contacts.box((.008, .004, .003), (x, .0025, z))
	add(c, root, "OutletRecesses", "ShellWhite", recesses, .001)
	add(c, root, "OutletSocketHoles", "InnerDark", holes)
	add(c, root, "OutletContacts", "BrushedBrass", contacts, .0005)


def wall_switch(c, root):
	back = K().box((.086, .011, .086), (0, -.009, .043))
	add(c, root, "SwitchBacking", "InnerDark", back, .006)
	frame = add(c, root, "SwitchFaceplate", "ShellWhite", K().box((.09, .021, .090), (0, .002, .045)), .007, 4)
	gk.cut(frame, K().box((.058, .026, .066), (0, .012, .045)))
	add(c, root, "SwitchRecess", "InnerDark", K().box((.057, .005, .065), (0, -.005, .045)), .0017)
	add(c, root, "SwitchRocker", "ShellWhite", K().box((.051, .012, .059), (0, .012, .045), (-7.0, 0, 0)), .003, 4)
	add(c, root, "SwitchLocator", "BrushedBrass", K().box((.013, .0017, .0018), (0, .021, .06)), .0004)


def landscape():
	"""An original small print from a deterministic set of painted ridgelines."""
	size = 1024
	y, x = np.mgrid[0:1:complex(size), 0:1:complex(size)]
	colors = [(0.51, 0.68, 0.70), (0.82, 0.76, 0.62), (0.89, 0.73, 0.48)]
	pixels = np.stack([np.interp(y, [0.0, 0.48, 1.0], [c[i] for c in colors]) for i in range(3)], axis=-1)
	sun = (x - .68) ** 2 + (y - .70) ** 2 < .107 ** 2
	pixels[sun] = (.94, .72, .43)
	for h, a, phase, color in (
		(.54, .12, 0.1, (.40, .49, .49)), (.43, .105, 2.4, (.29, .40, .42)),
		(.34, .09, 4.3, (.18, .32, .34)), (.225, .047, 5.8, (.14, .26, .24)),
		(.13, .065, 6.7, (.26, .31, .23)),
	):
		line = h + a * (.63 * np.sin(x * 12 + phase) + .25 * np.sin(x * 25 + phase * .5)
						+ .15 * np.sin(x * 55 + phase))
		pixels[y < line] = color
	grain = np.random.default_rng(411).normal(0, .022, (size, size, 1))
	rgba = np.concatenate(((pixels + grain).clip(0, 1), np.ones((size, size, 1))), axis=-1)
	img = bpy.data.images.new("RidgesPrint", size, size, alpha=False)
	img.pixels.foreach_set(rgba.astype(np.float32).ravel())
	img.filepath_raw = os.path.join(TEX, "ridges_print.png")
	img.file_format = "PNG"
	img.save()
	img.pack()
	mat = bm.gmat("RidgesPrint", (.52, .57, .50), rough=.83)
	tree = mat.node_tree
	texture = tree.nodes.new("ShaderNodeTexImage")
	texture.image = img
	tree.links.new(texture.outputs["Color"], next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
	return mat


def picture_frame(c, root):
	profiles = [
		(-.019, .604, .448, .009), (.014, .604, .448, .009), (.022, .596, .438, .006),
		(.024, .566, .411, .006), (.019, .552, .399, .005), (.018, .529, .371, .005),
		(-.016, .529, .371, .005), (-.019, .604, .448, .009),
	]
	frame = K().loft([[(x, y, z) for x, z in rrect(w, h, r, 8, cy=.224)] for y, w, h, r in profiles], cap=False)
	add(c, root, "FrameMoulding", "OakDark", frame)
	add(c, root, "FrameBacking", "InnerDark", K().box((.565, .008, .412), (0, -.017, .224)), .002)
	mat = add(c, root, "FrameMatboard", "MatBoard", K().box((.552, .004, .400), (0, .010, .224)), .003)
	gk.cut(mat, K().box((.410, .012, .270), (0, .010, .224)))
	mesh = bpy.data.meshes.new("FramePrint")
	mesh.from_pydata([(-.215, .0072, .084), (.215, .0072, .084), (.215, .0072, .364), (-.215, .0072, .364)], [], [(3, 2, 1, 0)])
	uv = mesh.uv_layers.new(name="UVMap")
	for loop, coord in zip(uv.uv, ((0, 1), (1, 1), (1, 0), (0, 0))):
		loop.vector = coord
	mesh.materials.append(landscape())
	print_obj = bpy.data.objects.new("FramePrint", mesh)
	c.objects.link(print_obj)
	print_obj.parent = root


def curtains(c, root):
	rod = K().cyl(.015, 1.56, (0, -.018, 1.581), (0, 90, 0), segs=20)
	for x in (-.80, .80):
		rod.cyl(.026, .047, (x, -.018, 1.581), (0, 90, 0), segs=20, r2=.019)
	add(c, root, "CurtainPole", "BrushedBrass", rod, .003)
	eyelets = K()
	for side in (-1, 1):
		rings = []
		for zi in range(21):
			v = zi / 20
			ring = []
			for xi in range(57):
				u = xi / 56
				wave = math.tau * (u * 5 + v * .10 * math.sin(u * math.pi) + side * .04)
				len_x = (0.332 + u * .43) - math.sin(v * math.pi) * (1 - u) * .043
				y = (.039 + .022 * (1 - v)) * math.sin(wave) + .006 * math.sin(wave * 2.0)
				z = v * 1.552 + .006 * math.cos(wave) * (1.0 - v)
				ring.append((side * len_x, y, z))
			rings.append(ring)
		add(c, root, "CurtainLeft" if side < 0 else "CurtainRight", "BlueLinen", K().loft(rings, cap=False, closed=False))
		for i in range(6):
			eyelets.torus(.020, .0035, (side * (.332 + i * .086), -.018, 1.579), (0, 90, 0), 16, 5)
	add(c, root, "CurtainRings", "BrushedBrass", eyelets)


def bedside_lamp(c, root):
	base = K().lathe([(0., .107), (.008, .116), (.027, .112), (.034, .094), (.041, .082), (.042, .034),
					 (.051, .026), (.26, .016), (.28, .015)], rot=(90, 0, 0), segs=36)
	add(c, root, "LampBase", "BrushedBrass", base)
	shade = K().ring([(.259, .155), (.265, .158), (.448, .109), (.455, .108),
					  (.455, .101), (.443, .101), (.265, .151), (.259, .150)], rot=(90, 0, 0), segs=44)
	add(c, root, "LampLinenShade", "NaturalLinen", shade)
	seams = K().torus(.154, .0035, (0, 0, .263), seg=44, ring=6).torus(.105, .003, (0, 0, .453), seg=44, ring=6)
	add(c, root, "LampShadeHems", "OakDark", seams)
	add(c, root, "LampBulb", "BulbWarm", K().sphere(.029, (0, 0, .337), 16, (1, 1, 1.39)))
	add(c, root, "LampSwitch", "InnerDark", K().cyl(.007, .008, (.035, .066, .040), segs=16), .0018)


MODELS = {
	"bathtub": bathtub, "sink_vanity": sink_vanity, "toilet": toilet, "ceiling_light": ceiling_light,
	"radiator": radiator, "wall_outlet": wall_outlet, "wall_switch": wall_switch,
	"picture_frame": picture_frame, "curtains": curtains, "bedside_lamp": bedside_lamp,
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
		print(f"DECOR {name} {tris} tris  {size.x:.3f} x {size.y:.3f} x {size.z:.3f} m", flush=True)
	bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bm.BUILD, "breche_decor.blend"))
	if built and "--no-preview" not in argv:
		sheet(built, "breche_decor", columns=4)
		for item in built:
			if item[0].name == "ceiling_light":
				sheet([item], "ceiling_light_under", angle=(1.1, 1.7, -2.0), ground=False)


if __name__ == "__main__":
	main()
