extends RefCounted
## Render the boundary of the solid cells. Collision and navigation keep the same grid.

const DEPTHS := [-1.0, -0.83, -0.63, 0.63, 0.83, 1.0]
const NEIGHBORS := [Vector2i.DOWN, Vector2i.RIGHT, Vector2i.UP, Vector2i.LEFT]
const FRACTURE_STEPS := [0.0, 0.23, 0.51, 0.77, 1.0]


static func build(hp: PackedFloat32Array, cols: int, rows: int, cell: Vector2, thickness: float) -> ArrayMesh:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var half_depth := thickness * 0.5
	for y in rows:
		for x in cols:
			if hp[y * cols + x] <= 0.0:
				continue
			var grid := [Vector2i(x, y), Vector2i(x + 1, y), Vector2i(x + 1, y + 1), Vector2i(x, y + 1)]
			var front := PackedVector3Array()
			var back := PackedVector3Array()
			var corners := PackedByteArray()
			for point: Vector2i in grid:
				var chipped := _chipped(hp, cols, rows, point)
				corners.append(1 if chipped else 0)
				front.append(_point(point, cell, half_depth, 1.0, chipped))
				back.append(_point(point, cell, half_depth, -1.0, chipped))
			var neighbors := PackedFloat32Array()
			for edge in 4:
				var n: Vector2i = NEIGHBORS[edge]
				var nx := x + n.x if edge % 2 == 1 else x
				var ny := y - n.y if edge % 2 == 0 else y
				var boundary := nx < 0 or ny < 0 or nx >= cols or ny >= rows
				neighbors.append(-1.0 if boundary else hp[ny * cols + nx])
			if not neighbors.has(0.0):
				_quad(surface, front[3], front[2], front[1], front[0], Vector3.BACK, Color.BLACK)
				_quad(surface, back[0], back[1], back[2], back[3], Vector3.FORWARD, Color.BLACK)
			for edge in 4:
				var j := (edge + 1) % 4
				var n: Vector2i = NEIGHBORS[edge]
				var normal := Vector3(n.x, -n.y, 0)
				var neighbor := neighbors[edge]
				var broken := neighbor == 0.0
				var stops := FRACTURE_STEPS if broken else [0.0, 1.0]
				if neighbors.has(0.0):
					for side in [-1.0, 1.0]:
						var axis := Vector3(0, 0, side)
						var mid := Vector3((x + 0.5) * cell.x, (y + 0.5) * cell.y, side * half_depth)
						for k in stops.size() - 1:
							var a := _lip_point(grid, corners, edge, cell, half_depth, side, stops[k], normal)
							var b := _lip_point(grid, corners, edge, cell, half_depth, side, stops[k + 1], normal)
							if (b - mid).cross(a - mid).dot(axis) < 0.0:
								_triangle(surface, mid, b, a, axis, Color.BLACK)
							else:
								_triangle(surface, mid, a, b, axis, Color.BLACK)
				if neighbor > 0.0:
					continue
				if not broken:
					_quad(surface, back[j], back[edge], front[edge], front[j], normal, Color.BLACK)
					continue
				for k in DEPTHS.size() - 1:
					var a: float = DEPTHS[k]
					var b: float = DEPTHS[k + 1]
					var color := Color(0, 1, 0)  # fracture
					if k == 0 or k == DEPTHS.size() - 2:
						color.b = 1.0  # chipped face skin
					for step in FRACTURE_STEPS.size() - 1:
						var t: float = FRACTURE_STEPS[step]
						var end: float = FRACTURE_STEPS[step + 1]
						_quad(surface,
							_lip_point(grid, corners, edge, cell, half_depth, a, end, normal),
							_lip_point(grid, corners, edge, cell, half_depth, a, t, normal),
							_lip_point(grid, corners, edge, cell, half_depth, b, t, normal),
							_lip_point(grid, corners, edge, cell, half_depth, b, end, normal),
							normal, color)
	surface.generate_tangents()
	return surface.commit()


static func _chipped(hp: PackedFloat32Array, cols: int, rows: int, p: Vector2i) -> bool:
	# Keep the original panel perimeter and the intact door/window frame straight.
	if p.x == 0 or p.x == cols or p.y == 0 or p.y == rows:
		return false
	var broken := false
	for y in range(p.y - 1, p.y + 1):
		for x in range(p.x - 1, p.x + 1):
			var v := hp[y * cols + x]
			if v < 0:
				return false
			broken = broken or v == 0.0
	return broken


static func _point(p: Vector2i, cell: Vector2, half_depth: float, depth: float, chipped: bool) -> Vector3:
	var q := Vector2(p) * cell
	if chipped:
		var phase := float(p.x * 47 + p.y * 101)
		var rough := Vector2(sin(phase + depth * 2.8), cos(phase * 2.17 + depth * 1.5))
		q += rough * cell * lerpf(0.13, 0.23, absf(depth))
	return Vector3(q.x, q.y, depth * half_depth)


static func _lip_point(grid: Array, corners: PackedByteArray, edge: int, cell: Vector2,
		half_depth: float, depth: float, t: float, out: Vector3) -> Vector3:
	var j := (edge + 1) % 4
	var head: Vector2i = grid[edge]
	var a := _point(head, cell, half_depth, depth, corners[edge] != 0)
	var b := _point(grid[j], cell, half_depth, depth, corners[j] != 0)
	var shape := sin(t * PI) * (0.50 + 0.50 * sin(float(head.x * 17 + head.y * 22 + edge) + t * 19.0 + depth * 2.0))
	return a.lerp(b, t) - out * (minf(cell.x, cell.y) * 0.24 * shape)


static func _quad(s: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, normal: Vector3, color: Color) -> void:
	# Godot fronts are clockwise. Use a consistent orientation for both sides of the break.
	if (c - a).cross(b - a).dot(normal) < 0.0:
		_triangle(s, a, c, b, normal, color)
		_triangle(s, a, d, c, normal, color)
	else:
		_triangle(s, a, b, c, normal, color)
		_triangle(s, a, c, d, normal, color)


static func _triangle(s: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, normal: Vector3, color: Color) -> void:
	var face := (c - a).cross(b - a).normalized()
	for v: Vector3 in [a, b, c]:
		s.set_normal(face)
		s.set_color(color)
		if absf(normal.z) > 0.5:
			s.set_uv(Vector2(-v.x * normal.z, -v.y))
		elif absf(normal.x) > 0.5:
			s.set_uv(Vector2(v.z * normal.x, -v.y))
		else:
			s.set_uv(Vector2(v.x, v.z * normal.y))
		s.add_vertex(v)
