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

var walls: Array = []
var hatches: Array = []
var barricade_slots: Array = []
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
	_exterior_props()
	_lights()
	_window_links()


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
	sm.panorama = load(Assets.PH + "hdri/farmland_overcast_1k.hdr")
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.45
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 0.82
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 2.2
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.fog_enabled = true
	env.fog_light_color = Color(0.72, 0.75, 0.8)
	env.fog_density = 0.0012
	env.fog_sky_affect = 0.2
	env.adjustment_enabled = true
	env.adjustment_saturation = 0.92
	env.adjustment_contrast = 1.12
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.light_color = Color(1.0, 0.96, 0.9)
	sun.light_energy = 1.25
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 80.0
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
	var grass_mat := _slab_mat("leafy_grass", "leafy_grass", 0.25, Color(0.62, 0.85, 0.45))
	for r in grass:
		_box(Vector3(r.get_center().x, -0.25, r.get_center().y), Vector3(r.size.x, 0.5, r.size.y), grass_mat)
	_box(Vector3(street.get_center().x, -0.24, street.get_center().y), Vector3(street.size.x, 0.5, street.size.y), _slab_mat("clean_asphalt", "clean_asphalt", 0.2))
	var concrete := _slab_mat("garage_floor", "garage_floor", 0.3)
	for r in [walk, drive, path]:
		_box(Vector3(r.get_center().x, -0.24, r.get_center().y), Vector3(r.size.x, 0.5, r.size.y), concrete)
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
		d.setup(Destructible.Kind.FLOOR, rect.size.x, rect.size.y, 0.2, 0.25, [], {"a": "plastered_wall_04", "b": "laminate_floor_02", "scale_b": 0.45})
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
	var rail := Assets.pbr("brown_planks_05", 0.8)
	_box(Vector3(STAIR.position.x + (STAIR.size.x - 0.8) * 0.5, rise + 0.5, STAIR.end.y + 0.04), Vector3(STAIR.size.x - 0.8, 1.0, 0.08), rail)
	_box(Vector3(STAIR.position.x - 0.04, rise + 0.5, STAIR.get_center().y), Vector3(0.08, 1.0, STAIR.size.y), rail)
	_box(Vector3((STAIR.position.x + 10.0) * 0.5, rise + 0.5, STAIR.position.y - 0.04), Vector3(10.0 - STAIR.position.x, 1.0, 0.08), rail)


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
	d.reinforceable = can_reinforce
	d.name = "Mur_%s_%s" % [room_front, room_back]
	geo.add_child(d)
	d.changed.connect(_on_surface_changed.bind(d))
	walls.append(d)


func _add_barricade_slot(fl: int, axis: String, fixed: float, o: Array, t: float, exterior: bool) -> void:
	if o[1] - o[0] > 3.0 or (fl == 1 and exterior):
		return
	var y0: float = FLOOR_Y[fl]
	var basis := Basis() if axis == "x" else Basis(Vector3.UP, -PI / 2.0)
	var origin := Vector3(o[0], y0 + o[2], fixed) if axis == "x" else Vector3(fixed, y0 + o[2], o[0])
	var center := origin + basis * Vector3((o[1] - o[0]) * 0.5, (o[3] - o[2]) * 0.5, 0)
	var front := room_at(center + basis.z * 0.8 + Vector3(0, 0.5 - (o[3] - o[2]) * 0.5, 0))
	var back := room_at(center - basis.z * 0.8 + Vector3(0, 0.5 - (o[3] - o[2]) * 0.5, 0))
	barricade_slots.append({
		"xf": Transform3D(basis, origin), "w": o[1] - o[0], "h": o[3] - o[2], "window": o[2] > 0.1,
		"center": center, "rooms": [front, back], "floor": fl, "exterior": exterior, "node": null,
	})


## Wooden barricade in a doorway or window.
func place_barricade(slot: Dictionary) -> Destructible:
	if slot.node != null and is_instance_valid(slot.node) and not (slot.node as Destructible).is_open():
		return null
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


func _place(id: String, pos: Vector3, rot_deg := 0.0, collide := true) -> Node3D:
	var n := Assets.prop(id, collide, Assets.L_WORLD, PROP_HEIGHT.get(id, 0.0))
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
	# Cuisine
	_place("electric_stove", Vector3(1.2, 0, 0.55), 0)
	_place("drawer_cabinet", Vector3(4.0, 0, 0.45), 0)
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
	# Salle de bain: a tub and a sink unit (simple shapes).
	var white := Assets.flat(Color(0.92, 0.93, 0.95), 0.25)
	_box(Vector3(18.8, y1 + 0.3, 4.6), Vector3(2.2, 0.6, 0.9), white)
	_box(Vector3(15.0, y1 + 0.45, 0.45), Vector3(1.0, 0.9, 0.6), white)
	# Palier
	_place("potted_plant_01", Vector3(8.6, y1, 13.4))
	# Ceiling light panels.
	var panel := Assets.flat(Color(1.0, 0.97, 0.9), 0.4, 0.0, Color(1.0, 0.92, 0.8))
	for room in ROOMS:
		var c := room_center(room)
		_box(Vector3(c.x, c.y + 2.98, c.z), Vector3(0.6, 0.03, 0.6), panel, false)


func _exterior_props() -> void:
	_place("covered_car", Vector3(4.0, 0, 18.2), 90)
	_place("covered_car", Vector3(25.0, 0, 26.0), 90)
	_place("concrete_road_barrier", Vector3(12.5, 0, 19.5), 0)
	_place("concrete_road_barrier", Vector3(-3.0, 0, -6.0), 90)
	_place("concrete_road_barrier", Vector3(22.0, 0, -5.0), 0)
	_place("street_lamp_01", Vector3(1.0, 0, 21.0), 0, true)
	_place("street_lamp_01", Vector3(21.0, 0, 21.0), 0, true)
	_place("metal_trash_can", Vector3(20.9, 0, 15.2))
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


func _lights() -> void:
	for room in ROOMS:
		var c := room_center(room)
		var rect: Rect2 = ROOMS[room][1]
		var l := OmniLight3D.new()
		l.light_color = Color(1.0, 0.9, 0.76)
		l.light_energy = 1.35
		l.omni_range = maxf(rect.size.x, rect.size.y) * 0.85 + 1.5
		l.omni_attenuation = 1.2
		l.shadow_enabled = true
		l.position = Vector3(c.x, c.y + 2.35, c.z)
		add_child(l)
	for p in [Vector3(1.0, 5.0, 21.0), Vector3(21.0, 5.0, 21.0)]:
		var s := OmniLight3D.new()
		s.light_color = Color(1.0, 0.85, 0.6)
		s.light_energy = 1.5
		s.omni_range = 12.0
		s.position = p
		add_child(s)
