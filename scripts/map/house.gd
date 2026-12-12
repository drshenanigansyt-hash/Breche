class_name House
extends Node3D
## Map "Le Pavillon": a two-storey suburban house with a garage, a garden and a street.
## x points east, z points south (the street side), y up. Ground floor at y = 0, upper floor at y = 3.2.

const FLOOR_Y := [0.0, 3.2]
const WALL_H := 3.0
const EXT_T := 0.3
const INT_T := 0.2
const PANEL := 2.0
const DOOR_H := 2.2
const SLAB_SHADER := preload("res://scripts/map/slab.gdshader")
## Room finishes: glazed tiles up to a height [m, colour], striped wallpaper.
const ROOM_TILES := {"Salle de bain": [2.0, Color(0.78, 0.85, 0.87)], "Buanderie": [1.3, Color(0.9, 0.89, 0.86)],
	"Cuisine": [0.0, Color.WHITE]}
const ROOM_PAPER := ["Chambre parentale", "Chambre d'enfant", "Salle à manger"]

## name -> [floor, Rect2(x, z, w, d), floor texture]
const ROOMS := {
	"Cuisine": [0, Rect2(0, 0, 8, 7), "floor_tiles_06"],
	"Salon": [0, Rect2(0, 7, 8, 7), "laminate_floor_02"],
	"Couloir": [0, Rect2(8, 0, 2, 9), "laminate_floor_02"],
	"Salle à manger": [0, Rect2(10, 0, 4, 9), "laminate_floor_02"],
	"Hall": [0, Rect2(8, 9, 6, 5), "floor_tiles_06"],
	"Buanderie": [0, Rect2(14, 0, 6, 6), "floor_tiles_06"],
	"Garage": [0, Rect2(14, 6, 6, 8), "garage_floor"],
	"Bureau": [1, Rect2(0, 0, 8, 7), "laminate_floor_02"],
	"Chambre parentale": [1, Rect2(0, 7, 8, 7), "laminate_floor_02"],
	"Couloir étage": [1, Rect2(8, 0, 2, 9), "laminate_floor_02"],
	"Chambre d'enfant": [1, Rect2(10, 0, 4, 9), "laminate_floor_02"],
	"Palier": [1, Rect2(8, 9, 6, 5), "laminate_floor_02"],
	"Salle de bain": [1, Rect2(14, 0, 6, 6), "floor_tiles_06"],
}

## [floor, axis, fixed, from, to, exterior, openings [[from, to, bottom, top], ...]]
## axis "x": the wall runs along x at z = fixed; axis "z": along z at x = fixed.
const WALLS := [
	[0, "x", 0.0, -0.15, 20.15, true, [[2.4, 3.5, 0, DOOR_H], [5.0, 7.0, 0.95, 2.2], [11.2, 12.8, 0.95, 2.2], [16.5, 17.6, 0, DOOR_H]]],
	[0, "x", 14.0, -0.15, 20.15, true, [[2.0, 4.5, 0.95, 2.2], [9.8, 10.9, 0, DOOR_H], [15.0, 19.0, 0, 2.6]]],
	[0, "z", 0.0, 0.15, 13.85, true, [[1.5, 3.0, 0.95, 2.2], [9.5, 11.5, 0.95, 2.2]]],
	[0, "z", 20.0, 0.15, 13.85, true, [[2.0, 3.5, 0.95, 2.2], [8.0, 9.1, 0, DOOR_H]]],
	[0, "x", 7.0, 0.0, 8.0, false, [[6.2, 7.3, 0, DOOR_H]]],
	[0, "z", 8.0, 0.0, 14.0, false, [[3.0, 4.1, 0, DOOR_H], [10.8, 11.9, 0, DOOR_H]]],
	[0, "z", 10.0, 0.0, 9.0, false, [[4.0, 5.1, 0, DOOR_H]]],
	[0, "x", 9.0, 10.0, 14.0, false, []],
	[0, "z", 14.0, 0.0, 14.0, false, [[2.0, 3.1, 0, DOOR_H]]],
	[0, "x", 6.0, 14.0, 20.0, false, [[16.0, 17.1, 0, DOOR_H]]],
	[1, "x", 0.0, -0.15, 20.15, true, [[2.5, 4.5, 0.95, 2.2], [11.2, 12.8, 0.95, 2.2], [16.5, 18.0, 1.3, 2.2]]],
	[1, "x", 14.0, -0.15, 14.15, true, [[2.0, 4.5, 0.95, 2.2], [9.2, 10.8, 0.95, 2.2]]],
	[1, "z", 0.0, 0.15, 13.85, true, [[2.0, 3.5, 0.95, 2.2], [9.5, 11.5, 0.95, 2.2]]],
	[1, "z", 20.0, 0.15, 6.0, true, [[2.0, 3.5, 1.3, 2.2]]],
	[1, "x", 6.0, 14.0, 20.15, true, []],
	[1, "z", 14.0, 6.0, 13.85, true, []],
	[1, "x", 7.0, 0.0, 8.0, false, [[6.2, 7.3, 0, DOOR_H]]],
	[1, "z", 8.0, 0.0, 14.0, false, [[3.0, 4.1, 0, DOOR_H], [10.8, 11.9, 0, DOOR_H]]],
	[1, "z", 10.0, 0.0, 9.0, false, [[4.0, 5.1, 0, DOOR_H]]],
	[1, "x", 9.0, 10.0, 14.0, false, [[12.9, 13.8, 0, DOOR_H]]],
	[1, "z", 14.0, 0.0, 6.0, false, [[2.0, 3.1, 0, DOOR_H]]],
]

## Stairs in the hall: a ramp rising towards +x along the north wall, landing at the east end.
const STAIR := Rect2(9.6, 9.15, 3.2, 1.5)
const HATCHES := [Rect2(2.5, 10.0, 1.0, 1.0), Rect2(4.0, 2.0, 1.0, 1.0)]

## Bomb sites: two rooms each, bomb positions.
const SITES := [
	{"name": "Rez-de-chaussée", "a": "Cuisine", "a_pos": Vector3(3.0, 0.0, 4.6), "b": "Salon", "b_pos": Vector3(5.6, 0.0, 12.2)},
	{"name": "Étage", "a": "Bureau", "a_pos": Vector3(2.2, 3.2, 1.6), "b": "Chambre parentale", "b_pos": Vector3(5.6, 3.2, 12.0)},
]

const ATTACK_SPAWNS := {
	"Rue": {"pos": Vector3(10.0, 0.0, 31.0), "look": Vector3(10.0, 1.5, 14.0)},
	"Jardin": {"pos": Vector3(10.0, 0.0, -24.0), "look": Vector3(10.0, 1.5, 0.0)},
}

const CAMERAS := [
	{"name": "Façade", "pos": Vector3(0.45, 2.75, 14.45), "look": Vector3(8.0, 0.5, 24.0)},
	{"name": "Jardin", "pos": Vector3(19.55, 2.75, -0.45), "look": Vector3(8.0, 0.5, -12.0)},
	{"name": "Hall", "pos": Vector3(8.4, 2.75, 13.6), "look": Vector3(12.0, 1.0, 9.5)},
	{"name": "Couloir étage", "pos": Vector3(9.6, 5.95, 0.45), "look": Vector3(9.0, 3.6, 9.0)},
	{"name": "Garage", "pos": Vector3(19.6, 2.75, 13.6), "look": Vector3(15.0, 0.5, 7.0)},
]

const BOUNDS := Rect2(-30, -32, 80, 72)
## Hard ground outside (street, pavement, drive, garden path), the rest is grass. Same rects as _ground().
const PAVED := [Rect2(-0.15, -0.15, 20.3, 14.3), Rect2(-30, 20.5, 80, 9.5), Rect2(14.5, 14.15, 5.0, 6.35), Rect2(9.5, 14.15, 1.7, 6.35)]

var walls: Array = []
var hatches: Array = []
var barricade_slots: Array = []
var rappel_routes: Array[Dictionary] = []
var nav_links: Array = []
var nav_region: NavigationRegion3D
var geo: Node3D
var _slab_mats := {}


func build() -> void:
	nav_region = NavigationRegion3D.new()
	nav_region.name = "Nav"
	add_child(nav_region)
	geo = nav_region
	_environment()
	_ground()
	_floors()
	_build_walls()
	_stairs()
	_roofs()
	_furniture()
	_joinery()
	_exterior_props()
	_lights()
	_acoustics()
	_doors()
	_grime()
	_dust()
	_window_links()
	_rappel_routes()
	Assets.apply_graphics()


# ---------------------------------------------------------------- queries

func room_at(p: Vector3) -> String:
	var fl := 1 if p.y > 2.9 else 0
	for room in ROOMS:
		var r: Array = ROOMS[room]
		if r[0] == fl and (r[1] as Rect2).grow(0.05).has_point(Vector2(p.x, p.z)):
			return room
	if p.y > 2.9 and Rect2(14, 6, 6, 8).has_point(Vector2(p.x, p.z)):
		return "Toit du garage"
	if p.z < 0.0:
		return "Jardin"
	if p.z > 20.0:
		return "Rue"
	return "Allée"


func is_inside(p: Vector3) -> bool:
	return ROOMS.has(room_at(p))


