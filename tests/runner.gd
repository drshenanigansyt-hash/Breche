extends Node3D
## Test runner scene. Usage: Godot --path . res://tests/runner.tscn -- <mode>
## Modes:
##   map       screenshots of the map
##   match     a whole match between bots, sped up, with screenshots and a summary
##   play      the player in attack: drone, first person, aiming, breaching charge, bots seen from the front
##   play_def  the player in defense: reinforcement, cameras
##   fps       first-person arms with every gun: hip, aim, shot, reload, throw (build/screens/fps_<id>_*.png)
##   menu      main menu, options, controls, operator selection
##   nav       paths from both attacker spawns to every bomb
##   models    the game's own models (tools/blender/build_models.py) and an operator in full gear
##   destruction  damage, fracture geometry, support, reinforcement, and collision
##   rappel       exterior rope approach, ascent, blocked entry, and window traversal
##   realism      surfaces underfoot, muffled sounds, doors, loose props, smoke, recoil pattern, wounds, ragdoll
## Always quits by itself (real-time limit per mode).

const LIMITS := {"map": 120.0, "nav": 60.0, "match": 600.0, "play": 150.0, "play_def": 150.0, "fps": 150.0, "menu": 90.0, "models": 90.0,
	"destruction": 35.0, "rappel": 45.0, "realism": 90.0}
const OWN_MODELS := ["drone", "frag", "impact", "sonar", "breach_detonator", "breach_pack", "tripwire_emitter",
	"defuser", "bomb", "helmet", "vest", "pouch", "backpack", "kneepad", "boot", "armband",
	"bathtub", "sink_vanity", "toilet", "ceiling_light", "radiator", "wall_outlet", "wall_switch", "picture_frame",
	"curtains", "bedside_lamp", "kitchen_base", "kitchen_drawers", "kitchen_sink", "kitchen_wall", "backsplash",
	"fridge", "counter_clutter", "rug", "books", "tree_a", "tree_b", "hedge", "bush",
	"wardrobe", "mirror", "towel_rail", "office_chair", "monitor", "floor_lamp"]
const MAP_SHOTS := [
	["exterieur_rue", Vector3(26.0, 9.0, 34.0), Vector3(9.0, 2.5, 8.0)],
	["exterieur_jardin", Vector3(-6.0, 7.0, -14.0), Vector3(10.0, 2.0, 6.0)],
	["salon", Vector3(7.2, 1.7, 13.2), Vector3(2.0, 1.0, 8.0)],
	["cuisine", Vector3(7.0, 1.7, 6.0), Vector3(1.0, 1.0, 1.0)],
	["cuisine_evier", Vector3(2.6, 1.7, 5.6), Vector3(6.4, 1.0, 0.4)],
	["bureau", Vector3(6.5, 4.8, 3.0), Vector3(0.5, 4.0, 5.2)],
	["hall_escalier", Vector3(8.8, 1.7, 13.0), Vector3(13.0, 2.0, 9.5)],
	["chambre", Vector3(7.0, 4.9, 13.0), Vector3(2.0, 3.6, 8.0)],
	["garage", Vector3(15.0, 1.8, 13.0), Vector3(18.0, 0.8, 7.0)],
	["salle_de_bain", Vector3(14.5, 4.9, 5.6), Vector3(19.0, 3.4, 1.0)],
	["chambre_rideaux", Vector3(5.5, 4.8, 9.0), Vector3(3.2, 4.2, 14.0)],
]

var _mode := "map"
var _start_ms := 0
var _result := {}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_start_ms = Time.get_ticks_msec()
	# Tests run silently (also start them with --audio-driver Dummy).
	AudioServer.set_bus_mute(0, true)
	# Without a window nothing waits for the screen: frames at the usual pace, so waits keep their length.
	if DisplayServer.get_name() == "headless":
		Engine.max_fps = 60
	var args := OS.get_cmdline_user_args()
	_mode = args[0] if args.size() > 0 else "map"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://build/screens"))
	match _mode:
		"map":
			await _map_shots()
		"match":
			await _match_test()
		"play":
			await _play_test(Catalog.Side.ATTACK)
		"play_def":
			await _play_test(Catalog.Side.DEFENSE)
		"fps":
			await _fps_test()
		"menu":
			await _menu_test()
		"nav":
			await _nav_test()
		"models":
			await _models_test()
		"destruction":
			await _destruction_test()
		"rappel":
			await _rappel_test()
		"realism":
			await _realism_test()
		_:
			push_error("Unknown mode: " + _mode)
	print("RUNNER DONE ", _mode)
	Engine.time_scale = 1.0
	# Sounds still playing would hold their streams past exit (reported as leaks).
	for n in get_tree().root.find_children("*", "AudioStreamPlayer3D", true, false) + get_tree().root.find_children("*", "AudioStreamPlayer", true, false):
		(n as Node).queue_free()
	await _frames(3)
	await get_tree().create_timer(0.16, true, false, true).timeout
	get_tree().quit()


func _process(_delta: float) -> void:
	var limit: float = LIMITS.get(_mode, 120.0)
	if (Time.get_ticks_msec() - _start_ms) / 1000.0 > limit:
		push_error("Runner timeout after %d s" % limit)
		get_tree().quit(1)


func _real() -> float:
	return (Time.get_ticks_msec() - _start_ms) / 1000.0


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _shot(file: String) -> void:
	await _frames(6)
	if DisplayServer.get_name() == "headless":
		return  # no rendering: logic and script errors only (tools/run_tests.py)
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("res://build/screens/%s.png" % file)
	print("screenshot ", file)


func _wait_until(cond: Callable, max_real: float) -> bool:
	var t0 := _real()
	while not cond.call():
		if _real() - t0 > max_real:
			return false
		await get_tree().process_frame
	return true


