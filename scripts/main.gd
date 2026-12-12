extends Node3D
## Entry point: main menu, quick match setup, operator selection each round, pause, options, results.

const ACCENT := Color(0.98, 0.6, 0.16)

var match_node: Match
var ui: CanvasLayer
var _screen: Control
var _theme: Theme
var _menu_house: House
var _menu_cam: Camera3D
var _menu_t := 0.0
var _gun_icons := {}  # weapon id -> side view texture (rendered once)
var _icon_root: Node
var _cfg := {"side": -1, "difficulty": 1}
var _choice := {}
var _last_op := {}
var _last_info := {}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	ui = CanvasLayer.new()
	ui.layer = 10
	add_child(ui)
	_theme = _make_theme()
	show_main()


func _process(delta: float) -> void:
	if _menu_cam:
		_menu_t += delta * 0.06
		var center := Vector3(10.0, 2.0, 7.0)
		_menu_cam.global_position = center + Vector3(sin(_menu_t) * 27.0, 9.0, cos(_menu_t) * 27.0)
		_menu_cam.look_at(center + Vector3(0, 1.5, 0), Vector3.UP)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") and match_node and _screen == null and match_node.phase in ["prep", "action", "end"]:
		get_viewport().set_input_as_handled()
		_pause()


# ---------------------------------------------------------------- theme and helpers

func _make_theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 18
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.07, 0.08, 0.1, 0.88)
	normal.border_color = Color(1, 1, 1, 0.14)
	normal.set_border_width_all(1)
	normal.set_content_margin_all(10)
	normal.content_margin_left = 18
	normal.content_margin_right = 18
	var hover := normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(0.16, 0.17, 0.2, 0.95)
	hover.border_color = ACCENT
	var pressed := normal.duplicate() as StyleBoxFlat
	pressed.bg_color = ACCENT
	pressed.border_color = ACCENT
	t.set_stylebox("normal", "Button", normal)
	t.set_stylebox("hover", "Button", hover)
	t.set_stylebox("pressed", "Button", pressed)
	t.set_stylebox("hover_pressed", "Button", pressed)
	t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	t.set_color("font_pressed_color", "Button", Color.BLACK)
	t.set_color("font_hover_pressed_color", "Button", Color.BLACK)
	var panel := StyleBoxFlat.new()
	panel.bg_color = Color(0.04, 0.05, 0.07, 0.86)
	panel.set_content_margin_all(22)
	panel.border_color = Color(1, 1, 1, 0.08)
	panel.set_border_width_all(1)
	t.set_stylebox("panel", "PanelContainer", panel)
	return t


func _new_screen() -> Control:
	_clear_screen()
	_screen = Control.new()
	_screen.set_anchors_preset(Control.PRESET_FULL_RECT)
	_screen.theme = _theme
	ui.add_child(_screen)
	return _screen


func _clear_screen() -> void:
	if _screen:
		_screen.queue_free()
		_screen = null


func _label(text: String, size := 18, col := Color.WHITE, wrap := true) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


func _button(text: String, cb: Callable, size := 18) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", size)
	b.pressed.connect(func():
		Assets.play2d("ui_click", -6.0)
		cb.call())
	return b


## Row of toggle buttons; `cb` gets the chosen value.
func _choices(options: Array, current: Variant, cb: Callable) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	var group := ButtonGroup.new()
	for o in options:
		var b := Button.new()
		b.text = str(o[0])
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = o[1] == current
		var value: Variant = o[1]
		b.pressed.connect(func():
			Assets.play2d("ui_click", -8.0)
			cb.call(value))
		row.add_child(b)
	return row


func _panel_at(parent: Control, rect: Rect2) -> VBoxContainer:
	var pc := PanelContainer.new()
	pc.position = rect.position
	pc.size = rect.size
	parent.add_child(pc)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	pc.add_child(v)
	return v


func _space(parent: Control, h: float) -> void:
	var c := Control.new()
	c.custom_minimum_size = Vector2(0, h)
	parent.add_child(c)


# ---------------------------------------------------------------- main menu

func _menu_background() -> void:
	if _menu_house:
		return
	_menu_house = House.new()
	add_child(_menu_house)
	_menu_house.build()
	_menu_cam = Camera3D.new()
	_menu_cam.fov = 55.0
	add_child(_menu_cam)
	_menu_cam.current = true


