"""Builds /Game/Breche/Maps/Pavillon, a grey mock-up of the Godot house (scripts/map/house.gd): floors by
room with their physical material, walls with their openings, slab, roofs, stairs, doors (ABrecheDoor) in
the doorways under 1.6 m, 5 attack starts outside and 5 defense starts inside, the two bomb sites tagged
Objective, a navmesh volume, sun, sky (farmland_overcast_4k.hdr) and fog. Rerunnable (editor Python).

Godot (x, y up, z) in metres becomes Unreal (x, z, y) in centimetres: Godot +z (south) is Unreal +Y.
"""
import math
import random

import unreal

BASE = "/Game/Breche"
MAP = f"{BASE}/Maps/Pavillon"
MAT = f"{BASE}/Materials"

FLOOR_Y = [0.0, 3.2]
WALL_H = 3.0
EXT_T = 0.3
INT_T = 0.2
DOOR_H = 2.2

# name -> [floor, (x, z, w, d), floor texture] (house.gd ROOMS)
ROOMS = {
	"Cuisine": [0, (0, 0, 8, 7), "floor_tiles_06"],
	"Salon": [0, (0, 7, 8, 7), "laminate_floor_02"],
	"Couloir": [0, (8, 0, 2, 9), "laminate_floor_02"],
	"Salle à manger": [0, (10, 0, 4, 9), "laminate_floor_02"],
	"Hall": [0, (8, 9, 6, 5), "floor_tiles_06"],
	"Buanderie": [0, (14, 0, 6, 6), "floor_tiles_06"],
	"Garage": [0, (14, 6, 6, 8), "garage_floor"],
	"Bureau": [1, (0, 0, 8, 7), "laminate_floor_02"],
	"Chambre parentale": [1, (0, 7, 8, 7), "laminate_floor_02"],
	"Couloir étage": [1, (8, 0, 2, 9), "laminate_floor_02"],
	"Chambre d'enfant": [1, (10, 0, 4, 9), "laminate_floor_02"],
	"Palier": [1, (8, 9, 6, 5), "laminate_floor_02"],
	"Salle de bain": [1, (14, 0, 6, 6), "floor_tiles_06"],
}

# [floor, axis, fixed, from, to, exterior, openings [[from, to, bottom, top], ...]] (house.gd WALLS)
WALLS = [
	[0, "x", 0.0, -0.15, 20.15, True, [[2.4, 3.5, 0, DOOR_H], [5.0, 7.0, 0.95, 2.2], [11.2, 12.8, 0.95, 2.2], [16.5, 17.6, 0, DOOR_H]]],
	[0, "x", 14.0, -0.15, 20.15, True, [[2.0, 4.5, 0.95, 2.2], [9.8, 10.9, 0, DOOR_H], [15.0, 19.0, 0, 2.6]]],
	[0, "z", 0.0, 0.15, 13.85, True, [[1.5, 3.0, 0.95, 2.2], [9.5, 11.5, 0.95, 2.2]]],
	[0, "z", 20.0, 0.15, 13.85, True, [[2.0, 3.5, 0.95, 2.2], [8.0, 9.1, 0, DOOR_H]]],
	[0, "x", 7.0, 0.0, 8.0, False, [[6.2, 7.3, 0, DOOR_H]]],
	[0, "z", 8.0, 0.0, 14.0, False, [[3.0, 4.1, 0, DOOR_H], [10.8, 11.9, 0, DOOR_H]]],
	[0, "z", 10.0, 0.0, 9.0, False, [[4.0, 5.1, 0, DOOR_H]]],
	[0, "x", 9.0, 10.0, 14.0, False, []],
	[0, "z", 14.0, 0.0, 14.0, False, [[2.0, 3.1, 0, DOOR_H]]],
	[0, "x", 6.0, 14.0, 20.0, False, [[16.0, 17.1, 0, DOOR_H]]],
	[1, "x", 0.0, -0.15, 20.15, True, [[2.5, 4.5, 0.95, 2.2], [11.2, 12.8, 0.95, 2.2], [16.5, 18.0, 1.3, 2.2]]],
	[1, "x", 14.0, -0.15, 14.15, True, [[2.0, 4.5, 0.95, 2.2], [9.2, 10.8, 0.95, 2.2]]],
	[1, "z", 0.0, 0.15, 13.85, True, [[2.0, 3.5, 0.95, 2.2], [9.5, 11.5, 0.95, 2.2]]],
	[1, "z", 20.0, 0.15, 6.0, True, [[2.0, 3.5, 1.3, 2.2]]],
	[1, "x", 6.0, 14.0, 20.15, True, []],
	[1, "z", 14.0, 6.0, 13.85, True, []],
	[1, "x", 7.0, 0.0, 8.0, False, [[6.2, 7.3, 0, DOOR_H]]],
	[1, "z", 8.0, 0.0, 14.0, False, [[3.0, 4.1, 0, DOOR_H], [10.8, 11.9, 0, DOOR_H]]],
	[1, "z", 10.0, 0.0, 9.0, False, [[4.0, 5.1, 0, DOOR_H]]],
	[1, "x", 9.0, 10.0, 14.0, False, [[12.9, 13.8, 0, DOOR_H]]],
	[1, "z", 14.0, 0.0, 6.0, False, [[2.0, 3.1, 0, DOOR_H]]],
]

