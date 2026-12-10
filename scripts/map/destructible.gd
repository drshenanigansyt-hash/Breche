class_name Destructible
extends StaticBody3D
## A wall, floor hatch or barricade made of small cells. Bullets, melee and explosives remove cells.
## Local frame: the surface spans x in [0, width], y in [0, height], z in [-thickness/2, thickness/2].

enum Kind { WALL, EXTERIOR, FLOOR, BARRICADE }

signal changed

const WALL_SHADER := preload("res://scripts/map/wall.gdshader")
const SKIN := preload("res://scripts/map/wall_skin.gd")
const SUPPORT_NEIGHBORS := [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]
const BULLET_SPLASH := 0.3  # share of a bullet's damage taken by the four cells around the hit
const MAX_DEBRIS := 36  # static pieces left on the floor and on the rim, per wall

var kind: Kind = Kind.WALL
var width := 4.0
var height := 3.0
var thickness := 0.2
var cols := 1
var rows := 1
var cell_w := 0.25
var cell_h := 0.25
var hp := PackedFloat32Array()
var max_cell_hp := 3.0
var reinforceable := false
var reinforced := false
var metal_side := 0.0  # side of the reinforcement sheet in local z, 0 when not reinforced
var rooms: Array = []
var openings: Array = []
var debris_color := Color(0.82, 0.8, 0.75)
var debris_kind := "plaster"  # shards thrown: "plaster", "wood" (fx_debris_<kind>.glb), "metal" once reinforced
var nav_holes: Array = []  # [x_start, x_end] runs already linked for navigation
var floor_opened := false

var _skin: MeshInstance3D
var _collider: CollisionShape3D
var _surface: ConcavePolygonShape3D
var _skin_dirty := false
var _mat: ShaderMaterial
var _alive := 0
var _impact_marks := {}
var _debris_left: Array = []


## openings: Array of Rect2 in local (x, y) metres where no cell exists (doors, windows).
## style: {"a": tex id, "b": tex id, "tint_a", "tint_b", "scale_a", "scale_b"}.
func setup(p_kind: Kind, w: float, h: float, t: float, cell: float, openings: Array, style: Dictionary) -> void:
	kind = p_kind
	width = w
	height = h
	thickness = t
	cols = maxi(1, roundi(w / cell))
	rows = maxi(1, roundi(h / cell))
	cell_w = w / cols
	cell_h = h / rows
	collision_mask = 0
	match kind:
		Kind.EXTERIOR:
			max_cell_hp = 6.0
			collision_layer = Assets.L_WORLD
			debris_color = Color(0.55, 0.3, 0.22)
			debris_kind = "masonry"
		Kind.BARRICADE:
			max_cell_hp = 1.0
			collision_layer = Assets.L_BARRICADE
			debris_color = Color(0.45, 0.32, 0.2)
			debris_kind = "wood"
		Kind.FLOOR:
			max_cell_hp = 4.0
			collision_layer = Assets.L_WORLD
			debris_color = Color(0.55, 0.42, 0.3)
			debris_kind = "wood"
		_:
			max_cell_hp = 3.0
			collision_layer = Assets.L_WORLD
	add_to_group("destructible")

	hp.resize(cols * rows)
	for r in rows:
		for c in cols:
			var i := r * cols + c
			var center := Vector3((c + 0.5) * cell_w, (r + 0.5) * cell_h, 0.0)
			var open := false
			for o in openings:
				if (o as Rect2).has_point(Vector2(center.x, center.y)):
					open = true
					break
			if open:
				hp[i] = -1.0
				continue
			hp[i] = max_cell_hp
			_alive += 1
	# Collision is the drawn surface itself, rebuilt with it: rays, vision, grenades and movement
	# meet exactly what is on screen. The cells stay the damage model.
	_surface = ConcavePolygonShape3D.new()
	_surface.backface_collision = true
	_collider = CollisionShape3D.new()
	_collider.name = "WallCollision"
	_collider.shape = _surface
	add_child(_collider)
	_skin = MeshInstance3D.new()
	_skin.name = "WallSkin"
	add_child(_skin)
	_mat = ShaderMaterial.new()
	_mat.shader = WALL_SHADER
	var a: String = style.get("a", "plastered_wall_04")
	var b: String = style.get("b", a)
	for pair in [["a", a], ["b", b], ["r", "painted_metal_shutter"]]:
		_mat.set_shader_parameter("albedo_" + pair[0], Assets.tex(pair[1], "diff"))
		_mat.set_shader_parameter("normal_" + pair[0], Assets.tex(pair[1], "nor_gl"))
		_mat.set_shader_parameter("arm_" + pair[0], Assets.tex(pair[1], "arm"))
	_mat.set_shader_parameter("tint_a", style.get("tint_a", Color.WHITE))
	_mat.set_shader_parameter("tint_b", style.get("tint_b", Color.WHITE))
	for key: String in ["tile_h_a", "tile_h_b", "tile_tint_a", "tile_tint_b", "paper_a", "paper_b"]:
		if style.has(key):
			_mat.set_shader_parameter(key, style[key])
	_mat.set_shader_parameter("scale_a", style.get("scale_a", 0.5))
	_mat.set_shader_parameter("scale_b", style.get("scale_b", 0.5))
	_mat.set_shader_parameter("scale_r", 0.6)
	_mat.set_shader_parameter("wall_kind", int(kind))
	_mat.set_shader_parameter("half_depth", t * 0.5)
	_mat.set_shader_parameter("course_height", cell_h)
	_skin.material_override = _mat
	_rebuild_skin()