func _free_menu_background() -> void:
	if _menu_house:
		_menu_house.queue_free()
		_menu_house = null
	if _menu_cam:
		_menu_cam.queue_free()
		_menu_cam = null


func show_main() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_menu_background()
	var s := _new_screen()
	var v := _panel_at(s, Rect2(70, 80, 520, 740))
	v.add_child(_label("BRÈCHE", 84, ACCENT))
	v.add_child(_label("Assaut tactique en 5 contre 5 · solo contre des bots", 17, Color(1, 1, 1, 0.75)))
	_space(v, 14)
	v.add_child(_label("PARTIE RAPIDE", 15, Color(1, 1, 1, 0.55)))
	v.add_child(_label("Camp de départ", 16))
	v.add_child(_choices([["Attaque", 0], ["Défense", 1], ["Au hasard", -1]], _cfg.side, func(x): _cfg.side = x))
	v.add_child(_label("Difficulté des bots", 16))
	v.add_child(_choices([["Recrue", 0], ["Normal", 1], ["Vétéran", 2]], _cfg.difficulty, func(x): _cfg.difficulty = x))
	v.add_child(_label("Première équipe à 4 manches. Changement de camp après la 3e.", 14, Color(1, 1, 1, 0.6)))
	_space(v, 6)
	v.add_child(_button("LANCER LA PARTIE", start_match, 24))
	_space(v, 6)
	v.add_child(_button("Options", func(): show_options(show_main)))
	v.add_child(_button("Commandes", func(): show_controls(show_main)))
	v.add_child(_button("Crédits", func(): show_credits(show_main)))
	v.add_child(_button("Quitter", func(): get_tree().quit()))


func show_options(back: Callable) -> void:
	var s := _new_screen()
	var v := _panel_at(s, Rect2(70, 80, 560, 520))
	v.add_child(_label("OPTIONS", 40, ACCENT))
	_slider(v, "Sensibilité de la souris", "sensitivity", 0.03, 0.4, 0.01)
	_slider(v, "Champ de vision", "fov", 70.0, 110.0, 1.0)
	_slider(v, "Volume", "volume", 0.0, 1.0, 0.05)
	v.add_child(_label("Qualité graphique", 16))
	v.add_child(_choices([["Basse", 0], ["Moyenne", 1], ["Haute", 2], ["Ultra", 3]], int(Assets.settings.quality), func(x):
		Assets.settings.quality = x
		Assets.apply_graphics()))
	_space(v, 10)
	v.add_child(_button("Retour", func():
		Assets.save_settings()
		back.call()))


func _slider(parent: Control, title: String, key: String, lo: float, hi: float, step: float) -> void:
	var lab := _label("%s : %s" % [title, _fmt(Assets.settings[key])], 16)
	parent.add_child(lab)
	var sl := HSlider.new()
	sl.min_value = lo
	sl.max_value = hi
	sl.step = step
	sl.value = float(Assets.settings[key])
	sl.custom_minimum_size = Vector2(480, 24)
	sl.value_changed.connect(func(x: float):
		Assets.settings[key] = x
		lab.text = "%s : %s" % [title, _fmt(x)]
		if key == "volume":
			Assets.apply_volume()
		if match_node and match_node.player and key == "fov":
			match_node.player.cam.fov = x)
	parent.add_child(sl)


func _fmt(x: Variant) -> String:
	var f := float(x)
	return str(int(f)) if f >= 10.0 else "%.2f" % f


