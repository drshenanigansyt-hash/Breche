class_name Destructible
extends StaticBody3D
## A wall, floor hatch or barricade made of small cells. Bullets, melee and explosives remove cells.
## Local frame: the surface spans x in [0, width], y in [0, height], z in [-thickness/2, thickness/2].

enum Kind { WALL, EXTERIOR, FLOOR, BARRICADE }

signal changed

const WALL_SHADER := preload("res://scripts/map/wall.gdshader")
const OFFSCREEN := Vector3(0, -5000, 0)

var kind: Kind = Kind.WALL
var width := 4.0
var height := 3.0
var thickness := 0.2
var cols := 1
var rows := 1
var cell_w := 0.25
var cell_h := 0.25
var hp := PackedFloat32Array()
var owner_ids := PackedInt32Array()
var max_cell_hp := 3.0
var reinforceable := false
var reinforced := false
var rooms: Array = []
var debris_color := Color(0.82, 0.8, 0.75)
var nav_holes: Array = []  # [x_start, x_end] runs already linked for navigation
var floor_opened := false

var _mm: MultiMesh
var _mmi: MultiMeshInstance3D
var _mat: ShaderMaterial
var _alive := 0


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
		Kind.BARRICADE:
			max_cell_hp = 1.0
			collision_layer = Assets.L_BARRICADE
			debris_color = Color(0.45, 0.32, 0.2)
		Kind.FLOOR:
			max_cell_hp = 4.0
			collision_layer = Assets.L_WORLD
			debris_color = Color(0.55, 0.42, 0.3)
		_:
			max_cell_hp = 3.0
			collision_layer = Assets.L_WORLD
	add_to_group("destructible")

	var box := BoxShape3D.new()
	box.size = Vector3(cell_w, cell_h, t)
	var mesh := BoxMesh.new()
	mesh.size = box.size
	_mm = MultiMesh.new()
	_mm.transform_format = MultiMesh.TRANSFORM_3D
	_mm.mesh = mesh
	_mm.instance_count = cols * rows
	hp.resize(cols * rows)
	owner_ids.resize(cols * rows)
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
				owner_ids[i] = -1
				_mm.set_instance_transform(i, Transform3D(Basis(), OFFSCREEN))
				continue
			hp[i] = max_cell_hp
			var oid := create_shape_owner(self)
			shape_owner_add_shape(oid, box)
			shape_owner_set_transform(oid, Transform3D(Basis(), center))
			owner_ids[i] = oid
			_mm.set_instance_transform(i, Transform3D(Basis(), center))
			_alive += 1
	_mmi = MultiMeshInstance3D.new()
	_mmi.multimesh = _mm
	add_child(_mmi)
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
	_mat.set_shader_parameter("scale_a", style.get("scale_a", 0.5))
	_mat.set_shader_parameter("scale_b", style.get("scale_b", 0.5))
	_mat.set_shader_parameter("scale_r", 0.6)
	_mmi.material_override = _mat


func _ready() -> void:
	_mat.set_shader_parameter("front_dir", global_transform.basis.z.normalized())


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
func bullet_hit(p: Vector3, dir: Vector3, damage: float) -> bool:
	if reinforced:
		_spark(p, -dir)
		return false
	var local := to_local(p + dir.normalized() * 0.02)
	var i := cell_at_local(local)
	if hp[i] > 0.0:
		hp[i] -= damage
		if hp[i] <= 0.0:
			_remove_cells([i], p, -dir)
	return true


## Explosion or melee: removes the cells whose centres are within the box half-extents (metres)
## around the world point. Hard breaches also cut reinforced surfaces.
func cut(world_center: Vector3, half_w: float, half_h: float, hard := false) -> int:
	if reinforced and not hard:
		_spark(world_center, global_transform.basis.z)
		return 0
	var lc := to_local(world_center)
	var hit: Array = []
	for i in hp.size():
		if hp[i] <= 0.0:
			continue
		var cc := cell_center(i)
		if absf(cc.x - lc.x) <= half_w and absf(cc.y - lc.y) <= half_h:
			hit.append(i)
	if not hit.is_empty():
		if hard and reinforced:
			Assets.play3d("debris_metal", world_center, 2.0, 50.0)
		_remove_cells(hit, world_center, global_transform.basis.z)
	return hit.size()


## Removes cells within a sphere (grenades).
func blast(world_center: Vector3, radius: float) -> int:
	if reinforced:
		return 0
	var lc := to_local(world_center)
	if absf(lc.z) > radius:
		return 0
	var r := sqrt(radius * radius - lc.z * lc.z)
	var hit: Array = []
	for i in hp.size():
		if hp[i] > 0.0 and Vector2(cell_center(i).x - lc.x, cell_center(i).y - lc.y).length() <= r:
			hit.append(i)
	if not hit.is_empty():
		_remove_cells(hit, world_center, global_transform.basis.z)
	return hit.size()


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
	_mat.set_shader_parameter("reinforced", side if side != 0.0 else 1.0)
	Assets.play3d("reinforce", global_transform * Vector3(width * 0.5, 1.2, 0), 0.0, 30.0)
	changed.emit()


func _remove_cells(indices: Array, fx_pos: Vector3, fx_normal: Vector3) -> void:
	for i in indices:
		hp[i] = 0.0
		if owner_ids[i] >= 0:
			shape_owner_set_disabled(owner_ids[i], true)
		_mm.set_instance_transform(i, Transform3D(Basis(), OFFSCREEN))
		_alive -= 1
	if kind == Kind.BARRICADE and intact_ratio() < 0.35 and _alive > 0:
		destroy_all()
		return
	_debris(fx_pos, fx_normal, indices.size())
	if indices.size() > 2:
		Assets.play3d("debris" if kind != Kind.BARRICADE else "wood_break", fx_pos, 0.0, 45.0)
	else:
		Assets.play3d("chip", fx_pos, -8.0, 25.0)
	changed.emit()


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
	Assets.play3d("ricochet", p, -6.0, 25.0)


func _debris(p: Vector3, n: Vector3, count: int) -> void:
	Effects.burst(p, n, debris_color, clampi(count * 3, 4, 40), 0.05 if count < 4 else 0.09, false)
	if count > 3:
		Effects.dust(p, clampf(count * 0.04, 0.6, 2.5))
