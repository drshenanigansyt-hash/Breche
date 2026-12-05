class_name Effects
extends RefCounted
## Short-lived visual effects: debris, dust, tracers, muzzle flashes, explosions, bullet holes.

const MAX_HOLES := 80
static var _holes: Array = []
static var _box_mesh: BoxMesh
static var _dust_mesh: QuadMesh
static var _flash_mesh: QuadMesh
static var _hole_mesh: QuadMesh


static func _root() -> Node:
	var tree := Engine.get_main_loop() as SceneTree
	return tree.current_scene if tree else null


static func _auto_free(n: Node, seconds: float) -> void:
	var t := n.get_tree().create_timer(seconds, false)
	t.timeout.connect(n.queue_free)


static func burst(pos: Vector3, normal: Vector3, color: Color, amount: int, size: float, glow: bool) -> void:
	var root := _root()
	if root == null:
		return
	if _box_mesh == null:
		_box_mesh = BoxMesh.new()
		_box_mesh.size = Vector3.ONE
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.amount = amount
	p.lifetime = 1.1 if not glow else 0.35
	p.explosiveness = 0.95
	p.mesh = _box_mesh
	p.direction = normal if normal.length() > 0.01 else Vector3.UP
	p.spread = 55.0
	p.initial_velocity_min = 1.5
	p.initial_velocity_max = 4.5 if not glow else 7.0
	p.gravity = Vector3(0, -9.8, 0)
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
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(p)
	p.global_position = pos
	p.emitting = true
	_auto_free(p, 2.0)


static func dust(pos: Vector3, size: float) -> void:
	var root := _root()
	if root == null:
		return
	if _dust_mesh == null:
		_dust_mesh = QuadMesh.new()
		_dust_mesh.size = Vector2.ONE
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.amount = 8
	p.lifetime = 2.2
	p.explosiveness = 0.9
	p.mesh = _dust_mesh
	p.direction = Vector3.UP
	p.spread = 180.0
	p.initial_velocity_min = 0.2
	p.initial_velocity_max = 0.9
	p.gravity = Vector3(0, 0.15, 0)
	p.scale_amount_min = size * 0.6
	p.scale_amount_max = size * 1.2
	var curve := Curve.new()
	curve.add_point(Vector2(0, 0.4))
	curve.add_point(Vector2(1, 1.0))
	p.scale_amount_curve = curve
	var grad := Gradient.new()
	grad.set_color(0, Color(0.75, 0.72, 0.68, 0.45))
	grad.set_color(1, Color(0.75, 0.72, 0.68, 0.0))
	p.color_ramp = grad
	var m := StandardMaterial3D.new()
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = _soft_dot()
	p.material_override = m
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(p)
	p.global_position = pos
	p.emitting = true
	_auto_free(p, 3.0)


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


static func muzzle_flash(parent: Node3D, local_pos: Vector3, layer := 1) -> void:
	if _flash_mesh == null:
		_flash_mesh = QuadMesh.new()
		_flash_mesh.size = Vector2(0.16, 0.16)
	var mi := MeshInstance3D.new()
	mi.mesh = _flash_mesh
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = _soft_dot()
	m.albedo_color = Color(1.0, 0.75, 0.35, 0.95)
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mi.material_override = m
	mi.layers = layer
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	mi.position = local_pos
	mi.scale = Vector3.ONE * randf_range(0.8, 1.4)
	var light := OmniLight3D.new()
	light.light_color = Color(1.0, 0.7, 0.35)
	light.light_energy = 2.5
	light.omni_range = 4.0
	parent.add_child(light)
	light.position = local_pos
	_auto_free(mi, 0.04)
	_auto_free(light, 0.05)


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


static func bullet_hole(pos: Vector3, normal: Vector3, parent: Node3D) -> void:
	var root := _root()
	if root == null:
		return
	if _hole_mesh == null:
		_hole_mesh = QuadMesh.new()
		_hole_mesh.size = Vector2(0.06, 0.06)
	var mi := MeshInstance3D.new()
	mi.mesh = _hole_mesh
	mi.material_override = Assets.flat(Color(0.05, 0.04, 0.04, 0.85), 1.0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	(parent if parent else root).add_child(mi)
	var up := Vector3.UP if absf(normal.y) < 0.95 else Vector3.FORWARD
	mi.look_at_from_position(pos + normal * 0.004, pos + normal, up)
	mi.rotate_object_local(Vector3.UP, PI)
	_holes.append(mi)
	while _holes.size() > MAX_HOLES:
		var old = _holes.pop_front()
		if is_instance_valid(old):
			old.queue_free()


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