STAIR = (9.6, 9.15, 3.2, 1.5)  # x, z, w, d: rises towards +x
SITES = [((3.0, 0.0, 4.6), "Cuisine"), ((2.2, 3.2, 1.6), "Bureau")]
BOUNDS = (-30, -32, 80, 72)
PAVED = [(-0.15, -0.15, 20.3, 14.3), (-30, 20.5, 80, 9.5), (14.5, 14.15, 5.0, 6.35), (9.5, 14.15, 1.7, 6.35)]
ATTACK = [((10.0, 0.0, 31.0), (10.0, 14.0)), ((10.0, 0.0, -24.0), (10.0, 0.0))]
DEFENSE = [("Cuisine", (4.0, 3.0)), ("Salon", (4.0, 10.5)), ("Hall", (11.5, 12.0)), ("Bureau", (4.0, 3.5)), ("Chambre parentale", (4.0, 10.5))]

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.EditorAssetLibrary
CUBE = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
SPHERE = unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere")


def log(msg):
	unreal.log(f"BRECHE {msg}")


def ue(x, y, z):
	"""Godot metres (x, y up, z) to Unreal centimetres."""
	return unreal.Vector(x * 100.0, z * 100.0, y * 100.0)


def mat(name):
	return unreal.load_asset(f"{MAT}/{name}")


def mesh_actor(mesh, loc, rot):
	"""A StaticMeshActor (spawning from the mesh asset needs the level editor's actor factories, absent in
	a commandlet)."""
	a = actors.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
	a.static_mesh_component.set_static_mesh(mesh)
	return a


def box(label, folder, center, size, material, phys=None, collide=True, shadow=True, rot=None):
	"""A cube of `size` (Godot metres: x, y up, z) centred on `center`."""
	a = mesh_actor(CUBE, ue(*center), rot or unreal.Rotator())
	a.set_actor_label(label)
	a.set_folder_path(folder)
	a.set_actor_scale3d(unreal.Vector(size[0], size[2], size[1]))
	c = a.static_mesh_component
	c.set_material(0, material)
	if phys:
		c.set_phys_material_override(phys)
	if not collide:
		c.set_collision_profile_name("NoCollision")
	c.set_editor_property("cast_shadow", shadow)
	return a


def floor_kind(tex):
	return "Tile" if "tiles" in tex else "Wood" if "laminate" in tex else "Concrete"


def rect_minus(r, hole):
	"""(x, z, w, d) minus a hole inside it: up to four rectangles."""
	x, z, w, d = r
	hx, hz, hw, hd = hole
	out = []
	if hx > x:
		out.append((x, z, hx - x, d))
	if hx + hw < x + w:
		out.append((hx + hw, z, x + w - hx - hw, d))
	if hz > z:
		out.append((hx, z, hw, hz - z))
	if hz + hd < z + d:
		out.append((hx, hz + hd, hw, z + d - hz - hd))
	return out


def ground():
	x, z, w, d = BOUNDS
	box("Herbe", "Sol", (x + w / 2, -0.11, z + d / 2), (w, 0.2, d), mat("MI_Grey_Grass"), mat("PM_Grass"))
	for i, (px, pz, pw, pd) in enumerate(PAVED[1:]):
		box(f"Revetement_{i}", "Sol", (px + pw / 2, -0.055, pz + pd / 2), (pw, 0.1, pd), mat("MI_Grey_Road"), mat("PM_Concrete"))


