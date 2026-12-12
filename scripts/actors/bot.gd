class_name Bot
extends Combatant
## AI operator. Attackers breach and push the bomb room; defenders reinforce, barricade and hold.

const SKILL := [
	{"reaction": 0.6, "turn": 220.0, "error": 2.2, "head": 0.12},
	{"reaction": 0.42, "turn": 340.0, "error": 1.3, "head": 0.22},
	{"reaction": 0.28, "turn": 520.0, "error": 0.7, "head": 0.35},
]

var skill := 1
var role := "support"
var tasks: Array = []
var hold_point := Vector3.ZERO
var push_at := 0.0

var _path := PackedVector3Array()
var _path_i := 0
var _goal := Vector3.INF
var _repath := 0.0
var _think := 0.0
var _target: Combatant
var _target_since := 0.0
var _reaction := 0.4
var _look := Vector3.FORWARD
var _pitch := 0.0
var _burst := 0
var _burst_pause := 0.0
var _heard := Vector3.INF
var _heard_at := -100.0
var _stuck := 0.0
var _last_pos := Vector3.ZERO
var _busy_left := 0.0
var _busy_target: Variant = null
var _traversing := false
var _idle_look := 0.0
var _crouch_peek := false
var _breach_charge: Node3D
var _breach_wait := 0.0
var _drone_target: Node3D


func _ready() -> void:
	visual = CharacterVisual.new()
	add_child(visual)
	visual.build(op_id, game.suit_color(side), Color(op.color), randf() < 0.4)
	visual.set_weapon(weapon().id)
	_look = forward()
	_last_pos = global_position


func aim_direction() -> Vector3:
	return _look


func hear(pos: Vector3) -> void:
	_heard = pos
	_heard_at = game.clock


func _physics_process(delta: float) -> void:
	if game == null or not game.running:
		return
	update_body(delta)
	apply_gravity(delta)
	if not alive:
		velocity.x = 0.0
		velocity.z = 0.0
		move_and_slide()
		return
	if _traversing:
		return
	_think -= delta
	if _think <= 0.0:
		_think = randf_range(0.18, 0.3)
		_decide()
	var fighting := _combat(delta)
	var wish := Vector3.ZERO
	if _busy_left > 0.0:
		_busy_left -= delta
		if _busy_left <= 0.0:
			_finish_busy()
	elif not fighting:
		wish = _follow_path()
	elif _crouch_peek:
		crouching = true
	velocity.x = lerpf(velocity.x, wish.x, minf(12.0 * delta, 1.0))
	velocity.z = lerpf(velocity.z, wish.z, minf(12.0 * delta, 1.0))
	if wish.length() > 0.1 and not fighting:
		var flat := Vector3(wish.x, 0, wish.z).normalized()
		_look = _turn(_look, flat, minf(delta * 8.0, 1.0))
	elif not fighting and _busy_left <= 0.0:
		_idle_scan(delta)
	_face(_look, delta)
	move_and_slide()
	push_props()
	if game.is_in_wire(self):
		slowed_until = game.clock + 0.2
	_check_stuck(delta)


func _face(dir: Vector3, _delta: float) -> void:
	var flat := Vector3(dir.x, 0, dir.z)
	if flat.length() > 0.01:
		rotation.y = atan2(-flat.x, -flat.z)
	_pitch = asin(clampf(dir.y, -1.0, 1.0))
	visual.aim_pitch = _pitch


# ---------------------------------------------------------------- decisions

func _decide() -> void:
	_scan_enemies()
	if game.phase == "prep":
		if side == Catalog.Side.DEFENSE:
			_do_prep_tasks()
		return
	if game.phase != "action":
		return
	if side == Catalog.Side.ATTACK:
		_attack_plan()
	else:
		_defense_plan()


