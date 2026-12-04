class_name Match
extends Node3D
## One 5v5 match against bots: rounds (selection, preparation, action, defuser), side swap, score.

signal round_select(info: Dictionary)
signal match_over(result: Dictionary)

const PREP_TIME := 45.0
const ACTION_TIME := 180.0
const PLANT_TIME := 45.0
const END_TIME := 6.0
const ROUNDS_TO_WIN := 4
const TEAM_SIZE := 5
const ATTACK_SUIT := Color(0.45, 0.42, 0.32)
const DEFENSE_SUIT := Color(0.2, 0.25, 0.34)
const APPROACH := {"Rue": Vector3(10.0, 0.0, 21.0), "Jardin": Vector3(10.0, 0.0, -9.0)}

var house: House
var hud: Hud
var clock := 0.0
var running := false
var phase := "select"  # select, prep, action, end, over
var phase_left := 0.0
var round_no := 0
var team_score := [0, 0]  # team 0 = the player's team
var start_side: int = Catalog.Side.ATTACK
var difficulty := 1
var autotest := false
var time_scale := 1.0
var prep_time := PREP_TIME
var action_time := ACTION_TIME
var combatants: Array = []
var player: Player
var team_names := [[], []]
var site := 0
var bombs: Array = []
var target_bomb := 0
var planted := false
var defuser_node: Node3D
var dropped_defuser: Node3D
var fetcher: Combatant
var reinforcements := [0, 0]
var breach_panel: Destructible
var cams: Array = []
var cam_index := 0
var pings: Array = []
var feed: Array = []
var banner := ""
var banner_sub := ""
var last_winner_team := -1
var site_known := false
var stats := {}
var history: Array = []
var _intel_t := 0.0
var _outside := {}
var _beep_t := 0.0
var _wire_noise := {}
var _menu_cam: Camera3D
var _menu_yaw := 0.0
var _bomb_nodes: Array = []


func start(cfg: Dictionary) -> void:
	difficulty = int(cfg.get("difficulty", 1))
	autotest = bool(cfg.get("autotest", false))
	time_scale = float(cfg.get("time_scale", 1.0))
	prep_time = float(cfg.get("prep_time", PREP_TIME))
	action_time = float(cfg.get("action_time", ACTION_TIME))
	start_side = int(cfg.get("side", randi() % 2))
	var names: Array = Catalog.BOT_NAMES.duplicate()
	names.shuffle()
	if autotest:
		team_names = [names.slice(0, 5), names.slice(5, 10)]
	else:
		team_names = [["Vous"] + names.slice(0, 4), names.slice(4, 9)]
	for t in 2:
		for n in team_names[t]:
			stats[n] = {"kills": 0, "deaths": 0, "score": 0, "team": t, "op": ""}
	hud = Hud.new()
	hud.game = self
	add_child(hud)
	next_round()


func team_side(team: int) -> int:
	var s := start_side
	if round_no > 3 and round_no <= 6:
		s = 1 - s
	return s if team == 0 else 1 - s


func player_side() -> int:
	return team_side(0)


# ---------------------------------------------------------------- round flow

func next_round() -> void:
	running = false
	round_no += 1
	_clear_round()
	house = House.new()
	house.name = "House"
	add_child(house)
	house.build()
	house.bake_navigation()
	_build_cams()
	site = randi() % 2
	phase = "select"
	banner = ""
	_menu_camera()
	await get_tree().physics_frame
	await get_tree().physics_frame
	if autotest:
		begin_round({})
	else:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		round_select.emit({"round": round_no, "side": player_side(), "score": team_score})