def floors():
	for name, (fl, (x, z, w, d), tex) in ROOMS.items():
		kind = floor_kind(tex)
		y = FLOOR_Y[fl]
		parts = [(x, z, w, d)]
		if name == "Palier":
			parts = rect_minus((x, z, w, d), STAIR)
		for i, (px, pz, pw, pd) in enumerate(parts):
			thick = 0.1 if fl == 0 else 0.2
			box(f"Sol_{name}_{i}", "Sol", (px + pw / 2, y - thick / 2, pz + pd / 2), (pw, thick, pd), mat(f"MI_Grey_{kind}"), mat(f"PM_{kind}"))
	# Roofs: the main block and the bathroom wing at 6.2 m, the garage at 3.2 m. A roof above = inside.
	roof = mat("MI_Grey_Roof")
	box("Toit", "Toit", (7.0, 6.3, 7.0), (14.3, 0.2, 14.3), roof)
	box("Toit_salle_de_bain", "Toit", (17.0, 6.3, 3.0), (6.3, 0.2, 6.3), roof)
	box("Toit_garage", "Toit", (17.0, 3.1, 10.0), (6.3, 0.2, 8.3), roof)


def wall_pieces(a, b, openings):
	"""Solid spans of a wall from a to b (metres along it): (start, end, bottom, top) boxes."""
	pieces = []
	cursor = a
	for o0, o1, bottom, top in sorted(openings):
		if o0 > cursor:
			pieces.append((cursor, o0, 0.0, WALL_H))
		if bottom > 0.01:
			pieces.append((o0, o1, 0.0, bottom))
		if top < WALL_H - 0.01:
			pieces.append((o0, o1, top, WALL_H))
		cursor = o1
	if cursor < b:
		pieces.append((cursor, b, 0.0, WALL_H))
	return pieces


def walls():
	doorways = []
	for i, (fl, axis, fixed, a, b, exterior, openings) in enumerate(WALLS):
		t = EXT_T if exterior else INT_T
		y0 = FLOOR_Y[fl]
		material = mat("MI_Grey_Brick" if exterior else "MI_Grey_Wall")
		for k, (s, e, bot, top) in enumerate(wall_pieces(a, b, openings)):
			mid = (s + e) / 2
			if axis == "x":
				center, size = (mid, y0 + (bot + top) / 2, fixed), (e - s, top - bot, t)
			else:
				center, size = (fixed, y0 + (bot + top) / 2, mid), (t, top - bot, e - s)
			box(f"Mur_{i}_{k}", "Murs", center, size, material)
		for o0, o1, bottom, top in openings:
			if bottom < 0.1 and o1 - o0 <= 1.6:
				doorways.append((fl, axis, fixed, o0, o1, exterior))
	return doorways


def stairs():
	x, z, w, d = STAIR
	steps = 16
	rise = FLOOR_Y[1]
	depth = w / steps
	for k in range(steps):
		top = (k + 1) * rise / steps
		box(f"Marche_{k}", "Escalier", (x + (k + 0.5) * depth, top / 2, z + d / 2), (depth, top, d), mat("MI_Grey_Wood"), mat("PM_Wood"))


def doors(doorways):
	rng = random.Random(7)
	door_cls = unreal.load_class(None, "/Script/Breche.BrecheDoor")
	for i, (fl, axis, fixed, o0, o1, exterior) in enumerate(doorways):
		# Hinge on the floor at the start of the doorway; the leaf runs along +X (Unreal) when closed.
		if axis == "x":
			loc, yaw = ue(o0, FLOOR_Y[fl], fixed), 0.0
		else:
			loc, yaw = ue(fixed, FLOOR_Y[fl], o0), 90.0
		a = actors.spawn_actor_from_class(door_cls, loc, unreal.Rotator(roll=0, pitch=0, yaw=yaw))
		a.set_actor_label(f"Porte_{i}")
		a.set_folder_path("Portes")
		a.set_editor_property("width", (o1 - o0) * 100.0)
		a.set_editor_property("height", DOOR_H * 100.0)
		# Exterior doors closed; inside, 60 % open (house.gd _doors).
		a.set_editor_property("start_open", (not exterior) and rng.random() < 0.6)
	log(f"doors {len(doorways)}")


def look_yaw(frm, to):
	"""Yaw in Unreal from Godot (x, z) points."""
	return math.degrees(math.atan2(to[1] - frm[1], to[0] - frm[0]))


