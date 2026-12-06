"""Builds the operator: skeleton, body and gear, all animations, exported to assets/breche/operator.glb.

Run from the project root (no Blender window):
	"C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --factory-startup
		--python tools/blender/build_operator.py [-- --sticks] [--no-preview] [--only Clip,Clip]

--sticks: no body, a stick figure (fast check of the animations).
--finish-existing: apply the cloth finish to the saved mesh and retain its rig, gear and actions.
Saves build/blender/operator.blend and contact sheets build/blender/anim_<page>.png.
"""
import bpy
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, Matrix
import op_rig
import op_anims

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "assets", "breche")
BUILD = os.path.join(ROOT, "build", "blender")
FPS = op_anims.FPS


def clear_scene():
	for o in list(bpy.data.objects):
		bpy.data.objects.remove(o, do_unlink=True)
	for a in list(bpy.data.actions):
		bpy.data.actions.remove(a)
	scn = bpy.context.scene
	scn.render.fps = FPS


def stick_figure(arm):
	"""Simple shapes on every bone, for checking motion without the body."""
	import bmesh
	arm.data.pose_position = "REST"
	bpy.context.view_layer.update()
	mat = bpy.data.materials.new("Stick")
	mat.diffuse_color = (0.6, 0.6, 0.62, 1)
	gun_mat = bpy.data.materials.new("StickGun")
	gun_mat.diffuse_color = (0.9, 0.3, 0.05, 1)
	for b in arm.data.bones:
		bm = bmesh.new()
		if b.name == "weapon":
			bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0.17, 0.03)) @ Matrix.Diagonal((0.05, 0.85, 0.09, 1)))
			bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0.0, -0.05)) @ Matrix.Diagonal((0.03, 0.04, 0.1, 1)))
		else:
			r = {"hips": 0.12, "spine": 0.11, "chest": 0.14, "head": 0.09, "neck": 0.05}.get(b.name, 0.04)
			if b.name.startswith(("thigh", "upper_arm")):
				r = 0.055
			bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r, radius2=r * 0.8, depth=b.length,
								  matrix=Matrix.Translation((0, b.length / 2, 0)) @ Matrix.Rotation(math.radians(-90), 4, "X"))
		me = bpy.data.meshes.new("Stick_" + b.name)
		bm.to_mesh(me)
		bm.free()
		me.materials.append(gun_mat if b.name == "weapon" else mat)
		o = bpy.data.objects.new("Stick_" + b.name, me)
		bpy.context.scene.collection.objects.link(o)
		o.parent = arm
		o.parent_type = "BONE"
		o.parent_bone = b.name
		o.matrix_world = arm.matrix_world @ b.matrix_local
	arm.data.pose_position = "POSE"


def make_actions(arm, only=None):
	rig = op_rig.Rig(arm)
	arm.animation_data_create()
	made = []
	for name, secs, loop, fn in op_anims.CLIPS:
		if only and name not in only:
			continue
		act = bpy.data.actions.new(name)
		act.use_fake_user = True
		arm.animation_data.action = act
		n = max(2, round(secs * FPS))
		for f in range(n + 1):
			t = (f / n) * secs
			if loop and f == n:
				t = 0.0
			op_anims.solve(rig, fn(t))
			for pb in arm.pose.bones:
				pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
				if pb.name == "hips":
					pb.keyframe_insert("location", frame=f, group=pb.name)
		slot = arm.animation_data.action_slot
		arm.animation_data.action = None
		track = arm.animation_data.nla_tracks.new()
		track.name = name
		strip = track.strips.new(name, 0, act)
		if slot is not None and hasattr(strip, "action_slot"):
			strip.action_slot = slot
		track.mute = True
		made.append((name, act, n, loop, slot))
	return made


def set_clip(arm, act, slot, frame):
	arm.animation_data.action = act
	if slot is not None:
		arm.animation_data.action_slot = slot
	pistol = act.name.startswith("PAim_") or act.name == "Reload_Pistol"
	for wid in ("fa9", "p9"):
		collection = bpy.data.collections.get("w_" + wid)
		if collection:
			for obj in collection.objects:
				obj.hide_render = pistol != (wid == "p9")
	bpy.context.scene.frame_set(frame)