func begin_round(choice: Dictionary) -> void:
	if _menu_cam:
		_menu_cam.queue_free()
		_menu_cam = null
	var pside := player_side()
	if pside == Catalog.Side.DEFENSE and choice.has("site"):
		site = int(choice.site)
	var s: Dictionary = House.SITES[site]
	bombs = [
		{"letter": "A", "pos": s.a_pos, "room": s.a},
		{"letter": "B", "pos": s.b_pos, "room": s.b},
	]
	target_bomb = randi() % 2
	_spawn_bombs()
	planted = false
	site_known = pside == Catalog.Side.DEFENSE or autotest
	reinforcements = [0, 10]
	clock = 0.0
	var atk_spawn: String = choice.get("spawn", "Rue" if randf() < 0.5 else "Jardin")
	for team in 2:
		var side := team_side(team)
		var ops := _team_ops(side, choice.get("op", "") if team == 0 and not autotest else "")
		for i in TEAM_SIZE:
			var is_player := team == 0 and i == 0 and not autotest
			var op_id: String = ops[i]
			var op: Dictionary = Catalog.OPERATORS[op_id]
			var primary: String = choice.get("primary", op.primaries[0]) if is_player else op.primaries[randi() % op.primaries.size()]
			if not primary in op.primaries:
				primary = op.primaries[0]
			var c: Combatant
			if is_player:
				player = Player.new()
				c = player
			else:
				var b := Bot.new()
				b.skill = clampi(difficulty, 0, 2)
				c = b
			c.name = str(team_names[team][i])
			c.setup(self, side, op_id, primary, team_names[team][i])
			stats[c.display_name].op = op.name
			var spawn := _spawn_point(side, i, atk_spawn if team == 0 else ("Rue" if randf() < 0.5 else "Jardin"))
			c.position = spawn[0]
			var look: Vector3 = spawn[1] - spawn[0]
			c.rotation.y = atan2(-look.x, -look.z)
			if side == Catalog.Side.ATTACK:
				c.gadgets["drone"] = 2
			if op_id == "rempart":
				reinforcements[Catalog.Side.DEFENSE] += 4
			add_child(c)
			c.died.connect(_on_died)
			combatants.append(c)
	_assign_roles()
	var attackers := alive_of(Catalog.Side.ATTACK)
	var carrier: Combatant = player if player and player.side == Catalog.Side.ATTACK else attackers[randi() % attackers.size()]
	carrier.carries_defuser = true
	phase = "prep"
	phase_left = prep_time
	running = true
	Engine.time_scale = time_scale
	if player:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		if player.side == Catalog.Side.ATTACK:
			player.use_gadget_charge("drone")
			player.enter_drone(Gadgets.throw_drone(player))
			notify(-1, "Préparation : repérez l'objectif avec votre drone", Color(0.8, 0.9, 1.0))
		else:
			notify(-1, "Préparation : renforcez les murs et barricadez (%s)" % Assets.key_label("interact"), Color(0.8, 0.9, 1.0))
	Assets.play2d("round_start", -4.0)


func _team_ops(side: int, player_op: String) -> Array:
	var roster: Array = Catalog.roster(side)
	var recruit: String = roster[roster.size() - 1]
	var specials: Array = roster.slice(0, roster.size() - 1)
	specials.shuffle()
	var out: Array = []
	if player_op != "":
		out.append(player_op)
	for op in specials:
		if not op in out:
			out.append(op)
	while out.size() < TEAM_SIZE:
		out.append(recruit)
	return out


func _spawn_point(side: int, i: int, spawn_name: String) -> Array:
	if side == Catalog.Side.ATTACK:
		var sp: Dictionary = House.ATTACK_SPAWNS[spawn_name]
		var p: Vector3 = sp.pos + Vector3((i - 2) * 1.3, 0.05, randf_range(-1.0, 1.0))
		return [p, sp.look]
	var rooms := house.site_rooms(site)
	var room: String = rooms[i % 2]
	var p := house.random_point_in_room(room, 1.0) + Vector3(0, 0.05, 0)
	return [p, house.room_center(room) + Vector3(randf_range(-2, 2), 1.5, randf_range(-2, 2))]