func _scan_enemies() -> void:
	var best: Combatant = null
	var best_d := 1e9
	var enemies: Array = [] if game.phase == "prep" else game.alive_of(1 - side)
	for c in enemies:
		var cc := c as Combatant
		if can_see(cc):
			var d := global_position.distance_to(cc.global_position)
			if d < best_d:
				best_d = d
				best = cc
	if best != _target:
		_target = best
		_target_since = game.clock
		_reaction = float(SKILL[skill].reaction) * randf_range(0.8, 1.3)
		_burst = 0
		_crouch_peek = randf() < 0.3
	if best == null and side == Catalog.Side.DEFENSE:
		_drone_target = _visible_drone()
	if best:
		game.spot(best, 1.5, self)
		if busy_action in ["plant", "disable", "reinforce", "barricade"] and best_d < 25.0:
			_cancel_busy()


func can_see(c: Combatant) -> bool:
	var eye := eye_position()
	var to := c.chest_position() - eye
	var dist := to.length()
	if dist > 50.0:
		return false
	if dist > 3.5 and to.normalized().dot(Vector3(_look.x, 0, _look.z).normalized()) < 0.35:
		return false
	var space := get_world_3d().direct_space_state
	for p in [c.eye_position(), c.chest_position()]:
		if Gadgets.smoke_blocks(eye, p):
			continue
		var q := PhysicsRayQueryParameters3D.create(eye, p, Assets.SIGHT_MASK, [get_rid()])
		if space.intersect_ray(q).is_empty():
			return true
	return false


func _attack_plan() -> void:
	var bomb: Dictionary = game.attack_bomb()
	if game.fetcher == self and is_instance_valid(game.dropped_defuser):
		var fp: Vector3 = game.dropped_defuser.global_position
		if _goal == Vector3.INF or _goal.distance_to(fp) > 1.0:
			_go(house.nav_point(fp))
		return
	if game.planted and is_instance_valid(game.defuser_node):
		var dpos: Vector3 = game.defuser_node.global_position
		if global_position.distance_to(dpos) > 5.0 or _goal == Vector3.INF:
			_go(house.nav_point(dpos + Vector3(randf_range(-3, 3), 0, randf_range(-3, 3))))
		return
	if _breach_logic():
		return
	if game.clock < push_at:
		if _goal == Vector3.INF or _goal.distance_to(hold_point) > 0.5:
			_go(hold_point)
		return
	if carries_defuser:
		var bpos: Vector3 = bomb.pos
		if global_position.distance_to(bpos) < 1.5 and absf(global_position.y - bpos.y) < 1.0:
			_start_busy("plant", 7.0, bomb)
			return
		if _goal == Vector3.INF or _goal.distance_to(bpos) > 1.0:
			_go(house.nav_point(bpos))
		return
	if role == "sonar" and gadget_count("sonar") > 0 and global_position.distance_to(bomb.pos) < 14.0:
		_look = (bomb.pos as Vector3 + Vector3.UP - eye_position()).normalized()
		Gadgets.use(self, "sonar")
	if _goal == Vector3.INF or global_position.distance_to(_goal) < 1.0:
		var room: String = bomb.room if randf() < 0.6 else game.site_rooms()[randi() % 2]
		_go(house.random_point_in_room(room))


## A bot with a breaching charge opens an outer wall of the bomb room before the push.
func _breach_logic() -> bool:
	if role != "breacher":
		return false
	var panel: Destructible = game.breach_panel
	if panel == null or not is_instance_valid(panel) or panel.walkable_holes().size() > 0:
		role = "support"
		return false
	if is_instance_valid(_breach_charge):
		_breach_wait -= 0.25
		if _breach_wait <= 0.0:
			Gadgets.use(self, "breach")
			role = "support"
		return true
	var outside := panel.to_global(Vector3(panel.width * 0.5, 0.0, 0.0))
	var normal := panel.global_transform.basis.z
	if house.room_at(outside + normal * 1.0 + Vector3.UP * 0.5) == str(game.attack_bomb().room):
		normal = -normal
	var stand := outside + normal * 0.8
	if global_position.distance_to(stand) > 0.8:
		if _goal == Vector3.INF or _goal.distance_to(stand) > 0.5:
			_go(house.nav_point(stand))
		return true
	var tool := "lance" if panel.reinforced else "breach"
	if panel.reinforced and gadget_count("lance") <= 0:
		role = "support"
		return false
	_look = (panel.to_global(Vector3(panel.width * 0.5, 1.2, 0.0)) - eye_position()).normalized()
	_face(_look, 0.0)
	Gadgets.use(self, tool)
	if tool == "breach":
		_breach_charge = Gadgets.last_charge(self)
		_breach_wait = 1.5
		_go(house.nav_point(stand + normal * 3.5))
	else:
		role = "support"
	return true


