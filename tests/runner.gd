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
## Always quits by itself (real-time limit per mode).

const LIMITS := {"map": 120.0, "nav": 60.0, "match": 600.0, "play": 150.0, "play_def": 150.0, "fps": 150.0, "menu": 90.0, "models": 90.0}
const OWN_MODELS := ["drone", "frag", "impact", "sonar", "breach_detonator", "breach_pack", "tripwire_emitter",
	"defuser", "bomb", "helmet", "vest", "pouch", "backpack", "kneepad", "boot", "armband"]
const MAP_SHOTS := [
	["exterieur_rue", Vector3(26.0, 9.0, 34.0), Vector3(9.0, 2.5, 8.0)],
	["exterieur_jardin", Vector3(-6.0, 7.0, -14.0), Vector3(10.0, 2.0, 6.0)],
	["salon", Vector3(7.2, 1.7, 13.2), Vector3(2.0, 1.0, 8.0)],
	["cuisine", Vector3(7.0, 1.7, 6.0), Vector3(1.0, 1.0, 1.0)],
	["hall_escalier", Vector3(8.8, 1.7, 13.0), Vector3(13.0, 2.0, 9.5)],
	["chambre", Vector3(7.0, 4.9, 13.0), Vector3(2.0, 3.6, 8.0)],
	["garage", Vector3(15.0, 1.8, 13.0), Vector3(18.0, 0.8, 7.0)],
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
		_:
			push_error("Unknown mode: " + _mode)
	print("RUNNER DONE ", _mode)
	Engine.time_scale = 1.0
	# Sounds still playing would hold their streams past exit (reported as leaks).
	for n in get_tree().root.find_children("*", "AudioStreamPlayer3D", true, false) + get_tree().root.find_children("*", "AudioStreamPlayer", true, false):
		(n as Node).queue_free()
	await _frames(3)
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
		await _shot("map_" + s[0])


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
			print("breach fired: ", Gadgets.use(p, "breach"), " holes=", panel.walkable_holes())
			await _frames(40)
			p.global_position = out + n * 3.0 + Vector3.UP * 0.05
			await _shot("play_atk_breach_done")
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
	p.call("viewmodel_gesture", "Throw")
	await _wait_real(0.35)
	await _shot("fps_throw")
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
	op.build(Color(0.32, 0.3, 0.24), Color(0.85, 0.35, 0.1), false)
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
	op2.build(Color(0.25, 0.3, 0.36), Color(0.2, 0.6, 0.9), true)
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