func show_controls(back: Callable) -> void:
	var s := _new_screen()
	var v := _panel_at(s, Rect2(70, 60, 760, 790))
	v.add_child(_label("COMMANDES", 40, ACCENT))
	var rows := [
		["move_forward", "Avancer"], ["move_back", "Reculer"], ["move_left", "Gauche"], ["move_right", "Droite"],
		["sprint", "Sprint"], ["crouch", "S'accroupir"], ["vault", "Escalader / corde / fenêtre / saut du drone"],
		["lean_left", "Se pencher à gauche"], ["lean_right", "Se pencher à droite"], ["reload", "Recharger"],
		["interact", "Ouvrir / fermer une porte ; maintenir : renforcer, barricader, poser / désactiver"],
		["melee", "Coup de crosse (casse les barricades)"], ["primary", "Arme principale"], ["secondary", "Arme secondaire"],
		["gadget_unique", "Gadget d'opérateur"], ["gadget_extra", "Gadget secondaire"],
		["drone", "Drone (attaque) / caméras (défense)"], ["ping", "Marquer"], ["scoreboard", "Tableau des scores"],
		["fast_forward", "Passer la préparation"], ["pause", "Pause"],
	]
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 24)
	grid.add_theme_constant_override("v_separation", 4)
	for r in rows:
		grid.add_child(_label(Assets.key_label(r[0]), 16, ACCENT))
		grid.add_child(_label(r[1], 16))
	grid.add_child(_label("Clic gauche", 16, ACCENT))
	grid.add_child(_label("Tirer", 16))
	grid.add_child(_label("Clic droit", 16, ACCENT))
	grid.add_child(_label("Viser", 16))
	v.add_child(grid)
	v.add_child(_label("Les touches suivent la position du clavier : sur AZERTY, avancer est sur Z.", 14, Color(1, 1, 1, 0.6)))
	v.add_child(_button("Retour", back))


func show_credits(back: Callable) -> void:
	var s := _new_screen()
	var v := _panel_at(s, Rect2(70, 80, 700, 520))
	v.add_child(_label("CRÉDITS", 40, ACCENT))
	v.add_child(_label("Brèche : jeu original, fait avec Godot 4.", 17))
	v.add_child(_label("Modèles 3D, textures et ciel : Poly Haven (CC0).", 17))
	v.add_child(_label("Opérateurs, animations, armes, bras, gadgets, effets et décor : modélisés dans Blender par les scripts du projet (tools/blender/).", 17))
	v.add_child(_label("Sons : générés par le projet (tools/gen_sounds.py).", 17))
	_space(v, 10)
	v.add_child(_button("Retour", back))


# ---------------------------------------------------------------- match

func start_match() -> void:
	_free_menu_background()
	_clear_screen()
	match_node = Match.new()
	match_node.name = "Match"
	add_child(match_node)
	match_node.process_mode = Node.PROCESS_MODE_PAUSABLE
	match_node.round_select.connect(_on_round_select)
	match_node.match_over.connect(_on_match_over)
	var side: int = _cfg.side if int(_cfg.side) >= 0 else randi() % 2
	match_node.start({"side": side, "difficulty": _cfg.difficulty})


func _on_round_select(info: Dictionary) -> void:
	_last_info = info
	var side: int = info.side
	var roster: Array = Catalog.roster(side)
	var op_id: String = _last_op.get(side, roster[0])
	_choice = {"op": op_id, "primary": Catalog.OPERATORS[op_id].primaries[0], "spawn": _choice.get("spawn", "Rue"), "site": _choice.get("site", 0)}
	_show_select()