# ---------------------------------------------------------------- map

func _map_shots() -> void:
	var house := House.new()
	add_child(house)
	house.build()
	var cam := Camera3D.new()
	cam.fov = 80
	add_child(cam)
	cam.current = true
	for s in MAP_SHOTS:
		cam.look_at_from_position(s[1], s[2], Vector3.UP)
		await _frames(45)  # let the auto exposure and the volumetric fog settle
		await _shot("map_" + s[0])
	# Decor hung on a wall comes down with the wall behind it.
	var before: int = house._hung.size()
	var entry: Array = house._hung[0]
	var hung: Node3D = entry[0]
	var held: Array = entry[1][0]
	var wall: Destructible = held[0]
	wall.blast(wall.global_transform * wall.cell_center(held[1]), 0.6)
	await _frames(3)
	print("HUNG %d props, %d after the blast (%s)" % [before, house._hung.size(), hung.name if is_instance_valid(hung) else "freed"])
	if house._hung.size() >= before or is_instance_valid(hung):
		push_error("A hung prop stayed up after its wall was blasted")


func _destruction_test() -> void:
	var house := House.new()
	add_child(house)
	house.geo = house
	house._environment()
	house._box(Vector3(1.8, -0.10, 0), Vector3(12, 0.20, 7), Assets.pbr("laminate_floor_02"), true)
	var panel := Destructible.new()
	panel.setup(Destructible.Kind.WALL, 4.0, 3.0, 0.24, 0.25, [], {"a": "plastered_wall_04"})
	panel.reinforceable = true
	house.add_child(panel)
	var cam := Camera3D.new()
	house.add_child(cam)
	cam.current = true
	cam.look_at_from_position(Vector3(3.55, 1.65, 3.2), Vector3(2.15, 1.35, 0), Vector3.UP)
	var lamp := OmniLight3D.new()
	lamp.light_energy = 1.25
	lamp.omni_range = 5.5
	lamp.position = Vector3(1.6, 2.45, 1.6)
	house.add_child(lamp)
	await get_tree().physics_frame
	var index := panel.cols * 7 + 4
	var p := panel.cell_center(index)
	panel.bullet_hit(p + Vector3.BACK * 0.12, Vector3.FORWARD, 1.0, Vector3.BACK)
	if panel.hp[index] != 2.0 or not panel._impact_marks.has(index):
		push_error("destruction: shallow impact did not retain the cell and mark")
	var skin_before: Mesh = panel._skin.mesh
	panel.bullet_hit(p + Vector3.BACK * 0.12, Vector3.FORWARD, 3.0, Vector3.BACK)
	await _frames(3)
	await get_tree().physics_frame
	var space := get_world_3d().direct_space_state
	var through := PhysicsRayQueryParameters3D.create(p + Vector3.BACK, p + Vector3.FORWARD, Assets.L_WORLD)
	var neighbor := p + Vector3.RIGHT * panel.cell_w
	var blocked := PhysicsRayQueryParameters3D.create(neighbor + Vector3.BACK, neighbor + Vector3.FORWARD, Assets.L_WORLD)
	if panel.hp[index] != 0.0 or panel._impact_marks.has(index) or skin_before == panel._skin.mesh:
		push_error("destruction: the cell, mark and wall mesh did not update together")
	if not space.intersect_ray(through).is_empty() or space.intersect_ray(blocked).is_empty():
		push_error("destruction: opening and surviving neighbor disagree with collision")

	var island := panel.cols * 5 + 9
	var ring: Array = [island - 1, island + 1, island - panel.cols, island + panel.cols]
	panel._remove_cells(ring, panel.cell_center(island), Vector3.BACK)
	if panel.hp[island] != 0.0:
		push_error("destruction: unsupported plaster stayed suspended")
	panel.cut(Vector3(0.62, 1.05, 0.12), 0.28, 0.35)  # melee-sized hole
	panel.cut(Vector3(2.65, 1.0, 0.12), 0.7, 1.0)  # wall charge size (gadgets.gd)
	await _frames(4)
	if panel.walkable_holes().is_empty():
		push_error("destruction: full-height breach was not recognized for navigation")
	await _check_precision(panel)
	await get_tree().create_timer(4.0).timeout  # dust settles before the capture
	await _shot("reprise_breach_plaster")

	var steel := Destructible.new()
	steel.setup(Destructible.Kind.EXTERIOR, 3.4, 3.0, 0.30, 0.25, [], {"a": "red_brick_03"})
	steel.position = Vector3(5, 0, 0)
	house.add_child(steel)
	steel.reinforce(steel.global_position + Vector3.BACK)
	var center := steel.to_global(Vector3(1.6, 1.2, 0.15))
	if steel.bullet_hit(center, Vector3.FORWARD, 99.0) or steel.blast(center, 1.0) != 0 or steel.cut(center, 0.7, 0.9) != 0:
		push_error("destruction: soft damage bypassed steel")
	if steel.cut(center, 0.7, 1.1, true) < 6:
		push_error("destruction: hard breach failed on steel")
	cam.look_at_from_position(Vector3(7.5, 1.7, 3.2), Vector3(6.6, 1.4, 0), Vector3.UP)
	await _shot("reprise_breach_steel")
	print("DESTRUCTION: impact, collision, unsupported cells, navigation and reinforcement checked")
	house.queue_free()
	await _frames(4)