func _ready() -> void:
	_mat.set_shader_parameter("front_dir", global_transform.basis.z.normalized())


func noise_seed() -> float:
	return position.x * 1.37 + position.y * 2.9 + position.z * 0.71


func _rebuild_skin() -> void:
	_skin_dirty = false
	var skin := SKIN.new()
	_skin.mesh = skin.build(hp, cols, rows, Vector2(cell_w, cell_h), thickness, noise_seed(), int(kind), metal_side) if _alive > 0 else null
	_collider.disabled = skin.solid_faces.is_empty()
	if not _collider.disabled:
		_surface.set_faces(skin.solid_faces)


## Rebuilds the surface and its collision now if cells changed (charges and blasts don't wait a frame).
func _flush_skin() -> void:
	if _skin_dirty:
		_rebuild_skin()


func cell_center(i: int) -> Vector3:
	return Vector3((i % cols + 0.5) * cell_w, (i / cols + 0.5) * cell_h, 0.0)


func cell_at_local(p: Vector3) -> int:
	var c := clampi(floori(p.x / cell_w), 0, cols - 1)
	var r := clampi(floori(p.y / cell_h), 0, rows - 1)
	return r * cols + c


func intact_ratio() -> float:
	var total := 0
	for v in hp:
		if v != -1.0:
			total += 1
	return float(_alive) / maxf(total, 1)


func is_open() -> bool:
	return _alive == 0


## A bullet hits at world point `p` travelling along `dir`. Returns true when it carries on through.
func bullet_hit(p: Vector3, dir: Vector3, damage: float, surface_normal := Vector3.ZERO) -> bool:
	if reinforced:
		_spark(p, surface_normal if surface_normal != Vector3.ZERO else -dir)
		return false
	var local := to_local(p + dir.normalized() * 0.02)
	var i := cell_at_local(local)
	if hp[i] <= 0.0:
		i = _solid_near(local)  # a drawn edge sticking into a hole belongs to the nearest standing cell
		if i < 0:
			return true
	if hp[i] > 0.0:
		# Part of the hit cracks the cells around it, so a burst in one spot opens one bigger hole.
		var broken: Array = []
		for side: Vector2i in SUPPORT_NEIGHBORS:
			var x := i % cols + side.x
			var y := floori(float(i) / cols) + side.y
			if x < 0 or y < 0 or x >= cols or y >= rows or hp[y * cols + x] <= 0.0:
				continue
			hp[y * cols + x] -= damage * BULLET_SPLASH
			if hp[y * cols + x] <= 0.0:
				hp[y * cols + x] = 0.001
				broken.append(y * cols + x)
		if hp[i] <= damage:
			broken.append(i)
		else:
			hp[i] -= damage
			var n := surface_normal if surface_normal != Vector3.ZERO else -dir
			var marks: Array = _impact_marks.get(i, [])
			marks.append(Effects.bullet_hole(p, n, self, debris_kind))
			_impact_marks[i] = marks
			Effects.burst(p, n, debris_color, 3, 0.026, false, debris_kind)
		if not broken.is_empty():
			_remove_cells(broken, p, -dir)
	return true