func _defense_plan() -> void:
	if game.planted and is_instance_valid(game.defuser_node):
		var dpos: Vector3 = game.defuser_node.global_position
		if global_position.distance_to(dpos) < 1.6:
			_start_busy("disable", 7.0, game.defuser_node)
		elif _goal == Vector3.INF or _goal.distance_to(dpos) > 1.2:
			_go(house.nav_point(dpos))
		return
	if role == "roamer":
		if game.clock - _heard_at < 4.0 and global_position.distance_to(_heard) < 14.0:
			if _goal == Vector3.INF or _goal.distance_to(_heard) > 2.0:
				_go(house.nav_point(_heard))
			return
		if _goal == Vector3.INF or global_position.distance_to(_goal) < 1.0:
			var rooms: Array = House.ROOMS.keys()
			_go(house.random_point_in_room(rooms[randi() % rooms.size()]))
		return
	if global_position.distance_to(hold_point) > 1.0 and (_goal == Vector3.INF or _goal.distance_to(hold_point) > 0.5):
		_go(hold_point)


func _do_prep_tasks() -> void:
	if _busy_left > 0.0:
		return
	while not tasks.is_empty():
		var t: Dictionary = tasks[0]
		if t.kind == "reinforce" and (not (t.panel as Destructible).can_reinforce() or game.reinforcements[side] <= 0):
			tasks.pop_front()
			continue
		if t.kind == "barricade" and t.slot.node != null and is_instance_valid(t.slot.node):
			tasks.pop_front()
			continue
		break
	if tasks.is_empty():
		if global_position.distance_to(hold_point) > 1.0 and (_goal == Vector3.INF or _goal.distance_to(hold_point) > 0.5):
			_go(hold_point)
		return
	var task: Dictionary = tasks[0]
	var stand: Vector3 = task.stand
	if global_position.distance_to(stand) > 0.7:
		if _goal == Vector3.INF or _goal.distance_to(stand) > 0.4:
			_go(house.nav_point(stand))
		return
	match task.kind:
		"reinforce":
			var d := task.panel as Destructible
			_look = (d.to_global(Vector3(d.width * 0.5, 1.2, 0.0)) - eye_position()).normalized()
			if d.kind == Destructible.Kind.FLOOR:
				_look = Vector3(0, -1, 0.01).normalized()
			_start_busy("reinforce", 1.5 if op_id == "rempart" else 3.0, task)
		"barricade":
			_start_busy("barricade", 1.5, task)
		"gadget":
			_look = (task.face as Vector3)
			_face(_look, 0.0)
			Gadgets.use(self, task.id)
			tasks.pop_front()


## Turns towards a point and uses a gadget (shield, wire...).
func use_toward(id: String, point: Vector3) -> void:
	var d := point - global_position
	d.y = 0.0
	if d.length() > 0.01:
		_look = d.normalized()
		_face(_look, 0.0)
	Gadgets.use(self, id)


func _start_busy(kind: String, seconds: float, target: Variant) -> void:
	if busy_action == kind:
		return
	busy_action = kind
	_busy_left = seconds
	_busy_target = target
	_path = PackedVector3Array()
	if kind == "plant":
		Assets.play3d("plant_start", global_position, 0.0, 30.0)


func _cancel_busy() -> void:
	busy_action = ""
	_busy_left = 0.0
	_busy_target = null


func _finish_busy() -> void:
	var kind := busy_action
	busy_action = ""
	match kind:
		"plant":
			if carries_defuser and not game.planted:
				game.plant(self, _busy_target)
		"disable":
			if game.planted:
				game.disable(self)
		"reinforce":
			var d := (_busy_target as Dictionary).panel as Destructible
			if d.can_reinforce() and game.reinforcements[side] > 0:
				game.reinforcements[side] -= 1
				d.reinforce((_busy_target as Dictionary).stand)
			tasks.erase(_busy_target)
		"barricade":
			house.place_barricade((_busy_target as Dictionary).slot)
			tasks.erase(_busy_target)
	_busy_target = null