## Rays straight through the wall must stop exactly where the drawn wall is solid and pass where it
## is open (points 10 cm or more from the outline, past the broken layers). Studs are drawn only.
func _check_precision(panel: Destructible) -> void:
	await get_tree().physics_frame
	var probe = Destructible.SKIN.new()
	probe.build(panel.hp, panel.cols, panel.rows, Vector2(panel.cell_w, panel.cell_h), panel.thickness,
		panel.noise_seed(), int(panel.kind), panel.metal_side)
	var space := get_world_3d().direct_space_state
	var rays := 0
	var wrong := 0
	var grid_wrong := 0
	var x := 0.04
	while x < panel.width:
		var y := 0.04
		while y < panel.height:
			var p := Vector2(x, y)
			var f: float = probe._field(p)
			var solid := f > 0.6  # inside the drawn outline: the front face is there
			var clear := f < 0.1
			for k in 8:
				if clear and probe._field(p + Vector2.from_angle(k * PI / 4.0) * 0.1) >= 0.1:
					clear = false
			if solid or clear:
				var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(
					panel.to_global(Vector3(x, y, 1.0)), panel.to_global(Vector3(x, y, -1.0)), Assets.L_WORLD))
				var blocked: bool = not hit.is_empty() and hit.collider == panel
				rays += 1
				if blocked != solid:
					wrong += 1
				if (panel.hp[panel.cell_at_local(Vector3(x, y, 0))] > 0.0) != solid:
					grid_wrong += 1
			y += 0.04
		x += 0.04
	print("PRECISION: %d rays, %d off the drawn wall (the 25 cm cells would get %d wrong)" % [rays, wrong, grid_wrong])
	if rays < 1000 or wrong > 0:
		push_error("destruction: collision does not match the drawn wall")


func _rappel_test() -> void:
	var m := Match.new()
	add_child(m)
	m.round_select.connect(func(_info): m.begin_round({"op": "torche", "primary": "k21", "spawn": "Jardin"}))
	m.start({"side": Catalog.Side.ATTACK, "difficulty": 0, "prep_time": 1.0, "action_time": 120.0})
	if not await _wait_until(func(): return m.phase == "action" and m.player != null, 25.0):
		push_error("rappel: no active player")
		return
	var p := m.player
	p.leave_special_view()
	for c in m.combatants:
		if c is Bot:
			(c as Node).process_mode = Node.PROCESS_MODE_DISABLED
	if m.house.rappel_routes.is_empty():
		push_error("rappel: no upper-floor routes")
		return
	var lane: Dictionary = m.house.rappel_routes[0]
	var foot: Vector3 = lane.foot
	var outward: Vector3 = lane.outward
	p.global_position = foot + outward * 0.43
	p.look_at(p.global_position - outward)
	p.pitch = 0.0
	await _frames(15)
	p.side = Catalog.Side.DEFENSE
	if p._begin_rappel():
		push_error("rappel: defender attached to attacker route")
	p.side = Catalog.Side.ATTACK
	p._traverse_requested = true
	await _frames(6)
	if p._rappel.is_empty() or not p._rope.visible:
		push_error("rappel: approach did not attach rope")
		return
	Input.action_press("move_forward")
	var reached := await _wait_until(func(): return absf(p.global_position.y - float(lane.entry_y)) < 0.06, 5.0)
	Input.action_release("move_forward")
	if not reached:
		push_error("rappel: ascent did not reach the upper window")
		return
	await _shot("reprise_rappel_window")
	var slot: Dictionary = lane.slot
	var barricade := slot.node as Destructible
	if not is_instance_valid(barricade) or barricade.is_open():
		barricade = m.house.place_barricade(slot)
	await _frames(3)
	if p._enter_rappel_window():
		push_error("rappel: player entered through a solid barricade")
		return
	barricade.destroy_all()
	await _frames(3)
	if not p._enter_rappel_window() or not p._rappel.is_empty() or p._rope.visible or not m.house.is_inside(p.global_position):
		push_error("rappel: clear window did not finish traversal")
	if m.house.rappel_routes[0].is_empty():
		push_error("rappel: detaching corrupted the map route")
	await _shot("reprise_rappel_inside")
	print("RAPPEL: attacker ascent, barricade block and clear entry checked")
	m.queue_free()
	await _frames(5)


# ---------------------------------------------------------------- bots against bots

func _match_test() -> void:
	Engine.physics_ticks_per_second = 120
	var m := Match.new()
	add_child(m)
	m.match_over.connect(func(r): _result = r)
	m.start({"autotest": true, "time_scale": 3.0, "prep_time": 10.0, "action_time": 120.0, "difficulty": 1, "side": 0})
	var cam := Camera3D.new()
	cam.fov = 70
	add_child(cam)
	var follow: Combatant = null
	var shots := 0
	var next_shot := 12.0
	while _result.is_empty():
		await get_tree().process_frame
		if not m.running:
			follow = null
			continue
		if get_viewport().get_camera_3d() == null or not get_viewport().get_camera_3d().current:
			cam.current = true
		cam.current = true
		if follow == null or not is_instance_valid(follow) or not follow.alive:
			var pool: Array = m.alive_of(Catalog.Side.ATTACK if shots % 2 == 0 else Catalog.Side.DEFENSE)
			if pool.is_empty():
				pool = m.alive_of(Catalog.Side.ATTACK) + m.alive_of(Catalog.Side.DEFENSE)
			if pool.is_empty():
				continue
			follow = pool[randi() % pool.size()]
		var back := follow.global_transform.basis.z * 2.6 + Vector3.UP * 1.9
		cam.look_at_from_position(follow.global_position + back, follow.chest_position() + follow.forward() * 3.0, Vector3.UP)
		if _real() > next_shot and shots < 10:
			await _shot("match_%02d_r%d_%s" % [shots, m.round_no, follow.display_name])
			shots += 1
			next_shot = _real() + 14.0
	print("MATCH RESULT score=%s" % [_result.score])
	for h in _result.history:
		print("  manche %d : %s, %s, %.0f s" % [h.round, "attaque" if h.winner_side == 0 else "défense", h.reason, h.time])
	for n in _result.stats:
		var st: Dictionary = _result.stats[n]
		print("  %s (%s, équipe %d) : %d élim, %d morts, score %d" % [n, st.op, st.team, st.kills, st.deaths, st.score])


