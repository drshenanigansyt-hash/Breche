"""Build Brèche's sprites and impact fragments. --muzzles-only recolours the saved flashes."""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm
import gunkit as gk
from asset_preview import sheet

TEX = os.path.join(bm.BUILD, "fx_textures")
FLASHES = {
	"fx_muzzle_rifle": (0.36, 0.15, 3, 0.76, 8.0),
	"fx_muzzle_pistol": (0.20, 0.095, 3, 0.57, 6.0),
	"fx_muzzle_shotgun": (0.29, 0.27, 4, 1.27, 9.0),
	"fx_spark": (0.075, 0.016, 2, 0.26, 5.0),
}
CHIPS = {
	"fx_debris_plaster": ((0.016, 0.025, 0.009), 5, "Plaster", "PlasterFace"),
	"fx_debris_wood": ((0.012, 0.043, 0.006), 5, "WoodSplit", "WoodFinish"),
	"fx_debris_metal": ((0.014, 0.029, 0.0038), 4, "MetalEdge", "MetalFace"),
}


def smoothstep(start, end, value):
	t = np.clip((value - start) / (end - start), 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


def flare_texture(name, shape, spark=False):
	"""Paint a hot core and uneven translucent tongues into a straight-alpha image."""
	w, h = (128, 256) if spark else (256, 512)
	y, x = np.mgrid[0:1:complex(h), -1:1:complex(w)]
	drift = 0.08 * np.sin(y * 11.0) * y
	if spark:
		radius = 0.43 * (1.0 - y) ** 1.4 + 0.014
		flicker = np.exp(-y * 2.8)
	else:
		bloom = np.exp(-((y - 0.18) / (0.22 * shape + 0.065)) ** 2)
		radius = (0.17 + bloom * (0.53 + 0.10 * shape)) * (1.0 - y) ** 0.57
		radius *= 1.0 + 0.12 * np.sin(y * 68.0 + x * 7.0) + 0.083 * np.sin(y * 111.0 - x * 15.0)
		flicker = 0.85 + 0.15 * np.sin(y * 18.0 + x * 4.5)
	distance = np.abs(x - drift) / np.maximum(radius, 0.009)
	end = 0.82 if name == "fx_muzzle_pistol" else 0.995
	falloff = smoothstep(0.0, 0.015, y) * (1.0 - smoothstep(end - 0.29, end, y))
	alpha = (1.0 - smoothstep(0.12, 1.10, distance)) * falloff * flicker
	if not spark:
		for pos, slope, length, power in ((0.18, 0.55, 0.62, 0.55), (0.11, -0.57, 0.46, 0.43), (0.32, 0.23, 0.85, 0.4)):
			tail = np.exp(-((x - slope * y * shape) / (0.043 + 0.035 * (1.0 - y))) ** 2)
			tail *= smoothstep(pos, pos + 0.07, y) * (1.0 - smoothstep(length * end - 0.22, length * end, y))
			alpha = np.maximum(alpha, power * tail)
	heat = (1.0 - smoothstep(0.0, 1.05, distance)) * (1.0 - y) ** 0.75
	if spark:
		green = 0.24 + 0.74 * heat
		blue = 0.048 + 0.83 * heat ** 2
	else:
		# Green follows the hot mantle. Blue rises only in the innermost core.
		green = 0.51 + 0.487 * (1.0 - (1.0 - heat) ** 2.2)
		blue = 0.019 + 0.79 * smoothstep(0.47, 0.96, heat)
	rgba = np.stack((np.ones_like(heat), green, blue, alpha), axis=-1)
	img = bpy.data.images.new(name, w, h, alpha=True)
	img.alpha_mode = "STRAIGHT"
	img.pixels.foreach_set(np.asarray(rgba, dtype=np.float32).ravel())
	img.filepath_raw = os.path.join(TEX, name + ".png")
	img.file_format = "PNG"
	img.save()
	img.pack()
	return img


def flare(c, root, spec):
	length, width, count, shape, energy = spec
	spark = c.name == "fx_spark"
	mat = bm.gmat("SparkTrail" if spark else "MuzzleFlare", (1.0, 0.53, 0.1), rough=1.0)
	mat = mat.copy()
	mat.name = c.name + "_Emit"
	mat.surface_render_method = "BLENDED"
	mat.use_backface_culling = False
	tree = mat.node_tree
	shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
	shader.inputs["Emission Strength"].default_value = energy
	tex = tree.nodes.new("ShaderNodeTexImage")
	tex.image = flare_texture(c.name, shape, spark)
	tex.extension = "CLIP"
	tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
	tree.links.new(tex.outputs["Color"], shader.inputs["Emission Color"])
	tree.links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
	for i in range(count):
		angle = i * math.pi / count
		x, z = math.cos(angle) * width / 2, math.sin(angle) * width / 2
		mesh = bpy.data.meshes.new("FlarePlane")
		mesh.from_pydata([(-x, 0, -z), (x, 0, z), (x, length, z), (-x, length, -z)], [], [(0, 1, 2, 3)])
		uv = mesh.uv_layers.new(name="UVMap")
		for loop, coord in zip(uv.uv, ((0, 0), (1, 0), (1, 1), (0, 1))):
			loop.vector = coord
		mesh.materials.append(mat)
		prefix = "SparkTrail" if spark else c.name.rsplit("_", 1)[-1].title() + "Flare"
		obj = bpy.data.objects.new(f"{prefix}_{i + 1}", mesh)
		c.objects.link(obj)
		obj.parent = root


def debris_looks():
	gk.look("Plaster", (0.59, 0.55, 0.46), rough=0.92, grain="cast", bump=0.39, dirt=0.24)
	gk.look("PlasterFace", (0.67, 0.72, 0.69), rough=0.82, grain="matte", bump=0.17)
	gk.look("WoodSplit", (0.40, 0.21, 0.088), rough=0.82, grain="wood", bump=0.31, tone_var=0.28)
	gk.look("WoodFinish", (0.25, 0.11, 0.048), rough=0.53, grain="wood", bump=0.16, tone_var=0.23)
	gk.look("MetalEdge", (0.39, 0.40, 0.42), metal=0.96, rough=0.34, grain="brushed", bump=0.11)
	gk.look("MetalFace", (0.084, 0.12, 0.14), metal=0.70, rough=0.49, grain="cast", bump=0.19)


def debris(c, root, spec):
	extent, count, base, face = spec
	rng = random.Random(c.name)
	for i in range(count):
		k = gk.K()
		n = 5 if i % 2 == 0 else 4
		scale = rng.uniform(0.65, 1.15)
		for side in (-1, 1):
			for j in range(n):
				a = math.tau * j / n + rng.uniform(-0.15, 0.15)
				k.bm.verts.new((scale * extent[0] * math.cos(a) * rng.uniform(.26, .55),
								scale * extent[1] * math.sin(a) * rng.uniform(.28, .54),
								scale * extent[2] * side * rng.uniform(.18, .52)))
		bmesh.ops.convex_hull(k.bm, input=list(k.bm.verts), use_existing_faces=False)
		prefix = c.name.rsplit("_", 1)[-1].title() + "Shard"
		obj = k.build(f"{prefix}_{i + 1:02d}", gk.look_mat(base), c, root, smooth=False)
		obj.data.materials.append(gk.look_mat(face))
		for poly in obj.data.polygons:
			if poly.normal.z > 0.63:
				poly.material_index = 1
		a = i / count * math.tau
		obj.location = (math.cos(a) * extent[0] * 1.48, math.sin(a) * extent[1] * 0.87, (i % 3 - 1) * extent[2])
		obj.rotation_euler = (rng.uniform(-0.55, 0.75), rng.uniform(-0.95, 0.55), a * 0.61)
	bpy.context.view_layer.update()
	gk.bake_gun(c, root, 512, TEX, preserve_objects=True, samples=16)


def update_muzzles(blend_path, do_preview):
	"""Swap only the flash textures and retain the other effects in the studio scene."""
	bpy.ops.wm.open_mainfile(filepath=blend_path)
	built = []
	for name in FLASHES | CHIPS:
		c = bpy.data.collections[name]
		if name.startswith("fx_muzzle_"):
			mat = bpy.data.materials[name + "_Emit"]
			node = next(node for node in mat.node_tree.nodes if node.type == "TEX_IMAGE")
			old = node.image
			node.image = None
			if old and not old.users:
				bpy.data.images.remove(old)
			node.image = flare_texture(name, FLASHES[name][3])
			print("FX", bm.export(c), flush=True)
		_, size, low = bm.stats(c)
		built.append((c, c.objects[name + "_root"], size, low))
	bpy.ops.wm.save_as_mainfile(filepath=blend_path)
	if do_preview:
		sheet(built, "breche_fx", ground=False, angle=(1.8, -1.3, 0.65))


def main():
	argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	want = {a for a in argv if not a.startswith("--")}
	os.makedirs(TEX, exist_ok=True)
	os.makedirs(bm.OUT, exist_ok=True)
	blend_path = os.path.join(bm.BUILD, "breche_fx.blend")
	if "--muzzles-only" in argv:
		update_muzzles(blend_path, "--no-preview" not in argv)
		return
	scene = bpy.context.scene
	for obj in list(bpy.data.objects):
		bpy.data.objects.remove(obj, do_unlink=True)
	debris_looks()
	built = []
	for name, spec in (FLASHES | CHIPS).items():
		if want and name not in want:
			continue
		c = bpy.data.collections.new(name)
		scene.collection.children.link(c)
		root = bpy.data.objects.new(name + "_root", None)
		c.objects.link(root)
		if name in FLASHES:
			flare(c, root, spec)
		else:
			debris(c, root, spec)
		bpy.context.view_layer.update()
		bm.export(c)
		tris, size, low = bm.stats(c)
		built.append((c, root, size, low))
		print(f"FX {name} {tris} tris  {size.x:.4f} x {size.y:.4f} x {size.z:.4f} m", flush=True)
	bpy.ops.wm.save_as_mainfile(filepath=blend_path)
	if built and "--no-preview" not in argv:
		sheet(built, "breche_fx", ground=False, angle=(1.8, -1.3, 0.65))


if __name__ == "__main__":
	main()