# ---------------------------------------------------------------- combat

func _visible_drone() -> Node3D:
	var eye := eye_position()
	var space := get_world_3d().direct_space_state
	for d in get_tree().get_nodes_in_group("drones"):
		var dn := d as Node3D
		if not dn.call("is_alive"):
			continue
		var p := dn.global_position + Vector3.UP * 0.08
		var to := p - eye
		if to.length() > 12.0 or to.normalized().dot(Vector3(_look.x, 0, _look.z).normalized()) < 0.2:
			continue
		var q := PhysicsRayQueryParameters3D.create(eye, p, Assets.SIGHT_MASK, [get_rid()])
		if space.intersect_ray(q).is_empty():
			return dn
	return null


func _shoot_drone(delta: float) -> bool:
	if _drone_target == null or not is_instance_valid(_drone_target) or not _drone_target.call("is_alive"):
		_drone_target = null
		return false
	var eye := eye_position()
	var want := (_drone_target.global_position + Vector3.UP * 0.08 - eye).normalized()
	var max_turn := deg_to_rad(float(SKILL[skill].turn)) * delta
	var angle := _look.angle_to(want)
	if angle > 0.0001:
		_look = _turn(_look, want, minf(max_turn / angle, 1.0))
	var w := weapon()
	if w.ammo <= 0:
		w.start_reload()
		return true
	if _look.angle_to(want) < deg_to_rad(3.0) and w.can_fire():
		fire(eye, _look, float(w.data.ads_spread))
	return true


func _combat(delta: float) -> bool:
	if _target == null or not is_instance_valid(_target) or not _target.alive:
		_target = null
		crouching = false
		return _shoot_drone(delta)
	var s: Dictionary = SKILL[skill]
	var eye := eye_position()
	var aim_point := _target.chest_position()
	if randf() < float(s.head):
		aim_point = _target.eye_position()
	var want := (aim_point - eye).normalized()
	var max_turn := deg_to_rad(float(s.turn)) * delta
	var angle := _look.angle_to(want)
	if angle > 0.0001:
		_look = _turn(_look, want, minf(max_turn / angle, 1.0))
	var w := weapon()
	if w.ammo <= 0:
		if not w.reloading():
			if not w.start_reload() and current == 0:
				switch_weapon(1)
			else:
				Assets.play3d("reload", global_position + Vector3.UP, -6.0, 18.0)
		return true
	if game.clock - _target_since < _reaction or _look.angle_to(want) > deg_to_rad(7.0):
		return true
	_burst_pause -= delta
	if _burst_pause > 0.0:
		return true
	if w.can_fire():
		var spread := (float(w.data.ads_spread) + float(s.error) + w.bloom * 0.5) * (1.0 + suppression * 1.2) * (1.3 if arm_wound else 1.0)
		fire(eye, _look, spread)
		_burst += 1
		var burst_len := 4 if bool(w.data.auto) else 1
		if _burst >= burst_len:
			_burst = 0
			_burst_pause = randf_range(0.12, 0.3) if bool(w.data.auto) else randf_range(0.2, 0.45)
	return true


## Bullets cracking past: the bot looks for where they came from, ducks, and its aim suffers.
func on_suppressed(amount: float, _at: Vector3) -> void:
	var shooter := Vector3.INF
	for c in game.alive_of(1 - side):
		var cc := c as Combatant
		if cc.weapon().since_shot < 0.05:
			shooter = cc.global_position
			break
	if shooter != Vector3.INF:
		hear(shooter)
	if _target != null:
		_reaction += amount * 0.25
	if suppression > 0.5 and randf() < 0.4:
		_crouch_peek = true


func on_damaged(_amount: float, attacker: Combatant) -> void:
	if attacker and (_target == null or not is_instance_valid(_target)):
		hear(attacker.global_position)
		_look = (attacker.global_position - global_position).normalized()