# ---------------------------------------------------------------- realism

func _check(ok: bool, what: String) -> void:
	print("REALISM %s %s" % ["OK  " if ok else "FAIL", what])
	if not ok:
		push_error("Realism check failed: " + what)


func _realism_test() -> void:
	var m := Match.new()
	add_child(m)
	m.start({"autotest": true, "time_scale": 1.0, "prep_time": 600.0, "action_time": 600.0, "difficulty": 1, "side": 0})
	await _wait_until(func(): return m.running and m.combatants.size() == 10, 30.0)
	var house: House = m.house
	# What is underfoot.
	var surf := [house.surface_at(Vector3(3, 0.05, 3)), house.surface_at(Vector3(3, 0.05, 10)), house.surface_at(Vector3(17, 0.05, 10)),
		house.surface_at(Vector3(5, 0.05, -10)), house.surface_at(Vector3(5, 0.05, 25)), house.surface_at(Vector3(3, 3.25, 3))]
	_check(surf == ["tile", "wood", "concrete", "grass", "concrete", "wood"], "surfaces %s" % [surf])
	# Muffled sounds: walls between a point and the camera.
	var cam := Camera3D.new()
	add_child(cam)
	cam.position = Vector3(4.0, 1.6, 3.5)
	cam.current = true
	await _frames(2)
	var same := Assets.walls_between(Vector3(2.0, 1.0, 2.0))
	var next_room := Assets.walls_between(Vector3(4.0, 1.0, 11.0))
	var upstairs := Assets.walls_between(Vector3(4.0, 4.4, 3.5))
	_check(same == 0 and next_room >= 1 and upstairs >= 1, "walls between: same room %d, next room %d, upstairs %d" % [same, next_room, upstairs])
	# Reverb volumes.
	var areas := house.find_children("Acoustic_*", "Area3D", false, false)
	_check(areas.size() == House.ROOMS.size(), "reverb volumes %d" % areas.size())
	# Doors: open, close, kicked down.
	var doors := get_tree().get_nodes_in_group("doors")
	_check(doors.size() >= 8, "doors %d" % doors.size())
	var fitted := 0
	for d: Door in doors:
		var leaf := d.get_node("Vantail") as Node3D
		var handles := d.find_children("Bequille*", "MeshInstance3D", false, false)
		var size := leaf.scale * Vector3(Door.MODEL_W, Door.MODEL_H, Door.MODEL_T)
		if not size.is_equal_approx(Vector3(d.width, d.height, Door.THICKNESS)) or handles.size() != 2:
			continue
		var sides := 0
		for h: Node3D in handles:
			var edge_gap := d.width - h.position.x
			var face_gap := absf(h.position.z) - Door.THICKNESS * 0.5
			if h.scale.is_equal_approx(Vector3.ONE) and is_equal_approx(edge_gap, 0.114) and is_equal_approx(face_gap, 0.052):
				sides |= 1 if h.position.z > 0 else 2
		if sides == 3:
			fitted += 1
	_check(fitted == doors.size(), "door leaves and paired handles %d/%d" % [fitted, doors.size()])
	var door := doors[0] as Door
	door.set_open(false, true)
	await get_tree().physics_frame
	var shut := door.global_transform.basis.x
	var face := door.global_transform.basis.z
	var mid := door.center() + Vector3.UP * (door.height * 0.5 - 1.0)
	if DisplayServer.get_name() != "headless":
		for side in [1.0, -1.0]:
			cam.look_at_from_position(mid + face * side * 1.85, mid, Vector3.UP)
			await _shot("realism_door_closed_" + ("front" if side > 0 else "back"))
			var handle := mid + shut * (door.width * 0.5 - 0.114) + Vector3.UP * (1.014 - door.height * 0.5)
			cam.look_at_from_position(handle + face * side * 0.21 - shut * 0.21 + Vector3.UP * 0.07, handle, Vector3.UP)
			await _shot("realism_door_handle_" + ("front" if side > 0 else "back"))
	door.set_open(true)
	await _wait_until(func(): return door._angle >= Door.OPEN_ANGLE - 0.01, 5.0)
	var swung := shut.angle_to(door.global_transform.basis.x)
	_check(door.is_open and swung > 1.4, "door swings %.2f rad" % swung)
	cam.look_at_from_position(mid + face * door.swing * 2.3 + shut * 0.95 + Vector3.UP * 0.3, mid, Vector3.UP)
	await _shot("realism_door")
	var bullet_from := door.center() + door.global_transform.basis.z * 2.0
	door.set_open(false, true)
	await get_tree().physics_frame
	var shooter := m.alive_of(Catalog.Side.ATTACK)[0] as Combatant
	var end := shooter.shoot_ray(bullet_from, -door.global_transform.basis.z, 30.0, 1.0, 30.0)
	_check(end.distance_to(bullet_from) > 2.2, "a bullet goes through a shut door (%.2f m)" % end.distance_to(bullet_from))
	for i in 3:
		door.kick(null)
	await _frames(2)
	_check(not is_instance_valid(door), "three kicks break a door")
	# Loose props move when shot.
	var props := get_tree().get_nodes_in_group("props")
	_check(props.size() >= 4, "loose props %d" % props.size())
	if not props.is_empty():
		var box := props[0] as RigidBody3D
		var before := box.global_position
		box.apply_central_impulse(Vector3.UP * box.mass * 3.5)
		await _wait_real(0.5)
		_check(box.global_position.distance_to(before) > 0.2, "a shoved prop moves (%.2f m)" % box.global_position.distance_to(before))
	# Check the model separately from the cloud.
	var canister := Gadgets.Thrown.new()
	m.add_child(canister)
	canister.set_physics_process(false)
	canister.setup(shooter, "smoke")
	canister.show()
	canister.global_position = Vector3(5, 1.5, -12)
	_check(canister.find_child("Corps", true, false) != null and canister.find_child("Bande", true, false) != null, "smoke model")
	cam.look_at_from_position(canister.global_position + Vector3(0.055, 0.042, 0.15), canister.global_position, Vector3.UP)
	await _shot("realism_smoke_model")
	canister.queue_free()
	# Smoke hides what is behind it.
	var smoke := Gadgets.Smoke.new()
	m.add_child(smoke)
	smoke.global_position = Vector3(5.0, 0.05, -12.0)
	await _wait_real(2.5)
	cam.look_at_from_position(Vector3(5.0, 1.7, -4.0), Vector3(5.0, 1.2, -12.0), Vector3.UP)
	await _shot("realism_smoke")
	var through := Gadgets.smoke_blocks(Vector3(0.0, 1.5, -12.0), Vector3(10.0, 1.5, -12.0))
	var past := Gadgets.smoke_blocks(Vector3(0.0, 1.5, -20.0), Vector3(10.0, 1.5, -20.0))
	_check(through and not past, "smoke blocks sight (through %s, beside %s, radius %.1f)" % [through, past, smoke.radius])
	smoke.queue_free()
	# Recoil: the same drift every spray.
	var w := Weapon.new("fa9")
	var side_a := 0.0
	var side_b := 0.0
	for i in 24:
		var k := w.next_recoil()
		if i >= 8 and i < 16:
			side_a += k.x
		elif i >= 16:
			side_b += k.x
	_check(side_a > 0.0 and side_b < 0.0, "fa9 drifts right then left (%.2f, %.2f)" % [side_a, side_b])
	# Wounds and suppression.
	var victim := m.alive_of(Catalog.Side.DEFENSE)[0] as Combatant
	var leg := victim.global_position + Vector3.UP * 0.4
	_check(victim.hit_zone(leg) == "leg" and victim.hit_zone(victim.chest_position()) == "torso", "hit zones")
	var speed := victim.move_speed()
	victim.leg_wound = true
	_check(victim.move_speed() < speed, "a leg wound slows (%.2f -> %.2f)" % [speed, victim.move_speed()])
	victim.suppress(0.5, victim.eye_position())
	_check(victim.suppression >= 0.5, "suppressed %.2f" % victim.suppression)
	# Ragdoll: killed, the body goes limp and falls.
	# Test on level ground. A roaming bot can otherwise fall across the kitchen bench.
	victim.global_position = Vector3(5.0, 0.05, -12.0)
	victim.reset_physics_interpolation()
	victim._last_hit_dir = victim.forward()
	victim.take_damage(999.0, shooter, true, victim.forward())
	await _wait_real(2.0)
	cam.look_at_from_position(victim.global_position + Vector3(1.6, 1.4, 1.6), victim.global_position + Vector3.UP * 0.2, Vector3.UP)
	await _shot("realism_ragdoll")
	var sim := victim.visual._ragdoll
	_check(sim != null and sim.get_child_count() >= 10, "ragdoll bones %d" % (sim.get_child_count() if sim else 0))
	if sim:
		# The skeleton's own pose query gives the pose before the ragdoll applies: read the body.
		var pbh := sim.get_node_or_null("PB_hips") as PhysicalBone3D
		var up := pbh.global_position.y - victim.global_position.y if pbh else 9.0
		_check(up < 0.45, "the body is down (hips %.2f m up)" % up)
	m.queue_free()
	await _frames(3)
	cam.queue_free()


