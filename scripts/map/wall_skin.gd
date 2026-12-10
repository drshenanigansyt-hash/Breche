extends RefCounted
## Render the solid cells with a fine, irregular outline. Collision, damage and navigation keep the
## coarse grid: only the visible surface follows a smoothed field, sampled SUB times per cell side
## (marching squares). Cells far from any break stay one quad per face, so intact walls cost the same.

## Floors and barricades: depth stops of a fracture (fraction of half the thickness) and how far each
## one sticks out past the face outline (metres for a 0.2 m wall). Walls use stepped layers (_steps).
const DEPTHS := [-1.0, -0.83, -0.63, 0.0, 0.63, 0.83, 1.0]
const SPALL := [0.0, 0.012, 0.028, 0.044, 0.028, 0.012, 0.0]
## Interior wall studs, on the timber bands that wall.gdshader paints in the core.
const STUD_STEP := 1.0 / 2.6
const STUD_START := 0.2 / 2.6
const STUD_HALF := 0.024
const WOOD := Color(1, 1, 0)
const SUB := 4
## Outline roughness in field units. Below 0.5, so intact and open areas never flip.
const NOISE := 0.3
## Cell sides in corner order: bottom, right, top, left.
const SIDES := [Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)]
const RIM := Color(1, 0, 0)  # face vertex on a cut: the shader chips the paint around it
const SKIN := Color(0, 1, 1)  # fracture layer just under the paint
const CORE := Color(0, 1, 0)

var hp: PackedFloat32Array
var cols := 1
var rows := 1
var cell := Vector2.ONE
var half := 0.1
var seed_offset := Vector2.ZERO
var spall_scale := 1.0
var nx := 1
var samples := PackedFloat32Array()
var dirs := {}
var profiles := {}
var kind := 0
var metal_side := 0.0
var modes := PackedInt32Array()
var broken := false
## Triangles of the drawn surface without the studs: the wall's collision (see Destructible).
var solid_faces := PackedVector3Array()
var verts := PackedVector3Array()
var norms := PackedVector3Array()
var colors := PackedColorArray()
var uvs := PackedVector2Array()


func build(p_hp: PackedFloat32Array, p_cols: int, p_rows: int, p_cell: Vector2, thickness: float, noise_seed := 0.0,
		p_kind := 0, p_metal_side := 0.0) -> ArrayMesh:
	hp = p_hp
	kind = p_kind
	metal_side = p_metal_side
	cols = p_cols
	rows = p_rows
	cell = p_cell
	half = thickness * 0.5
	seed_offset = Vector2(noise_seed, noise_seed * 0.61 + 3.7)
	spall_scale = clampf(half / 0.1, 0.35, 1.3)
	nx = cols * SUB + 1
	samples.resize(nx * (rows * SUB + 1))
	samples.fill(INF)
	modes.resize(cols * rows)
	for y in rows:
		for x in cols:
			var mode := -2
			if _state(x, y) >= 0:
				mode = _around(x, y)
				broken = broken or mode != 1
			modes[y * cols + x] = mode
			match mode:
				1:
					_full_cell(x, y)
				-1:
					_mixed_cell(x, y)
	solid_faces = verts.duplicate()
	if kind == 0 and broken:
		_studs()
	if verts.is_empty():
		return null
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var surface := SurfaceTool.new()
	surface.create_from_arrays(arrays)
	surface.generate_tangents()
	return surface.commit()


## 1 = solid, 0 = broken, -1 = no cell (opening or outside the panel).
func _state(x: int, y: int) -> int:
	if x < 0 or y < 0 or x >= cols or y >= rows:
		return -1
	var v := hp[y * cols + x]
	if v > 0.0:
		return 1
	return 0 if v == 0.0 else -1