func _idle_scan(delta: float) -> void:
	if game.clock - _heard_at < 3.0 and _heard != Vector3.INF:
		_look = _turn(_look, (_heard + Vector3.UP - eye_position()).normalized(), minf(delta * 4.0, 1.0))
		return
	_idle_look -= delta
	if _idle_look <= 0.0:
		_idle_look = randf_range(1.5, 3.5)
		var a := randf() * TAU
		_look = Vector3(sin(a), 0, cos(a))
		var known: Array = game.known_enemies(side)
		if not known.is_empty():
			var k: Vector3 = (known[randi() % known.size()] as Combatant).global_position
			_look = (k + Vector3.UP - eye_position()).normalized()


# ---------------------------------------------------------------- movement

func _go(p: Vector3) -> void:
	_goal = p
	var map := get_world_3d().navigation_map
	_path = NavigationServer3D.map_get_path(map, global_position, p, true)
	_path_i = 1 if _path.size() > 1 else 0
	_repath = 2.5


func _follow_path() -> Vector3:
	if _path.is_empty() or _path_i >= _path.size():
		return Vector3.ZERO
	_repath -= 0.016
	if _repath <= 0.0 and _goal != Vector3.INF:
		_go(_goal)
		if _path.is_empty():
			return Vector3.ZERO
	var next := _path[_path_i]
	var to := next - global_position
	var flat := Vector2(to.x, to.z)
	if flat.length() < 0.35 and absf(to.y) < 1.2:
		_path_i += 1
		if _path_i < _path.size():
			var after := _path[_path_i]
			var link: Dictionary = house.link_at(next, 0.7)
			if not link.is_empty() and (after - next).length() > 1.0:
				_traverse(after, link.kind)
		return Vector3.ZERO
	var blocker := house.blocking_barricade(global_position + Vector3(to.x, 0, to.z).normalized() * 0.7, 0.9)
	if blocker:
		_look = (blocker.to_global(Vector3(blocker.width * 0.5, 1.1, 0)) - eye_position()).normalized()
		_face(_look, 0.0)
		if weapon().cooldown <= 0.0:
			melee()
			weapon().cooldown = 0.6
		return Vector3.ZERO
	var spd := move_speed()
	if carries_defuser or (side == Catalog.Side.DEFENSE and game.phase == "action" and role != "roamer"):
		spd *= 0.85
	crouching = false
	return Vector3(to.x, 0, to.z).normalized() * spd


func _traverse(dest: Vector3, kind: String) -> void:
	_traversing = true
	var start := global_position
	var mid := (start + dest) * 0.5 + Vector3(0, 1.1 if kind == "window" else 0.2, 0)
	var tw := create_tween()
	tw.tween_property(self, "global_position", mid, 0.3)
	tw.tween_property(self, "global_position", dest + Vector3(0, 0.05, 0), 0.3 if kind != "hatch" else 0.45)
	tw.tween_callback(func(): _traversing = false)
	Assets.play3d("vault", global_position, -2.0, 18.0)


func _check_stuck(delta: float) -> void:
	if _path.is_empty() or _path_i >= _path.size() or _busy_left > 0.0 or _target != null:
		_stuck = 0.0
		_last_pos = global_position
		return
	_stuck += delta
	if _stuck > 1.2:
		if global_position.distance_to(_last_pos) < 0.25:
			var blocker := house.blocking_barricade(global_position, 1.6)
			if blocker:
				melee()
			elif _goal != Vector3.INF:
				global_position += Vector3(randf_range(-0.3, 0.3), 0.05, randf_range(-0.3, 0.3))
				_go(_goal)
		_stuck = 0.0
		_last_pos = global_position


## Turns a direction towards another (normalised lerp: safe even when they are opposite).
func _turn(from: Vector3, to: Vector3, weight: float) -> Vector3:
	if from.dot(to) < -0.9:
		from = from.rotated(Vector3.UP, 0.6) if absf(from.y) < 0.9 else Vector3.FORWARD
	var r := from.lerp(to, clampf(weight, 0.0, 1.0))
	return r.normalized() if r.length() > 0.001 else to
