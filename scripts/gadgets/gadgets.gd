class_name Gadgets
extends RefCounted
## Operator gadgets: breaching charge, thermal lance, sonar beacon, grenades, deployable shield,
## barbed wire, tripwire alarm, the attackers' drones and the defenders' security cameras.

const REACH := 1.9

static var _charges: Dictionary = {}


static func use(user: Combatant, id: String) -> String:
	if not user.alive or user.busy_action != "":
		return ""
	match id:
		"breach":
			return _breach(user, false)
		"lance":
			return _breach(user, true)
		"sonar", "frag", "impact", "smoke":
			if not user.use_gadget_charge(id):
				return _none_left(id)
			var t := Thrown.new()
			user.game.add_child(t)
			t.setup(user, id)
		"shield":
			return _shield(user)
		"wire":
			return _wire(user)
		"tripwire":
			return _tripwire(user)
	return ""


static func _none_left(id: String) -> String:
	return "Plus de gadget : %s." % str(Catalog.GADGETS[id].name).to_lower()


## The breaching charge this operator placed and has not fired yet.
static func last_charge(user: Combatant) -> Node3D:
	var c: Variant = _charges.get(user.get_instance_id())
	if c != null and is_instance_valid(c):
		return c as Node3D
	return null


static func _exclude(user: Combatant, extra: RID = RID()) -> Array[RID]:
	var ex: Array[RID] = user.hit_exclusions()
	if extra.is_valid():
		ex.append(extra)
	return ex


static func _aim_hit(user: Combatant, reach: float, mask: int) -> Dictionary:
	var from := user.eye_position()
	var q := PhysicsRayQueryParameters3D.create(from, from + user.aim_direction() * reach, mask, _exclude(user))
	return user.get_world_3d().direct_space_state.intersect_ray(q)


static func _ground_at(user: Combatant, p: Vector3) -> Vector3:
	var q := PhysicsRayQueryParameters3D.create(p + Vector3.UP * 1.0, p + Vector3.DOWN * 2.5, Assets.L_WORLD, _exclude(user))
	var hit := user.get_world_3d().direct_space_state.intersect_ray(q)
	return hit.position if not hit.is_empty() else p


static func _flat_forward(user: Combatant) -> Vector3:
	var f := user.aim_direction()
	f.y = 0.0
	if f.length() < 0.01:
		f = user.forward()
		f.y = 0.0
	return f.normalized()