# ---------------------------------------------------------------- the player

func _play_test(side: int) -> void:
	var m := Match.new()
	add_child(m)
	var op := "torche" if side == Catalog.Side.ATTACK else "rempart"
	m.round_select.connect(func(_info): m.begin_round({"op": op, "primary": Catalog.OPERATORS[op].primaries[0], "spawn": "Rue", "site": 0}))
	m.start({"side": side, "difficulty": 0, "prep_time": 8.0, "action_time": 90.0})
	await _wait_until(func(): return m.running and m.player != null, 30.0)
	await _frames(20)
	var p := m.player
	var cam := Camera3D.new()
	add_child(cam)
	if side == Catalog.Side.ATTACK:
		await _shot("play_atk_drone")
		await _wait_until(func(): return m.phase == "action", 30.0)
		# The defenders hold still while the player works on the facade: the breach check must not
		# depend on a firefight (they could kill the player or shoot the charge off the wall).
		var defenders: Array = m.alive_of(Catalog.Side.DEFENSE).filter(func(c): return c is Bot)
		for b: Node in defenders:
			b.process_mode = Node.PROCESS_MODE_DISABLED
		await _frames(10)
		await _shot("play_atk_fps_spawn")
		# In front of the house, aiming at the facade.
		p.global_position = Vector3(5.0, 0.05, 17.0)
		p.rotation.y = 0.0
		p.pitch = -0.05
		await _frames(30)
		await _shot("play_atk_fps_facade")
		p.aiming = true
		await _frames(30)
		await _shot("play_atk_ads")
		p.aiming = false
		# Breaching charge on a solid outer wall panel of the ground floor.
		var panel: Destructible = null
		for w in m.house.walls:
			var d := w as Destructible
			if d.reinforceable and d.kind == Destructible.Kind.EXTERIOR and d.global_position.y < 1.0 and not d.reinforced:
				panel = d
				break
		if panel:
			var n := panel.global_transform.basis.z
			var out := panel.to_global(Vector3(panel.width * 0.5, 0.0, 0.0))
			if m.house.is_inside(out + n * 1.0 + Vector3.UP * 0.5):
				n = -n
			p.global_position = out + n * 1.1 + Vector3.UP * 0.05
			p.rotation.y = atan2(n.x, n.z)
			p.pitch = 0.0
			await _frames(10)
			print("breach placed on %s: %s" % [panel.name, Gadgets.use(p, "breach")])
			await _shot("play_atk_breach_placed")
			p.global_position = out + n * 4.5 + Vector3.UP * 0.05
			await _frames(5)
			var fired := Gadgets.use(p, "breach")
			var openings := panel.walkable_holes()
			print("breach fired: ", fired, " holes=", openings)
			if fired != "" or openings.is_empty():
				push_error("play: a wall charge did not leave a traversable opening")
			await get_tree().create_timer(4.0).timeout  # let the dust settle so the breach shows
			p.global_position = out + n * 3.0 + Vector3.UP * 0.05
			await _shot("play_atk_breach_done")
		for b: Node in defenders:
			if is_instance_valid(b):
				b.process_mode = Node.PROCESS_MODE_INHERIT
		p.vm_layer.visible = false
		# Bots seen from the front, to check facing and guns.
		var bots: Array = m.alive_of(Catalog.Side.ATTACK).filter(func(c): return c is Bot)
		if not bots.is_empty():
			var b := bots[0] as Combatant
			cam.current = true
			cam.look_at_from_position(b.global_position + b.forward() * 2.6 + Vector3.UP * 1.5, b.chest_position(), Vector3.UP)
			await _shot("play_bot_front")
			cam.look_at_from_position(b.global_position + b.global_transform.basis.x * 2.6 + Vector3.UP * 1.4, b.chest_position(), Vector3.UP)
			await _shot("play_bot_side")
	else:
		await _shot("play_def_prep")
		p.call("_toggle_view")
		await _frames(10)
		await _shot("play_def_cams")
		m.cams_cycle(1)
		await _shot("play_def_cams_2")
		p.call("_toggle_view")
		await _frames(10)
		var targets: Array = m.house.reinforce_targets(m.site).filter(func(t): return (t as Destructible).kind != Destructible.Kind.FLOOR)
		if not targets.is_empty():
			var d := targets[0] as Destructible
			d.reinforce(m.house.reinforce_stand_point(d, m.site))
			var sp := m.house.reinforce_stand_point(d, m.site)
			p.global_position = sp + Vector3(0, 0.05, 0)
			var look := d.to_global(Vector3(d.width * 0.5, 1.4, 0.0)) - p.global_position
			p.rotation.y = atan2(-look.x, -look.z)
			p.pitch = 0.0
			await _frames(20)
			await _shot("play_def_reinforced")
		await _wait_until(func(): return m.phase == "action", 30.0)
		await _frames(30)
		await _shot("play_def_action")
	print("player health %.0f, mode %s" % [p.health, p.mode])
	m.queue_free()
	await _frames(5)