## 1 when the cell and its neighbours are all solid, 0 when all broken, -1 when the outline crosses it.
func _around(x: int, y: int) -> int:
	var seen := 0
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var v := _state(x + dx, y + dy)
			if v == 1:
				seen |= 1
			elif v == 0:
				seen |= 2
	if seen == 1:
		return 1
	return 0 if seen == 2 else -1


## Solid above 0.5: cell values blended between cell centres (cells that do not exist are left out,
## so frames and panel edges stay straight), plus a fixed noise for a broken look.
func _field(p: Vector2) -> float:
	var g := Vector2(p.x / cell.x - 0.5, p.y / cell.y - 0.5)
	var gx := floori(g.x)
	var gy := floori(g.y)
	var fx := g.x - gx
	var fy := g.y - gy
	var sum := 0.0
	var weight := 0.0
	for k in 4:
		var right := (k & 1) == 1
		var up := (k & 2) == 2
		var v := _state(gx + (1 if right else 0), gy + (1 if up else 0))
		if v < 0:
			continue
		var w := (fx if right else 1.0 - fx) * (fy if up else 1.0 - fy)
		sum += w * v
		weight += w
	var base := sum / weight if weight > 0.000001 else 1.0
	return base + NOISE * (_value(p * 11.0 + seed_offset) * 0.7 + _value(p * 26.0 - seed_offset) * 0.3)


func _value(p: Vector2) -> float:
	var i := p.floor()
	var f := p - i
	f = f * f * (Vector2(3.0, 3.0) - f * 2.0)
	return lerpf(lerpf(_hash(i.x, i.y), _hash(i.x + 1.0, i.y), f.x),
		lerpf(_hash(i.x, i.y + 1.0), _hash(i.x + 1.0, i.y + 1.0), f.x), f.y)


func _hash(x: float, y: float) -> float:
	return fposmod(sin(x * 127.1 + y * 311.7) * 43758.5453, 1.0) * 2.0 - 1.0


func _pos(i: int, j: int) -> Vector2:
	return Vector2(i * cell.x / SUB, j * cell.y / SUB)


func _sample(i: int, j: int) -> float:
	var k := j * nx + i
	if samples[k] == INF:
		samples[k] = _field(_pos(i, j))
	return samples[k]


## Where the outline crosses between two samples. Same order on both sides of an edge, so neighbours
## get the exact same point and the mesh stays closed.
func _cross(a: Vector2i, b: Vector2i) -> Vector2:
	if b.y * nx + b.x < a.y * nx + a.x:
		var swap := a
		a = b
		b = swap
	var fa := _sample(a.x, a.y)
	var fb := _sample(b.x, b.y)
	var t := clampf((0.5 - fa) / (fb - fa), 0.04, 0.96)
	return _pos(a.x, a.y).lerp(_pos(b.x, b.y), t)


func _full_cell(x: int, y: int) -> void:
	var c := PackedVector2Array([
		Vector2(x * cell.x, y * cell.y), Vector2((x + 1) * cell.x, y * cell.y),
		Vector2((x + 1) * cell.x, (y + 1) * cell.y), Vector2(x * cell.x, (y + 1) * cell.y)])
	_face(c, PackedByteArray([0, 0, 0, 0]))
	for side in 4:
		var n: Vector2i = SIDES[side]
		if _state(x + n.x, y + n.y) < 0:
			_frame(c[side], c[(side + 1) % 4], n)


## Fully solid sub-squares of a row are merged into one quad.
func _mixed_cell(x: int, y: int) -> void:
	for b in SUB:
		var run := -1
		for a in SUB:
			if _sub_square(x, y, a, b):
				if run < 0:
					run = a
			elif run >= 0:
				_run(x, y, run, a, b)
				run = -1
		if run >= 0:
			_run(x, y, run, SUB, b)


func _run(x: int, y: int, a0: int, a1: int, b: int) -> void:
	var i0 := x * SUB + a0
	var i1 := x * SUB + a1
	var j := y * SUB + b
	_face(PackedVector2Array([_pos(i0, j), _pos(i1, j), _pos(i1, j + 1), _pos(i0, j + 1)]), PackedByteArray([0, 0, 0, 0]))