## What a foot at `p` stands on, for footsteps and impacts: "wood", "tile", "concrete" or "grass".
func surface_at(p: Vector3) -> String:
	var room := room_at(p)
	if ROOMS.has(room):
		var floor_tex: String = ROOMS[room][2]
		if floor_tex.contains("tiles"):
			return "tile"
		return "wood" if floor_tex.contains("laminate") else "concrete"
	if room == "Toit du garage" or p.y > 1.0:
		return "concrete"
	var xz := Vector2(p.x, p.z)
	for r: Rect2 in PAVED:
		if r.has_point(xz):
			return "concrete"
	return "grass"


func rappel_near(p: Vector3, facing: Vector3) -> Dictionary:
	var best := {}
	var distance := 1.30
	for route in rappel_routes:
		var foot: Vector3 = route.foot
		var outward: Vector3 = route.outward
		if absf(p.y - foot.y) > 0.38 or facing.dot(outward) > -0.43:
			continue
		if (p - foot).dot(outward) < -0.13:
			continue
		var d := Vector2(p.x - foot.x, p.z - foot.z).length()
		if d < distance:
			distance = d
			best = route
	return best


func room_center(room: String) -> Vector3:
	var r: Array = ROOMS[room]
	var rect: Rect2 = r[1]
	return Vector3(rect.get_center().x, FLOOR_Y[r[0]], rect.get_center().y)


func random_point_in_room(room: String, margin := 0.8) -> Vector3:
	var r: Array = ROOMS[room]
	var rect: Rect2 = (r[1] as Rect2).grow(-margin)
	var p := Vector3(randf_range(rect.position.x, rect.end.x), FLOOR_Y[r[0]], randf_range(rect.position.y, rect.end.y))
	return nav_point(p)


func nav_point(p: Vector3) -> Vector3:
	var map := get_world_3d().navigation_map
	if NavigationServer3D.map_get_iteration_id(map) == 0:
		return p
	return NavigationServer3D.map_get_closest_point(map, p)


func site_rooms(site: int) -> Array:
	return [SITES[site].a, SITES[site].b]


## Panels that defenders of `site` should reinforce, best first (outer walls of the two rooms).
func reinforce_targets(site: int) -> Array:
	var rooms := site_rooms(site)
	var out: Array = []
	for w in walls:
		var d := w as Destructible
		if not d.can_reinforce():
			continue
		var touches := false
		for r in d.rooms:
			if r in rooms:
				touches = true
		if not touches:
			continue
		var between_sites: bool = (d.rooms[0] in rooms) and (d.rooms[1] in rooms)
		if not between_sites:
			out.append(d)
	for h in hatches:
		var hd := h as Destructible
		if hd.can_reinforce() and (hd.rooms[0] in rooms or hd.rooms[1] in rooms):
			out.append(hd)
	return out


## Point on the defenders' side of a panel, where a defender stands to reinforce it.
func reinforce_stand_point(d: Destructible, site: int) -> Vector3:
	var rooms := site_rooms(site)
	if d.kind == Destructible.Kind.FLOOR:
		return d.to_global(Vector3(d.width * 0.5, d.height * 0.5, -0.1)) + Vector3(0, 0.1, 0.9)
	var side := 1.0 if d.rooms[0] in rooms else -1.0
	if not (d.rooms[0] in rooms or d.rooms[1] in rooms):
		side = 1.0 if ROOMS.has(d.rooms[0]) else -1.0
	var p := d.to_global(Vector3(d.width * 0.5, 0.0, 0.75 * side))
	return p


# ---------------------------------------------------------------- environment

func _environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := PanoramaSkyMaterial.new()
	sm.panorama = load(Assets.PH + "hdri/farmland_overcast_4k.hdr")
	sky.sky_material = sm
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	env.sky = sky
	env.background_energy_multiplier = 0.77
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.36
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	# AgX: highlights roll off to white the way film does (windows, the sky) instead of clipping to flat
	# colour, and dark corners keep their detail.
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0
	env.tonemap_agx_contrast = 1.18
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.65
	# Light bounced between nearby surfaces on screen: sunlit floors tint walls and ceilings.
	# Screen space only, so it follows breaches and destroyed walls.
	env.ssil_enabled = true
	env.ssil_radius = 4.0
	env.ssil_intensity = 1.4
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.fog_enabled = true
	env.fog_light_color = Color(0.72, 0.75, 0.8)
	env.fog_density = 0.0012
	env.fog_sky_affect = 0.2
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.04
	env.adjustment_contrast = 1.06
	# Screen-space reflections (high quality and up): glossy tiles and laminate catch the windows.
	env.ssr_max_steps = 48
	env.ssr_fade_in = 0.2
	env.ssr_fade_out = 2.5
	env.ssr_depth_tolerance = 0.25
	# Light shafts: a thin volumetric fog lit by the sun and lamps (not by the sky, so rooms stay clear)
	# shows the beams through windows and breaches, and a soft haze outside.
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.012
	env.volumetric_fog_albedo = Color(0.86, 0.88, 0.9)
	env.volumetric_fog_anisotropy = 0.6
	env.volumetric_fog_length = 48.0
	env.volumetric_fog_ambient_inject = 0.0
	env.volumetric_fog_sky_affect = 0.25
	var we := WorldEnvironment.new()
	we.environment = env
	we.add_to_group("world_env")
	# The eye adapts: dim rooms open up, the outside glares through windows, then settles.
	var eye := CameraAttributesPractical.new()
	eye.auto_exposure_enabled = true
	eye.auto_exposure_scale = 0.4
	eye.auto_exposure_speed = 1.0
	# Average luminance clamped to [min, max] * 0.00125: at most x1.5 brighter, x0.77 darker than the manual exposure.
	eye.auto_exposure_min_sensitivity = 215.0
	eye.auto_exposure_max_sensitivity = 415.0
	we.camera_attributes = eye
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.light_color = Color(1.0, 0.96, 0.9)
	sun.light_energy = 1.14
	sun.light_angular_distance = 1.20
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 65.0
	sun.rotation_degrees = Vector3(-48, -32, 0)
	add_child(sun)


# ---------------------------------------------------------------- geometry helpers

func _box(center: Vector3, size: Vector3, mat: Material, collide := true, parent: Node3D = null, layer := Assets.L_WORLD) -> Node3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	if not collide:
		mi.position = center
		(parent if parent else geo).add_child(mi)
		return mi
	var body := StaticBody3D.new()
	body.collision_layer = layer
	body.collision_mask = 0
	body.position = center
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	body.add_child(cs)
	body.add_child(mi)
	(parent if parent else geo).add_child(body)
	return body


## Splits `full` (x, z) into rectangles that avoid every rectangle in `holes`.
func _rects_without(full: Rect2, holes: Array) -> Array:
	var xs: Array = [full.position.x, full.end.x]
	for h in holes:
		var hr := (h as Rect2).intersection(full)
		if hr.has_area():
			xs.append(hr.position.x)
			xs.append(hr.end.x)
	xs.sort()
	var out: Array = []
	for i in xs.size() - 1:
		var x0: float = xs[i]
		var x1: float = xs[i + 1]
		if x1 - x0 < 0.001:
			continue
		var zs: Array = [full.position.y, full.end.y]
		var blocked: Array = []
		for h in holes:
			var hr := (h as Rect2).intersection(full)
			if hr.has_area() and hr.position.x < x1 - 0.001 and hr.end.x > x0 + 0.001:
				blocked.append(Vector2(hr.position.y, hr.end.y))
				zs.append(hr.position.y)
				zs.append(hr.end.y)
		zs.sort()
		for j in zs.size() - 1:
			var z0: float = zs[j]
			var z1: float = zs[j + 1]
			if z1 - z0 < 0.001:
				continue
			var mid := (z0 + z1) * 0.5
			var inside := false
			for b in blocked:
				if mid > b.x and mid < b.y:
					inside = true
			if not inside:
				out.append(Rect2(x0, z0, x1 - x0, z1 - z0))
	return out


func _slab_mat(top: String, bottom: String, top_scale := 0.5, tint := Color.WHITE) -> ShaderMaterial:
	var key := top + "|" + bottom + "|" + str(top_scale) + str(tint)
	if _slab_mats.has(key):
		return _slab_mats[key]
	var m := ShaderMaterial.new()
	m.shader = SLAB_SHADER
	for pair in [["top", top], ["bottom", bottom]]:
		m.set_shader_parameter("albedo_" + pair[0], Assets.tex(pair[1], "diff"))
		m.set_shader_parameter("normal_" + pair[0], Assets.tex(pair[1], "nor_gl"))
		m.set_shader_parameter("arm_" + pair[0], Assets.tex(pair[1], "arm"))
	m.set_shader_parameter("scale_top", top_scale)
	m.set_shader_parameter("scale_bottom", 0.4)
	m.set_shader_parameter("tint_top", tint)
	m.set_shader_parameter("paint_bottom", 0.8 if bottom == "plastered_wall_04" else 0.0)
	_slab_mats[key] = m
	return m


# ---------------------------------------------------------------- ground, floors, roofs