# ---------------------------------------------------------------- first-person arms

func _wait_real(seconds: float) -> void:
	var t0 := _real()
	while _real() - t0 < seconds:
		await get_tree().process_frame


func _fps_test() -> void:
	var m := Match.new()
	add_child(m)
	m.round_select.connect(func(_info): m.begin_round({"op": "torche", "primary": Catalog.OPERATORS["torche"].primaries[0], "spawn": "Rue", "site": 0}))
	m.start({"side": Catalog.Side.ATTACK, "difficulty": 0, "prep_time": 1.0, "action_time": 120.0})
	await _wait_until(func(): return m.running and m.phase == "action" and m.player != null, 40.0)
	var p := m.player
	if p == null:
		push_error("fps: no player")
		return
	p.call("leave_special_view")
	# Bots stand still: only the arms are under test.
	for c in m.alive_of(Catalog.Side.ATTACK) + m.alive_of(Catalog.Side.DEFENSE):
		if c is Bot:
			(c as Node).process_mode = Node.PROCESS_MODE_DISABLED
	await _frames(10)
	for id in ["fa9", "k21", "pm45", "cal12", "v762", "p9", "m44"]:
		p.global_position = Vector3(5.0, 0.05, 17.0)
		p.rotation.y = 0.0
		p.pitch = -0.04
		p.health = p.max_health
		p.weapons[p.current] = Weapon.new(id)
		p.call("_refresh_viewmodel")
		await _wait_real(0.12)
		await _shot("fps_%s_draw" % id)
		await _wait_real(0.8)
		await _shot("fps_%s_hip" % id)
		Input.action_press("aim")
		await _wait_real(0.6)
		await _shot("fps_%s_ads" % id)
		Input.action_release("aim")
		await _wait_real(0.4)
		p.weapon().cooldown = 0.0
		p.call("_try_fire")
		if id in ["cal12", "v762"]:
			await _wait_real(0.3)
		await _shot("fps_%s_fire" % id)
		await _wait_real(1.3)
		p.weapon().ammo = 0
		p.weapon().start_reload()
		await _wait_real(float(p.weapon().data.reload) * 0.4)
		await _shot("fps_%s_reload" % id)
		await _wait_until(func(): return not p.weapon().reloading(), 6.0)
		await _wait_real(0.3)
	p.gadgets["frag"] = 1
	Gadgets.use(p, "frag")
	await _wait_real(0.18)
	if not is_instance_valid(p._held_gadget) or p._held_gadget.get_parent() != p._vm_bones.get("held_l"):
		push_error("fps: thrown gadget did not follow the hand during windup")
	await _shot("fps_throw")
	await _wait_real(0.40)
	if is_instance_valid(p._held_gadget):
		push_error("fps: thrown gadget stayed in the hand after release")
	p.call("_vm_play", "Melee")
	await _wait_real(0.2)
	await _shot("fps_melee")
	Input.action_press("sprint")
	Input.action_press("move_forward")
	await _wait_real(0.6)
	await _shot("fps_sprint")
	Input.action_release("sprint")
	Input.action_release("move_forward")
	print("player health %.0f, mode %s" % [p.health, p.mode])
	m.queue_free()
	await _frames(5)