func _assign_roles() -> void:
	var rooms := house.site_rooms(site)
	breach_panel = _choose_breach_panel()
	var bots_atk: Array = []
	var bots_def: Array = []
	for c in combatants:
		if c is Bot:
			if (c as Bot).side == Catalog.Side.ATTACK:
				bots_atk.append(c)
			else:
				bots_def.append(c)
	var breacher_set := false
	bots_atk.sort_custom(func(x, y): return (x as Bot).op_id == "torche" and (y as Bot).op_id != "torche")
	for b in bots_atk:
		var bot := b as Bot
		var spawn_side := "Rue" if bot.global_position.z > 10.0 else "Jardin"
		bot.hold_point = house.nav_point(APPROACH[spawn_side] + Vector3(randf_range(-6, 6), 0, randf_range(-2, 2)))
		bot.push_at = prep_time + randf_range(3.0, 22.0)
		if not breacher_set and breach_panel and (bot.gadget_count("breach") > 0 or bot.gadget_count("lance") > 0):
			bot.role = "breacher"
			bot.push_at = prep_time + 2.0
			breacher_set = true
		elif bot.op_id == "radar":
			bot.role = "sonar"
		else:
			bot.role = "support"
	var roamer_set := false
	for i in bots_def.size():
		var bot := bots_def[i] as Bot
		if not roamer_set and bot.op_id != "rempart" and randf() < 0.6:
			bot.role = "roamer"
			roamer_set = true
		else:
			bot.role = "anchor"
		bot.hold_point = house.random_point_in_room(rooms[i % 2], 1.0)
	# Preparation tasks, shared out between the defending bots.
	if bots_def.is_empty():
		return
	var targets := house.reinforce_targets(site)
	targets.shuffle()
	var k := 0
	for d in targets:
		var bot := bots_def[k % bots_def.size()] as Bot
		bot.tasks.append({"kind": "reinforce", "panel": d, "stand": house.reinforce_stand_point(d, site)})
		k += 1
	for slot in house.barricade_slots:
		if not (slot.rooms[0] in rooms or slot.rooms[1] in rooms):
			continue
		var inside := _slot_inside_point(slot, rooms, 0.7)
		var bot := bots_def[k % bots_def.size()] as Bot
		bot.tasks.append({"kind": "barricade", "slot": slot, "stand": inside})
		k += 1
	for b in bots_def:
		var bot := b as Bot
		for gid in ["tripwire", "wire"]:
			var n := bot.gadget_count(gid)
			var doors: Array = house.barricade_slots.filter(func(s): return not s.window and (s.rooms[0] in rooms or s.rooms[1] in rooms))
			doors.shuffle()
			for slot in doors.slice(0, n):
				var dist := 1.3 if gid == "wire" else 0.75
				var stand := _slot_inside_point(slot, rooms, dist)
				var face: Vector3 = (slot.center as Vector3) - stand
				face.y = 0.0
				bot.tasks.append({"kind": "gadget", "id": gid, "stand": stand, "face": face.normalized()})


func _slot_inside_point(slot: Dictionary, rooms: Array, dist: float) -> Vector3:
	var n: Vector3 = (slot.xf as Transform3D).basis.z
	var c: Vector3 = slot.center
	var y: float = House.FLOOR_Y[slot.floor]
	var a := Vector3(c.x, y, c.z) + n * dist
	var b := Vector3(c.x, y, c.z) - n * dist
	if house.room_at(a + Vector3.UP * 0.5) in rooms:
		return a
	if house.room_at(b + Vector3.UP * 0.5) in rooms:
		return b
	return a if house.is_inside(a + Vector3.UP * 0.5) else b


func _choose_breach_panel() -> Destructible:
	var room: String = attack_bomb().room
	var best: Destructible = null
	var best_score := -1e9
	for w in house.walls:
		var d := w as Destructible
		if not d.reinforceable or not (room in d.rooms):
			continue
		var other: String = d.rooms[1] if d.rooms[0] == room else d.rooms[0]
		if other in site_rooms():
			continue
		var upstairs := d.global_position.y > 2.0
		var outside := not House.ROOMS.has(other)
		if upstairs and outside:
			continue
		var s := randf() + (1.0 if outside else 0.0)
		if s > best_score:
			best_score = s
			best = d
	return best