## Emits the part of one sub-square that is solid. Returns true when all of it is (left to _run).
func _sub_square(x: int, y: int, a: int, b: int) -> bool:
	var i := x * SUB + a
	var j := y * SUB + b
	var ids: Array[Vector2i] = [Vector2i(i, j), Vector2i(i + 1, j), Vector2i(i + 1, j + 1), Vector2i(i, j + 1)]
	var f := PackedFloat32Array()
	var inside := 0
	for k in 4:
		f.append(_sample(ids[k].x, ids[k].y))
		if f[k] > 0.5:
			inside |= 1 << k
	if inside == 0:
		return false
	var on_side := [b == 0, a == SUB - 1, b == SUB - 1, a == 0]
	for side in 4:
		var n: Vector2i = SIDES[side]
		if not on_side[side] or _state(x + n.x, y + n.y) >= 0:
			continue
		var q := (side + 1) % 4
		var p_in := (inside & (1 << side)) != 0
		var q_in := (inside & (1 << q)) != 0
		if not p_in and not q_in:
			continue
		var pa := _pos(ids[side].x, ids[side].y) if p_in else _cross(ids[side], ids[q])
		var pb := _pos(ids[q].x, ids[q].y) if q_in else _cross(ids[side], ids[q])
		_frame(pa, pb, n)
	if inside == 15:
		return true
	if (inside == 5 or inside == 10) and (f[0] + f[1] + f[2] + f[3]) * 0.25 <= 0.5:
		# Saddle with an open centre: two separate corners.
		for k in 4:
			if (inside & (1 << k)) == 0:
				continue
			var e_in := _cross(ids[(k + 3) % 4], ids[k])
			var e_out := _cross(ids[k], ids[(k + 1) % 4])
			_face(PackedVector2Array([e_in, _pos(ids[k].x, ids[k].y), e_out]), PackedByteArray([1, 0, 1]))
			_cut(e_out, e_in)
		return false
	# Walk the corners counter-clockwise: the solid polygon, with the outline crossings in between.
	var pts := PackedVector2Array()
	var rim := PackedByteArray()
	for k in 4:
		var next := (k + 1) % 4
		var k_in := (inside & (1 << k)) != 0
		if k_in:
			pts.append(_pos(ids[k].x, ids[k].y))
			rim.append(0)
		if k_in != ((inside & (1 << next)) != 0):
			pts.append(_cross(ids[k], ids[next]))
			rim.append(1)
	_face(pts, rim)
	var count := pts.size()
	for m in count:
		if rim[m] == 1 and rim[(m + 1) % count] == 1:
			_cut(pts[m], pts[(m + 1) % count])
	return false


## Front and back paint of a convex polygon.
func _face(pts: PackedVector2Array, rim: PackedByteArray) -> void:
	for side in [1.0, -1.0]:
		var z: float = side * half
		var normal := Vector3(0, 0, side)
		for k in range(1, pts.size() - 1):
			_tri(Vector3(pts[0].x, pts[0].y, z), Vector3(pts[k].x, pts[k].y, z), Vector3(pts[k + 1].x, pts[k + 1].y, z),
				RIM if rim[0] == 1 else Color.BLACK, RIM if rim[k] == 1 else Color.BLACK, RIM if rim[k + 1] == 1 else Color.BLACK, normal)


## Straight edge along a door, window or panel border.
func _frame(a: Vector2, b: Vector2, n: Vector2i) -> void:
	var normal := Vector3(n.x, n.y, 0)
	_quad(Vector3(a.x, a.y, -half), Vector3(b.x, b.y, -half), Vector3(b.x, b.y, half), Vector3(a.x, a.y, half), normal, Color.BLACK)