# ---------------------------------------------------------------- menus

func _menu_test() -> void:
	var main: Node = load("res://scenes/main.tscn").instantiate()
	add_child(main)
	await _frames(30)
	await _shot("menu_main")
	main.show_options(main.show_main)
	await _shot("menu_options")
	main.show_controls(main.show_main)
	await _shot("menu_controls")
	main.show_main()
	main._cfg.side = 0
	main.start_match()
	await _wait_until(func(): return main._screen != null, 20.0)
	await _frames(20)
	await _shot("menu_select_atk")
	main._choice.op = "radar"
	main._show_select()
	await _shot("menu_select_radar")
	main.queue_free()
	await _frames(5)


# ---------------------------------------------------------------- own models

func _models_test() -> void:
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.16, 0.17, 0.19)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.55, 0.57, 0.62)
	env.environment.ambient_light_energy = 0.7
	env.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.8, -0.5, 0.0)
	sun.shadow_enabled = true
	add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(40, 40)
	ground.mesh = pm
	ground.material_override = Assets.flat(Color(0.28, 0.28, 0.29), 0.9)
	add_child(ground)
	var cam := Camera3D.new()
	cam.fov = 50
	add_child(cam)
	cam.current = true
	# Grid of small models, each fitted in a 0.5 m cell, fronts toward the camera (-Z).
	var cols := 6
	for i in OWN_MODELS.size():
		var m := Assets.model(OWN_MODELS[i])
		add_child(m)
		var box := Assets.aabb_of(m)
		var k := 0.45 / maxf(box.size[box.size.max_axis_index()], 0.05)
		m.scale = Vector3.ONE * minf(k, 4.0)
		var cell := Vector3((i % cols - (cols - 1) * 0.5) * 0.75, 0.0, floorf(i / float(cols)) * 0.9)
		m.position = cell - Vector3(box.get_center().x, box.position.y, box.get_center().z) * m.scale.x
		var label := Label3D.new()
		label.text = OWN_MODELS[i]
		label.pixel_size = 0.0018
		label.font_size = 48
		label.outline_size = 10
		label.position = cell + Vector3(0, 0.02, -0.3)
		label.rotation = Vector3(-PI / 2.0, PI, 0.0)
		add_child(label)
	cam.look_at_from_position(Vector3(0, 2.3, -2.4), Vector3(0, 0.1, 0.9), Vector3.UP)
	await _shot("models_grid")
	cam.look_at_from_position(Vector3(-1.3, 0.9, -0.9), Vector3(-1.1, 0.12, 0.3), Vector3.UP)
	await _shot("models_grid_close")
	# Big gadgets placed as in the game, away from the grid.
	var area := Node3D.new()
	area.position = Vector3(0, 0, 8)
	add_child(area)
	var wall := MeshInstance3D.new()
	var wm := BoxMesh.new()
	wm.size = Vector3(5.0, 2.6, 0.2)
	wall.mesh = wm
	wall.material_override = Assets.flat(Color(0.55, 0.52, 0.47), 0.85)
	wall.position = Vector3(0, 1.3, 1.6)
	area.add_child(wall)
	var frame := Node3D.new()
	frame.position = Vector3(-1.2, 1.0, 1.5)
	area.add_child(frame)
	var size := Vector2(1.3, 1.9)
	for s in [-0.5, 0.5]:
		Gadgets._model(frame, "breach_strip", Vector3(0, size.y * s, 0), Vector3.ZERO, Vector3(size.x, 1, 1))
		Gadgets._model(frame, "breach_strip", Vector3(size.x * s, 0, 0), Vector3(0, 0, PI / 2.0), Vector3(size.y, 1, 1))
	Gadgets._model(frame, "breach_detonator", Vector3(0, -size.y * 0.5 + 0.15, 0))
	var lance_node := Node3D.new()
	lance_node.position = Vector3(1.0, 1.0, 1.5)
	area.add_child(lance_node)
	Gadgets._model(lance_node, "lance", Vector3.ZERO)
	Gadgets._model(area, "shield", Vector3(-0.6, 0, -0.4), Vector3(0, 0.35, 0))
	Gadgets._model(area, "wire", Vector3(1.2, 0, -0.6))
	cam.look_at_from_position(area.position + Vector3(0.0, 1.7, -3.6), area.position + Vector3(0, 0.8, 0.6), Vector3.UP)
	await _shot("models_gadgets")
	# An operator in full gear, front then back.
	var op := CharacterVisual.new()
	op.position = Vector3(0, 0, 16)
	add_child(op)
	op.build("torche", Color(0.32, 0.3, 0.24), Color(0.85, 0.35, 0.1))
	op.set_weapon(Catalog.WEAPONS.keys()[0])
	await _frames(10)
	cam.look_at_from_position(op.position + Vector3(0.6, 1.3, -2.2), op.position + Vector3(0, 1.0, 0), Vector3.UP)
	await _shot("models_operator_front")
	cam.look_at_from_position(op.position + Vector3(-0.8, 1.4, 2.0), op.position + Vector3(0, 1.0, 0), Vector3.UP)
	await _shot("models_operator_back")
	cam.look_at_from_position(op.position + Vector3(0.25, 1.75, -0.75), op.position + Vector3(0, 1.55, 0), Vector3.UP)
	await _shot("models_operator_head")
	cam.look_at_from_position(op.position + Vector3(2.2, 1.3, -0.3), op.position + Vector3(0, 1.0, 0), Vector3.UP)
	await _shot("models_operator_side")
	# A second operator: female body, pistol, crouched.
	var op2 := CharacterVisual.new()
	op2.position = Vector3(0, 0, 20)
	add_child(op2)
	op2.build("radar", Color(0.25, 0.3, 0.36), Color(0.2, 0.6, 0.9))
	var pistol := ""
	for id in Catalog.WEAPONS:
		if float(Catalog.WEAPONS[id].length) < 0.4:
			pistol = id
	op2.set_weapon(pistol)
	for i in 30:
		op2.update_anim(Vector2.ZERO, true, "", true)
		await get_tree().process_frame
	cam.look_at_from_position(op2.position + Vector3(1.4, 1.0, -1.6), op2.position + Vector3(0, 0.7, 0), Vector3.UP)
	await _shot("models_operator_pistol")
	await _cast(cam)
	_tint_check()