func _start_action() -> void:
	phase = "action"
	phase_left = action_time
	if player and player.mode == "drone":
		player.leave_special_view()
	for c in combatants:
		if c is Bot and (c as Bot).side == Catalog.Side.DEFENSE and (c as Bot).gadget_count("shield") > 0:
			var bot := c as Bot
			var slot: Dictionary = house.barricade_slot_near(bot.hold_point, 8.0)
			if not slot.is_empty():
				bot.use_toward("shield", slot.center)
	notify(-1, "Assaut !", Color(1.0, 0.85, 0.4))
	Assets.play2d("alarm", -10.0, 1.3)


func _end_round(winner_side: int, reason: String) -> void:
	if phase == "end" or phase == "over":
		return
	running = false
	phase = "end"
	phase_left = END_TIME
	var team := 0 if team_side(0) == winner_side else 1
	team_score[team] += 1
	last_winner_team = team
	if autotest:
		banner = "MANCHE : %s" % ("ATTAQUE" if winner_side == Catalog.Side.ATTACK else "DÉFENSE")
	else:
		banner = "MANCHE GAGNÉE" if team == 0 else "MANCHE PERDUE"
	banner_sub = reason
	for c in combatants:
		var cc := c as Combatant
		var st: Dictionary = stats[cc.display_name]
		st.kills += cc.kills
		st.deaths += cc.deaths
		st.score += cc.score
	history.append({"round": round_no, "winner_side": winner_side, "team": team, "reason": reason, "time": clock})
	print("[Brèche] Manche %d : %s (%s) score %d-%d, %.0f s" % [round_no, "attaque" if winner_side == 0 else "défense", reason, team_score[0], team_score[1], clock])
	if player:
		Assets.play2d("round_win" if team == 0 else "round_lose", -2.0)
		if player.mode == "drone" or player.mode == "cams":
			player.leave_special_view()


func _after_round() -> void:
	if team_score.max() >= ROUNDS_TO_WIN:
		phase = "over"
		Engine.time_scale = 1.0
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		match_over.emit({"score": team_score, "won": team_score[0] > team_score[1], "stats": stats, "history": history})
	else:
		next_round()


func _clear_round() -> void:
	for c in combatants:
		if is_instance_valid(c):
			c.free()
	combatants.clear()
	player = null
	fetcher = null
	for g in get_tree().get_nodes_in_group("gadgets"):
		g.free()
	cams.clear()
	for n in _bomb_nodes:
		if is_instance_valid(n):
			n.free()
	_bomb_nodes.clear()
	for n in [defuser_node, dropped_defuser]:
		if n != null and is_instance_valid(n):
			n.free()
	defuser_node = null
	dropped_defuser = null
	pings.clear()
	_outside.clear()
	_wire_noise.clear()
	if house:
		house.free()
		house = null
	Effects.clear()


func _menu_camera() -> void:
	_menu_cam = Camera3D.new()
	_menu_cam.fov = 60.0
	add_child(_menu_cam)
	_menu_cam.current = true
	_orbit(0.0)


func _orbit(delta: float) -> void:
	_menu_yaw += delta * 0.08
	var center := Vector3(10.0, 2.0, 7.0)
	_menu_cam.global_position = center + Vector3(sin(_menu_yaw) * 30.0, 13.0, cos(_menu_yaw) * 30.0)
	_menu_cam.look_at(center, Vector3.UP)


# ---------------------------------------------------------------- per frame

func _process(delta: float) -> void:
	if _menu_cam:
		_orbit(delta)
	if not running:
		if phase == "end":
			phase_left -= delta
			if phase_left <= 0.0:
				_after_round()
		return
	clock += delta
	phase_left -= delta
	match phase:
		"prep":
			if phase_left <= 0.0:
				_start_action()
		"action":
			if planted:
				_beep_t -= delta
				if _beep_t <= 0.0 and is_instance_valid(defuser_node):
					_beep_t = lerpf(0.35, 1.0, clampf(phase_left / PLANT_TIME, 0.0, 1.0))
					Assets.play3d("plant_beep", defuser_node.global_position, -2.0, 45.0)
				if phase_left <= 0.0:
					_end_round(Catalog.Side.ATTACK, "Le désamorceur a neutralisé la bombe")
					return
			elif phase_left <= 0.0:
				_end_round(Catalog.Side.DEFENSE, "Temps écoulé")
				return
	_check_elimination()
	_update_defuser_drop()
	_intel_t -= delta
	if _intel_t <= 0.0:
		_intel_t = 0.5
		_intel()
	pings = pings.filter(func(p): return float(p.until) > clock)
	feed = feed.filter(func(f): return float(f.until) > clock)