## Fracture wall under an outline segment a -> b (solid on the left), one strip per layer: layers that
## break at different depths leave ledges facing the room.
func _cut(a: Vector2, b: Vector2) -> void:
	var d := b - a
	if d.length_squared() < 0.0000001:
		return
	var out := Vector3(d.y, -d.x, 0).normalized()
	var pa := _profile(a)
	var pb := _profile(b)
	for k in pa.size() - 1:
		var dz := pa[k + 1].z - pa[k].z + pb[k + 1].z - pb[k].z
		var grow := (pa[k + 1] - pa[k] + pb[k + 1] - pb[k]).dot(out)
		var normal := out * dz - Vector3(0, 0, grow)
		if normal.length_squared() < 0.00000001:
			continue
		var color := SKIN if maxf(absf(pa[k].z), absf(pa[k + 1].z)) > 0.7 * half else CORE
		_quad(pa[k], pb[k], pb[k + 1], pa[k + 1], normal, color)
	if metal_side != 0.0:
		_flap(a, b, out)


## Fracture points of one outline point, from the back face to the front face.
func _profile(p: Vector2) -> PackedVector3Array:
	if profiles.has(p):
		return profiles[p]
	var dir := _spall_dir(p)
	var pts := PackedVector3Array()
	for s: Vector2 in _steps(p):
		var o := s.y * spall_scale
		pts.append(Vector3(p.x + dir.x * o, p.y + dir.y * o, s.x * half))
	profiles[p] = pts
	return pts


## (depth, metres past the outline) per layer change.
func _steps(p: Vector2) -> PackedVector2Array:
	if kind == 0:
		# Finish coat, plaster board (each side breaks on its own line), then the cavity.
		var back := 0.008 + 0.06 * _layer(p, 1)
		var core := 0.004 + 0.05 * _layer(p, 2)
		var front := 0.008 + 0.06 * _layer(p, 3)
		return PackedVector2Array([Vector2(-1, 0), Vector2(-0.88, 0), Vector2(-0.88, back), Vector2(-0.66, back),
			Vector2(-0.66, core), Vector2(0.66, core), Vector2(0.66, front), Vector2(0.88, front), Vector2(0.88, 0), Vector2(1, 0)])
	if kind == 1:
		# Three rows of bricks, each brick pulled back or sticking out on its own.
		var w1 := _brick(p, 1)
		var w2 := _brick(p, 2)
		var w3 := _brick(p, 3)
		return PackedVector2Array([Vector2(-1, 0), Vector2(-0.9, 0), Vector2(-0.9, w1), Vector2(-0.3, w1),
			Vector2(-0.3, w2), Vector2(0.3, w2), Vector2(0.3, w3), Vector2(0.9, w3), Vector2(0.9, 0), Vector2(1, 0)])
	var steps := PackedVector2Array()
	for k in DEPTHS.size():
		var spall: float = SPALL[k]
		var depth: float = DEPTHS[k]
		steps.append(Vector2(depth, spall * (0.4 + 0.6 * (_hash(p.x * 61.0 + k * 7.3, p.y * 59.0) + 1.0))))
	return steps


## Slow noise in [0, 1] for one layer, so a ledge widens and narrows along the hole.
func _layer(p: Vector2, layer: int) -> float:
	return clampf(0.5 + 0.6 * _value(p * 6.5 + Vector2(layer * 17.3, layer * 9.1) + seed_offset), 0.0, 1.0)


## Same offset over a whole brick (21 x 8 cm, half-brick bond), different in each row of the thickness.
func _brick(p: Vector2, row: int) -> float:
	var course := floori(p.y / 0.08)
	var brick := floori(p.x / 0.21 + 0.5 * (course & 1))
	return 0.008 + 0.06 * (0.5 + 0.5 * _hash(brick * 1.7 + row * 31.3, course * 2.3 + seed_offset.x))