## The six operators side by side in their team colours (the recruits: one of each body).
## Each one shows exactly one body and its own gear. Then a close-up of each face.
func _cast(cam: Camera3D) -> void:
	var ids := Catalog.ATTACK_ROSTER + Catalog.DEFENSE_ROSTER
	var row := Node3D.new()
	row.position = Vector3(0, 0, 26)
	add_child(row)
	for i in ids.size():
		var id: String = ids[i]
		var op: Dictionary = Catalog.OPERATORS[id]
		var suit := Match.ATTACK_SUIT if op.side == Catalog.Side.ATTACK else Match.DEFENSE_SUIT
		var v := CharacterVisual.new()
		v.position = Vector3(((ids.size() - 1) / 2.0 - i) * 1.3, 0, 0)  # attackers on the left, seen from the front
		row.add_child(v)
		v.build(id, suit, Color(op.color), id == "recrue_def")
		v.set_weapon(op.primaries[0])
		var names := v.mesh_names()
		print("CAST %s %s" % [id, ", ".join(names)])
		var bodies := Array(names).filter(func(n: String) -> bool: return n.begins_with("Body_"))
		var gear := Array(names).filter(func(n: String) -> bool: return n == "Gear" or n.begins_with("Gear_"))
		if bodies.size() != 1 or gear.size() != 1:
			push_error("models: operator %s shows %s" % [id, names])
	await _frames(10)
	cam.look_at_from_position(row.position + Vector3(0, 1.3, -5.2), row.position + Vector3(0, 0.95, 0), Vector3.UP)
	await _shot("models_cast")
	for v: Node3D in row.get_children():
		var i := v.get_index()
		cam.look_at_from_position(v.global_position + Vector3(-0.5, 1.7, -0.65), v.global_position + Vector3(0, 1.6, 0), Vector3.UP)
		await _shot("models_face_" + ids[i])
	row.queue_free()


## Team colours on baked models: the part of the colour atlas each tinted surface uses must be neutral
## grey to be kept under the tint. Reads the UVs from the glTF files (no mesh data without a renderer).
func _tint_check() -> void:
	for id in OWN_MODELS + ["operator", "fp_arms", "vm_sleeve"]:
		var path := "res://assets/breche/%s.glb" % id
		if not FileAccess.file_exists(path):
			continue
		var doc := GLTFDocument.new()
		var state := GLTFState.new()
		if doc.append_from_file(path, state) != OK:
			push_error("Cannot read " + path)
			continue
		var seen := {}
		for gm: GLTFMesh in state.meshes:
			var im := gm.mesh
			for s in im.get_surface_count():
				var mat := im.get_surface_material(s) as BaseMaterial3D
				if mat == null or not mat.resource_name.begins_with("Tint") or mat.albedo_texture == null:
					continue
				var arrays := im.get_surface_arrays(s)
				var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
				var mean := Assets.map_mean(mat.albedo_texture, uvs)
				var line := "TINT %s %s/%s mean (%.2f %.2f %.2f) -> %s" % [id, gm.resource_name, mat.resource_name,
					mean.r, mean.g, mean.b, "colour map kept" if Assets.neutral_map(mean) else "colour map dropped"]
				if not seen.has(line):
					seen[line] = true
					print(line)


# ---------------------------------------------------------------- navigation

## Paths from both attacker spawns to every bomb: prints where each path ends.
func _nav_test() -> void:
	var house := House.new()
	add_child(house)
	house.build()
	house.bake_navigation()
	await _frames(5)
	await _nav_probe(house)
	var map := get_world_3d().navigation_map
	for s in House.SITES:
		for key in ["a_pos", "b_pos"]:
			var goal: Vector3 = house.nav_point(s[key])
			for spawn in House.ATTACK_SPAWNS:
				var from: Vector3 = house.nav_point(House.ATTACK_SPAWNS[spawn].pos)
				var path := NavigationServer3D.map_get_path(map, from, goal, true)
				var end: Vector3 = path[path.size() - 1] if path.size() > 0 else from
				print("NAV %s %s from %s: %d points, ends %.2f m from goal (goal %s, snapped from %s)" % [s.name, key, spawn, path.size(), end.distance_to(goal), goal, s[key]])


func _nav_probe(house: House) -> void:
	var map := get_world_3d().navigation_map
	for x in [9.0, 9.4, 9.8, 10.4, 11.2, 12.0, 12.6, 13.0, 13.3]:
		var y: float = clampf((x - House.STAIR.position.x) / House.STAIR.size.x, 0.0, 1.0) * 3.2
		var p := Vector3(x, y, House.STAIR.get_center().y)
		print("PROBE x=%.1f expected y=%.2f -> closest %s" % [x, y, NavigationServer3D.map_get_closest_point(map, p)])
	var path := NavigationServer3D.map_get_path(map, Vector3(8.8, 0.0, 11.5), Vector3(13.3, 3.2, 11.5), true)
	print("PATH hall->landing: ", path)
