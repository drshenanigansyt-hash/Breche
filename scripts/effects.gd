class_name Effects
extends RefCounted
## Short-lived visual effects: debris, dust, tracers, muzzle flashes, explosions, bullet holes.

const MAX_HOLES := 80
static var _holes: Array = []
static var _box_mesh: BoxMesh
static var _dust_mesh: QuadMesh
static var _hole_mesh: QuadMesh
static var _shards := {}  # "plaster" / "wood" / "metal" -> Array of shard meshes (fx_debris_<kind>.glb)
static var _spark_mesh: Mesh
static var _impact_mats := {}


static func _root() -> Node:
	var tree := Engine.get_main_loop() as SceneTree
	return tree.current_scene if tree else null


static func _auto_free(n: Node, seconds: float) -> void:
	var t := n.get_tree().create_timer(seconds, false)
	t.timeout.connect(n.queue_free)


## Flying bits from `pos` along `normal`: sparks (`glow`), shards (`debris` = "plaster", "wood" or
## "metal", from fx_debris_<debris>.glb; plaster takes `color`) or small boxes of `color`.
static func burst(pos: Vector3, normal: Vector3, color: Color, amount: int, size: float, glow: bool, debris := "") -> void:
	var root := _root()
	if root == null:
		return
	var meshes: Array = []
	if glow:
		var sm := _spark()
		if sm:
			meshes = [sm]
	elif debris != "":
		meshes = _shard_meshes(debris)
	if meshes.is_empty():
		_emit(root, pos, normal, color, amount, size, glow, null, 1.0)
		return
	# One emitter per shard shape (a few), the bits shared between them.
	var shapes := mini(meshes.size(), 3 if amount >= 6 else 1)
	meshes.shuffle()
	for k in shapes:
		var n := floori(float(amount) / shapes) + (1 if k < amount % shapes else 0)
		if n > 0:
			_emit(root, pos, normal, color, n, size, glow, meshes[k], 1.0 if glow else size / 0.06)


static func _emit(root: Node, pos: Vector3, normal: Vector3, color: Color, amount: int, size: float, glow: bool, mesh: Mesh, scale: float) -> void:
	if _box_mesh == null:
		_box_mesh = BoxMesh.new()
		_box_mesh.size = Vector3.ONE
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.amount = amount
	p.lifetime = 1.1 if not glow else 0.35
	p.explosiveness = 0.95
	p.direction = normal if normal.length() > 0.01 else Vector3.UP
	p.spread = 55.0
	p.initial_velocity_min = 1.5
	p.initial_velocity_max = 4.5 if not glow else 7.0
	p.gravity = Vector3(0, -9.8, 0)
	if mesh == null:
		p.mesh = _box_mesh
		p.scale_amount_min = size * 0.5
		p.scale_amount_max = size * 1.3
		p.angular_velocity_min = -360
		p.angular_velocity_max = 360
		var m := StandardMaterial3D.new()
		m.albedo_color = color
		m.roughness = 0.9
		if glow:
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			m.emission_enabled = true
			m.emission = color
			m.emission_energy_multiplier = 4.0
		p.material_override = m
	else:
		p.mesh = mesh
		p.scale_amount_min = scale * 0.6
		p.scale_amount_max = scale * 1.3
		if glow:
			# The streak trails behind its spark.
			p.particle_flag_align_y = true
		else:
			p.angular_velocity_min = -540
			p.angular_velocity_max = 540
			p.angle_min = -180
			p.angle_max = 180
			p.material_override = _tinted_shard(mesh, color)
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(p)
	p.global_position = pos
	p.emitting = true
	_auto_free(p, 2.0)


static func _shard_meshes(kind: String) -> Array:
	if kind == "masonry":
		kind = "plaster"
	if not _shards.has(kind):
		var list: Array = []
		var src := Assets.model("fx_debris_" + kind)
		for n in src.find_children("*", "MeshInstance3D", true, false):
			list.append((n as MeshInstance3D).mesh)
		src.free()
		_shards[kind] = list
	return _shards[kind]