static func _mesh(parent: Node3D, mesh: Mesh, mat: Material, pos: Vector3, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.rotation = rot
	parent.add_child(mi)
	return mi


static func _model(parent: Node3D, id: String, pos: Vector3, rot := Vector3.ZERO, scale := Vector3.ONE) -> Node3D:
	var m := Assets.model(id)
	m.position = pos
	m.rotation = rot
	m.scale = scale
	parent.add_child(m)
	return m


static func _box_mesh(size: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = size
	return b


static func _shape(parent: CollisionObject3D, shape: Shape3D, pos := Vector3.ZERO) -> void:
	var cs := CollisionShape3D.new()
	cs.shape = shape
	cs.position = pos
	parent.add_child(cs)


static func _sparks(pos: Vector3, normal: Vector3) -> void:
	Effects.burst(pos, normal, Color(1.0, 0.8, 0.4), 10, 0.025, true)
	Assets.play3d("debris_metal", pos, -2.0, 30.0)


# ---------------------------------------------------------------- explosions

## Explosion: damages people in `radius` (soft walls let part of it through), breaks surfaces
## within `wall_radius` and destroys gadgets nearby.
static func explode(by: Combatant, pos: Vector3, radius: float, max_damage: float, wall_radius: float) -> void:
	Effects.explosion(pos, radius)
	var game: Node = by.game
	if wall_radius > 0.0:
		for d in surfaces_near(game.house, pos, wall_radius + 3.5):
			(d as Destructible).blast(pos, wall_radius)
	for g in by.get_tree().get_nodes_in_group("gadgets"):
		if g is Node3D and not (g as Node).is_queued_for_deletion() and (g as Node3D).global_position.distance_to(pos) < radius * 0.7 and g.has_method("bullet_hit"):
			g.call("bullet_hit", by, 999.0)
	for d in by.get_tree().get_nodes_in_group("doors"):
		var door := d as Door
		if not door.is_queued_for_deletion() and door.center().distance_to(pos) < maxf(radius * 0.6, wall_radius + 1.0):
			door.break_apart()
	for p in by.get_tree().get_nodes_in_group("props"):
		var rb := p as RigidBody3D
		var away := rb.global_position + Vector3.UP * 0.2 - pos
		if away.length() < radius * 1.5:
			rb.apply_central_impulse(away.normalized() * rb.mass * 6.0 * (1.0 - away.length() / (radius * 1.5)))
	for c in game.combatants:
		var cc := c as Combatant
		if not cc.alive:
			continue
		var target := cc.chest_position()
		var dist := target.distance_to(pos)
		if dist > radius:
			continue
		var factor := _exposure(by, pos, target)
		if factor > 0.0:
			# The direction's length tells the body how hard it is thrown if this kills it.
			var push := (target - pos).normalized() * (2.0 + 2.0 * (1.0 - dist / radius)) + Vector3.UP
			cc.take_damage((max_damage * (1.0 - dist / radius) + 8.0) * factor, by, false, push)
	game.make_noise(pos, 70.0, by)


## 1 in the open, less behind soft walls, 0 behind solid or reinforced cover.
static func _exposure(by: Combatant, from: Vector3, to: Vector3) -> float:
	var space := by.get_world_3d().direct_space_state
	var ex: Array[RID] = []
	var factor := 1.0
	for i in 4:
		var q := PhysicsRayQueryParameters3D.create(from, to, Assets.L_WORLD | Assets.L_GADGET, ex)
		var hit := space.intersect_ray(q)
		if hit.is_empty():
			return factor
		var col: Object = hit.collider
		if col is Destructible and not (col as Destructible).reinforced:
			factor *= 0.6
			ex.append((col as Destructible).get_rid())
			continue
		return 0.0
	return factor


static func surfaces_near(house: House, pos: Vector3, r: float) -> Array:
	var all: Array = house.walls + house.hatches
	for s in house.barricade_slots:
		if s.node != null and is_instance_valid(s.node):
			all.append(s.node)
	var out: Array = []
	for d in all:
		var dd := d as Destructible
		var local := dd.to_local(pos)
		var nearest := Vector3(clampf(local.x, 0.0, dd.width), clampf(local.y, 0.0, dd.height), 0.0)
		if local.distance_squared_to(nearest) < r * r:
			out.append(dd)
	return out


# ---------------------------------------------------------------- breaching charge and thermal lance

static func _breach(user: Combatant, lance: bool) -> String:
	if not lance:
		var placed := last_charge(user)
		if placed:
			_charges.erase(user.get_instance_id())
			placed.call("detonate")
			return ""
	var id := "lance" if lance else "breach"
	if user.gadget_count(id) <= 0:
		return _none_left(id)
	var hit := _aim_hit(user, REACH, Assets.L_WORLD | Assets.L_BARRICADE)
	if hit.is_empty() or not (hit.collider is Destructible):
		return "Visez de près un mur, une trappe ou une barricade."
	var d := hit.collider as Destructible
	if d.reinforced and not lance:
		return "Mur renforcé : il faut une lance thermique."
	user.use_gadget_charge(id)
	var c := Charge.new()
	user.game.add_child(c)
	c.setup(user, d, hit.position, hit.normal, lance)
	if lance:
		return "Lance thermique en place : ouverture dans 5 s."
	_charges[user.get_instance_id()] = c
	Assets.play3d("beep", c.global_position, -4.0, 20.0)
	return "Charge posée : réappuyez sur la touche du gadget pour la faire sauter."


class Charge extends Area3D:
	var user: Combatant
	var surface: Destructible
	var center := Vector3.ZERO
	var half := Vector2(0.7, 1.0)
	var lance := false
	var burn := 0.0
	var _spark_t := 0.0
	var _sound_t := 0.0
	var _size := Vector2(0.5, 0.35)

	func setup(p_user: Combatant, d: Destructible, hit_pos: Vector3, normal: Vector3, p_lance: bool) -> void:
		user = p_user
		surface = d
		lance = p_lance
		add_to_group("gadgets")
		collision_layer = Assets.L_GADGET
		collision_mask = 0
		monitoring = false
		var local := d.to_local(hit_pos)
		match d.kind:
			Destructible.Kind.FLOOR:
				half = Vector2(0.7, 0.7)
				center = hit_pos
				_size = Vector2(0.9, 0.9)
			Destructible.Kind.BARRICADE:
				half = Vector2(9.0, 9.0)
				center = hit_pos
			_:
				half = Vector2(0.8, 1.1) if lance else Vector2(0.7, 1.0)
				var lx := clampf(local.x, half.x, maxf(half.x, d.width - half.x))
				center = d.to_global(Vector3(lx, half.y, local.z))
				_size = Vector2(half.x * 2.0 - 0.1, half.y * 2.0 - 0.1)
		global_position = center + normal * 0.03
		var up := Vector3.UP if absf(normal.y) < 0.9 else Vector3.FORWARD
		look_at(global_position + normal, up)
		# `det`: centre of the part that bullets can hit (the detonator, or the lance control box).
		var det := Vector3(0, -0.21, -0.06)
		if lance:
			Gadgets._model(self, "lance", Vector3.ZERO)
		elif d.kind == Destructible.Kind.BARRICADE:
			Gadgets._model(self, "breach_pack", Vector3.ZERO)
			Gadgets._model(self, "breach_detonator", Vector3(0, -0.07, -0.055))
			det = Vector3(0, -0.07, -0.085)
		else:
			# A frame of charge strips (one metre long, stretched to the opening) and its detonator.
			for s in [-0.5, 0.5]:
				Gadgets._model(self, "breach_strip", Vector3(0, _size.y * s, 0), Vector3.ZERO, Vector3(_size.x, 1, 1))
				Gadgets._model(self, "breach_strip", Vector3(_size.x * s, 0, 0), Vector3(0, 0, PI / 2.0), Vector3(_size.y, 1, 1))
			Gadgets._model(self, "breach_detonator", Vector3(0, -_size.y * 0.5 + 0.15, 0))
			det = Vector3(0, -_size.y * 0.5 + 0.15, -0.03)
		var box := BoxShape3D.new()
		box.size = Vector3(0.2, 0.16, 0.1)
		Gadgets._shape(self, box, det)
		Assets.play3d("reinforce", global_position, -8.0, 15.0, 1.6)

	func _physics_process(delta: float) -> void:
		if not lance:
			return
		burn += delta
		_spark_t -= delta
		_sound_t -= delta
		if _spark_t <= 0.0:
			_spark_t = 0.07
			var off := Vector3(randf_range(-_size.x, _size.x) * 0.5, randf_range(-_size.y, _size.y) * 0.5, -0.05)
			Effects.burst(global_transform * off, -global_transform.basis.z, Color(1.0, 0.65, 0.25), 3, 0.03, true)
		if _sound_t <= 0.0:
			_sound_t = 0.9
			Assets.play3d("thermal", global_position, 0.0, 45.0)
			user.game.make_noise(global_position, 30.0, user)
		if burn >= 5.0:
			detonate()

	func detonate() -> void:
		if is_queued_for_deletion():
			return
		if is_instance_valid(surface):
			if surface.kind == Destructible.Kind.BARRICADE:
				surface.destroy_all()
			else:
				surface.cut(center, half.x, half.y, lance)
		if lance:
			Effects.burst(global_position, -global_transform.basis.z, Color(1.0, 0.7, 0.3), 24, 0.04, true)
			Effects.dust(global_position, 1.4)
		else:
			Gadgets.explode(user, global_position - global_transform.basis.z * 0.25, 2.4, 85.0, 0.0)
		queue_free()

	func bullet_hit(by: Combatant, dmg: float) -> void:
		if dmg < 999.0 and (lance or (by != null and by.side == user.side)):
			return
		Gadgets._sparks(global_position, -global_transform.basis.z)
		queue_free()


# ---------------------------------------------------------------- thrown gadgets

class Thrown extends Area3D:
	var kind := "frag"
	var user: Combatant
	var vel := Vector3.ZERO
	var age := 0.0
	var resting := false
	var pulses := 0
	var _pulse_t := 0.0
	var _windup := 0.0

	func setup(p_user: Combatant, p_kind: String) -> void:
		user = p_user
		kind = p_kind
		add_to_group("gadgets")
		collision_layer = 0
		collision_mask = 0
		monitoring = false
		var s := SphereShape3D.new()
		s.radius = 0.12
		Gadgets._shape(self, s)
		# Models "sonar", "frag" and "impact"; a stuck sonar points its dome out of the surface (-Z).
		# The smoke grenade is the frag body, longer and painted grey-green.
		if kind == "smoke":
			var body := Gadgets._model(self, "frag", Vector3.ZERO, Vector3.ZERO, Vector3(1.0, 1.0, 1.3))
			for mi in body.find_children("*", "MeshInstance3D", true, false):
				(mi as MeshInstance3D).material_override = Assets.flat(Color(0.42, 0.47, 0.4), 0.6)
		else:
			Gadgets._model(self, kind, Vector3.ZERO)
		user.visual.action("throw")
		if user is Player:
			_windup = (user as Player).prepare_throw(kind)
		if _windup > 0.0:
			hide()
		else:
			_launch()

	func _launch() -> void:
		if user is Player:
			(user as Player).release_gadget()
		show()
		collision_layer = Assets.L_GADGET
		var dir := user.aim_direction()
		global_position = user.eye_position() + dir * 0.45
		vel = dir * (14.0 if kind == "impact" else 11.0) + Vector3.UP * 2.2 + user.velocity * 0.5
		Assets.play3d("swing", global_position, -6.0, 15.0)

	func _physics_process(delta: float) -> void:
		if _windup > 0.0:
			if not is_instance_valid(user) or not user.alive:
				queue_free()
				return
			_windup -= delta
			if _windup <= 0.0:
				_launch()
			return
		age += delta
		if not resting:
			vel.y -= 14.0 * delta
			var from := global_position
			var to := from + vel * delta
			var q := PhysicsRayQueryParameters3D.create(from, to, Assets.L_WORLD | Assets.L_BARRICADE | Assets.L_BODY | Assets.L_GADGET, Gadgets._exclude(user, get_rid()))
			var hit := get_world_3d().direct_space_state.intersect_ray(q)
			if hit.is_empty():
				global_position = to
				rotation += Vector3(7.0, 5.0, 0.0) * delta
			else:
				var n: Vector3 = hit.normal
				global_position = (hit.position as Vector3) + n * 0.07
				if kind == "impact" and age > 0.06:
					_explode()
					return
				if kind == "sonar":
					resting = true
					var up := Vector3.FORWARD if absf(n.y) > 0.9 else Vector3.UP
					look_at(global_position + n, up)
					rotate_object_local(Vector3.RIGHT, -PI / 2.0)
					Assets.play3d("beep", global_position, -4.0, 20.0)
				else:
					vel = vel.bounce(n) * 0.4
					Assets.play3d("chip", global_position, -10.0, 15.0)
					if vel.length() < 1.0 and n.y > 0.6:
						resting = true
		match kind:
			"frag":
				if age >= 3.0:
					_explode()
			"impact":
				if age >= 4.0:
					_explode()
			"smoke":
				if age >= 1.8:
					var cloud := Smoke.new()
					user.game.add_child(cloud)
					cloud.global_position = global_position
					queue_free()
			"sonar":
				if resting:
					_pulse_t -= delta
					if _pulse_t <= 0.0:
						_pulse_t = 1.0
						pulses += 1
						Assets.play3d("sonar_ping", global_position, -2.0, 25.0)
						for c in user.game.alive_of(1 - user.side):
							if (c as Combatant).global_position.distance_to(global_position) < 9.0:
								user.game.spot(c, 1.4, user)
						if pulses >= 9:
							queue_free()
				elif age > 6.0:
					queue_free()

	func _explode() -> void:
		if is_queued_for_deletion():
			return
		if kind == "frag":
			Gadgets.explode(user, global_position, 4.0, 120.0, 1.3)
		else:
			Gadgets.explode(user, global_position, 2.2, 55.0, 1.0)
		queue_free()

	func bullet_hit(by: Combatant, dmg: float) -> void:
		if kind != "sonar":
			return
		if dmg >= 999.0 or by == null or by.side != user.side:
			Gadgets._sparks(global_position, Vector3.UP)
			queue_free()


# ---------------------------------------------------------------- smoke

## True when a line of sight from `a` to `b` crosses a smoke cloud thick enough to hide behind.
static func smoke_blocks(a: Vector3, b: Vector3) -> bool:
	var tree := Engine.get_main_loop() as SceneTree
	if tree == null:
		return false
	for n in tree.get_nodes_in_group("smoke"):
		var sm := n as Smoke
		if sm.radius < 1.0:
			continue
		var c := sm.global_position + Vector3.UP * sm.radius * 0.45
		var p := Geometry3D.get_closest_point_to_segment(c, a, b)
		if p.distance_to(c) < sm.radius * 0.85:
			return true
	return false


## A thick cloud: grows for 2 s, holds, thins out over the last 4 s. Billboards everywhere, a fog
## volume as well where the volumetric fog is on (high quality).
class Smoke extends Node3D:
	const LIFE := 18.0
	const MAX_RADIUS := 3.3
	var age := 0.0
	var radius := 0.0
	var _puffs: Array = []
	var _fog: FogVolume
	var _fog_mat: FogMaterial

	func _ready() -> void:
		add_to_group("smoke")
		Assets.play3d("smoke", global_position, 0.0, 35.0)
		if DisplayServer.get_name() == "headless":
			return
		var quad := QuadMesh.new()
		quad.size = Vector2.ONE
		for i in 52:
			var mi := MeshInstance3D.new()
			mi.mesh = quad
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var mat := StandardMaterial3D.new()
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_VERTEX
			mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
			mat.billboard_keep_scale = true
			mat.albedo_texture = Effects._soft_dot()
			var g := randf_range(0.5, 0.62)
			mat.albedo_color = Color(g, g, g * 0.97, 0.0)
			mi.material_override = mat
			add_child(mi)
			# Unit offsets in a squashed ball, scaled by the radius each frame.
			var dir := Vector3(randf_range(-1, 1), randf_range(-0.2, 1.0), randf_range(-1, 1))
			_puffs.append({"node": mi, "mat": mat, "off": dir.limit_length(1.0) * randf_range(0.1, 0.75),
				"size": randf_range(2.0, 3.2), "spin": randf_range(-0.3, 0.3), "alpha": randf_range(0.8, 0.95)})
		if int(Assets.settings.get("quality", 1)) >= 2:
			_fog = FogVolume.new()
			_fog.shape = RenderingServer.FOG_VOLUME_SHAPE_ELLIPSOID
			_fog_mat = FogMaterial.new()
			_fog_mat.density = 0.0
			_fog_mat.albedo = Color(0.85, 0.86, 0.85)
			_fog.material = _fog_mat
			add_child(_fog)

	func _process(delta: float) -> void:
		age += delta
		if age >= LIFE:
			queue_free()
			return
		var grow := clampf(age / 2.0, 0.0, 1.0)
		var fade := clampf((LIFE - age) / 4.0, 0.0, 1.0)
		radius = MAX_RADIUS * sqrt(grow) * lerpf(0.6, 1.0, fade)
		var thick := fade * minf(age / 0.6, 1.0)
		for p: Dictionary in _puffs:
			var mi := p.node as MeshInstance3D
			var off: Vector3 = p.off
			mi.position = off * radius + Vector3(0, radius * 0.45, 0) + Vector3(sin(age * 0.3 + off.x * 4.0), 0.0, cos(age * 0.25 + off.z * 4.0)) * 0.15
			mi.scale = Vector3.ONE * float(p.size) * (0.4 + 0.6 * grow)
			var c: Color = (p.mat as StandardMaterial3D).albedo_color
			c.a = float(p.alpha) * thick
			(p.mat as StandardMaterial3D).albedo_color = c
		if _fog:
			_fog.size = Vector3(radius * 2.2, radius * 1.5, radius * 2.2)
			_fog.position = Vector3(0, radius * 0.45, 0)
			_fog_mat.density = 2.5 * thick


# ---------------------------------------------------------------- deployable shield

static func _shield(user: Combatant) -> String:
	if user.gadget_count("shield") <= 0:
		return _none_left("shield")
	var f := _flat_forward(user)
	var p := _ground_at(user, user.global_position + f * 1.0)
	user.use_gadget_charge("shield")
	var s := Shield.new()
	user.game.add_child(s)
	s.setup(p, f)
	return ""


class Shield extends StaticBody3D:
	var hp := 3

	func setup(p: Vector3, f: Vector3) -> void:
		add_to_group("gadgets")
		collision_layer = Assets.L_GADGET
		collision_mask = 0
		global_position = p
		look_at(p + f, Vector3.UP)
		var box := BoxShape3D.new()
		box.size = Vector3(1.1, 1.05, 0.1)
		Gadgets._shape(self, box, Vector3(0, 0.525, 0))
		Gadgets._model(self, "shield", Vector3.ZERO)
		Assets.play3d("reinforce", p, -4.0, 20.0)

	func bullet_hit(_by: Combatant, dmg: float) -> void:
		Effects.burst(global_position + Vector3.UP * 0.6, -global_transform.basis.z, Color(1.0, 0.85, 0.5), 3, 0.02, true)
		if dmg >= 999.0:
			hp = 0
		elif dmg >= 99.0:
			hp -= 1
		else:
			Assets.play3d("ricochet", global_position + Vector3.UP * 0.6, -6.0, 25.0)
		if hp <= 0:
			Gadgets._sparks(global_position + Vector3.UP * 0.5, Vector3.UP)
			queue_free()


# ---------------------------------------------------------------- barbed wire

static func _wire(user: Combatant) -> String:
	if user.gadget_count("wire") <= 0:
		return _none_left("wire")
	var f := _flat_forward(user)
	var p := _ground_at(user, user.global_position + f * 1.1)
	user.use_gadget_charge("wire")
	var w := Wire.new()
	user.game.add_child(w)
	w.setup(p, f)
	return ""


class Wire extends Area3D:
	func setup(p: Vector3, f: Vector3) -> void:
		add_to_group("gadgets")
		add_to_group("wires")
		collision_layer = Assets.L_GADGET
		collision_mask = 0
		monitoring = false
		global_position = p
		look_at(p + f, Vector3.UP)
		var box := BoxShape3D.new()
		box.size = Vector3(1.9, 0.3, 0.8)
		Gadgets._shape(self, box, Vector3(0, 0.15, 0))
		Gadgets._model(self, "wire", Vector3.ZERO)
		Assets.play3d("wire", p, -2.0, 20.0)

	func contains(p: Vector3) -> bool:
		var l := to_local(p)
		return absf(l.x) < 0.95 and absf(l.z) < 0.45 and l.y > -0.4 and l.y < 1.2

	func bullet_hit(_by: Combatant, dmg: float) -> void:
		if dmg >= 99.0:
			Assets.play3d("wire", global_position, 0.0, 20.0, 0.8)
			queue_free()


# ---------------------------------------------------------------- tripwire alarm

static func _tripwire(user: Combatant) -> String:
	if user.gadget_count("tripwire") <= 0:
		return _none_left("tripwire")
	var f := _flat_forward(user)
	var center := _ground_at(user, user.global_position + f * 0.6) + Vector3.UP * 0.16
	var across := f.cross(Vector3.UP).normalized()
	var space := user.get_world_3d().direct_space_state
	var ends: Array = []
	for s in [-1.0, 1.0]:
		var q := PhysicsRayQueryParameters3D.create(center, center + across * s * 1.4, Assets.L_WORLD | Assets.L_BARRICADE, _exclude(user))
		var hit := space.intersect_ray(q)
		ends.append(hit.position if not hit.is_empty() else center + across * s * 0.9)
	user.use_gadget_charge("tripwire")
	var t := Tripwire.new()
	user.game.add_child(t)
	t.setup(user, ends[0], ends[1])
	return ""


class Tripwire extends Area3D:
	var user: Combatant
	var game: Node
	var a := Vector3.ZERO
	var b := Vector3.ZERO

	func setup(p_user: Combatant, p_a: Vector3, p_b: Vector3) -> void:
		user = p_user
		game = p_user.game
		a = p_a
		b = p_b
		add_to_group("gadgets")
		collision_layer = Assets.L_GADGET
		collision_mask = 0
		monitoring = false
		var x := (b - a)
		var length := x.length()
		x = x.normalized()
		var z := x.cross(Vector3.UP).normalized()
		global_transform = Transform3D(Basis(x, Vector3.UP, z), (a + b) * 0.5)
		var box := BoxShape3D.new()
		box.size = Vector3(length, 0.08, 0.08)
		Gadgets._shape(self, box)
		Gadgets._mesh(self, Gadgets._box_mesh(Vector3(length, 0.008, 0.008)), Assets.flat(Color.BLACK, 0.5, 0.0, Color(1.0, 0.1, 0.1) * 3.0), Vector3.ZERO)
		for s in [-0.5, 0.5]:
			Gadgets._model(self, "tripwire_emitter", Vector3(s * length, 0, 0), Vector3(0, PI if s > 0.0 else 0.0, 0))
		Assets.play3d("beep", global_position, -6.0, 15.0)

	func _physics_process(_delta: float) -> void:
		if game == null or not game.running:
			return
		for c in game.alive_of(1 - user.side):
			var p := (c as Combatant).global_position + Vector3.UP * 0.15
			if Geometry3D.get_closest_point_to_segment(p, a, b).distance_to(p) < 0.35:
				_trigger(c)
				return

	func _trigger(c: Combatant) -> void:
		Assets.play3d("alarm", global_position, 6.0, 60.0)
		game.spot(c, 6.0, user)
		game.notify(user.side, "Fil d'alarme : %s" % game.house.room_at(global_position), Color(1.0, 0.5, 0.4))
		queue_free()

	func bullet_hit(by: Combatant, dmg: float) -> void:
		if dmg >= 999.0 or by == null or by.side != user.side:
			Gadgets._sparks(global_position, Vector3.UP)
			queue_free()


# ---------------------------------------------------------------- drones

static func throw_drone(user: Combatant) -> Node3D:
	var d := Drone.new()
	user.game.add_child(d)
	d.setup(user)
	return d


class Drone extends CharacterBody3D:
	var user: Combatant
	var cam: Camera3D
	var yaw := 0.0
	var pitch := -0.15
	var alive := true
	var _hop_cd := 0.0
	var _hum := 0.0

	func setup(p_user: Combatant) -> void:
		user = p_user
		add_to_group("gadgets")
		add_to_group("drones")
		collision_layer = Assets.L_DRONE
		collision_mask = Assets.L_WORLD | Assets.L_GADGET
		floor_snap_length = 0.15
		var box := BoxShape3D.new()
		box.size = Vector3(0.3, 0.14, 0.34)
		Gadgets._shape(self, box, Vector3(0, 0.08, 0))
		Gadgets._model(self, "drone", Vector3.ZERO)
		Assets.set_render_layer(self, Assets.R_DRONE)
		cam = Camera3D.new()
		# In front of the lens of the camera head.
		cam.position = Vector3(0, 0.168, -0.09)
		cam.fov = 85.0
		cam.near = 0.02
		cam.far = 300.0
		cam.cull_mask = 0xFFFFF & ~(Assets.R_VIEWMODEL | Assets.R_DRONE)
		add_child(cam)
		var f := Gadgets._flat_forward(user)
		yaw = atan2(-f.x, -f.z)
		rotation.y = yaw
		global_position = user.global_position + Vector3.UP * 1.0 + f * 0.5
		velocity = f * 6.0 + Vector3.UP * 2.0
		Assets.play3d("swing", global_position, -6.0, 15.0)

	func _physics_process(delta: float) -> void:
		if not alive:
			return
		var controlled: bool = user is Player and (user as Player).mode == "drone" and (user as Player).drone == self and user.game.running
		var wish := Vector3.ZERO
		if controlled:
			var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
			wish = Basis(Vector3.UP, yaw) * Vector3(input.x, 0, input.y) * 3.4
		if is_on_floor():
			velocity.x = lerpf(velocity.x, wish.x, minf(10.0 * delta, 1.0))
			velocity.z = lerpf(velocity.z, wish.z, minf(10.0 * delta, 1.0))
			velocity.y = maxf(velocity.y, -0.5)
		else:
			velocity.y -= 14.0 * delta
		move_and_slide()
		rotation.y = yaw
		cam.rotation.x = pitch
		_hop_cd -= delta
		if wish.length() > 0.1 and is_on_floor():
			_hum -= delta
			if _hum <= 0.0:
				_hum = 0.45
				Assets.play3d("drone_loop", global_position, -14.0, 10.0)
				user.game.make_noise(global_position, 5.0, user)

	func look(rel: Vector2) -> void:
		yaw -= rel.x
		pitch = clampf(pitch - rel.y, -0.9, 0.7)

	func hop() -> void:
		if is_on_floor() and _hop_cd <= 0.0:
			velocity.y = 4.8
			_hop_cd = 1.2
			Assets.play3d("vault", global_position, -10.0, 10.0, 1.5)

	func ping(by: Combatant) -> void:
		var from := cam.global_position
		var q := PhysicsRayQueryParameters3D.create(from, from - cam.global_transform.basis.z * 40.0, Assets.BULLET_MASK, [get_rid()])
		q.collide_with_areas = true
		var hit := get_world_3d().direct_space_state.intersect_ray(q)
		if hit.is_empty():
			return
		var col: Object = hit.collider
		if col is Area3D and (col as Area3D).has_meta("owner"):
			var c := (col as Area3D).get_meta("owner") as Combatant
			if c.side != by.side and c.alive:
				by.game.spot(c, 5.0, by)
				if by is Player:
					(by as Player).say("Ennemi repéré : %s" % c.display_name)
				return
		by.game.add_ping(hit.position, by.side)

	func make_current() -> void:
		cam.current = true

	func is_alive() -> bool:
		return alive

	func bullet_hit(by: Combatant, dmg: float) -> void:
		if not alive or (dmg < 999.0 and by != null and by.side == user.side):
			return
		alive = false
		Gadgets._sparks(global_position + Vector3.UP * 0.1, Vector3.UP)
		if user is Player and (user as Player).drone == self and (user as Player).mode == "drone":
			(user as Player).say("Drone détruit.")
			(user as Player).leave_special_view()
		if user.game.has_method("notify") and by != null:
			user.game.notify(user.side, "Drone de %s détruit" % user.display_name, Color(0.8, 0.8, 0.8))
		queue_free()


# ---------------------------------------------------------------- security cameras

class SecurityCam extends Area3D:
	var cam_name := ""
	var cam: Camera3D
	var model: Node3D
	var alive := true
	var base_yaw := 0.0
	var base_pitch := 0.0
	var yaw := 0.0
	var pitch := 0.0
	var game: Node

	func setup(p_game: Node, data: Dictionary, p_model: Node3D) -> void:
		game = p_game
		cam_name = data.name
		model = p_model
		add_to_group("gadgets")
		collision_layer = Assets.L_GADGET
		collision_mask = 0
		monitoring = false
		global_position = data.pos
		var s := SphereShape3D.new()
		s.radius = 0.2
		Gadgets._shape(self, s)
		var dir: Vector3 = ((data.look as Vector3) - (data.pos as Vector3)).normalized()
		base_yaw = atan2(-dir.x, -dir.z)
		base_pitch = asin(dir.y)
		cam = Camera3D.new()
		cam.fov = 78.0
		cam.near = 0.05
		cam.far = 300.0
		cam.cull_mask = 0xFFFFF & ~Assets.R_VIEWMODEL
		cam.position = dir * 0.3
		add_child(cam)
		_apply()

	func _apply() -> void:
		cam.global_rotation = Vector3(base_pitch + pitch, base_yaw + yaw, 0.0)

	func look(rel: Vector2) -> void:
		yaw = clampf(yaw - rel.x, -1.2, 1.2)
		pitch = clampf(pitch - rel.y, -0.6, 0.6)
		_apply()

	func forward() -> Vector3:
		return -cam.global_transform.basis.z

	func bullet_hit(by: Combatant, dmg: float) -> void:
		if not alive or (dmg < 999.0 and by != null and by.side == Catalog.Side.DEFENSE):
			return
		alive = false
		Gadgets._sparks(global_position, Vector3.DOWN)
		if model:
			model.rotate_object_local(Vector3.RIGHT, 0.7)
		collision_layer = 0
		game.on_cam_destroyed(self)
