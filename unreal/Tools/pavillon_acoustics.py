"""Generate listener-based, non-blocking room reverb volumes for the Pavillon.

Run through build_showcase.py. BRECHE_ONLY=room_acoustics updates only the room
audio volumes and the two project reverb assets, without a Godot dump.
"""
import unreal

SOUNDS = "/Game/Breche/Sounds"
FOLDER = "Ambiance"
TAG = "BrechePavillonRoomReverb"


def room_specs(rooms, floor_heights, wall_height):
	for name, (floor, (x, y, width, length), _) in rooms.items():
		big = width * length >= 40.0
		# Godot horizontal coordinates and metres become Unreal X/Y and centimetres.
		center = (100 * (x + width / 2), 100 * (y + length / 2),
			100 * (floor_heights[floor] + wall_height / 2))
		yield name, center, (100 * width, 100 * length, 100 * wall_height), big


def reverb_asset(name, properties):
	editor = unreal.EditorAssetLibrary
	path = f"{SOUNDS}/{name}"
	asset = editor.load_asset(path) if editor.does_asset_exist(path) else (
		unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, SOUNDS, unreal.ReverbEffect, unreal.ReverbEffectFactory()))
	if not isinstance(asset, unreal.ReverbEffect):
		raise RuntimeError(f"Unable to create the project reverb preset: {path}")
	for name, value in properties.items():
		asset.set_editor_property(name, value)
	if not editor.save_loaded_asset(asset, False):
		raise RuntimeError(f"Unable to save: {path}")
	return asset


def place_room_reverb(rooms, floor_heights, wall_height, actors):
	world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
	attenuation = unreal.EditorAssetLibrary.load_asset(f"{SOUNDS}/ATT_Default")
	if not attenuation or not attenuation.get_editor_property("attenuation").get_editor_property("enable_reverb_send"):
		raise RuntimeError("Enable Reverb Send on ATT_Default before generating room acoustics.")
	room = reverb_asset("RV_PavillonRoom", {"decay_time": 0.65, "gain": 0.27, "decay_hf_ratio": 0.76})
	hall = reverb_asset("RV_PavillonHall", {"decay_time": 1.15, "gain": 0.31, "decay_hf_ratio": 0.84})
	previous = [a for a in actors.get_all_level_actors()
		if isinstance(a, unreal.AudioVolume) and TAG in map(str, a.get_editor_property("tags"))]
	new = []
	primitive = unreal.GeometryScriptPrimitiveOptions()
	options = unreal.GeometryScriptCreateNewVolumeFromMeshOptions()
	options.set_editor_property("volume_type", unreal.AudioVolume.static_class())
	try:
		for name, center, size, big in room_specs(rooms, floor_heights, wall_height):
			mesh = unreal.DynamicMesh()
			# UE 5.9: the origin is an argument of append_box, not a field of the options.
			unreal.GeometryScript_Primitives.append_box(mesh, primitive, unreal.Transform(), *size, 0, 0, 0,
				unreal.GeometryScriptPrimitiveOriginMode.CENTER)
			transform = unreal.Transform(location=unreal.Vector(*center))
			volume, _, outcome = unreal.GeometryScript_NewAssetUtils.create_new_volume_from_mesh(
				mesh, world, transform, f"RoomReverb_{len(new)}", options)
			if volume:
				new.append(volume)
			if not isinstance(volume, unreal.AudioVolume) or outcome != unreal.GeometryScriptOutcomePins.SUCCESS:
				raise RuntimeError(f"Could not create an audio volume for {name}")
			volume.set_actor_label(f"Réverbération — {name}")
			volume.set_folder_path(FOLDER)
			volume.set_editor_property("tags", [TAG])
			volume.set_editor_property("priority", 1.0)
			volume.set_reverb_settings(unreal.ReverbSettings(
				apply_reverb=True, reverb_effect=hall if big else room,
				volume=0.55 if big else 0.45, fade_time=0.35))
	except Exception:
		for volume in new:
			actors.destroy_actor(volume)
		raise
	for volume in previous:
		actors.destroy_actor(volume)
	return len(new)
