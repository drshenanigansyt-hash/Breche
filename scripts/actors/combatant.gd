class_name Combatant
extends CharacterBody3D
## Shared by the player and the bots: health, weapons, gadgets, hitboxes, shooting and death.

signal died(victim: Combatant, killer: Combatant, headshot: bool)

const STAND_EYE := 1.62
const CROUCH_EYE := 1.05
const BASE_SPEED := 3.5
const GRAVITY := 18.0

var game: Node  # Match
var house: House
var side: int = Catalog.Side.ATTACK
var op_id := "recrue_atk"
var op: Dictionary
var display_name := "?"
var is_player := false
var health := 100.0
var max_health := 100.0
var alive := true
var weapons: Array = []
var current := 0
var gadgets := {}
var crouching := false
var lean := 0.0
var aiming := false
var slowed_until := 0.0
var revealed_until := 0.0
var kills := 0
var deaths := 0
var score := 0
var carries_defuser := false
var busy_action := ""  # "plant", "disable", "reinforce", "barricade": blocks shooting
var visual: CharacterVisual
var last_attacker: Combatant
## Bullets passing close: 0..1, fades. Shakes the aim and widens the spread.
var suppression := 0.0
## Wounds until the end of the round: a leg limps (slower, no sprint), an arm shakes the aim.
var leg_wound := false
var arm_wound := false

var _col: CollisionShape3D
var _capsule: CapsuleShape3D
var _head_area: Area3D
var _body_area: Area3D
var _head_shape: CollisionShape3D
var _body_shape: CollisionShape3D
var _step_timer := 0.0
var _was_reloading := false
var _last_hit_dir := Vector3.ZERO  # length > 1 for blasts (a harder push on the body)
var _last_hit_pos := Vector3.INF
var _was_on_floor := true
var _fall_speed := 0.0


func setup(p_game: Node, p_side: int, p_op: String, primary: String, p_name: String) -> void:
	game = p_game
	house = p_game.house
	side = p_side
	op_id = p_op
	op = Catalog.OPERATORS[p_op]
	display_name = p_name
	max_health = Catalog.health_for(op.armor)
	health = max_health
	weapons = [Weapon.new(primary), Weapon.new(op.secondaries[0])]
	gadgets = {op.unique: int(op.unique_count)}
	gadgets[op.extra] = int(gadgets.get(op.extra, 0)) + int(op.extra_count)
	collision_layer = Assets.L_BODY
	collision_mask = Assets.L_WORLD | Assets.L_BARRICADE | Assets.L_BODY | Assets.L_GADGET | Assets.L_PROP
	floor_snap_length = 0.4
	floor_max_angle = deg_to_rad(50)
	_capsule = CapsuleShape3D.new()
	_capsule.radius = 0.3
	_capsule.height = 1.8
	_col = CollisionShape3D.new()
	_col.shape = _capsule
	_col.position.y = 0.9
	add_child(_col)
	_body_area = _hitbox(false)
	_head_area = _hitbox(true)


func _hitbox(head: bool) -> Area3D:
	var a := Area3D.new()
	a.collision_layer = Assets.L_HITBOX
	a.collision_mask = 0
	a.monitoring = false
	a.set_meta("owner", self)
	a.set_meta("head", head)
	var cs := CollisionShape3D.new()
	if head:
		var s := SphereShape3D.new()
		s.radius = 0.15
		cs.shape = s
		_head_shape = cs
	else:
		var c := CapsuleShape3D.new()
		c.radius = 0.28
		c.height = 1.4
		cs.shape = c
		_body_shape = cs
	a.add_child(cs)
	add_child(a)
	return a


func weapon() -> Weapon:
	return weapons[current]


func eye_height() -> float:
	return CROUCH_EYE if crouching else STAND_EYE


func eye_position() -> Vector3:
	return global_transform * Vector3(lean * 0.32, eye_height(), 0.0)


func chest_position() -> Vector3:
	return global_transform * Vector3(lean * 0.15, eye_height() - 0.45, 0.0)


func forward() -> Vector3:
	return -global_transform.basis.z


func hit_exclusions() -> Array[RID]:
	return [get_rid(), _head_area.get_rid(), _body_area.get_rid()]