def starts():
	for i in range(5):
		(x, y, z), look = ATTACK[0] if i < 3 else ATTACK[1]
		off = (i % 3 - 1) * 1.5 if i < 3 else (i - 3.5) * 1.5
		p = actors.spawn_actor_from_class(unreal.PlayerStart, ue(x + off, y + 0.95, z), unreal.Rotator(roll=0, pitch=0, yaw=look_yaw((x, z), look)))
		p.set_editor_property("player_start_tag", "Attack")
		p.set_actor_label(f"Attaque_{i}")
		p.set_folder_path("Apparitions")
	for i, (room, (x, z)) in enumerate(DEFENSE):
		fl = ROOMS[room][0]
		p = actors.spawn_actor_from_class(unreal.PlayerStart, ue(x, FLOOR_Y[fl] + 0.95, z), unreal.Rotator(roll=0, pitch=0, yaw=look_yaw((x, z), (10.0, 20.0))))
		p.set_editor_property("player_start_tag", "Defense")
		p.set_actor_label(f"Defense_{i}_{room}")
		p.set_folder_path("Apparitions")


def objectives():
	bomb = unreal.load_asset(f"{BASE}/Models/bomb/SM_bomb")
	for i, ((x, y, z), room) in enumerate(SITES):
		a = mesh_actor(bomb, ue(x, y, z), unreal.Rotator())
		a.set_actor_label(f"Objectif_{room}")
		a.set_folder_path("Objectifs")
		a.tags = ["Objective"]
		a.static_mesh_component.set_collision_profile_name("NoCollision")


def navigation():
	x, z, w, d = (-14.0, -26.0, 48.0, 60.0)
	v = actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, ue(x + w / 2, 3.0, z + d / 2), unreal.Rotator())
	# The default brush is a 200 cm cube.
	v.set_actor_scale3d(unreal.Vector(w * 100 / 200.0, d * 100 / 200.0, 12.0 * 100 / 200.0))
	v.set_actor_label("Navigation")


def lighting():
	sun = actors.spawn_actor_from_class(unreal.DirectionalLight, ue(0, 30, 0), unreal.Rotator(roll=0, pitch=-48, yaw=-35))
	sun.set_actor_label("Soleil")
	lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
	lc.set_editor_property("intensity", 4.0)
	lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
	lc.set_editor_property("atmosphere_sun_light", True)
	sky = actors.spawn_actor_from_class(unreal.SkyLight, ue(10, 8, 7), unreal.Rotator())
	sky.set_actor_label("Ciel")
	sc = sky.get_component_by_class(unreal.SkyLightComponent)
	sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
	sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
	sc.set_editor_property("cubemap", unreal.load_asset(f"{BASE}/Environment/HDR_FarmlandOvercast"))
	sc.set_editor_property("intensity", 1.0)
	dome = mesh_actor(SPHERE, ue(10, 0, 7), unreal.Rotator())
	dome.set_actor_label("Ciel_HDRI")
	dome.set_actor_scale3d(unreal.Vector(3000.0, 3000.0, 3000.0))
	dc = dome.static_mesh_component
	dc.set_material(0, mat("M_Sky"))
	# The profile, not just the flag: a 1.5 km sphere that blocks pushes every spawn out to its surface.
	dc.set_collision_profile_name("NoCollision")
	dc.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
	dc.set_editor_property("cast_shadow", False)
	fog = actors.spawn_actor_from_class(unreal.ExponentialHeightFog, ue(10, 0, 7), unreal.Rotator())
	fog.set_actor_label("Brume")
	pp = actors.spawn_actor_from_class(unreal.PostProcessVolume, ue(10, 3, 7), unreal.Rotator())
	pp.set_editor_property("unbound", True)
	ps = pp.get_editor_property("settings")
	for k, v in (("override_motion_blur_amount", True), ("motion_blur_amount", 0.0),
			("override_auto_exposure_bias", True), ("auto_exposure_bias", -0.5)):
		ps.set_editor_property(k, v)
	pp.set_editor_property("settings", ps)
	pp.set_actor_label("Post")


def main():
	les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
	if assets.does_asset_exist(MAP):
		# Rebuild in place: an asset still known to the registry cannot be replaced by a new level.
		if not les.load_level(MAP):
			raise RuntimeError("load_level failed")
		for a in actors.get_all_level_actors():
			if not isinstance(a, (unreal.WorldSettings, unreal.Brush)) or isinstance(a, unreal.Volume):
				actors.destroy_actor(a)
	elif not les.new_level(MAP):
		raise RuntimeError("new_level failed")
	ground()
	floors()
	doorways = walls()
	stairs()
	doors(doorways)
	starts()
	objectives()
	navigation()
	lighting()
	les.save_current_level()
	log(f"map saved {MAP}, {len(actors.get_all_level_actors())} actors")


# build_showcase.py imports this file for its starts, objectives and navigation.
import builtins
if not getattr(builtins, "BRECHE_LIB", False):
	main()