static func rubble(pos: Vector3, normal: Vector3, kind: String, color: Color) -> void:
	var root := _root()
	if root == null or DisplayServer.get_name() == "headless":
		return
	var lineage := root.get_tree().get_nodes_in_group("breach_rubble")
	if lineage.size() >= 48:
		lineage[0].queue_free()
	var options := _shard_meshes(kind)
	if options.is_empty():
		return
	var mesh: Mesh = options[randi() % options.size()]
	var body := RigidBody3D.new()
	body.collision_layer = 0
	body.collision_mask = Assets.L_WORLD
	body.add_to_group("breach_rubble")
	var model := MeshInstance3D.new()
	model.mesh = mesh
	model.material_override = _tinted_shard(mesh, color)
	var extent := randf_range(0.052, 0.14)
	var box := mesh.get_aabb()
	var scale := extent / maxf(box.get_longest_axis_size(), 0.01)
	model.scale = Vector3.ONE * scale
	model.position = -box.get_center() * scale
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = (box.size * scale).max(Vector3.ONE * 0.016)
	collision.shape = shape
	body.add_child(model)
	body.add_child(collision)
	root.add_child(body)
	body.global_position = pos
	body.linear_velocity = normal * randf_range(1.0, 2.8) + Vector3(randf_range(-0.4, 0.4), randf_range(0.4, 1.4), 0.0)
	body.angular_velocity = Vector3(randf_range(-7, 7), randf_range(-7, 7), randf_range(-7, 7))
	_auto_free(body, 19.0)


## Plaster shards take the surface's colour (white walls, brick outside); wood and metal keep theirs.
static func _tinted_shard(mesh: Mesh, color: Color) -> Material:
	var mat := mesh.surface_get_material(0) as BaseMaterial3D
	if mat == null or not mat.resource_name.to_lower().contains("plaster"):
		return null
	var key := "shard|%s" % color
	if not _shards.has(key):
		var d := mat.duplicate() as BaseMaterial3D
		d.albedo_color = Color(minf(color.r * 1.2, 1.0), minf(color.g * 1.2, 1.0), minf(color.b * 1.2, 1.0))
		_shards[key] = d
	return _shards[key]


## The spark streak of fx_spark.glb turned to trail along -Y, as particles align +Y with their motion.
static func _spark() -> Mesh:
	if _spark_mesh:
		return _spark_mesh
	var src := Assets.model("fx_spark")
	var out := ArrayMesh.new()
	var turn := Basis(Vector3.RIGHT, -PI / 2.0)
	for n in src.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var arrays := mi.mesh.surface_get_arrays(i)
			var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			if verts.is_empty():
				continue  # no mesh data without a renderer (headless tests)
			var place := mi.transform
			for v in verts.size():
				verts[v] = turn * (place * verts[v])
			arrays[Mesh.ARRAY_VERTEX] = verts
			if arrays[Mesh.ARRAY_NORMAL] != null:
				var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
				for v in norms.size():
					norms[v] = turn * (place.basis * norms[v])
				arrays[Mesh.ARRAY_NORMAL] = norms
			arrays[Mesh.ARRAY_TANGENT] = null
			out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
			out.surface_set_material(out.get_surface_count() - 1, mi.mesh.surface_get_material(i))
	src.free()
	if out.get_surface_count() > 0:
		_spark_mesh = out
	return _spark_mesh


## A static shard of fx_debris_<kind> about `extent` metres long, centred on the returned pivot.
## No physics: for debris that stays where it is put. Null without a renderer.
static func shard(kind: String, color: Color, extent: float) -> Node3D:
	if DisplayServer.get_name() == "headless":
		return null
	var options := _shard_meshes(kind)
	if options.is_empty():
		return null
	var mesh: Mesh = options[randi() % options.size()]
	var pivot := Node3D.new()
	var model := MeshInstance3D.new()
	model.mesh = mesh
	model.material_override = _tinted_shard(mesh, color)
	var box := mesh.get_aabb()
	var scale := extent / maxf(box.get_longest_axis_size(), 0.01)
	model.scale = Vector3.ONE * scale
	model.position = -box.get_center() * scale
	pivot.add_child(model)
	return pivot