func _check_elimination() -> void:
	if phase != "action" and phase != "prep":
		return
	if alive_of(Catalog.Side.DEFENSE).is_empty():
		_end_round(Catalog.Side.ATTACK, "Défenseurs éliminés")
	elif alive_of(Catalog.Side.ATTACK).is_empty() and not planted:
		_end_round(Catalog.Side.DEFENSE, "Attaquants éliminés")


func _intel() -> void:
	# Defenders who stay outside the building are revealed.
	for c in alive_of(Catalog.Side.DEFENSE):
		var cc := c as Combatant
		if house.is_inside(cc.global_position + Vector3.UP * 0.5):
			_outside[cc] = 0.0
		else:
			_outside[cc] = float(_outside.get(cc, 0.0)) + 0.5
			if float(_outside[cc]) > 4.0:
				spot(cc, 1.0, null)
	if phase != "action":
		_find_objective()
		return
	# Someone on the defending team watches a random working camera.
	var working: Array = cams.filter(func(k): return k.alive)
	if not working.is_empty() and not alive_of(Catalog.Side.DEFENSE).is_empty():
		var k = working[randi() % working.size()]
		var space := get_world_3d().direct_space_state
		for a in alive_of(Catalog.Side.ATTACK):
			var ac := a as Combatant
			var to := ac.chest_position() - (k.cam.global_position as Vector3)
			if to.length() > 22.0 or to.normalized().dot(k.forward()) < 0.55:
				continue
			var q := PhysicsRayQueryParameters3D.create(k.cam.global_position, ac.chest_position(), Assets.SIGHT_MASK)
			if space.intersect_ray(q).is_empty():
				spot(ac, 2.0, null)
	_find_objective()


func _find_objective() -> void:
	if site_known:
		return
	var watchers: Array = []
	for c in alive_of(Catalog.Side.ATTACK):
		if (c as Combatant).side == player_side():
			watchers.append((c as Combatant).global_position)
	if player and is_instance_valid(player.drone) and player.drone.call("is_alive"):
		watchers.append(player.drone.global_position)
	for w in watchers:
		if house.room_at((w as Vector3) + Vector3.UP * 0.3) in site_rooms():
			site_known = true
			notify(player_side(), "Objectif repéré : %s (%s / %s)" % [House.SITES[site].name, bombs[0].room, bombs[1].room], Color(1.0, 0.85, 0.3))
			Assets.play2d("beep", -4.0, 1.2)
			return


func _update_defuser_drop() -> void:
	if dropped_defuser == null or not is_instance_valid(dropped_defuser):
		fetcher = null
		return
	var p := dropped_defuser.global_position
	var best: Combatant = null
	var best_d := 1e9
	for c in alive_of(Catalog.Side.ATTACK):
		var cc := c as Combatant
		var d := cc.global_position.distance_to(p)
		if d < 1.3:
			cc.carries_defuser = true
			dropped_defuser.queue_free()
			dropped_defuser = null
			fetcher = null
			notify(Catalog.Side.ATTACK, "%s a récupéré le désamorceur" % cc.display_name, Color(1.0, 0.8, 0.3))
			return
		if cc is Bot and d < best_d:
			best_d = d
			best = cc
	fetcher = best


# ---------------------------------------------------------------- bombs and defuser