def preview_pages(arm, made):
	scn = bpy.context.scene
	scn.render.engine = "BLENDER_WORKBENCH"
	scn.display.shading.light = "STUDIO"
	scn.display.shading.color_type = "MATERIAL"
	scn.display.shading.show_shadows = True
	scn.render.resolution_x, scn.render.resolution_y = 220, 280
	scn.render.film_transparent = False
	world = bpy.data.worlds.new("W")
	scn.world = world
	cam_data = bpy.data.cameras.new("Cam")
	cam_data.type = "ORTHO"
	cam_data.ortho_scale = 2.3
	cam = bpy.data.objects.new("Cam", cam_data)
	scn.collection.objects.link(cam)
	scn.camera = cam
	target = Vector((0, 0.15, 0.85))
	cam.location = target + Vector((3.0, 2.6, 1.2))
	cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
	import bmesh
	bm = bmesh.new()
	bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1.5)
	me = bpy.data.meshes.new("Floor")
	bm.to_mesh(me)
	bm.free()
	floor = bpy.data.objects.new("Floor", me)
	scn.collection.objects.link(floor)
	tmp = os.path.join(BUILD, "_thumb.png")
	pages = {"loco": [], "more": [], "actions": [], "aim": []}
	for name, act, n, loop, slot in made:
		if name.startswith(("Aim", "PAim")):
			pages["aim"].append((name, act, n, slot))
		elif name.startswith(("Reload", "Throw", "Melee", "Hit", "Death")):
			pages["actions"].append((name, act, n, slot))
		elif name.startswith(("Idle", "Walk", "Jog_F", "Jog_B")):
			pages["loco"].append((name, act, n, slot))
		else:
			pages["more"].append((name, act, n, slot))
	for page, clips in pages.items():
		if not clips:
			continue
		if page == "aim":
			cols, rows = 6, (len(clips) + 5) // 6
			cells = [[(c, 0)] for c in clips]
		else:
			cols, rows = 6, len(clips)
			cells = []
			for c in clips:
				cells.append([(c, round(c[2] * k / 5)) for k in range(6)])
		w, h = 220, 280
		sheet = np.zeros((rows * h, cols * w, 4), dtype=np.float32)
		i = 0
		for r, row in enumerate(cells if page != "aim" else [cells[k:k + cols] for k in range(0, len(cells), cols)]):
			items = row if page != "aim" else [c[0] for c in row]
			for ci, ((name, act, n, slot), frame) in enumerate(items):
				set_clip(arm, act, slot, frame)
				scn.render.filepath = tmp
				bpy.ops.render.render(write_still=True)
				img = bpy.data.images.load(tmp)
				px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
				bpy.data.images.remove(img)
				y0 = (rows - 1 - r) * h
				sheet[y0:y0 + h, ci * w:(ci + 1) * w] = px
				i += 1
		out = bpy.data.images.new("sheet_" + page, cols * w, rows * h, alpha=True)
		out.pixels = sheet.ravel()
		out.filepath_raw = os.path.join(BUILD, "anim_%s.png" % page)
		out.file_format = "PNG"
		out.save()
		print("SHEET", page, [c[0] for c in clips])
	arm.animation_data.action = None


def proxy_gun(arm):
	"""A rough rifle on the weapon bone, for the preview renders only (not exported: rendered after export)."""
	import bmesh
	import build_models as bmod
	bm = bmesh.new()
	for size, loc in (((0.05, 0.42, 0.07), (0, 0.12, 0.05)), ((0.022, 0.4, 0.022), (0, 0.5, 0.06)),
					  ((0.035, 0.25, 0.08), (0, -0.2, 0.03)), ((0.03, 0.05, 0.11), (0, 0.04, -0.03)),
					  ((0.03, 0.045, 0.1), (0, 0.13, -0.04)), ((0.045, 0.2, 0.05), (0, 0.27, 0.05))):
		bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(loc) @ Matrix.Diagonal((size[0], size[1], size[2], 1)))
	me = bpy.data.meshes.new("ProxyGun")
	bm.to_mesh(me)
	bm.free()
	m = bmod.gmat("ProxyGunMat", (0.03, 0.03, 0.035), rough=0.56)
	me.materials.append(m)
	o = bpy.data.objects.new("ProxyGun", me)
	bpy.context.scene.collection.objects.link(o)
	arm.data.pose_position = "REST"
	bpy.context.view_layer.update()
	o.parent = arm
	o.parent_type = "BONE"
	o.parent_bone = "weapon"
	o.matrix_world = arm.matrix_world @ arm.data.bones["weapon"].matrix_local
	arm.data.pose_position = "POSE"