## `puffs` billboards; `density` above 1 makes them more opaque and slower to clear (breaches).
static func dust(pos: Vector3, size: float, puffs := 4, density := 1.0) -> void:
	var root := _root()
	if root == null or DisplayServer.get_name() == "headless":
		return
	if _dust_mesh == null:
		_dust_mesh = QuadMesh.new()
		_dust_mesh.size = Vector2.ONE
	for i in puffs:
		var puff := MeshInstance3D.new()
		puff.mesh = _dust_mesh
		puff.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var mat := StandardMaterial3D.new()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		mat.billboard_keep_scale = true
		mat.albedo_texture = _soft_dot()
		var tint := Color(0.68, 0.63, 0.55, minf(randf_range(0.21, 0.34) * density, 0.62))
		mat.albedo_color = tint
		puff.material_override = mat
		root.add_child(puff)
		puff.global_position = pos + Vector3(randf_range(-0.25, 0.25), randf_range(0.04, 0.24), randf_range(-0.25, 0.25)) * size
		puff.scale = Vector3.ONE * size * 0.50
		var drift := Vector3(randf_range(-0.42, 0.42), randf_range(0.22, 0.59), randf_range(-0.42, 0.42))
		var life := randf_range(1.45, 2.15) * (1.0 + (density - 1.0) * 1.2)
		var tween := puff.create_tween().set_parallel().set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)
		tween.tween_property(puff, "global_position", puff.global_position + drift, life)
		tween.tween_property(puff, "scale", puff.scale * randf_range(2.2, 3.1), life)
		tween.tween_property(mat, "albedo_color", Color(tint.r, tint.g, tint.b, 0), life)
		tween.chain().tween_callback(puff.queue_free)


static var _dot: ImageTexture
static func _soft_dot() -> ImageTexture:
	if _dot:
		return _dot
	var img := Image.create(32, 32, false, Image.FORMAT_RGBA8)
	for y in 32:
		for x in 32:
			var d := Vector2(x - 15.5, y - 15.5).length() / 15.5
			img.set_pixel(x, y, Color(1, 1, 1, clampf(1.0 - d, 0.0, 1.0) ** 1.6))
	_dot = ImageTexture.create_from_image(img)
	return _dot


static func tracer(from: Vector3, to: Vector3, layer := 1) -> void:
	var root := _root()
	if root == null or from.distance_to(to) < 1.0:
		return
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	var len := from.distance_to(to)
	bm.size = Vector3(0.012, 0.012, len)
	mi.mesh = bm
	mi.material_override = Assets.flat(Color(1.0, 0.85, 0.5, 0.7), 1.0, 0.0, Color(1.0, 0.8, 0.4))
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.layers = layer
	root.add_child(mi)
	mi.look_at_from_position((from + to) * 0.5, to, Vector3.UP if absf((to - from).normalized().y) < 0.99 else Vector3.RIGHT)
	_auto_free(mi, 0.045)


## Which flash a gun makes: "pistol", "shotgun" or "rifle" (fx_muzzle_<kind>.glb).
static func flash_kind(weapon_id: String) -> String:
	if weapon_id in ["p9", "m44"]:
		return "pistol"
	return "shotgun" if weapon_id == "cal12" else "rifle"