func _spawn_bombs() -> void:
	for b in bombs:
		var n := Node3D.new()
		n.name = "Bombe_" + str(b.letter)
		add_child(n)
		n.global_position = house.nav_point(b.pos)
		var case := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.55, 0.36, 0.38)
		case.mesh = bm
		case.material_override = Assets.flat(Color(0.16, 0.17, 0.16), 0.5, 0.5)
		case.position.y = 0.18
		n.add_child(case)
		var screen := MeshInstance3D.new()
		var sm := BoxMesh.new()
		sm.size = Vector3(0.3, 0.12, 0.02)
		screen.mesh = sm
		screen.material_override = Assets.flat(Color.BLACK, 0.3, 0.0, Color(1.0, 0.2, 0.1) * 2.5)
		screen.position = Vector3(0, 0.26, -0.195)
		n.add_child(screen)
		var label := Label3D.new()
		label.text = str(b.letter)
		label.font_size = 64
		label.pixel_size = 0.004
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.modulate = Color(1.0, 0.85, 0.3)
		label.outline_size = 12
		label.position.y = 0.6
		label.layers = Assets.R_WORLD
		n.add_child(label)
		b["node"] = n
		_bomb_nodes.append(n)


func _defuser_mesh(p: Vector3, dropped: bool) -> Node3D:
	var n := Node3D.new()
	n.name = "Desamorceur"
	add_child(n)
	n.global_position = p
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.32, 0.22, 0.22)
	mi.mesh = bm
	mi.material_override = Assets.flat(Color(0.85, 0.5, 0.1), 0.5, 0.3)
	mi.position.y = 0.11
	n.add_child(mi)
	var light := OmniLight3D.new()
	light.light_color = Color(1.0, 0.3, 0.1) if not dropped else Color(1.0, 0.7, 0.2)
	light.light_energy = 0.8
	light.omni_range = 2.5
	light.position.y = 0.35
	n.add_child(light)
	return n


func attack_bomb() -> Dictionary:
	return bombs[target_bomb]


func site_rooms() -> Array:
	return house.site_rooms(site)


func bomb_near(pos: Vector3, r: float) -> Dictionary:
	for b in bombs:
		var bp: Vector3 = (b.node as Node3D).global_position if b.has("node") else b.pos
		if Vector2(bp.x - pos.x, bp.z - pos.z).length() < r and absf(bp.y - pos.y) < 1.3:
			return b
	return {}


func plant(c: Combatant, bomb: Dictionary) -> void:
	if planted or phase != "action" or not c.carries_defuser:
		return
	planted = true
	c.carries_defuser = false
	c.score += 100
	phase_left = PLANT_TIME
	defuser_node = _defuser_mesh(c.global_position + c.forward() * 0.4, false)
	site_known = true
	notify(-1, "Désamorceur posé sur la bombe %s !" % bomb.letter, Color(1.0, 0.55, 0.2))
	Assets.play2d("plant_beep", 0.0, 1.3)


func disable(c: Combatant) -> void:
	if not planted:
		return
	planted = false
	c.score += 100
	if is_instance_valid(defuser_node):
		defuser_node.queue_free()
	_end_round(Catalog.Side.DEFENSE, "Désamorceur désactivé")


# ---------------------------------------------------------------- deaths and information

func _on_died(victim: Combatant, killer: Combatant, headshot: bool) -> void:
	var weapon_name := ""
	if killer and killer != victim:
		weapon_name = str(killer.weapon().data.name)
	var text := "%s  [%s%s]  %s" % [killer.display_name if killer else "?", weapon_name if weapon_name != "" else "explosion", " • tête" if headshot else "", victim.display_name]
	if killer == victim or killer == null:
		text = "%s s'est éliminé" % victim.display_name
	var col := Color(0.55, 0.75, 1.0) if killer and killer.side == player_side() else Color(1.0, 0.5, 0.45)
	feed.append({"text": text, "color": col, "until": clock + 7.0, "kill": true})
	print("[Brèche] ", text)
	if victim.carries_defuser:
		victim.carries_defuser = false
		dropped_defuser = _defuser_mesh(victim.global_position, true)
		notify(Catalog.Side.ATTACK, "Désamorceur lâché !", Color(1.0, 0.8, 0.3))
	if killer == player and victim != player and hud:
		hud.kill_confirm(headshot)


func make_noise(pos: Vector3, radius: float, source: Combatant) -> void:
	for c in combatants:
		if c is Bot and (c as Bot).alive and (source == null or (c as Bot).side != source.side):
			if (c as Bot).global_position.distance_to(pos) < radius:
				(c as Bot).hear(pos)