def preview_weapons(arm):
	"""Attach finished weapons only after export of the skinned operator."""
	wids = ("fa9", "p9")
	if not all(os.path.isfile(os.path.join(OUT, f"w_{wid}.glb")) for wid in wids):
		proxy_gun(arm)
		return
	from build_fp import import_preview_gun

	arm.data.pose_position = "REST"
	bpy.context.view_layer.update()
	for wid in wids:
		_, root = import_preview_gun(wid)
		root.parent = arm
		root.parent_type = "BONE"
		root.parent_bone = "weapon"
		root.matrix_world = arm.matrix_world @ arm.data.bones["weapon"].matrix_local
	arm.data.pose_position = "POSE"


def hero_sheet(arm, made, poses, name, cam_offset=(1.3, 2.6, 0.55), target=(0, 0.1, 0.95), scale=2.2, size=(420, 640)):
	"""A few poses rendered with Cycles, side by side."""
	scn = bpy.context.scene
	import gunkit as gk
	gk.use_gpu(scn)
	scn.cycles.samples = 24
	scn.cycles.use_denoising = True
	scn.view_settings.view_transform = "AgX"
	scn.view_settings.look = "AgX - Medium High Contrast"
	scn.view_settings.exposure = -0.3
	scn.render.resolution_x, scn.render.resolution_y = size
	scn.render.film_transparent = False
	if scn.world is None:
		scn.world = bpy.data.worlds.new("W")
	scn.world.use_nodes = True
	scn.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.055, 0.06, 1)
	if "Key" not in bpy.data.objects:
		for lname, loc, energy in (("Key", (2.5, 3.5, 3.5), 650), ("Rim", (-2.5, -2.0, 2.8), 385), ("Fill", (-2.0, 3.0, 1.0), 145)):
			ld = bpy.data.lights.new(lname, "AREA")
			ld.energy = energy
			ld.size = 2.5
			lo = bpy.data.objects.new(lname, ld)
			scn.collection.objects.link(lo)
			lo.location = loc
			lo.rotation_euler = (Vector((0, 0, 0.9)) - lo.location).to_track_quat("-Z", "Y").to_euler()
	if "Floor" not in bpy.data.objects:
		import bmesh
		bm = bmesh.new()
		bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4)
		me = bpy.data.meshes.new("Floor")
		bm.to_mesh(me)
		bm.free()
		fl = bpy.data.objects.new("Floor", me)
		scn.collection.objects.link(fl)
		fm = bpy.data.materials.new("FloorMat")
		fm.diffuse_color = (0.2, 0.2, 0.21, 1)
		me.materials.append(fm)
	cam = bpy.data.objects.get("HeroCam")
	if cam is None:
		cd = bpy.data.cameras.new("HeroCam")
		cam = bpy.data.objects.new("HeroCam", cd)
		scn.collection.objects.link(cam)
	cam.data.type = "ORTHO"
	cam.data.ortho_scale = scale
	t = Vector(target)
	cam.location = t + Vector(cam_offset)
	cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
	scn.camera = cam
	by_name = {m[0]: m for m in made}
	tmp = os.path.join(BUILD, "_hero.png")
	w, h = size
	sheet = np.zeros((h, w * len(poses), 4), dtype=np.float32)
	for i, (clip, u) in enumerate(poses):
		_n, act, n, _loop, slot = by_name[clip]
		set_clip(arm, act, slot, round(n * u))
		scn.render.filepath = tmp
		bpy.ops.render.render(write_still=True)
		img = bpy.data.images.load(tmp)
		sheet[:, i * w:(i + 1) * w] = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
		bpy.data.images.remove(img)
	out = bpy.data.images.new("hero_" + name, w * len(poses), h, alpha=True)
	out.pixels = sheet.ravel()
	out.filepath_raw = os.path.join(BUILD, "hero_%s.png" % name)
	out.file_format = "PNG"
	out.save()
	print("HERO", name)