## Called every physics frame by subclasses.
func update_body(delta: float) -> void:
	for w in weapons:
		(w as Weapon).tick(delta)
	var h := 1.2 if crouching else 1.8
	_capsule.height = lerpf(_capsule.height, h, minf(delta * 12.0, 1.0))
	_col.position.y = _capsule.height * 0.5
	var eye := eye_height()
	_head_shape.position = Vector3(lean * 0.32, eye + 0.02, 0.0)
	(_body_shape.shape as CapsuleShape3D).height = eye - 0.15
	_body_shape.position = Vector3(lean * 0.12, (eye - 0.15) * 0.5, 0.0)
	if visual:
		var local := global_transform.basis.inverse() * velocity
		visual.lean = lean
		visual.update_anim(Vector2(local.x, -local.z), crouching, busy_action, alive)
		# Reload gesture follows the weapon's own reload timer (started from anywhere).
		var w := weapon()
		if w.reloading() and not _was_reloading:
			visual.reload(float(w.data.reload))
		elif _was_reloading and not w.reloading() and w.ammo < int(w.data.mag):
			visual.cancel_reload()
		_was_reloading = w.reloading()
	suppression = maxf(suppression - delta * 0.45, 0.0)
	_footsteps(delta)


## One step per stride on the surface underfoot: crouched steps are faint, running ones loud.
## A landing after a fall thuds.
func _footsteps(delta: float) -> void:
	var on_floor := is_on_floor()
	if not on_floor:
		_fall_speed = maxf(_fall_speed, -velocity.y)
	elif not _was_on_floor:
		if _fall_speed > 3.5 and alive:
			Assets.play3d("land", global_position, (-8.0 if is_player else -2.0) + minf(_fall_speed - 3.5, 6.0), 28.0)
			game.make_noise(global_position, 12.0, self)
			on_landed(_fall_speed)
		_fall_speed = 0.0
	_was_on_floor = on_floor
	var speed := Vector2(velocity.x, velocity.z).length()
	if not on_floor or speed < 0.6 or not alive:
		_step_timer = minf(_step_timer, 0.12)
		return
	var stride := 0.8 if crouching else (1.55 if speed > 4.5 else 1.25)
	_step_timer -= delta
	if _step_timer > 0.0:
		return
	_step_timer = stride / speed
	var vol := -14.0 if crouching else (3.0 if speed > 4.5 else 0.0)
	var surface := house.surface_at(global_position) if house else "wood"
	Assets.play3d("step_" + surface, global_position, vol + (-10.0 if is_player else -4.0), 26.0, randf_range(0.92, 1.08))
	game.make_noise(global_position, 3.0 if crouching else (14.0 if speed > 4.5 else 9.0), self)


## Overridden: a fall just ended at `speed` m/s.
func on_landed(_speed: float) -> void:
	pass


## Characters shove the loose props they walk into (called after move_and_slide).
func push_props() -> void:
	for i in get_slide_collision_count():
		var c := get_slide_collision(i)
		var rb := c.get_collider() as RigidBody3D
		if rb:
			var push := -c.get_normal()
			push.y = maxf(push.y, 0.0)
			rb.apply_impulse(push * 40.0 * get_physics_process_delta_time(), c.get_position() - rb.global_position)


## A bullet went by at `distance` m (closest point `at`).
func suppress(amount: float, at: Vector3) -> void:
	suppression = minf(suppression + amount, 1.0)
	on_suppressed(amount, at)


func on_suppressed(_amount: float, _at: Vector3) -> void:
	pass


## Which part of the body a hit on the body hitbox landed on: "leg", "arm" or "torso".
func hit_zone(p: Vector3) -> String:
	var local := global_transform.affine_inverse() * p
	if local.y < eye_height() * 0.55:
		return "leg"
	if absf(local.x - lean * 0.12) > 0.19:
		return "arm"
	return "torso"


func move_speed() -> float:
	var s := BASE_SPEED * Catalog.speed_for(op.speed)
	if crouching:
		s *= 0.5
	if aiming:
		s *= 0.7
	if float(game.clock) < slowed_until:
		s *= 0.35
	if leg_wound:
		s *= 0.82
	if busy_action != "":
		s = 0.0
	return s