func _ground() -> void:
	var house := Rect2(-0.15, -0.15, 20.3, 14.3)
	var street := Rect2(BOUNDS.position.x, 22.0, BOUNDS.size.x, 8.0)
	var walk := Rect2(BOUNDS.position.x, 20.5, BOUNDS.size.x, 1.5)
	var drive := Rect2(14.5, 14.15, 5.0, 6.35)
	var path := Rect2(9.5, 14.15, 1.7, 6.35)
	var grass := _rects_without(BOUNDS, [house, street, walk, drive, path])
	var grass_mat := _slab_mat("leafy_grass", "leafy_grass", 0.36, Color(0.56, 0.65, 0.48))
	grass_mat.set_shader_parameter("ground_variation", 0.17)
	for r in grass:
		_box(Vector3(r.get_center().x, -0.25, r.get_center().y), Vector3(r.size.x, 0.5, r.size.y), grass_mat)
	_grass_tufts(grass)
	_box(Vector3(street.get_center().x, -0.24, street.get_center().y), Vector3(street.size.x, 0.5, street.size.y), _slab_mat("clean_asphalt", "clean_asphalt", 0.2))
	var concrete := _slab_mat("garage_floor", "garage_floor", 0.3)
	for r in [walk, drive, path]:
		_box(Vector3(r.get_center().x, -0.24, r.get_center().y), Vector3(r.size.x, 0.5, r.size.y), concrete)
	var curb := Assets.flat(Color(0.52, 0.51, 0.47), 0.94)
	for z: float in [22.0, 30.0]:
		for i in 40:
			_box(Vector3(BOUNDS.position.x + i * 2.0 + 1.0, 0.035, z), Vector3(1.988, 0.09, 0.23), curb, false)
	var road_paint := Assets.flat(Color(0.68, 0.67, 0.59), 0.92)
	for i in 15:
		_box(Vector3(-25.0 + i * 5.0, 0.012, 26.0), Vector3(2.35, 0.004, 0.09), road_paint, false)
	var earth := _slab_mat("leafy_grass", "leafy_grass", 0.72, Color(0.42, 0.32, 0.22))
	for bed: Vector3 in [Vector3(3.2, 0.02, 15.0), Vector3(12.8, 0.02, 15.0), Vector3(23.4, 0.02, 13.7)]:
		_box(bed, Vector3(2.8, 0.07, 0.9), earth, false)
		_box(bed + Vector3(0, 0.018, 0.47), Vector3(2.86, 0.12, 0.08), curb, false)
		for offset: float in [-0.86, 0.0, 0.86]:
			_place("potted_plant_01", bed + Vector3(offset, 0.035, 0), 67.0 + offset * 40.0, false)
	# Map limits (invisible) and a wooden fence around the garden.
	var b := BOUNDS
	for wall in [Rect2(b.position.x - 1, b.position.y - 1, b.size.x + 2, 1), Rect2(b.position.x - 1, b.end.y, b.size.x + 2, 1),
			Rect2(b.position.x - 1, b.position.y, 1, b.size.y), Rect2(b.end.x, b.position.y, 1, b.size.y)]:
		var body := StaticBody3D.new()
		body.collision_layer = Assets.L_WORLD
		body.position = Vector3(wall.get_center().x, 5.0, wall.get_center().y)
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(wall.size.x, 10.0, wall.size.y)
		cs.shape = bs
		body.add_child(cs)
		add_child(body)
	var planks := Assets.pbr("brown_planks_05", 0.7)
	for seg in [[Vector2(-10, -16), Vector2(8.2, -16)], [Vector2(11.8, -16), Vector2(30, -16)],
			[Vector2(-10, -16), Vector2(-10, 0)], [Vector2(30, -16), Vector2(30, 0)]]:
		var a: Vector2 = seg[0]
		var c: Vector2 = seg[1]
		var mid := (a + c) * 0.5
		var size := Vector3(maxf(absf(c.x - a.x), 0.1), 1.6, maxf(absf(c.y - a.y), 0.1))
		_box(Vector3(mid.x, 0.8, mid.y), size, planks)


## Grass tufts on the lawns around the house: blade clusters in one MultiMesh per 8 m chunk, no collision
## (the navmesh reads static colliders only), no shadows, hidden past 40 m. Seeded: the same every match.
const TUFT_AREA := Rect2(-14, -22, 48, 62)
const TUFT_DENSITY := 3.5


func _grass_tufts(areas: Array) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for k in 9:
		var a := rng.randf() * TAU
		var dir := Vector3(cos(a), 0, sin(a))
		var side := Vector3(-dir.z, 0, dir.x) * rng.randf_range(0.008, 0.014)
		var base := Vector3(rng.randf_range(-0.08, 0.08), -0.01, rng.randf_range(-0.08, 0.08))
		var tip := base + dir * rng.randf_range(0.03, 0.09) + Vector3(0, rng.randf_range(0.1, 0.22), 0)
		# Both windings, each lit with an upward normal (a culled-off back face would flip it down and go black).
		for w in [-1.0, 1.0]:
			st.set_normal(Vector3.UP)
			st.set_color(Color(0.2, 0.25, 0.1))
			st.add_vertex(base - side * w)
			st.add_vertex(base + side * w)
			st.set_color(Color(0.43, 0.49, 0.21))
			st.add_vertex(tip)
	var mesh := st.commit()
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.roughness = 0.9
	mesh.surface_set_material(0, mat)
	var chunks := {}
	for r: Rect2 in areas:
		var area := r.intersection(TUFT_AREA)
		if area.get_area() <= 0.0:
			continue
		for i in int(area.get_area() * TUFT_DENSITY):
			var p := Vector2(rng.randf_range(area.position.x, area.end.x), rng.randf_range(area.position.y, area.end.y))
			var key := Vector2i(floori(p.x / 8.0), floori(p.y / 8.0))
			if not chunks.has(key):
				chunks[key] = []
			var basis := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(0.7, 1.4))
			(chunks[key] as Array).append(Transform3D(basis, Vector3(p.x, 0.0, p.y)))
	for key: Vector2i in chunks:
		var xfs: Array = chunks[key]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = xfs.size()
		for i in xfs.size():
			mm.set_instance_transform(i, xfs[i])
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mmi.visibility_range_end = 40.0
		add_child(mmi)


func _floors() -> void:
	# Ground floor: one slab per room (y -0.2 .. 0), garage included.
	for room in ROOMS:
		var r: Array = ROOMS[room]
		var rect: Rect2 = r[1]
		var mat := _slab_mat(r[2], "plastered_wall_04", 0.45 if r[2] != "floor_tiles_06" else 0.6)
		if r[0] == 0:
			_box(Vector3(rect.get_center().x, -0.1, rect.get_center().y), Vector3(rect.size.x, 0.2, rect.size.y), mat)
		else:
			var holes: Array = [STAIR]
			holes.append_array(HATCHES)
			for piece in _rects_without(rect, holes):
				_box(Vector3(piece.get_center().x, 3.1, piece.get_center().y), Vector3(piece.size.x, 0.2, piece.size.y), mat)
	# Garage roof (flat) and the ceiling of the upper floor.
	_box(Vector3(17.0, 3.1, 10.0), Vector3(6.0, 0.2, 8.0), _slab_mat("clean_asphalt", "plastered_wall_04", 0.3))
	var ceil := _slab_mat("clean_asphalt", "plastered_wall_04", 0.3)
	_box(Vector3(7.0, 6.3, 7.0), Vector3(14.3, 0.2, 14.3), ceil)
	_box(Vector3(17.075, 6.3, 3.0), Vector3(5.85, 0.2, 6.3), ceil)
	# Hatches: breakable floor panels on the upper floor.
	for h in HATCHES:
		var rect: Rect2 = h
		var d := Destructible.new()
		d.setup(Destructible.Kind.FLOOR, rect.size.x, rect.size.y, 0.2, 0.25, [], {"a": "plastered_wall_04", "tint_a": Color(1.45, 1.43, 1.37), "b": "laminate_floor_02", "scale_b": 0.45})
		d.transform = Transform3D(Basis(Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(0, -1, 0)), Vector3(rect.position.x, 3.1, rect.position.y))
		var below := room_at(Vector3(rect.get_center().x, 0.5, rect.get_center().y))
		var above := room_at(Vector3(rect.get_center().x, 3.5, rect.get_center().y))
		d.rooms = [below, above]
		d.reinforceable = true
		d.name = "Trappe_" + above
		geo.add_child(d)
		d.changed.connect(_on_surface_changed.bind(d))
		hatches.append(d)


func _roofs() -> void:
	var tiles := Assets.pbr("grey_roof_tiles", 0.5).duplicate() as StandardMaterial3D
	tiles.cull_mode = BaseMaterial3D.CULL_DISABLED
	tiles.albedo_color = Color(0.67, 0.68, 0.69)
	tiles.normal_scale = 0.65
	var brick := Assets.pbr("red_brick_03", 0.5).duplicate() as StandardMaterial3D
	brick.cull_mode = BaseMaterial3D.CULL_DISABLED
	_gable(Rect2(-0.5, -0.5, 15.0, 15.0), 6.4, 8.8, tiles, brick)
	_gable(Rect2(14.3, -0.5, 6.2, 7.0), 6.4, 7.9, tiles, brick)