## Reinforcement sheet torn along the outline and bent away from the wall on its side.
func _flap(a: Vector2, b: Vector2, out: Vector3) -> void:
	var z := metal_side * half
	var la := 0.02 + 0.1 * _layer(a, 5)
	var lb := 0.02 + 0.1 * _layer(b, 5)
	var da := _spall_dir(a)
	var db := _spall_dir(b)
	var a0 := Vector3(a.x, a.y, z)
	var b0 := Vector3(b.x, b.y, z)
	var a1 := Vector3(a.x + da.x * la * 0.5, a.y + da.y * la * 0.5, z + metal_side * la * 0.85)
	var b1 := Vector3(b.x + db.x * lb * 0.5, b.y + db.y * lb * 0.5, z + metal_side * lb * 0.85)
	var normal := Vector3(0, 0, metal_side) - out * 0.6
	_quad(a0, b0, b1, a1, normal, CORE)
	_quad(a0, b0, b1, a1, -normal, CORE)


## Open (0), solid (1) or no cell (-1) at a point, using the cell modes to skip the field when possible.
func _open_at(x: float, y: float) -> int:
	var cx := clampi(floori(x / cell.x), 0, cols - 1)
	var cy := clampi(floori(y / cell.y), 0, rows - 1)
	var mode := modes[cy * cols + cx]
	if mode == -2:
		return -1
	if mode != -1:
		return mode
	return 1 if _field(Vector2(x, y)) > 0.5 else 0


## Wooden studs inside interior walls: whole across a small hole, snapped stubs across a big one.
func _studs() -> void:
	var width := cols * cell.x
	var step := cell.y / SUB
	var count := rows * SUB
	var k := 0
	var x := STUD_START
	while x < width - 0.04:
		if x > 0.04:
			var line := PackedInt32Array()
			for j in count + 1:
				line.append(_open_at(x, j * step))
			var j0 := -1
			for j in count + 2:
				var open := j <= count and line[j] == 0
				if open and j0 < 0:
					j0 = j
				elif not open and j0 >= 0:
					_stud(x, k, line, j0, j - 1, step, count)
					j0 = -1
		x += STUD_STEP
		k += 1


func _stud(x: float, k: int, line: PackedInt32Array, j0: int, j1: int, step: float, count: int) -> void:
	var bottom := 0.0 if j0 == 0 else ((j0 - 1) * step if line[j0 - 1] == 1 else -1.0)
	var top := count * step if j1 == count else ((j1 + 1) * step if line[j1 + 1] == 1 else -1.0)
	if bottom < 0.0 and top < 0.0:
		return
	var r1 := 0.5 + 0.5 * _hash(k * 3.1 + 0.7, j0 * 1.9 + seed_offset.x)
	var r2 := 0.5 + 0.5 * _hash(k * 5.3 + 2.1, j1 * 2.7 + seed_offset.y)
	var gap := (j1 - j0 + 1) * step
	if bottom >= 0.0 and top >= 0.0 and gap < 0.55:
		_beam(x, bottom, top, false, r1, r2)
		return
	# Stubs stay short where people walk through: on the floor plate and hanging over a breach.
	var rise := 0.12 if j0 == 0 else 0.45
	if bottom >= 0.0:
		_beam(x, bottom, j0 * step + clampf(gap * (0.12 + 0.3 * r1), 0.04, rise), true, r1, r2)
	if top >= 0.0:
		_beam(x, top, j1 * step - clampf(gap * (0.1 + 0.25 * r2), 0.05, 0.3), true, r2, r1)