func _show_select() -> void:
	var info := _last_info
	var side: int = info.side
	var s := _new_screen()
	var top := _panel_at(s, Rect2(40, 24, 1520, 70))
	var head := HBoxContainer.new()
	head.add_child(_label("MANCHE %d  ·  VOUS ÊTES EN %s" % [info.round, "ATTAQUE" if side == Catalog.Side.ATTACK else "DÉFENSE"], 26, ACCENT, false))
	var sc := _label("      Score : %d - %d" % [info.score[0], info.score[1]], 22, Color.WHITE, false)
	head.add_child(sc)
	top.add_child(head)
	# Operators.
	var left := _panel_at(s, Rect2(40, 120, 330, 640))
	left.add_child(_label("OPÉRATEURS", 15, Color(1, 1, 1, 0.55)))
	var group := ButtonGroup.new()
	for id in Catalog.roster(side):
		var op: Dictionary = Catalog.OPERATORS[id]
		var b := Button.new()
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = id == _choice.op
		b.text = "%s\n%s" % [op.name, Catalog.GADGETS[op.unique].name]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 74)
		var op_id: String = id
		b.pressed.connect(func():
			Assets.play2d("ui_click", -8.0)
			_choice.op = op_id
			_choice.primary = Catalog.OPERATORS[op_id].primaries[0]
			_show_select())
		left.add_child(b)
	# Details.
	var op: Dictionary = Catalog.OPERATORS[_choice.op]
	if not _choice.primary in op.primaries:
		_choice.primary = op.primaries[0]
	var mid := _panel_at(s, Rect2(400, 120, 720, 640))
	mid.add_child(_label(op.name, 44, op.color))
	mid.add_child(_label(op.bio, 17, Color(1, 1, 1, 0.85)))
	mid.add_child(_label("Armure  %s      Vitesse  %s      Points de vie  %d" % [_bars(op.armor), _bars(op.speed), Catalog.health_for(op.armor)], 17))
	_space(mid, 4)
	mid.add_child(_label("GADGETS", 15, Color(1, 1, 1, 0.55)))
	for pair in [[op.unique, op.unique_count], [op.extra, op.extra_count]]:
		var g: Dictionary = Catalog.GADGETS[pair[0]]
		mid.add_child(_label("%s ×%d : %s" % [g.name, pair[1], g.hint], 16))
	if side == Catalog.Side.ATTACK:
		mid.add_child(_label("Drone ×2 : explorez et marquez les ennemis (touche %s)." % Assets.key_label("drone"), 16))
	else:
		mid.add_child(_label("Caméras de sécurité (touche %s), renforts muraux et 2 barricades." % Assets.key_label("drone"), 16))
	_space(mid, 4)
	mid.add_child(_label("ARME PRINCIPALE", 15, Color(1, 1, 1, 0.55)))
	var opts: Array = []
	for wid in op.primaries:
		opts.append([Catalog.WEAPONS[wid].name, wid])
	var weapons := _choices(opts, _choice.primary, func(x):
		_choice.primary = x
		_show_select())
	for i in weapons.get_child_count():
		var wb := weapons.get_child(i) as Button
		wb.icon = _gun_icon(op.primaries[i])
		wb.expand_icon = true
		wb.vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP
		wb.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		wb.custom_minimum_size = Vector2(220, 112)
	mid.add_child(weapons)
	var w: Dictionary = Catalog.WEAPONS[_choice.primary]
	mid.add_child(_label("Dégâts %d  ·  Cadence %d coups/min  ·  Chargeur %d  ·  %s" % [w.damage * (w.pellets if w.pellets > 1 else 1), w.rpm, w.mag, "automatique" if w.auto else "coup par coup"], 15, Color(1, 1, 1, 0.75)))
	var sec := HBoxContainer.new()
	sec.add_theme_constant_override("separation", 10)
	var pic := TextureRect.new()
	pic.texture = _gun_icon(op.secondaries[0])
	pic.expand_mode = TextureRect.EXPAND_FIT_WIDTH_PROPORTIONAL
	pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	pic.custom_minimum_size = Vector2(0, 50)
	sec.add_child(pic)
	sec.add_child(_label("Arme secondaire : %s" % Catalog.WEAPONS[op.secondaries[0]].name, 15, Color(1, 1, 1, 0.75), false))
	mid.add_child(sec)
	# Spawn or site.
	var right := _panel_at(s, Rect2(1150, 120, 410, 640))
	if side == Catalog.Side.ATTACK:
		right.add_child(_label("POINT D'APPARITION", 15, Color(1, 1, 1, 0.55)))
		right.add_child(_choices([["Rue", "Rue"], ["Jardin", "Jardin"]], _choice.spawn, func(x): _choice.spawn = x))
		right.add_child(_label("L'objectif est inconnu : pendant la préparation, cherchez les bombes avec votre drone.", 16))
		right.add_child(_label("Vous portez le désamorceur : posez-le sur une bombe (maintenir %s) et tenez 45 s." % Assets.key_label("interact"), 16))
	else:
		right.add_child(_label("SITE À DÉFENDRE", 15, Color(1, 1, 1, 0.55)))
		var sites: Array = []
		for i in House.SITES.size():
			sites.append(["%s\n%s / %s" % [House.SITES[i].name, House.SITES[i].a, House.SITES[i].b], i])
		var row := _choices(sites, _choice.site, func(x): _choice.site = x)
		right.add_child(row)
		right.add_child(_label("Renforcez les murs des deux salles et barricadez portes et fenêtres pendant les 45 s de préparation.", 16))
		right.add_child(_label("Si le désamorceur est posé, désactivez-le (maintenir %s)." % Assets.key_label("interact"), 16))
	_space(right, 20)
	right.add_child(_button("PRÊT", _ready_round, 26))
	right.add_child(_button("Abandonner la partie", _quit_match))