## A gable roof whose ridge runs along x. Visual only: the flat ceiling slab carries the collision.
func _gable(r: Rect2, eave: float, ridge: float, roof_mat: Material, gable_mat: Material) -> void:
	var zc := r.get_center().y
	var x0 := r.position.x
	var x1 := r.end.x
	var z0 := r.position.y
	var z1 := r.end.y
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for q in [[Vector3(x0, eave, z1), Vector3(x1, eave, z1), Vector3(x1, ridge, zc), Vector3(x0, ridge, zc)],
			[Vector3(x1, eave, z0), Vector3(x0, eave, z0), Vector3(x0, ridge, zc), Vector3(x1, ridge, zc)]]:
		for idx in [0, 2, 1, 0, 3, 2]:
			st.add_vertex(q[idx])
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = roof_mat
	geo.add_child(mi)
	var gt := SurfaceTool.new()
	gt.begin(Mesh.PRIMITIVE_TRIANGLES)
	for x in [x0 + 0.5, x1 - 0.5]:
		gt.add_vertex(Vector3(x, eave - 0.2, z0 + 0.5))
		gt.add_vertex(Vector3(x, ridge - 0.4, zc))
		gt.add_vertex(Vector3(x, eave - 0.2, z1 - 0.5))
	gt.generate_normals()
	var gm := MeshInstance3D.new()
	gm.mesh = gt.commit()
	gm.material_override = gable_mat
	geo.add_child(gm)
	var gutter := Assets.flat(Color(0.17, 0.179, 0.183), 0.52, 0.24)
	for z: float in [z0, z1]:
		_box(Vector3(r.get_center().x, eave - 0.08, z), Vector3(r.size.x, 0.13, 0.18), gutter, false)
	var ridge_cap := Assets.flat(Color(0.25, 0.255, 0.25), 0.8)
	_box(Vector3(r.get_center().x, ridge, zc), Vector3(r.size.x, 0.12, 0.19), ridge_cap, false)


func _stairs() -> void:
	var wood := Assets.pbr("laminate_floor_02", 0.6)
	var rise: float = FLOOR_Y[1]
	var run := STAIR.size.x
	var angle := atan2(rise, run)
	var length := sqrt(rise * rise + run * run)
	# Walkable ramp (collision), rising towards +x.
	var body := StaticBody3D.new()
	body.collision_layer = Assets.L_WORLD
	var basis := Basis(Vector3.BACK, angle)
	var mid := Vector3(STAIR.get_center().x, rise * 0.5, STAIR.get_center().y)
	body.transform = Transform3D(basis, mid - basis.y * 0.1)
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(length, 0.2, STAIR.size.y)
	cs.shape = bs
	body.add_child(cs)
	geo.add_child(body)
	# Visible steps, solid down to the floor.
	var steps := 16
	var depth := run / steps
	for k in steps:
		var top := (k + 1) * rise / steps
		var x := STAIR.position.x + (k + 0.5) * depth
		_box(Vector3(x, top * 0.5, STAIR.get_center().y), Vector3(depth, top, STAIR.size.y), wood, false)
		if k > 0:
			# Invisible block under the ramp, so nobody walks beneath the stairs.
			var low := k * rise / steps
			_box(Vector3(x, low * 0.5, STAIR.get_center().y), Vector3(depth, low, STAIR.size.y - 0.02), wood, true).get_child(1).queue_free()
	# Railings around the stairwell on the upper floor (the top of the ramp opens onto the landing, east).
	_railing(Vector2(STAIR.position.x, STAIR.end.y + 0.04), Vector2(STAIR.end.x - 0.8, STAIR.end.y + 0.04), rise)
	_railing(Vector2(STAIR.position.x - 0.04, STAIR.position.y), Vector2(STAIR.position.x - 0.04, STAIR.end.y), rise)
	_railing(Vector2(STAIR.position.x, STAIR.position.y - 0.04), Vector2(10.0, STAIR.position.y - 0.04), rise)


func _railing(a: Vector2, b: Vector2, floor_y: float) -> void:
	var along_x := absf(b.x - a.x) > absf(b.y - a.y)
	var length := a.distance_to(b)
	var center := (a + b) * 0.5
	var horizontal := Vector3(length + 0.052, 0.05, 0.064) if along_x else Vector3(0.064, 0.05, length + 0.052)
	var hitbox := _box(Vector3(center.x, floor_y + 0.50, center.y), Vector3(horizontal.x, 1.0, horizontal.z), null)
	hitbox.get_child(1).queue_free()
	var cap := Assets.pbr("brown_planks_05", 0.9, true, Color(0.56, 0.45, 0.36))
	var metal := Assets.flat(Color(0.12, 0.13, 0.13), 0.46, 0.68)
	_box(Vector3(center.x, floor_y + 0.975, center.y), horizontal, cap, false)
	_box(Vector3(center.x, floor_y + 0.10, center.y), horizontal * Vector3(0.99, 0.62, 0.99), metal, false)
	var count := maxi(2, ceili(length / 0.14))
	for i in count + 1:
		var point := a.lerp(b, float(i) / count)
		var d := 0.048 if i == 0 or i == count else 0.028
		_box(Vector3(point.x, floor_y + 0.5, point.y), Vector3(d, 1.0, d), metal, false)


# ---------------------------------------------------------------- walls

func _build_walls() -> void:
	for wdef in WALLS:
		var fl: int = wdef[0]
		var axis: String = wdef[1]
		var fixed: float = wdef[2]
		var from: float = wdef[3]
		var to: float = wdef[4]
		var exterior: bool = wdef[5]
		var openings: Array = wdef[6]
		var t := EXT_T if exterior else INT_T
		# Cut the wall into panels of about PANEL metres, keeping every opening inside one panel.
		var cuts: Array = [from]
		var n := maxi(1, roundi((to - from) / PANEL))
		var step := (to - from) / n
		for k in range(1, n):
			var c := from + k * step
			for o in openings:
				if c > o[0] - 0.3 and c < o[1] + 0.3:
					c = o[1] + 0.3 if c - o[0] > o[1] - c else o[0] - 0.3
			if c > cuts.back() + 0.5 and c < to - 0.5:
				cuts.append(c)
		cuts.append(to)
		for k in cuts.size() - 1:
			var a: float = cuts[k]
			var b: float = cuts[k + 1]
			var local_openings: Array = []
			var has_door := false
			for o in openings:
				if o[1] > a and o[0] < b:
					local_openings.append(Rect2(o[0] - a, o[2], o[1] - o[0], o[3] - o[2]))
					has_door = has_door or o[2] < 0.1
					_add_barricade_slot(fl, axis, fixed, o, t, exterior)
			_make_panel(fl, axis, fixed, a, b, t, exterior, local_openings, local_openings.is_empty())


func _make_panel(fl: int, axis: String, fixed: float, a: float, b: float, t: float, exterior: bool, openings: Array, can_reinforce: bool) -> void:
	var d := Destructible.new()
	var y0: float = FLOOR_Y[fl]
	var xf: Transform3D
	if axis == "x":
		xf = Transform3D(Basis(), Vector3(a, y0, fixed))
	else:
		xf = Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3(fixed, y0, a))
	var mid := xf * Vector3((b - a) * 0.5, 1.2, 0.0)
	var normal := xf.basis.z
	var room_front := room_at(mid + normal * 0.6)
	var room_back := room_at(mid - normal * 0.6)
	var style := {"a": "plastered_wall_04", "b": "plastered_wall_04", "scale_a": 0.5, "scale_b": 0.5}
	var tints := [Color(1.0, 0.97, 0.92), Color(0.86, 0.9, 0.95), Color(0.95, 0.9, 0.82), Color(0.9, 0.95, 0.88)]
	style["tint_a"] = tints[absi(room_front.hash()) % tints.size()]
	style["tint_b"] = tints[absi(room_back.hash()) % tints.size()]
	for side: Array in [["a", room_front], ["b", room_back]]:
		var tiles: Array = ROOM_TILES.get(side[1], [0.0, Color.WHITE])
		style["tile_h_" + side[0]] = tiles[0]
		style["tile_tint_" + side[0]] = tiles[1]
		style["paper_" + side[0]] = 1.0 if side[1] in ROOM_PAPER else 0.0
	if exterior:
		if ROOMS.has(room_front):
			style["b"] = "red_brick_03"
			style["tint_b"] = Color.WHITE
			style["scale_b"] = 0.45
		else:
			style["a"] = "red_brick_03"
			style["tint_a"] = Color.WHITE
			style["scale_a"] = 0.45
	d.setup(Destructible.Kind.EXTERIOR if exterior else Destructible.Kind.WALL, b - a, WALL_H, t, 0.25, openings, style)
	d.transform = xf
	d.rooms = [room_front, room_back]
	d.openings = openings
	d.reinforceable = can_reinforce
	d.name = "Mur_%s_%s" % [room_front, room_back]
	geo.add_child(d)
	d.changed.connect(_on_surface_changed.bind(d))
	walls.append(d)


func _add_barricade_slot(fl: int, axis: String, fixed: float, o: Array, t: float, exterior: bool) -> void:
	if o[1] - o[0] > 3.0:
		return
	var y0: float = FLOOR_Y[fl]
	var basis := Basis() if axis == "x" else Basis(Vector3.UP, -PI / 2.0)
	var origin := Vector3(o[0], y0 + o[2], fixed) if axis == "x" else Vector3(fixed, y0 + o[2], o[0])
	var center := origin + basis * Vector3((o[1] - o[0]) * 0.5, (o[3] - o[2]) * 0.5, 0)
	var front := room_at(center + basis.z * 0.8 + Vector3(0, 0.5 - (o[3] - o[2]) * 0.5, 0))
	var back := room_at(center - basis.z * 0.8 + Vector3(0, 0.5 - (o[3] - o[2]) * 0.5, 0))
	barricade_slots.append({
		"xf": Transform3D(basis, origin), "w": o[1] - o[0], "h": o[3] - o[2], "window": o[2] > 0.1,
		"center": center, "rooms": [front, back], "floor": fl, "exterior": exterior, "node": null, "thickness": t,
		"door": null,
	})