## Explosion or melee: removes the cells whose centres are within the box half-extents (metres)
## around the world point. Hard breaches also cut reinforced surfaces.
func cut(world_center: Vector3, half_w: float, half_h: float, hard := false) -> int:
	if reinforced and not hard:
		_spark(world_center, global_transform.basis.z)
		return 0
	var lc := to_local(world_center)
	# Wall charges keep a hidden walkable core (0.8 m wide, floor to 1.9 m) inside a taller oval.
	var passage := half_h >= 0.9
	# Large enough that the core always stays inside, even where the outline dips.
	var a := maxf(half_w * (1.1 if passage else 1.05), cell_w * 0.5)
	var b := maxf(half_h * (1.3 if passage else 1.0), cell_h * 0.5)
	var power := 2.2 if passage else 2.0
	var phase := Vector3(randf(), randf(), randf()) * TAU
	var rough := 0.6 if hard else 1.0
	var hit: Array = []
	for i in hp.size():
		if hp[i] <= 0.0:
			continue
		var cc := cell_center(i)
		var dx := (cc.x - lc.x) / a
		var dy := (cc.y - lc.y + (0.05 if passage else 0.0)) / b
		var reach := 1.05 + _ragged(atan2(dy, dx), phase) * rough
		if not passage and _next_to_hole(i):
			reach *= 1.25  # small holes grow into the ones already there
		var inside := pow(absf(dx), power) + pow(absf(dy), power) <= pow(reach, power)
		if passage and absf(cc.x - lc.x) <= 0.4 and cc.y < lc.y + 0.95 and cc.y > lc.y - half_h - 0.2:
			inside = true
		if inside:
			hit.append(i)
	if not hit.is_empty():
		if hard and reinforced:
			Assets.play3d("debris_metal", world_center, 2.0, 50.0)
		_remove_cells(hit, world_center, global_transform.basis.z)
		_flush_skin()
	return hit.size()


## Removes cells within a sphere (grenades).
func blast(world_center: Vector3, radius: float) -> int:
	if reinforced:
		return 0
	var lc := to_local(world_center)
	if absf(lc.z) > radius:
		return 0
	var r := sqrt(radius * radius - lc.z * lc.z)
	var phase := Vector3(randf(), randf(), randf()) * TAU
	var hit: Array = []
	for i in hp.size():
		if hp[i] <= 0.0:
			continue
		var off := Vector2(cell_center(i).x - lc.x, cell_center(i).y - lc.y)
		var t := off.length() / maxf(r * (1.0 + 1.4 * _ragged(off.angle(), phase)), 0.01)
		if t >= 1.0:
			continue
		# Blown out near the centre, cracked (weaker) towards the edge.
		hp[i] -= max_cell_hp * 3.5 * (1.0 - t)
		if hp[i] <= 0.0:
			hp[i] = 0.001
			hit.append(i)
	if not hit.is_empty():
		_remove_cells(hit, world_center, global_transform.basis.z)
		_flush_skin()
	return hit.size()


## Smooth noise around a hole (about +-0.15), so its outline is irregular without notches.
static func _ragged(angle: float, phase: Vector3) -> float:
	return 0.07 * sin(2.0 * angle + phase.x) + 0.05 * sin(5.0 * angle + phase.y) + 0.03 * sin(9.0 * angle + phase.z)