## The flash at a gun's muzzle (parent: the gun, barrel along -Z), kept on the gun and shown briefly.
static func muzzle_flash(parent: Node3D, local_pos: Vector3, layer := 1, kind := "rifle") -> void:
	var f := parent.get_node_or_null("MuzzleFlash") as Node3D
	if f == null:
		f = Node3D.new()
		f.name = "MuzzleFlash"
		f.add_child(Assets.model("fx_muzzle_" + kind))
		Assets.set_render_layer(f, layer)
		for mi in f.find_children("*", "GeometryInstance3D", true, false):
			(mi as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var light := OmniLight3D.new()
		light.light_color = Color(1.0, 0.81, 0.50)
		light.light_cull_mask = Assets.R_VIEWMODEL if layer == Assets.R_VIEWMODEL else Assets.R_WORLD | Assets.R_SELF
		light.omni_range = 2.75 if kind == "pistol" else 4.2
		light.omni_attenuation = 1.65
		light.name = "FlashLight"
		f.add_child(light)
		parent.add_child(f)
	f.position = local_pos
	f.basis = Basis(Vector3.BACK, randf() * TAU).scaled(Vector3(1.0, 1.0, randf_range(0.8, 1.2)) * randf_range(0.85, 1.15))
	f.visible = true
	var lamp := f.get_node("FlashLight") as OmniLight3D
	if lamp.has_meta("pulse"):
		(lamp.get_meta("pulse") as Tween).kill()
	lamp.light_energy = 1.65 if kind == "pistol" else 2.7
	var pulse := lamp.create_tween()
	lamp.set_meta("pulse", pulse)
	pulse.tween_property(lamp, "light_energy", 0.0, 0.05).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	pulse.tween_callback(f.hide)


## A spent case or shell (models "fx_casing", "fx_shell") thrown out of a gun: tumbles and falls.
static func casing(model_id: String, xform: Transform3D, vel: Vector3, layer := 1) -> void:
	var root := _root()
	if root == null:
		return
	var c := Casing.new()
	c.add_child(Assets.model(model_id))
	Assets.set_render_layer(c, layer)
	root.add_child(c)
	c.global_transform = xform
	c.vel = vel
	c.spin = Vector3(randf_range(-25.0, 25.0), randf_range(8.0, 20.0), randf_range(-8.0, 8.0))


class Casing extends Node3D:
	var vel := Vector3.ZERO
	var spin := Vector3.ZERO
	var life := 0.8

	func _process(delta: float) -> void:
		life -= delta
		if life <= 0.0:
			queue_free()
			return
		vel.y -= 9.8 * delta
		global_position += vel * delta
		rotate_object_local(Vector3.RIGHT, spin.x * delta)
		rotate_object_local(Vector3.UP, spin.y * delta)
		rotate_object_local(Vector3.BACK, spin.z * delta)


static func bullet_hole(pos: Vector3, normal: Vector3, parent: Node3D, kind := "plaster") -> MeshInstance3D:
	var root := _root()
	if root == null:
		return null
	if _hole_mesh == null:
		_hole_mesh = QuadMesh.new()
		_hole_mesh.size = Vector2(0.095, 0.095)
	var mi := MeshInstance3D.new()
	mi.mesh = _hole_mesh
	mi.material_override = _impact_mat(kind)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	(parent if parent else root).add_child(mi)
	var up := Vector3.UP if absf(normal.y) < 0.95 else Vector3.FORWARD
	mi.look_at_from_position(pos + normal * 0.004, pos + normal, up)
	mi.rotate_object_local(Vector3.UP, PI)
	mi.rotate_object_local(Vector3.BACK, randf() * TAU)
	_holes.append(mi)
	while _holes.size() > MAX_HOLES:
		var old = _holes.pop_front()
		if is_instance_valid(old):
			old.queue_free()
	return mi


static func _impact_mat(kind: String) -> StandardMaterial3D:
	if _impact_mats.has(kind):
		return _impact_mats[kind]
	var rim: Color = {"wood": Color(0.47, 0.31, 0.17), "masonry": Color(0.51, 0.34, 0.28), "tile": Color(0.86, 0.86, 0.84)}.get(kind, Color(0.71, 0.66, 0.59))
	var tex := Image.create_empty(48, 48, false, Image.FORMAT_RGBA8)
	for y in 48:
		for x in 48:
			var q := (Vector2(x, y) - Vector2(23.5, 23.5)) / 23.5
			var a := q.angle()
			var r := q.length() / (0.73 + 0.11 * sin(a * 5.0) + 0.082 * sin(a * 13.0 + 1.1))
			var dark := 1.0 - smoothstep(0.31, 0.54, r)
			var c := rim.lerp(Color(0.055, 0.047, 0.041), dark)
			c.a = (1.0 - smoothstep(0.65, 1.0, r)) * lerpf(0.64, 0.97, dark)
			tex.set_pixel(x, y, c)
	var material := StandardMaterial3D.new()
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = ImageTexture.create_from_image(tex)
	material.roughness = 0.94
	_impact_mats[kind] = material
	return material


static func explosion(pos: Vector3, radius: float) -> void:
	var root := _root()
	if root == null:
		return
	burst(pos, Vector3.UP, Color(1.0, 0.6, 0.2), 30, 0.06, true)
	dust(pos, radius * 0.9)
	var light := OmniLight3D.new()
	light.light_color = Color(1.0, 0.6, 0.25)
	light.light_energy = 8.0
	light.omni_range = radius * 3.0
	root.add_child(light)
	light.global_position = pos + Vector3.UP * 0.3
	var tw := light.create_tween()
	tw.tween_property(light, "light_energy", 0.0, 0.35)
	tw.tween_callback(light.queue_free)
	Assets.play3d("explosion", pos, 6.0, 90.0)


## Removes the bullet holes left by the previous round.
static func clear() -> void:
	for h in _holes:
		if is_instance_valid(h):
			h.queue_free()
	_holes.clear()