func _rappel_routes() -> void:
	for slot: Dictionary in barricade_slots:
		if not slot.exterior or not slot.window or slot.floor != 1 or slot.h < 1.15:
			continue
		var xf: Transform3D = slot.xf
		var outward := -xf.basis.z if ROOMS.has(slot.rooms[0]) else xf.basis.z
		var midpoint: Vector3 = slot.center
		var stand := midpoint + outward * (EXT_T * 0.5 + 0.44)
		stand.y = 0.055
		rappel_routes.append({
			"foot": stand,
			"outward": outward,
			"tangent": Vector3.UP.cross(outward),
			"width": maxf(0.0, float(slot.w) * 0.5 - 0.44),
			"entry_y": xf.origin.y + 0.14,
			"anchor": Vector3(midpoint.x, FLOOR_Y[1] + WALL_H + 0.13, midpoint.z) + outward * 0.27,
			"slot": slot,
		})


## A door in every doorway up to 1.6 m wide (not the garage). The front doors start shut, some
## inside ones too; they open into the room (inside ones toward the front of their slot).
func _doors() -> void:
	for slot: Dictionary in barricade_slots:
		if slot.window or float(slot.w) > 1.6:
			continue
		var d := Door.new()
		var swing := 1.0
		if slot.exterior and not ROOMS.has(slot.rooms[0]):
			swing = -1.0
		d.setup(slot, swing, not slot.exterior and randf() < 0.6)
		geo.add_child(d)
		slot.door = d


## The door the operator at `from` is looking at, within reach.
func door_facing(from: Vector3, dir: Vector3, reach := 1.9) -> Door:
	var q := PhysicsRayQueryParameters3D.create(from, from + dir * reach, Assets.L_WORLD | Assets.L_BARRICADE)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if hit.is_empty():
		return null
	return hit.collider as Door


## Wooden barricade in a doorway or window.
func place_barricade(slot: Dictionary) -> Destructible:
	if slot.node != null and is_instance_valid(slot.node) and not (slot.node as Destructible).is_open():
		return null
	if slot.get("door") != null and is_instance_valid(slot.door):
		(slot.door as Door).set_open(true, true)
	var d := Destructible.new()
	d.setup(Destructible.Kind.BARRICADE, slot.w, slot.h, 0.06, 0.3, [], {"a": "brown_planks_05", "b": "brown_planks_05", "scale_a": 0.9, "scale_b": 0.9})
	d.transform = slot.xf
	d.rooms = slot.rooms
	d.name = "Barricade"
	add_child(d)
	slot.node = d
	Assets.play3d("barricade", slot.center, 0.0, 30.0)
	return d


func barricade_slot_near(p: Vector3, max_dist := 1.6) -> Dictionary:
	var best := {}
	var best_d := max_dist
	for s in barricade_slots:
		var c: Vector3 = s.center
		var dd := Vector2(c.x - p.x, c.z - p.z).length()
		if absf(c.y - p.y) < 2.0 and dd < best_d:
			best_d = dd
			best = s
	return best


## Intact barricades block bots: returns one that is within `dist` of p.
func blocking_barricade(p: Vector3, dist := 1.0) -> Destructible:
	for s in barricade_slots:
		var n = s.node
		if n != null and is_instance_valid(n) and not (n as Destructible).is_open():
			var c: Vector3 = s.center
			if Vector2(c.x - p.x, c.z - p.z).length() < dist and absf(c.y - p.y) < 2.0:
				return n
	return null


# ---------------------------------------------------------------- navigation

func bake_navigation() -> void:
	var nm := NavigationMesh.new()
	nm.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nm.geometry_collision_mask = Assets.L_WORLD
	nm.cell_size = 0.15
	nm.cell_height = 0.1
	nm.agent_radius = 0.3
	nm.agent_height = 1.7
	nm.agent_max_climb = 0.3
	nm.agent_max_slope = 50.0
	nm.filter_baking_aabb = AABB(Vector3(BOUNDS.position.x, -1.0, BOUNDS.position.y), Vector3(BOUNDS.size.x, 6.0, BOUNDS.size.y))
	var map := get_world_3d().navigation_map
	NavigationServer3D.map_set_cell_size(map, 0.15)
	NavigationServer3D.map_set_cell_height(map, 0.1)
	nav_region.navigation_mesh = nm
	nav_region.bake_navigation_mesh(false)


func _link(a: Vector3, b: Vector3, kind: String, bidirectional := true) -> void:
	var l := NavigationLink3D.new()
	l.bidirectional = bidirectional
	l.start_position = a
	l.end_position = b
	add_child(l)
	nav_links.append({"a": a, "b": b, "kind": kind, "node": l})


func _window_links() -> void:
	for s in barricade_slots:
		if s.window and s.floor == 0:
			var xf: Transform3D = s.xf
			var c: Vector3 = s.center
			var base := Vector3(c.x, FLOOR_Y[0] + 0.05, c.z)
			_link(base + xf.basis.z * 0.9, base - xf.basis.z * 0.9, "window")


func link_at(p: Vector3, max_dist := 0.6) -> Dictionary:
	for l in nav_links:
		if (l.a as Vector3).distance_to(p) < max_dist or (l.b as Vector3).distance_to(p) < max_dist:
			return l
	return {}


func _on_surface_changed(d: Destructible) -> void:
	if d.kind == Destructible.Kind.FLOOR:
		if not d.floor_opened and d.intact_ratio() < 0.45:
			d.floor_opened = true
			var top := d.to_global(Vector3(d.width * 0.5, d.height * 0.5, -0.2))
			_link(top + Vector3(0, 0.05, 0), Vector3(top.x, FLOOR_Y[0] + 0.05, top.z), "hatch", false)
		return
	for run in d.walkable_holes():
		var known := false
		for k in d.nav_holes:
			if run[0] < k[1] and run[1] > k[0]:
				known = true
		if known:
			continue
		d.nav_holes.append(run)
		var mid := (float(run[0]) + float(run[1])) * 0.5
		var a := d.to_global(Vector3(mid, 0.05, 0.75))
		var b := d.to_global(Vector3(mid, 0.05, -0.75))
		_link(a, b, "hole")


# ---------------------------------------------------------------- furniture and props

## Some Poly Haven models are not authored at real scale: wanted height in metres.
const PROP_HEIGHT := {"steel_frame_shelves_01": 2.0}


## Small things that move when pushed, shot or blown: id -> mass in kg.
const LOOSE := {"cardboard_box_01": 4.0, "korean_fire_extinguisher_01": 9.0, "office_chair": 12.0, "wooden_crate_01": 15.0}


func _place(id: String, pos: Vector3, rot_deg := 0.0, collide := true, own := false) -> Node3D:
	var n := Assets.prop(id, collide or LOOSE.has(id), Assets.L_WORLD, PROP_HEIGHT.get(id, 0.0), own, float(LOOSE.get(id, 0.0)))
	n.position = pos
	n.rotation_degrees.y = rot_deg
	geo.add_child(n)
	return n