func _solid_near(local: Vector3) -> int:
	var cx := clampi(floori(local.x / cell_w), 0, cols - 1)
	var cy := clampi(floori(local.y / cell_h), 0, rows - 1)
	var best := -1
	var best_d := INF
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var x := cx + dx
			var y := cy + dy
			if x < 0 or y < 0 or x >= cols or y >= rows or hp[y * cols + x] <= 0.0:
				continue
			var d := Vector2((x + 0.5) * cell_w - local.x, (y + 0.5) * cell_h - local.y).length_squared()
			if d < best_d:
				best_d = d
				best = y * cols + x
	return best


func _next_to_hole(i: int) -> bool:
	for side: Vector2i in SUPPORT_NEIGHBORS:
		var x := i % cols + side.x
		var y := floori(float(i) / cols) + side.y
		if x >= 0 and y >= 0 and x < cols and y < rows and hp[y * cols + x] == 0.0:
			return true
	return false


func destroy_all() -> void:
	var hit: Array = []
	for i in hp.size():
		if hp[i] > 0.0:
			hit.append(i)
	if not hit.is_empty():
		_remove_cells(hit, to_global(Vector3(width * 0.5, height * 0.5, 0)), global_transform.basis.z)


## Reinforcing: the defenders' side shows metal; bullets and normal charges stop.
func can_reinforce() -> bool:
	return reinforceable and not reinforced and intact_ratio() > 0.9


func reinforce(defender_point: Vector3) -> void:
	reinforced = true
	max_cell_hp = 9999.0
	for i in hp.size():
		if hp[i] > 0.0:
			hp[i] = max_cell_hp
	var side := signf(to_local(defender_point).z)
	metal_side = side if side != 0.0 else 1.0
	_mat.set_shader_parameter("reinforced", metal_side)
	Assets.play3d("reinforce", global_transform * Vector3(width * 0.5, 1.2, 0), 0.0, 30.0)
	changed.emit()


func _remove_cells(indices: Array, fx_pos: Vector3, fx_normal: Vector3) -> void:
	for i: int in indices:
		_open_cell(i)
	if kind == Kind.WALL and _alive > 0:
		var disconnected := _unsupported()
		for i: int in disconnected:
			_open_cell(i)
		indices.append_array(disconnected)
	if not _skin_dirty:
		_skin_dirty = true
		_flush_skin.call_deferred()
	if kind == Kind.BARRICADE and intact_ratio() < 0.35 and _alive > 0:
		destroy_all()
		return
	_debris(fx_pos, fx_normal, indices.size())
	_leave_debris(indices)
	if indices.size() >= 5:
		for j in mini(indices.size(), 6):
			var i: int = indices[floori(float(j * indices.size()) / 6.0)]
			var source := to_global(cell_center(i)) + fx_normal * (thickness * 0.55)
			Effects.rubble(source, fx_normal, "metal" if reinforced else debris_kind, debris_color)
	if indices.size() > 2:
		Assets.play3d("debris" if kind != Kind.BARRICADE else "wood_break", fx_pos, 0.0, 45.0)
	else:
		Assets.play3d("chip", fx_pos, -8.0, 25.0)
	changed.emit()


func _open_cell(i: int) -> void:
	hp[i] = 0.0
	_alive -= 1
	for mark in _impact_marks.get(i, []):
		if is_instance_valid(mark):
			mark.queue_free()
	_impact_marks.erase(i)


func _unsupported() -> Array[int]:
	var visited := PackedByteArray()
	visited.resize(hp.size())
	var queue: Array[int] = []
	for y in rows:
		for x in cols:
			if x != 0 and x != cols - 1 and y != 0 and y != rows - 1:
				continue
			var i := y * cols + x
			if hp[i] > 0.0:
				visited[i] = 1
				queue.append(i)
	var next := 0
	while next < queue.size():
		var i := queue[next]
		next += 1
		for n: Vector2i in SUPPORT_NEIGHBORS:
			var x := i % cols + n.x
			var y := floori(float(i) / cols) + n.y
			if x < 0 or y < 0 or x >= cols or y >= rows:
				continue
			var j := y * cols + x
			if hp[j] > 0.0 and visited[j] == 0:
				visited[j] = 1
				queue.append(j)
	var result: Array[int] = []
	for i in hp.size():
		if hp[i] > 0.0 and visited[i] == 0:
			result.append(i)
	return result