## One stud from y_from (inside the wall) to y_to; a broken one is bent with a splintered end.
func _beam(x: float, y_from: float, y_to: float, snapped: bool, r1: float, r2: float) -> void:
	var hd := minf(0.6 * half, 0.045)
	var dir := signf(y_to - y_from)
	var bend := Vector3((r2 - 0.5) * 0.04, 0, (r1 - 0.5) * 0.05) if snapped else Vector3.ZERO
	var corners := [Vector2(-STUD_HALF, -hd), Vector2(STUD_HALF, -hd), Vector2(STUD_HALF, hd), Vector2(-STUD_HALF, hd)]
	var sides := [Vector3(0, 0, -1), Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(-1, 0, 0)]
	var base := PackedVector3Array()
	var tip := PackedVector3Array()
	for i in 4:
		var c: Vector2 = corners[i]
		base.append(Vector3(x + c.x, y_from, c.y))
		var short := 0.06 * (0.5 + 0.5 * _hash(x * 13.0 + i, y_to * 7.0 + i * 3.0)) if snapped else 0.0
		tip.append(Vector3(x + c.x, y_to - dir * short, c.y) + bend)
	for i in 4:
		var q := (i + 1) % 4
		_quad(base[i], base[q], tip[q], tip[i], sides[i], WOOD)
	if snapped:
		var spike := Vector3(x + (r1 - 0.5) * STUD_HALF, y_to + dir * 0.03 * r2, (r2 - 0.5) * hd) + bend
		for i in 4:
			var side: Vector3 = sides[i]
			_tri(tip[i], tip[(i + 1) % 4], spike, WOOD, WOOD, WOOD, Vector3(0, dir, 0) + side * 0.5)


## Direction from the solid into the hole at an outline point (zero against a frame, which stays flat).
func _spall_dir(p: Vector2) -> Vector2:
	if dirs.has(p):
		return dirs[p]
	var dir := Vector2.ZERO
	if not _on_frame(p):
		var e := 0.004
		var g := Vector2(_field(p + Vector2(e, 0)) - _field(p - Vector2(e, 0)), _field(p + Vector2(0, e)) - _field(p - Vector2(0, e)))
		if g.length_squared() > 0.000000000001:
			dir = -g.normalized()
	dirs[p] = dir
	return dir


func _on_frame(p: Vector2) -> bool:
	var g := Vector2(p.x / cell.x, p.y / cell.y)
	var ix := roundi(g.x)
	var iy := roundi(g.y)
	if absf(g.x - ix) < 0.0001:
		var cy := clampi(floori(g.y), 0, rows - 1)
		if _state(ix - 1, cy) < 0 or _state(ix, cy) < 0:
			return true
	if absf(g.y - iy) < 0.0001:
		var cx := clampi(floori(g.x), 0, cols - 1)
		if _state(cx, iy - 1) < 0 or _state(cx, iy) < 0:
			return true
	return false


func _quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, normal: Vector3, color: Color) -> void:
	_tri(a, b, c, color, color, color, normal)
	_tri(a, c, d, color, color, color, normal)


## Godot fronts are clockwise: orient each triangle so it faces `normal`.
func _tri(a: Vector3, b: Vector3, c: Vector3, ca: Color, cb: Color, cc: Color, normal: Vector3) -> void:
	var face := (c - a).cross(b - a)
	if face.length_squared() < 0.00000000000001:
		return
	if face.dot(normal) < 0.0:
		var swap := b
		b = c
		c = swap
		var swap_color := cb
		cb = cc
		cc = swap_color
		face = -face
	face = face.normalized()
	_vertex(a, ca, face, normal)
	_vertex(b, cb, face, normal)
	_vertex(c, cc, face, normal)


func _vertex(v: Vector3, color: Color, face: Vector3, normal: Vector3) -> void:
	verts.append(v)
	norms.append(face)
	colors.append(color)
	var n := normal.abs()
	if n.z >= n.x and n.z >= n.y:
		uvs.append(Vector2(-v.x * signf(normal.z), -v.y))
	elif n.x >= n.y:
		uvs.append(Vector2(v.z * signf(normal.x), -v.y))
	else:
		uvs.append(Vector2(v.x, v.z * signf(normal.y)))