func _furniture() -> void:
	var y1: float = FLOOR_Y[1]
	# Salon
	_place("Sofa_01", Vector3(3.0, 0, 7.55), 0)
	_place("CoffeeTable_01", Vector3(3.0, 0, 9.3))
	_place("drawer_cabinet", Vector3(3.0, 0, 13.6), 180)
	_place("Television_01", Vector3(3.0, 0.8, 13.6), 180, false)
	_place("ArmChair_01", Vector3(6.4, 0, 9.6), -90)
	_place("potted_plant_01", Vector3(0.6, 0, 13.4))
	_place("Shelf_01", Vector3(7.6, 0, 8.4), -90)
	# Cuisine: fitted units, fridge, stove, clutter on the worktop.
	_kitchen()
	_place("WoodenTable_01", Vector3(4.2, 0, 4.2))
	_place("korean_fire_extinguisher_01", Vector3(7.6, 0, 6.6), 0, false)
	_place("cardboard_box_01", Vector3(0.6, 0, 6.3))
	# Salle à manger
	_place("WoodenTable_01", Vector3(12.0, 0, 4.5), 90)
	_place("side_table_01", Vector3(13.5, 0, 8.4))
	# Hall
	_place("side_table_01", Vector3(8.6, 0, 13.4))
	_place("potted_plant_01", Vector3(11.8, 0, 13.4))
	# Buanderie
	_place("steel_frame_shelves_01", Vector3(19.4, 0, 1.2), -90)
	_place("Barrel_01", Vector3(15.0, 0, 0.8))
	_place("cardboard_box_01", Vector3(19.2, 0, 5.2))
	# Garage
	_place("covered_car", Vector3(17.0, 0, 10.2), 0)
	_place("steel_frame_shelves_01", Vector3(14.6, 0, 9.0), 90)
	_place("wooden_crate_01", Vector3(19.3, 0, 6.8))
	_place("cardboard_box_01", Vector3(19.4, 0, 7.8))
	_place("mounted_fluorescent_lights", Vector3(17.0, 2.95, 10.0), 0, false)
	# Bureau
	_place("metal_office_desk", Vector3(4.6, y1, 0.75), 0)
	_place("wooden_bookshelf_worn", Vector3(0.45, y1, 5.4), 90)
	_place("cardboard_box_01", Vector3(7.4, y1, 0.6))
	# Chambre parentale
	_place("old_bed_frame", Vector3(3.2, y1, 8.6), 0)
	_place("side_table_01", Vector3(1.4, y1, 7.5))
	_place("drawer_cabinet", Vector3(7.5, y1, 13.3), -90)
	_place("ArmChair_01", Vector3(1.2, y1, 13.0), 45)
	# Chambre d'enfant
	_place("old_bed_frame", Vector3(12.5, y1, 2.0), -90)
	_place("Shelf_01", Vector3(10.4, y1, 7.6), 90)
	_place("cardboard_box_01", Vector3(13.4, y1, 6.0))
	# Salle de bain: sink under the north wall, tub along the south wall, toilet against the east wall.
	_place("sink_vanity", Vector3(15.0, y1, 0.451), 180, true, true)
	_place("bathtub", Vector3(18.75, y1, 5.4), 0, true, true)
	_place("toilet", Vector3(19.539, y1, 1.0), 90, true, true)
	# Palier
	_place("potted_plant_01", Vector3(8.6, y1, 13.4))
	# Wardrobes, office chair and screen, floor lamp, bathroom mirror and towel rail.
	_place("wardrobe", Vector3(5.2, y1, 7.1 + 0.318), 180, true, true)
	_place("wardrobe", Vector3(13.9 - 0.318, y1, 4.8), 90, true, true)
	_place("office_chair", Vector3(4.6, y1, 1.75), 10, true, true)
	_place("monitor", Vector3(4.6, y1 + 0.79, 0.62), 180, false, true)
	_place("floor_lamp", Vector3(0.55, 0, 7.55), 0, true, true)
	var glow := OmniLight3D.new()
	glow.light_color = Color(1.0, 0.78, 0.52)
	glow.light_energy = 0.6
	glow.omni_range = 3.5
	glow.position = Vector3(0.55, 1.45, 7.55)
	geo.add_child(glow)
	_hang("mirror", "x", 0.0, 15.0, y1 + 1.0, 1)
	_hang("towel_rail", "z", 14.0, 4.6, y1 + 0.9, 1)
	# Rugs and books.
	_place("rug", Vector3(3.0, 0.002, 9.4), 0, false, true)
	_place("rug", Vector3(3.2, y1 + 0.002, 10.6), 0, false, true)
	for b: Array in [[Vector3(7.47, 0.64, 8.4), 90.0], [Vector3(7.47, 1.2, 8.3), 90.0],
			[Vector3(0.5, y1 + 0.65, 5.4), -90.0], [Vector3(0.5, y1 + 1.25, 5.5), -90.0]]:
		_place("books", b[0], b[1], false, true)
	# Bedside lamps on side tables.
	for spot: Vector3 in [Vector3(1.4, y1, 7.5), Vector3(8.6, 0, 13.4)]:
		_lamp_on(spot)
	# Ceiling lights, flush under the ceiling (the garage has its strip light).
	for room in ROOMS:
		if room != "Garage":
			var c := room_center(room)
			_place("ceiling_light", Vector3(c.x, c.y + WALL_H - 0.05, c.z), 0, false, true)
	_wall_decor()


## Props hung on walls: id -> [half depth, height] (back on local +Z, centred on the base).
const HANG := {
	"radiator": [0.056, 0.566], "wall_outlet": [0.014, 0.086], "wall_switch": [0.018, 0.09],
	"picture_frame": [0.023, 0.448], "curtains": [0.072, 1.613],
	"kitchen_wall": [0.188, 0.7], "backsplash": [0.0065, 0.6],
	"mirror": [0.06, 0.935], "towel_rail": [0.042, 0.513],
}

## Kitchen base units [model, position along the wall]: north wall (inner face z = 0.15, sink under the
## window) and east wall (inner face x = 7.9). Splashback tiles and wall cabinets hang above them.
const KITCHEN_NORTH := [["kitchen_base", 1.8], ["kitchen_drawers", 3.9], ["kitchen_base", 4.5],
	["kitchen_base", 5.1], ["kitchen_sink", 6.0], ["kitchen_base", 6.9], ["kitchen_drawers", 7.5]]
const KITCHEN_EAST := [["kitchen_drawers", 1.08], ["kitchen_base", 1.68], ["kitchen_base", 2.28]]
const BASE_HALF_DEPTH := 0.32


func _kitchen() -> void:
	for k: Array in KITCHEN_NORTH:
		_place(k[0], Vector3(k[1], 0, 0.15 + BASE_HALF_DEPTH), 180, true, true)
	for k: Array in KITCHEN_EAST:
		_place(k[0], Vector3(7.9 - BASE_HALF_DEPTH, 0, k[1]), 90, true, true)
	_place("fridge", Vector3(0.45, 0, 0.15 + 0.343), 180, true, true)
	_place("electric_stove", Vector3(1.2, 0, 0.47), 0)
	_place("counter_clutter", Vector3(4.2, 0.9, 0.32), 180, false, true)
	var spots := [Vector3(-0.25, 0.3, 0), Vector3(0.25, 0.3, 0)]
	for u: float in [1.2, 1.8, 3.9, 4.5, 7.5]:
		_hang("backsplash", "x", 0.0, u, 0.9, 1, spots)
	for u: float in [0.48, 1.08, 1.68, 2.28]:
		_hang("backsplash", "z", 8.0, u, 0.9, -1, spots)
	for u: float in [1.8, 3.9, 4.5, 7.5]:
		_hang("kitchen_wall", "x", 0.0, u, 1.5, 1, spots)
	for u: float in [1.08, 1.68, 2.28]:
		_hang("kitchen_wall", "z", 8.0, u, 1.5, -1, spots)

## Hung props still up: [node, [[Destructible, cell], ...]]. They come down with the wall behind them.
var _hung: Array = []


func _wall_decor() -> void:
	var y1: float = FLOOR_Y[1]
	# Radiators under windows: [axis, fixed, u, floor y, side of the room].
	for r: Array in [
		["x", 0.0, 12.0, 0.0, 1], ["z", 0.0, 2.25, 0.0, 1], ["z", 0.0, 10.5, 0.0, 1],
		["x", 0.0, 3.2, y1, 1], ["x", 0.0, 12.0, y1, 1], ["x", 0.0, 17.25, y1, 1], ["z", 0.0, 2.75, y1, 1],
		["z", 0.0, 10.5, y1, 1], ["x", 14.0, 3.25, y1, -1], ["x", 14.0, 10.0, y1, -1],
	]:
		_hang("radiator", r[0], r[1], r[2], r[3], r[4], [Vector3(-0.4, 0.3, 0), Vector3(0.4, 0.3, 0)])
	# Light switches beside the doors.
	for s: Array in [
		["x", 7.0, 5.95, 0.0, -1], ["x", 7.0, 5.95, 0.0, 1], ["z", 10.0, 3.75, 0.0, 1], ["x", 6.0, 15.75, 0.0, 1],
		["x", 7.0, 5.95, y1, -1], ["x", 7.0, 5.95, y1, 1], ["z", 10.0, 3.75, y1, 1], ["z", 14.0, 1.75, y1, 1],
	]:
		_hang("wall_switch", s[0], s[1], s[2], s[3] + 1.1, s[4])
	# Sockets near the floor.
	for o: Array in [
		["z", 8.0, 12.8, 0.0, -1], ["x", 7.0, 2.0, 0.0, -1], ["x", 9.0, 11.0, 0.0, -1],
		["x", 7.0, 5.5, y1, -1], ["x", 0.0, 5.6, y1, 1], ["x", 7.0, 1.9, y1, 1], ["z", 10.0, 2.5, y1, 1],
	]:
		_hang("wall_outlet", o[0], o[1], o[2], o[3] + 0.3, o[4])
	# Pictures: above the sofa and the bed, in the hall, the dining room, the office and on the landing.
	for f: Array in [
		["x", 7.0, 3.0, 0.0, 1], ["x", 7.0, 3.2, y1, 1], ["z", 14.0, 11.5, 0.0, -1],
		["z", 14.0, 4.5, 0.0, -1], ["z", 8.0, 1.5, y1, -1], ["x", 9.0, 11.5, y1, 1],
	]:
		_hang("picture_frame", f[0], f[1], f[2], f[3] + 1.45, f[4])
	# Curtains on the living room, dining room and bedroom windows: [axis, fixed, from, to, floor y, side].
	for c: Array in [
		["x", 14.0, 2.0, 4.5, 0.0, -1], ["z", 0.0, 9.5, 11.5, 0.0, 1], ["x", 0.0, 11.2, 12.8, 0.0, 1],
		["x", 14.0, 2.0, 4.5, y1, -1], ["x", 0.0, 11.2, 12.8, y1, 1],
	]:
		_curtains(c[0], c[1], c[2], c[3], c[4], c[5])