func _bars(n: int) -> String:
	return "%d/3" % n


## Side view of a weapon model, rendered once in its own small world and kept for later screens.
func _gun_icon(weapon_id: String) -> Texture2D:
	if _gun_icons.has(weapon_id):
		return _gun_icons[weapon_id]
	if _icon_root == null:
		_icon_root = Node.new()
		_icon_root.name = "GunIcons"
		add_child(_icon_root)
	var vp := SubViewport.new()
	vp.size = Vector2i(384, 144)
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	_icon_root.add_child(vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.75, 0.78, 0.82)
	env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-35, 60, 0)  # from above, on the camera side
	sun.light_energy = 1.6
	vp.add_child(sun)
	var gun := Assets.gun(weapon_id)
	vp.add_child(gun)
	# Fit an orthographic camera on the model's bounds, looking at its right side (barrel to the right).
	var box := AABB()
	var first := true
	for n in gun.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		var b := mi.global_transform * mi.get_aabb()
		box = b if first else box.merge(b)
		first = false
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	# Texture as wide as the model needs (a pistol gets a narrower one than a rifle).
	var aspect := clampf(box.size.z / maxf(box.size.y, 0.01), 1.2, 2.67)
	vp.size = Vector2i(roundi(144 * aspect), 144)
	cam.size = maxf(box.size.y, box.size.z / aspect) * 1.12
	vp.add_child(cam)
	var center := box.get_center()
	cam.look_at_from_position(center + Vector3(box.size.x + 1.0, 0, 0), center, Vector3.UP)
	cam.near = 0.05
	cam.far = box.size.x + 3.0
	cam.current = true
	var tex: Texture2D = vp.get_texture()
	_gun_icons[weapon_id] = tex
	return tex


func _ready_round() -> void:
	_last_op[_last_info.side] = _choice.op
	_clear_screen()
	match_node.begin_round(_choice)


func _pause() -> void:
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_show_pause()


func _show_pause() -> void:
	var s := _new_screen()
	var shade := ColorRect.new()
	shade.color = Color(0, 0, 0, 0.45)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	s.add_child(shade)
	var v := _panel_at(s, Rect2(600, 250, 400, 400))
	v.add_child(_label("PAUSE", 40, ACCENT))
	v.add_child(_button("Reprendre", _resume))
	v.add_child(_button("Options", func(): show_options(_show_pause)))
	v.add_child(_button("Commandes", func(): show_controls(_show_pause)))
	v.add_child(_button("Abandonner la partie", _quit_match))


func _resume() -> void:
	_clear_screen()
	get_tree().paused = false
	Assets.save_settings()
	if match_node and match_node.player:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _quit_match() -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0
	if match_node:
		match_node.queue_free()
		match_node = null
	show_main()


func _on_match_over(result: Dictionary) -> void:
	var won: bool = result.won
	var s := _new_screen()
	var v := _panel_at(s, Rect2(400, 90, 800, 720))
	v.add_child(_label("VICTOIRE" if won else "DÉFAITE", 64, Color(0.45, 0.72, 1.0) if won else Color(1.0, 0.36, 0.3)))
	v.add_child(_label("Score final : %d - %d" % [result.score[0], result.score[1]], 24))
	var grid := GridContainer.new()
	grid.columns = 5
	grid.add_theme_constant_override("h_separation", 30)
	for h in ["Joueur", "Opérateur", "Élim.", "Morts", "Score"]:
		grid.add_child(_label(h, 15, Color(1, 1, 1, 0.55)))
	var names: Array = result.stats.keys()
	names.sort_custom(func(a, b): return [result.stats[a].team, -int(result.stats[a].score)] < [result.stats[b].team, -int(result.stats[b].score)])
	for n in names:
		var st: Dictionary = result.stats[n]
		var col := Color(0.45, 0.72, 1.0) if int(st.team) == 0 else Color(1.0, 0.45, 0.4)
		for cell in [n, st.op, st.kills, st.deaths, st.score]:
			grid.add_child(_label(str(cell), 16, col))
	v.add_child(grid)
	_space(v, 10)
	v.add_child(_button("Rejouer", func():
		_quit_match()
		start_match()))
	v.add_child(_button("Menu principal", _quit_match))