def load_saved_operator(path):
	"""Read the rig, meshes and original actions directly from the saved scene."""
	bpy.ops.wm.open_mainfile(filepath=path)
	arm = bpy.data.objects["Armature"]
	tracks = arm.animation_data.nla_tracks
	made = []
	for name, _, loop, _ in op_anims.CLIPS:
		strip = tracks[name].strips[0]
		act = strip.action
		made.append((name, act, round(act.frame_range[1]), loop, strip.action_slot))
	bodies = [bpy.data.objects[name] for name in ("Body_M", "Body_F")]
	return arm, bodies, made


def main():
	argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	sticks = "--sticks" in argv
	only = None
	if "--only" in argv:
		only = argv[argv.index("--only") + 1].split(",")
	os.makedirs(OUT, exist_ok=True)
	os.makedirs(BUILD, exist_ok=True)
	import op_body
	path = os.path.join(BUILD, "operator.blend")
	if "--gear-only" in argv:
		arm, bodies, made = load_saved_operator(path)
		old = bpy.data.objects["Gear"]
		old.data.calc_loop_triangles()
		before = len(old.data.loop_triangles)
		old_mesh = old.data
		bpy.data.objects.remove(old, do_unlink=True)
		bpy.data.meshes.remove(old_mesh)
		op_body.bmod.make_materials()
		gear = op_body.build_gear(arm, bodies[0], None)
		gear.data.calc_loop_triangles()
		after = len(gear.data.loop_triangles)
		print("GEAR TRIANGLES", before, after, flush=True)
		assert after <= before + 15000
		op_body.finish_gear(gear, BUILD)
	elif "--finish-existing" in argv:
		arm, bodies, made = load_saved_operator(path)
		op_body.finish(arm, bodies, BUILD)
	else:
		clear_scene()
		arm = op_rig.build_armature()
		if sticks:
			stick_figure(arm)
		else:
			bodies, _gear = op_body.build(arm)
			op_body.finish_gear(_gear, BUILD)
			op_body.finish(arm, bodies, BUILD)
		made = make_actions(arm, only)
	print("CLIPS", len(made))
	bpy.ops.wm.save_as_mainfile(filepath=path)
	if not sticks:
		op_body.export(arm, os.path.join(OUT, "operator.glb"))
	if "--hero" in argv:
		preview_weapons(arm)
		body_f = bpy.data.objects.get("Body_F")
		if body_f:
			body_f.hide_render = True
		hero_sheet(arm, made, [("Idle", 0.0), ("Aim_C_M", 0.0), ("Walk_F", 0.25), ("Crouch_Idle", 0.0), ("Sprint", 0.3), ("Kneel_Work", 0.0)], "poses")
		hero_sheet(arm, made, [("Aim_C_M", 0.0), ("PAim_C_M", 0.0), ("Reload", 0.4)], "close", (0.9, 1.6, 0.25), (0.05, 0.15, 1.35), 0.95, (520, 520))
		hero_sheet(arm, made, [("Aim_C_M", 0.0), ("Idle", 0.0)], "side", (2.6, 0.2, 0.3), (0.0, 0.2, 1.2), 1.5, (520, 520))
		hero_sheet(arm, made, [("Idle", 0.0), ("Aim_C_M", 0.0)], "back", (-1.4, -2.4, 0.6), (0, 0, 0.95), 2.2)
		if body_f:
			body_f.hide_render = False
			bpy.data.objects["Body_M"].hide_render = True
			hero_sheet(arm, made, [("Idle", 0.0), ("Aim_C_M", 0.0)], "female")
			body_f.hide_render = True
			bpy.data.objects["Body_M"].hide_render = False
	if "--no-preview" not in argv:
		preview_pages(arm, made)
	print("OPERATOR DONE")


if __name__ == "__main__":
	main()