## Hangs `id` on the wall `axis`/`fixed` (as in WALLS) at `u` along it, base at height `y`,
## facing the room on the `side` (+1/-1) of the wall. `spots`: points of the prop (local) that need the wall behind.
func _hang(id: String, axis: String, fixed: float, u: float, y: float, side: int, spots: Array = []) -> Node3D:
	var size: Array = HANG[id]
	var hd: float = size[0]
	var d := _wall_at(Vector3(u, y + 0.1, fixed) if axis == "x" else Vector3(fixed, y + 0.1, u))
	var t := d.thickness if d else INT_T
	var off := fixed + side * (t * 0.5 + hd)
	var pos := Vector3(u, y, off) if axis == "x" else Vector3(off, y, u)
	var rot := (180.0 if side > 0 else 0.0) if axis == "x" else (-90.0 if side > 0 else 90.0)
	var n := _place(id, pos, rot, false, true)
	if spots.is_empty():
		spots = [Vector3(0, float(size[1]) * 0.5, 0)]
	var basis := Basis(Vector3.UP, deg_to_rad(rot))
	var cells: Array = []
	for s: Vector3 in spots:
		var p := pos + basis * (s + Vector3(0, 0, hd + 0.06))
		var w := _wall_at(p)
		if w == null:
			continue
		var cell := w.cell_at_local(w.transform.affine_inverse() * p)
		if w.hp[cell] <= 0.0:
			continue  # an opening: nothing to hold on to there
		cells.append([w, cell])
		if not w.changed.is_connected(_drop_hung):
			w.changed.connect(_drop_hung)
	if not cells.is_empty():
		_hung.append([n, cells])
	return n


## Curtains drawn either side of the window opening from `a` to `b` along the wall.
func _curtains(axis: String, fixed: float, a: float, b: float, y: float, side: int) -> void:
	# The model's panels leave 0.58 m between them: slide them out past the window edges, stretch the pole.
	var spread := maxf(0.0, (b - a) * 0.5 + 0.05 - 0.289)
	var u := (a + b) * 0.5
	var n := _hang("curtains", axis, fixed, u, y + 2.35 - 1.613, side,
		[Vector3(-(0.525 + spread), 1.2, 0), Vector3(0.525 + spread, 1.2, 0)])
	var left := n.find_child("CurtainLeft", true, false) as Node3D
	var right := n.find_child("CurtainRight", true, false) as Node3D
	var pole := n.find_child("CurtainPole", true, false) as Node3D
	var rings := n.find_child("CurtainRings", true, false) as Node3D
	if left:
		left.position.x -= spread
	if right:
		right.position.x += spread
	if pole:
		pole.transform = Transform3D(Basis.from_scale(Vector3((0.824 + spread) / 0.824, 1, 1)), Vector3.ZERO) * pole.transform
	if rings and spread > 0.0:
		rings.visible = false  # one mesh for both sides: it no longer lines up with the moved panels


## The wall panel containing `p` (house space), or null.
func _wall_at(p: Vector3) -> Destructible:
	for d: Destructible in walls:
		var l := d.transform.affine_inverse() * p
		if l.x >= 0.0 and l.x <= d.width and l.y >= 0.0 and l.y <= d.height and absf(l.z) <= d.thickness * 0.5 + 0.02:
			return d
	return null


## A wall changed: hung props that lost at least half of what held them fall off in a puff of plaster.
func _drop_hung() -> void:
	for k in range(_hung.size() - 1, -1, -1):
		var entry: Array = _hung[k]
		var n: Node3D = entry[0]
		var cells: Array = entry[1]
		var gone := 0
		for c: Array in cells:
			if (c[0] as Destructible).hp[int(c[1])] <= 0.0:
				gone += 1
		if gone * 2 < cells.size():
			continue
		_hung.remove_at(k)
		if is_instance_valid(n):
			var front := n.global_basis * Vector3.FORWARD
			Effects.burst(n.global_position + Vector3(0, 0.2, 0), front, Color(0.9, 0.89, 0.86), 6, 0.04, false, "plaster")
			n.queue_free()


## A bedside lamp on the side table at `spot`, with a small warm light under its shade.
func _lamp_on(spot: Vector3) -> void:
	var table: Node3D = null
	for c in geo.get_children():
		if c is Node3D and (c as Node3D).position.is_equal_approx(spot):
			table = c
			break
	var top := spot.y + (Assets.aabb_of(table).end.y if table else 0.6)
	_place("bedside_lamp", Vector3(spot.x, top, spot.z), 180, false, true)
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.78, 0.5)
	l.light_energy = 0.6
	l.omni_range = 2.5
	l.position = Vector3(spot.x, top + 0.34, spot.z)
	geo.add_child(l)


func _joinery() -> void:
	var paint := Assets.flat(Color(0.69, 0.655, 0.59), 0.62)
	var shadow := Assets.flat(Color(0.30, 0.27, 0.22), 0.74)
	var casing := Assets.flat(Color(0.38, 0.36, 0.31), 0.64)
	var stone := Assets.pbr("plastered_wall_04", 0.85, true, Color(0.46, 0.44, 0.40))
	for wall: Destructible in walls:
		for side in [-1, 1]:
			if not ROOMS.has(wall.rooms[0 if side == 1 else 1]):
				continue
			var start := -1
			for x in wall.cols + 1:
				var solid := x < wall.cols and wall.hp[x] > 0.0
				if solid and start < 0:
					start = x
				elif not solid and start >= 0:
					var length := float(x - start) * wall.cell_w
					var u := float(start + x) * 0.5 * wall.cell_w
					var trim := Node3D.new()
					wall.add_child(trim)
					var z := float(side) * (wall.thickness * 0.5 + 0.017)
					_box(Vector3(u, 0.064, z), Vector3(length, 0.115, 0.034), paint, false, trim)
					_box(Vector3(u, 0.126, z), Vector3(length, 0.014, 0.036), shadow, false, trim)
					var holds: Array = []
					for i in range(start, x):
						holds.append([wall, i])
					_hung.append([trim, holds])
					start = -1
		for opening: Rect2 in wall.openings:
			_trim_opening(wall, opening, casing if wall.kind == Destructible.Kind.EXTERIOR else paint, stone)
		if not wall.changed.is_connected(_drop_hung):
			wall.changed.connect(_drop_hung)


func _trim_opening(wall: Destructible, opening: Rect2, face: Material, sill: Material) -> void:
	var lo_x := ceili(opening.position.x / wall.cell_w - 0.5)
	var hi_x := ceili(opening.end.x / wall.cell_w - 0.5)
	var lo_y := ceili(opening.position.y / wall.cell_h - 0.5)
	var hi_y := ceili(opening.end.y / wall.cell_h - 0.5)
	var x0 := float(lo_x) * wall.cell_w
	var x1 := float(hi_x) * wall.cell_w
	var y0 := float(lo_y) * wall.cell_h
	var y1 := float(hi_y) * wall.cell_h
	var trim := Node3D.new()
	wall.add_child(trim)
	var lip := 0.046
	var depth := wall.thickness + 0.052
	for x in [x0 - lip * 0.49, x1 + lip * 0.49]:
		_box(Vector3(x, (y0 + y1) * 0.5, 0), Vector3(lip, y1 - y0, depth), face, false, trim)
	_box(Vector3((x0 + x1) * 0.5, y1 + lip * 0.5, 0), Vector3(x1 - x0 + lip * 2.0, lip, depth), face, false, trim)
	if lo_y > 0:
		_box(Vector3((x0 + x1) * 0.5, y0 - 0.028, 0), Vector3(x1 - x0 + lip * 3.4, 0.058, depth + 0.15), sill, false, trim)
	var holds: Array = []
	for p: Vector2i in [Vector2i(lo_x - 1, lo_y), Vector2i(hi_x, lo_y), Vector2i(lo_x, hi_y), Vector2i(hi_x - 1, hi_y)]:
		if p.x >= 0 and p.x < wall.cols and p.y >= 0 and p.y < wall.rows and wall.hp[p.y * wall.cols + p.x] > 0.0:
			holds.append([wall, p.y * wall.cols + p.x])
	if not holds.is_empty():
		_hung.append([trim, holds])


## Trees outside the fences and across the street: [model, x, z, rotation].
const TREES := [
	["tree_a", -22.0, -22.0, 0.0], ["tree_b", -6.0, -27.0, 70.0], ["tree_a", 24.0, -28.0, 140.0],
	["tree_b", 37.0, -21.0, 200.0], ["tree_b", -20.0, -4.0, 110.0], ["tree_a", -25.0, 12.0, 250.0],
	["tree_b", 39.0, -3.0, 300.0], ["tree_a", 44.0, 13.0, 160.0], ["tree_b", -21.0, 35.0, 20.0],
	["tree_a", -5.0, 36.0, 90.0], ["tree_b", 25.0, 35.0, 180.0], ["tree_a", 39.0, 36.0, 270.0],
]


## Trees (trunk collision only), a tall hedge just outside the garden fence (the gate gap stays open)
## and bushes along the façade.
func _greenery() -> void:
	for t: Array in TREES:
		var n := _place(t[0], Vector3(t[1], 0, t[2]), t[3], false, true)
		var body := StaticBody3D.new()
		body.collision_layer = Assets.L_WORLD
		body.collision_mask = 0
		var cs := CollisionShape3D.new()
		var cyl := CylinderShape3D.new()
		cyl.radius = 0.3
		cyl.height = 3.0
		cs.shape = cyl
		cs.position.y = 1.5
		body.add_child(cs)
		n.add_child(body)
	var x := -8.7
	while x < 29.0:
		if x < 6.8 or x > 13.2:
			_place("hedge", Vector3(x, 0, -16.6), 0.0 if int(x) % 2 == 0 else 180.0, true, true)
		x += 2.6
	var z := -14.7
	while z < 0.0:
		_place("hedge", Vector3(-10.6, 0, z), 90, true, true)
		_place("hedge", Vector3(30.6, 0, z), -90, true, true)
		z += 2.6
	for b: float in [0.8, 5.8, 7.3]:
		_place("bush", Vector3(b, 0, 14.9), b * 40.0, false, true)