func spot(c: Combatant, seconds: float, _by: Combatant) -> void:
	if c and c.alive:
		c.reveal(seconds)


func known_enemies(side: int) -> Array:
	return alive_of(1 - side).filter(func(c): return (c as Combatant).is_revealed())


func add_ping(pos: Vector3, side: int) -> void:
	pings.append({"pos": pos, "side": side, "until": clock + 6.0})
	if side == player_side():
		Assets.play2d("beep", -8.0, 1.4)


## A message for one side (-1: everyone) in the HUD feed.
func notify(side: int, text: String, color := Color.WHITE) -> void:
	if side != -1 and side != player_side() and not autotest:
		return
	feed.append({"text": text, "color": color, "until": clock + 5.0, "kill": false})


func is_in_wire(c: Combatant) -> bool:
	if c.side != Catalog.Side.ATTACK:
		return false
	for w in get_tree().get_nodes_in_group("wires"):
		if w.contains(c.global_position):
			if clock - float(_wire_noise.get(c, -10.0)) > 0.6:
				_wire_noise[c] = clock
				Assets.play3d("wire", c.global_position, -4.0, 25.0)
				make_noise(c.global_position, 16.0, c)
			return true
	return false


func alive_of(side: int) -> Array:
	return combatants.filter(func(c): return (c as Combatant).alive and (c as Combatant).side == side)


func suit_color(side: int) -> Color:
	return ATTACK_SUIT if side == Catalog.Side.ATTACK else DEFENSE_SUIT


func player_hit_marker(head: bool) -> void:
	if hud:
		hud.hitmarker(head)


func view_changed(_p: Player) -> void:
	pass


# ---------------------------------------------------------------- security cameras

func _build_cams() -> void:
	cams.clear()
	for data in House.CAMERAS:
		var model := house.geo.find_child("CamModel_" + str(data.name), false, false) as Node3D
		var k := Gadgets.SecurityCam.new()
		add_child(k)
		k.setup(self, data, model)
		cams.append(k)
	cam_index = 0


func cams_enter() -> void:
	if not _select_cam(0):
		if player:
			player.say("Toutes les caméras sont détruites.")
			player.leave_special_view()


func _select_cam(step: int) -> bool:
	if cams.is_empty():
		return false
	for i in cams.size():
		var idx := posmod(cam_index + step + i * (1 if step >= 0 else -1), cams.size())
		if cams[idx].alive:
			cam_index = idx
			cams[idx].cam.current = true
			return true
	return false


func cams_cycle(dir: int) -> void:
	if _select_cam(dir):
		Assets.play2d("camera_switch", -8.0)
	elif player:
		player.leave_special_view()


func cams_look(rel: Vector2) -> void:
	if not cams.is_empty() and cams[cam_index].alive:
		cams[cam_index].look(rel)


func cams_ping(by: Combatant) -> void:
	if cams.is_empty() or not cams[cam_index].alive:
		return
	var k = cams[cam_index]
	var from: Vector3 = k.cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from + (k.forward() as Vector3) * 60.0, Assets.BULLET_MASK, [k.get_rid()])
	q.collide_with_areas = true
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if hit.is_empty():
		return
	var col: Object = hit.collider
	if col is Area3D and (col as Area3D).has_meta("owner"):
		var c := (col as Area3D).get_meta("owner") as Combatant
		if c.side != by.side:
			spot(c, 5.0, by)
			if by is Player:
				(by as Player).say("Ennemi repéré : %s" % c.display_name)
			return
	add_ping(hit.position, by.side)


func on_cam_destroyed(k: Node) -> void:
	notify(Catalog.Side.DEFENSE, "Caméra détruite : %s" % k.cam_name, Color(0.8, 0.8, 0.8))
	if player and player.mode == "cams" and cams[cam_index] == k:
		cams_cycle(1)


func _unhandled_input(event: InputEvent) -> void:
	if running and phase == "prep" and event.is_action_pressed("fast_forward") and phase_left > 3.0:
		phase_left = 3.0
		notify(-1, "Préparation écourtée", Color(0.8, 0.9, 1.0))
