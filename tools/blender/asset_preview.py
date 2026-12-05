"""Orthographic studio sheets for modeled props and effects."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import build_models as bm
import gunkit as gk


def sheet(built, filename, *, columns=4, angle=(1.1, 2.0, 1.15), ground=True, size=(480, 340)):
	"""Render one independently framed tile per collection."""
	scene = bpy.context.scene
	gk.use_gpu(scene)
	scene.cycles.samples = 22
	scene.cycles.use_denoising = True
	scene.view_settings.view_transform = "AgX"
	scene.render.image_settings.file_format = "PNG"
	scene.render.resolution_x, scene.render.resolution_y = size
	scene.render.resolution_percentage = 100
	scene.world = bpy.data.worlds.new("AssetStudio")
	scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.075, 0.083, 0.097, 1)
	camera = bpy.data.objects.new("AssetCamera", bpy.data.cameras.new("AssetCamera"))
	scene.collection.objects.link(camera)
	scene.camera = camera
	camera.data.type = "ORTHO"
	camera.data.clip_start = 0.001
	view = Vector(angle).normalized()
	cam_rotation = (-view).to_track_quat("-Z", "Y")
	camera.rotation_euler = cam_rotation.to_euler()
	sides = [cam_rotation @ Vector((1, 0, 0)), cam_rotation @ Vector((0, 1, 0))]
	lights = []
	for name, location, energy, color in (
		("AssetKey", (1.2, 1.5, 2.3), 250, (1.0, 0.92, 0.82)),
		("AssetFill", (-1.9, 0.7, 1.3), 120, (0.81, 0.9, 1.0)),
		("AssetRim", (-0.5, -1.7, 1.8), 185, (1.0, 0.92, 0.86)),
	):
		data = bpy.data.lights.new(name, "AREA")
		data.color = color
		obj = bpy.data.objects.new(name, data)
		scene.collection.objects.link(obj)
		lights.append((obj, Vector(location), energy))
	floor = None
	if ground:
		material = bm.gmat("AssetGround", (0.115, 0.119, 0.125), rough=0.82)
		floor = bm.Mesh().box((100, 100, 0.01), (0, 0, -0.005)).build("AssetGround", material, scene.collection, None)

	w, h = size
	columns = min(columns, len(built))
	rows = math.ceil(len(built) / columns)
	gap = 4
	col_width, row_height = w + gap, h + gap
	canvas = np.full((rows * row_height - gap, columns * col_width - gap, 4), (0.035, 0.039, 0.045, 1), dtype=np.float32)
	previous = {obj: obj.hide_render for obj in scene.objects if obj.type == "MESH" and obj != floor}
	tmp = os.path.join(bm.BUILD, "_" + filename + "_tile.png")
	for i, (collection, _root, bounds, low) in enumerate(built):
		for obj, hidden in previous.items():
			obj.hide_render = hidden or collection not in obj.users_collection
		focus = low + bounds / 2
		scale = max(bounds.x, bounds.y, bounds.z, 0.04)
		view_width, view_height = [sum(abs(side[k]) * bounds[k] for k in range(3)) for side in sides]
		camera.data.ortho_scale = max(view_width, view_height * w / h) * 1.23
		camera.location = focus + view * (scale * 3.2)
		if floor:
			floor.location.z = low.z - scale * 0.012
		for obj, offset, energy in lights:
			obj.location = focus + offset * scale
			obj.rotation_euler = (focus - obj.location).to_track_quat("-Z", "Y").to_euler()
			obj.data.energy = energy * scale * scale
			obj.data.size = scale * 1.35
		scene.render.filepath = tmp
		bpy.ops.render.render(write_still=True)
		img = bpy.data.images.load(tmp)
		pixels = np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
		bpy.data.images.remove(img)
		row, col = divmod(i, columns)
		x, y = col * col_width, (rows - 1 - row) * row_height
		canvas[y:y+h, x:x+w] = pixels
		print("TILE", collection.name, flush=True)
	for obj, hidden in previous.items():
		obj.hide_render = hidden

	out = bpy.data.images.new(filename, canvas.shape[1], canvas.shape[0], alpha=True)
	out.pixels = canvas.ravel()
	out.filepath_raw = os.path.join(bm.BUILD, filename + ".png")
	out.file_format = "PNG"
	out.save()
	print("PREVIEW", out.filepath_raw, flush=True)