func _exterior_props() -> void:
	_greenery()
	_place("covered_car", Vector3(4.0, 0, 18.2), 90)
	_place("covered_car", Vector3(25.0, 0, 26.0), 90)
	_place("concrete_road_barrier", Vector3(12.5, 0, 19.5), 0)
	_place("concrete_road_barrier", Vector3(-3.0, 0, -6.0), 90)
	_place("concrete_road_barrier", Vector3(22.0, 0, -5.0), 0)
	_place("street_lamp_01", Vector3(1.0, 0, 21.0), 0, true)
	_place("street_lamp_01", Vector3(21.0, 0, 21.0), 0, true)
	_place("metal_trash_can", Vector3(20.9, 0, 15.2))
	for point in [Vector3(1.95, 0, 14.49), Vector3(11.45, 0, 14.55), Vector3(3.88, 0, -0.65)]:
		_place("potted_plant_01", point, 0.0, false)
	_place("utility_box_01", Vector3(21.0, 0, 3.0), -90)
	_place("wooden_crate_01", Vector3(6.0, 0, -6.0))
	_place("wooden_crate_01", Vector3(6.9, 0, -6.2), 20)
	_place("Barrel_01", Vector3(15.0, 0, -8.0))
	_place("wooden_crate_01", Vector3(-4.5, 0, 10.0), 10)
	_place("Barrel_01", Vector3(24.0, 0, 9.0))
	for cam in CAMERAS:
		var n := _place("security_camera_01", cam.pos, 0, false)
		n.look_at(cam.look, Vector3.UP)
		n.rotate_object_local(Vector3.UP, PI)
		n.name = "CamModel_" + str(cam.name)


## Lived-in floors: dirt gathered along the walls and in the corners, a worn darker patch in front of
## each doorway. Decals projected down onto the floor (Forward+), textures made from noise.
func _grime() -> void:
	var edge := _grime_texture(11, 0.55)
	var worn := _grime_texture(23, 0.35)
	for room in ROOMS:
		var rect: Rect2 = ROOMS[room][1]
		var y: float = FLOOR_Y[ROOMS[room][0]]
		var outside: bool = room == "Garage"
		for side in 4:
			var along := side < 2
			var length := rect.size.x if along else rect.size.y
			var count := maxi(1, int(length / 2.2))
			for k in count:
				var u := (k + randf_range(0.3, 0.7)) / count
				var p := Vector3(rect.position.x + rect.size.x * u, y, rect.position.y + (0.12 if side == 0 else rect.size.y - 0.12)) if along \
					else Vector3(rect.position.x + (0.12 if side == 2 else rect.size.x - 0.12), y, rect.position.y + rect.size.y * u)
				var size := Vector3(randf_range(1.2, 2.0), 0.4, randf_range(0.35, 0.6)) if along else Vector3(randf_range(0.35, 0.6), 0.4, randf_range(1.2, 2.0))
				_decal(edge, p, size, randf_range(0.45, 0.75) * (1.4 if outside else 1.0))
	for slot: Dictionary in barricade_slots:
		if slot.window:
			continue
		var c: Vector3 = slot.center
		var xf: Transform3D = slot.xf
		var ground := Vector3(c.x, xf.origin.y, c.z)
		for dir in [1.0, -1.0]:
			_decal(worn, ground + xf.basis.z * dir * 0.55, Vector3(float(slot.w) + 0.3, 0.4, 0.9), 0.55)


func _decal(tex: Texture2D, pos: Vector3, size: Vector3, strength: float) -> void:
	var d := Decal.new()
	d.texture_albedo = tex
	d.size = size
	d.albedo_mix = strength
	d.modulate = Color(0.32, 0.27, 0.21)
	d.upper_fade = 0.2
	d.lower_fade = 0.2
	d.cull_mask = Assets.R_WORLD
	d.position = pos
	d.rotation.y = randf_range(-0.08, 0.08)
	d.add_to_group("grime")
	add_child(d)


static func _grime_texture(seed_value: int, coverage: float) -> ImageTexture:
	var noise := FastNoiseLite.new()
	noise.seed = seed_value
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = 0.035
	noise.fractal_octaves = 5
	var img := Image.create_empty(128, 128, false, Image.FORMAT_RGBA8)
	for y in 128:
		for x in 128:
			var q := Vector2(x - 63.5, y - 63.5) / 63.5
			var falloff := clampf(1.0 - maxf(absf(q.x), absf(q.y)) ** 3.0, 0.0, 1.0)
			var n := noise.get_noise_2d(x, y) * 0.5 + 0.5
			var a := smoothstep(1.0 - coverage, 1.0, n) * falloff
			img.set_pixel(x, y, Color(1, 1, 1, a))
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


## Dust hanging in the air of each room: tiny specks that only show where light catches them.
func _dust() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var speck := QuadMesh.new()
	speck.size = Vector2(0.006, 0.006)
	var mat := StandardMaterial3D.new()
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = Color(1.0, 0.97, 0.9, 0.55)
	mat.roughness = 1.0
	speck.material = mat
	for room in ROOMS:
		var rect: Rect2 = ROOMS[room][1]
		var size := Vector3(rect.size.x, WALL_H, rect.size.y)
		var p := GPUParticles3D.new()
		p.amount = int(rect.get_area() * 2.5)
		p.lifetime = 24.0
		p.preprocess = 24.0
		p.draw_pass_1 = speck
		p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		p.visibility_aabb = AABB(-size * 0.5, size)
		var pm := ParticleProcessMaterial.new()
		pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
		pm.emission_box_extents = size * 0.5
		pm.gravity = Vector3(0, -0.004, 0)
		pm.direction = Vector3(1, 0.3, 0)
		pm.spread = 180.0
		pm.initial_velocity_min = 0.005
		pm.initial_velocity_max = 0.03
		pm.turbulence_enabled = true
		pm.turbulence_noise_strength = 0.15
		pm.turbulence_noise_scale = 3.0
		pm.scale_min = 0.6
		pm.scale_max = 1.6
		p.process_material = pm
		p.position = room_center(room) + Vector3(0, WALL_H * 0.5, 0)
		p.add_to_group("dust")
		add_child(p)


## One reverb volume per room (Assets buses "Room" and "Hall"): sounds made inside ring in it.
func _acoustics() -> void:
	for room in ROOMS:
		var rect: Rect2 = ROOMS[room][1]
		var a := Area3D.new()
		a.name = "Acoustic_" + room
		a.collision_layer = Assets.L_AUDIO
		a.collision_mask = 0
		a.monitoring = false
		a.reverb_bus_enabled = true
		var big := rect.get_area() >= 40.0
		a.reverb_bus_name = &"Hall" if big else &"Room"
		a.reverb_bus_amount = 0.55 if big else 0.45
		a.reverb_bus_uniformity = 0.3
		var cs := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = Vector3(rect.size.x, WALL_H, rect.size.y)
		cs.shape = box
		a.add_child(cs)
		a.position = room_center(room) + Vector3(0, WALL_H * 0.5, 0)
		add_child(a)


func _lights() -> void:
	for room in ROOMS:
		var c := room_center(room)
		var rect: Rect2 = ROOMS[room][1]
		var l := SpotLight3D.new()
		var warm: bool = room in ["Salon", "Chambre parentale", "Salle à manger", "Hall"]
		l.light_color = Color(1.0, 0.87, 0.72) if warm else Color(0.91, 0.95, 1.0)
		l.light_energy = 2.25 if warm else 1.95
		l.spot_range = maxf(rect.size.x, rect.size.y) * 0.61 + 2.4
		l.spot_angle = 78.0
		l.spot_angle_attenuation = 0.54
		l.spot_attenuation = 1.10
		l.shadow_enabled = true
		l.add_to_group("room_light")
		l.position = Vector3(c.x, c.y + WALL_H - 0.125, c.z)
		l.rotation_degrees.x = -90.0
		add_child(l)
		# Indoor ambient: the room's own light colour instead of the sky, so ceilings and corners
		# facing away from the lamp are not black. Also gives floors box-projected reflections.
		var probe := ReflectionProbe.new()
		probe.size = Vector3(rect.size.x, WALL_H, rect.size.y)
		probe.position = Vector3(c.x, c.y + WALL_H * 0.5, c.z)
		probe.interior = true
		probe.box_projection = true
		probe.ambient_mode = ReflectionProbe.AMBIENT_COLOR
		probe.ambient_color = l.light_color.lerp(Color.WHITE, 0.5)
		probe.ambient_color_energy = 1.1
		probe.update_mode = ReflectionProbe.UPDATE_ONCE
		add_child(probe)
		# Light the lamp throws back from the floor: a soft unshadowed spot aimed at the ceiling,
		# brightest above the lit floor, as a real room would look.
		var bounce := SpotLight3D.new()
		bounce.light_color = l.light_color
		bounce.light_energy = l.light_energy * 0.5
		bounce.light_specular = 0.0
		bounce.spot_range = WALL_H * 2.5
		bounce.spot_angle = 80.0
		bounce.spot_angle_attenuation = 1.0
		bounce.position = Vector3(c.x, c.y + 0.1, c.z)
		bounce.rotation_degrees.x = 90.0
		add_child(bounce)
	for p in [Vector3(1.0, 5.0, 21.0), Vector3(21.0, 5.0, 21.0)]:
		var s := OmniLight3D.new()
		s.light_color = Color(1.0, 0.85, 0.6)
		s.light_energy = 1.5
		s.omni_range = 12.0
		s.position = p
		add_child(s)