func apply_gravity(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	else:
		velocity.y = maxf(velocity.y, -1.0)


## Shoots the current weapon from `origin` along `dir`. `spread` in degrees.
func fire(origin: Vector3, dir: Vector3, spread: float) -> Array:
	var w := weapon()
	w.ammo -= 1
	w.cooldown = 60.0 / float(w.data.rpm)
	w.bloom = minf(w.bloom + 0.35, 2.5)
	var ends: Array = []
	for i in int(w.data.pellets):
		var d := spread_dir(dir, spread)
		ends.append(shoot_ray(origin, d, float(w.data.damage), float(w.data.wall_damage), float(w.data.range)))
	Assets.play3d(w.data.sound, origin, 0.0 if not is_player else -3.0, 120.0)
	# The shot's echo: a short slap off the walls indoors, a long roll outside heard far away.
	var inside := house != null and house.is_inside(origin)
	Assets.play3d("tail_in" if inside else "tail_out", origin, -6.0 if inside else -3.0, 60.0 if inside else 220.0)
	game.make_noise(origin, 40.0, self)
	_suppress_near(origin, ends)
	if visual:
		visual.flash()
	return ends


## Enemies a bullet of this shot went close by are suppressed (once per shot, by the nearest pellet).
func _suppress_near(origin: Vector3, ends: Array) -> void:
	for c in game.combatants:
		var cc := c as Combatant
		if cc == self or not cc.alive or cc.side == side:
			continue
		var head := cc.eye_position()
		var best := 1e9
		var at := Vector3.ZERO
		for e in ends:
			var p := Geometry3D.get_closest_point_to_segment(head, origin, e as Vector3)
			var dd := p.distance_to(head)
			if dd < best:
				best = dd
				at = p
		if best < 1.8 and origin.distance_to(at) > 2.5:
			cc.suppress((1.8 - best) / 1.8 * 0.32, at)


static func spread_dir(dir: Vector3, degrees: float) -> Vector3:
	if degrees <= 0.0:
		return dir
	var r := deg_to_rad(degrees) * sqrt(randf())
	var a := randf() * TAU
	var right := dir.cross(Vector3.UP)
	if right.length() < 0.01:
		right = Vector3.RIGHT
	right = right.normalized()
	var up := right.cross(dir).normalized()
	return (dir + (right * cos(a) + up * sin(a)) * tan(r)).normalized()


## A bullet: passes through soft walls and barricades (losing damage), stops on people,
## reinforced walls and solid geometry. Returns the end point.
func shoot_ray(origin: Vector3, dir: Vector3, damage: float, wall_damage: float, falloff: float) -> Vector3:
	var space := get_world_3d().direct_space_state
	var exclude := hit_exclusions()
	var from := origin
	var dmg := damage
	for i in 5:
		var q := PhysicsRayQueryParameters3D.create(from, from + dir * 150.0, Assets.BULLET_MASK, exclude)
		q.collide_with_areas = true
		var hit := space.intersect_ray(q)
		if hit.is_empty():
			return from + dir * 150.0
		var col: Object = hit.collider
		var pos: Vector3 = hit.position
		if col is Area3D and (col as Area3D).has_meta("owner"):
			var target := (col as Area3D).get_meta("owner") as Combatant
			if target.side == side or not target.alive:
				exclude.append_array(target.hit_exclusions())
				from = pos
				continue
			var dist := origin.distance_to(pos)
			var mult := 1.0 if dist <= falloff else maxf(0.55, 1.0 - (dist - falloff) / falloff * 0.45)
			var head := bool((col as Area3D).get_meta("head"))
			var zone := "head" if head else target.hit_zone(pos)
			mult *= {"leg": 0.75, "arm": 0.85}.get(zone, 1.0)
			if dmg * mult >= 15.0:
				if zone == "leg":
					target.leg_wound = true
				elif zone == "arm":
					target.arm_wound = true
			target._last_hit_pos = pos
			target.take_damage(dmg * mult, self, head, dir)
			Effects.burst(pos, -dir, Color(0.35, 0.08, 0.08), 4, 0.03, false)
			if is_player:
				game.player_hit_marker(bool((col as Area3D).get_meta("head")))
			return pos
		if col is Destructible:
			var d := col as Destructible
			if d.bullet_hit(pos, dir, wall_damage, hit.normal):
				exclude.append(d.get_rid())
				from = pos
				dmg *= 0.7
				continue
			return pos
		if col is Door:
			# Thin wood: the bullet goes through, a little weaker, and leaves a hole on both faces.
			var door := col as Door
			Effects.bullet_hole(pos, hit.normal, door, "wood")
			Effects.burst(pos, hit.normal, Color(0.5, 0.36, 0.22), 3, 0.02, false, "wood")
			door.damage(dmg * 0.25)
			exclude.append(door.get_rid())
			from = pos
			dmg *= 0.8
			continue
		if col is RigidBody3D:
			var rb := col as RigidBody3D
			rb.apply_impulse(dir * clampf(dmg * 0.05, 0.8, 4.0), pos - rb.global_position)
			Effects.bullet_hole(pos, hit.normal, rb, "wood")
			Effects.burst(pos, hit.normal, Color(0.55, 0.45, 0.32), 3, 0.02, false, "wood")
			Assets.play3d("prop_hit", pos, -6.0, 25.0)
			return pos
		if col is Node and (col as Node).has_method("bullet_hit"):
			(col as Node).call("bullet_hit", self, dmg)
			return pos
		var kind := "plaster"
		var n: Vector3 = hit.normal
		if n.y > 0.7 and house:
			kind = {"wood": "wood", "tile": "tile", "concrete": "masonry", "grass": "earth"}.get(house.surface_at(pos), "plaster")
		Effects.burst(pos, n, Color(0.7, 0.68, 0.62) if kind != "earth" else Color(0.35, 0.28, 0.2), 3, 0.025, false, "wood" if kind == "wood" else "plaster")
		if kind != "earth":
			Effects.bullet_hole(pos, n, null, kind)
		return pos
	return from


func take_damage(amount: float, attacker: Combatant, headshot := false, _dir := Vector3.ZERO) -> void:
	if not alive:
		return
	if attacker and attacker != self and attacker.side == side:
		return
	if headshot:
		amount = 999.0
	health -= amount
	last_attacker = attacker
	_last_hit_dir = _dir
	on_damaged(amount, attacker)
	if health > 0.0 and visual:
		visual.action("hit")
	if health <= 0.0:
		die(attacker, headshot)


func on_damaged(_amount: float, _attacker: Combatant) -> void:
	pass


func heal_full() -> void:
	health = max_health


func die(killer: Combatant, headshot := false) -> void:
	if not alive:
		return
	alive = false
	health = 0.0
	busy_action = ""
	velocity = Vector3.ZERO
	collision_layer = 0
	_head_area.collision_layer = 0
	_body_area.collision_layer = 0
	deaths += 1
	if killer and killer != self:
		killer.kills += 1
		killer.score += 100
	if visual:
		# The body goes limp and takes the hit's push; an animated fall if it has no ragdoll.
		var push := _last_hit_dir * 22.0 if _last_hit_dir.length() > 0.01 else Vector3.ZERO
		var at := _last_hit_pos if _last_hit_pos != Vector3.INF else chest_position()
		if not visual.ragdoll(push, at, velocity):
			var facing := -global_transform.basis.z
			visual.play_death(_last_hit_dir.length() > 0.01 and _last_hit_dir.normalized().dot(facing) > 0.2)
	Assets.play3d("death", global_position + Vector3.UP, -2.0, 30.0)
	var fall_at := global_position
	get_tree().create_timer(0.45, false).timeout.connect(func(): Assets.play3d("body_fall", fall_at, -3.0, 25.0))
	died.emit(self, killer, headshot)


func melee() -> void:
	var space := get_world_3d().direct_space_state
	var from := eye_position()
	var dir := aim_direction()
	var q := PhysicsRayQueryParameters3D.create(from, from + dir * 1.7, Assets.BULLET_MASK, hit_exclusions())
	q.collide_with_areas = true
	var hit := space.intersect_ray(q)
	if visual:
		visual.action("Punch_Jab")
	Assets.play3d("swing", from, -4.0, 15.0)
	if hit.is_empty():
		return
	var col: Object = hit.collider
	if col is Area3D and (col as Area3D).has_meta("owner"):
		var t := (col as Area3D).get_meta("owner") as Combatant
		t._last_hit_pos = hit.position
		t.take_damage(55.0, self, false, dir)
		Assets.play3d("melee_hit", hit.position, 0.0, 25.0)
	elif col is Door:
		(col as Door).kick(self)
		Assets.play3d("melee_hit", hit.position, 0.0, 30.0)
	elif col is RigidBody3D:
		var rb := col as RigidBody3D
		rb.apply_impulse(dir * 6.0, (hit.position as Vector3) - rb.global_position)
		Assets.play3d("prop_hit", hit.position, 0.0, 25.0)
	elif col is Destructible:
		var d := col as Destructible
		if d.kind == Destructible.Kind.BARRICADE:
			d.cut(hit.position, 0.5, 0.8)
		elif d.kind != Destructible.Kind.EXTERIOR:
			var r := randf_range(0.2, 0.32)  # round hole, grows into a hole already there
			d.cut(hit.position, r, r * 1.1)
		else:
			var r := randf_range(0.12, 0.18)
			d.cut(hit.position, r, r)
		Assets.play3d("melee_hit", hit.position, 0.0, 30.0)
	elif col is Node and (col as Node).has_method("bullet_hit"):
		(col as Node).call("bullet_hit", self, 100.0)
	game.make_noise(hit.position, 25.0, self)


## Overridden: where the operator is looking.
func aim_direction() -> Vector3:
	return forward()


func switch_weapon(i: int) -> void:
	if i == current or i < 0 or i >= weapons.size():
		return
	weapon().cancel_reload()
	current = i
	weapon().cooldown = 0.45
	if visual:
		visual.set_weapon(weapon().id)
	Assets.play3d("equip", global_position + Vector3.UP, -8.0, 10.0)


func gadget_count(id: String) -> int:
	return int(gadgets.get(id, 0))


func use_gadget_charge(id: String) -> bool:
	if gadget_count(id) <= 0:
		return false
	gadgets[id] = gadget_count(id) - 1
	return true


func is_revealed() -> bool:
	return float(game.clock) < revealed_until


func reveal(seconds: float) -> void:
	revealed_until = maxf(revealed_until, float(game.clock) + seconds)