## Columns (metres) where the bottom 1.9 m is fully open: places where a person can walk through.
func walkable_holes() -> Array:
	var runs: Array = []
	var need_rows := mini(rows, ceili(1.9 / cell_h))
	var start := -1
	for c in cols + 1:
		var open := false
		if c < cols:
			open = true
			for r in need_rows:
				if hp[r * cols + c] > 0.0:
					open = false
					break
		if open and start < 0:
			start = c
		elif not open and start >= 0:
			if (c - start) * cell_w >= 0.75:
				runs.append([start * cell_w, c * cell_w])
			start = -1
	return runs


func _spark(p: Vector3, n: Vector3) -> void:
	Effects.burst(p, n, Color(1.0, 0.8, 0.4), 6, 0.03, true)
	Effects.burst(p, n, debris_color, 2, 0.025, false, "metal")
	Assets.play3d("ricochet", p, -6.0, 25.0)


func _debris(p: Vector3, n: Vector3, count: int) -> void:
	Effects.burst(p, n, debris_color, clampi(count * 3, 4, 40), 0.05 if count < 4 else 0.09, false, "metal" if reinforced else debris_kind)
	if count >= 12:
		# Breach: a thick cloud on both sides that hangs for a while.
		var size := clampf(count * 0.05, 1.4, 3.2)
		Effects.dust(p + n * 0.35, size, 10, 1.7)
		Effects.dust(p - n * 0.35, size * 0.8, 6, 1.4)
	elif count > 3:
		Effects.dust(p, clampf(count * 0.05, 0.6, 2.5), 6, 1.2)


## Pieces that stay for the round, without physics: chunks on the floor on both sides of the hole and
## a few hanging from its rim (they go when the cell holding them breaks).
func _leave_debris(indices: Array) -> void:
	if indices.size() < 3 or DisplayServer.get_name() == "headless" or not is_inside_tree():
		return
	var kind_name := "metal" if reinforced else debris_kind
	var space := get_world_3d().direct_space_state
	var half_t := thickness * 0.5
	for j in clampi(indices.size() >> 1, 3, 12):
		var c := cell_center(indices[randi() % indices.size()])
		var side := 1.0 if j % 2 == 0 else -1.0
		var from := to_global(Vector3(c.x + randf_range(-0.15, 0.15), c.y, side * (half_t + randf_range(0.04, 0.5))))
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * 4.0, Assets.L_WORLD))
		if not hit.is_empty():
			_keep(Effects.shard(kind_name, debris_color, randf_range(0.05, 0.14)), hit.position + Vector3.UP * 0.015)
	var hung := 0
	for i: int in indices:
		if hung >= 4:
			break
		for n: Vector2i in SUPPORT_NEIGHBORS:
			var x := i % cols + n.x
			var y := floori(float(i) / cols) + n.y
			if x < 0 or y < 0 or x >= cols or y >= rows or hp[y * cols + x] <= 0.0 or randf() > 0.35:
				continue
			var at := cell_center(i).lerp(cell_center(y * cols + x), 0.5)
			at.z = randf_range(0.5, 1.0) * half_t * (1.0 if randf() < 0.5 else -1.0)
			_keep(Effects.shard(kind_name, debris_color, randf_range(0.035, 0.08)), to_global(at), y * cols + x)
			hung += 1
			break


func _keep(piece: Node3D, pos: Vector3, holder := -1) -> void:
	if piece == null:
		return
	add_child(piece)
	piece.global_position = pos
	piece.rotation = Vector3(randf_range(-PI, PI), randf_range(-PI, PI), randf_range(-PI, PI))
	_debris_left.append(piece)
	if holder >= 0:
		var marks: Array = _impact_marks.get(holder, [])
		marks.append(piece)
		_impact_marks[holder] = marks
	while _debris_left.size() > MAX_DEBRIS:
		var old: Node = _debris_left.pop_front()
		if is_instance_valid(old):
			old.queue_free()
