class_name Hud
extends CanvasLayer
## In-game interface: timer and score, health, ammo, gadgets, crosshair, prompts, killfeed,
## markers (spotted enemies, allies, pings, objectives), drone and camera overlays, scoreboard.

const ALLY := Color(0.45, 0.72, 1.0)
const ENEMY := Color(1.0, 0.36, 0.3)
const GOLD := Color(1.0, 0.82, 0.32)

var game: Match
var _canvas: Control
var _font: Font
var _hit := 0.0
var _hit_head := false
var _kill_t := 0.0
var _kill_head := false
var _lens: ShaderMaterial


func _ready() -> void:
	layer = 5
	_font = ThemeDB.fallback_font
	_canvas = Control.new()
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_draw_hud)
	add_child(_canvas)
	# The lens (vignette, grain) sits over the 3D view and the first-person arms, under the HUD.
	var lens_layer := CanvasLayer.new()
	lens_layer.layer = 0
	add_child(lens_layer)
	var lens := ColorRect.new()
	lens.set_anchors_preset(Control.PRESET_FULL_RECT)
	lens.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lens = ShaderMaterial.new()
	_lens.shader = preload("res://scripts/ui/lens.gdshader")
	lens.material = _lens
	lens_layer.add_child(lens)


func hitmarker(head: bool) -> void:
	_hit = 1.0
	_hit_head = head
	Assets.play2d("hitmarker", -8.0, 1.25 if head else 1.0)


func kill_confirm(head: bool) -> void:
	_kill_t = 2.2
	_kill_head = head


func _process(delta: float) -> void:
	_hit = maxf(_hit - delta * 4.0, 0.0)
	_kill_t = maxf(_kill_t - delta, 0.0)
	var p: Player = game.player if game else null
	_lens.set_shader_parameter("aim", p.ads if p and p.mode == "body" and not p.scoped() else 0.0)
	_canvas.queue_redraw()


# ---------------------------------------------------------------- drawing helpers

func _text(pos: Vector2, s: String, size: int, col: Color, align := HORIZONTAL_ALIGNMENT_LEFT, width := -1.0) -> void:
	_canvas.draw_string(_font, pos + Vector2(1.5, 1.5), s, align, width, size, Color(0, 0, 0, 0.75 * col.a))
	_canvas.draw_string(_font, pos, s, align, width, size, col)


func _center_text(x: float, y: float, s: String, size: int, col: Color) -> void:
	_text(Vector2(x - 600.0, y), s, size, col, HORIZONTAL_ALIGNMENT_CENTER, 1200.0)


func _right_text(x: float, y: float, s: String, size: int, col: Color) -> void:
	_text(Vector2(x - 900.0, y), s, size, col, HORIZONTAL_ALIGNMENT_RIGHT, 900.0)


func _panel(r: Rect2, alpha := 0.45) -> void:
	_canvas.draw_rect(r, Color(0.04, 0.05, 0.07, alpha))


func _clock(t: float) -> String:
	var s := maxi(ceili(t), 0)
	return "%d:%02d" % [s / 60, s % 60]


# ---------------------------------------------------------------- main

func _draw_hud() -> void:
	if game == null or game.phase == "select" or game.phase == "over":
		return
	var vp := _canvas.size
	var p := game.player
	_draw_markers(vp)
	if p:
		match p.mode:
			"body":
				_draw_body(vp, p)
			"drone":
				_draw_drone(vp, p)
			"cams":
				_draw_cams(vp, p)
			"dead":
				_draw_dead(vp, p)
		if p.mode != "dead":
			_draw_status(vp, p)
			_draw_compass(vp, p)
		if p.message != "" and game.clock < p.message_until:
			_center_text(vp.x * 0.5, vp.y * 0.68, p.message, 22, Color(1, 1, 1, 0.95))
		if p.damage_flash > 0.0:
			_draw_damage(vp, p)
		if p.suppression > 0.02 and p.mode == "body":
			_draw_suppression(vp, p.suppression)
	_draw_top(vp)
	_draw_feed(vp)
	if game.phase == "end":
		_draw_banner(vp)
	if Input.is_action_pressed("scoreboard") or game.phase == "end":
		_draw_scoreboard(vp)


func _draw_top(vp: Vector2) -> void:
	var cx := vp.x * 0.5
	_panel(Rect2(cx - 190, 8, 380, 74))
	var t := game.phase_left
	var timer_col := Color.WHITE
	var phase_label := "PRÉPARATION" if game.phase == "prep" else "ACTION"
	if game.planted:
		timer_col = ENEMY
		phase_label = "DÉSAMORCEUR POSÉ"
	elif game.phase == "end":
		phase_label = "FIN DE MANCHE"
		t = 0.0
	_center_text(cx, 50, _clock(t), 34, timer_col)
	_center_text(cx, 74, "%s · Manche %d" % [phase_label, game.round_no], 14, Color(1, 1, 1, 0.75))
	var my_side := game.player_side()
	_text(Vector2(cx - 180, 48), str(game.team_score[0]), 34, ALLY)
	_right_text(cx + 180, 48, str(game.team_score[1]), 34, ENEMY)
	_text(Vector2(cx - 180, 72), "ATTAQUE" if my_side == Catalog.Side.ATTACK else "DÉFENSE", 13, ALLY)
	_right_text(cx + 180, 72, "DÉFENSE" if my_side == Catalog.Side.ATTACK else "ATTAQUE", 13, ENEMY)
	# Alive markers for both teams.
	for team in 2:
		var side := game.team_side(team)
		var members: Array = game.combatants.filter(func(c): return (c as Combatant).side == side)
		for i in members.size():
			var c := members[i] as Combatant
			var col := (ALLY if team == 0 else ENEMY)
			if not c.alive:
				col = Color(0.3, 0.3, 0.3, 0.8)
			var x := cx - 230 - i * 22 if team == 0 else cx + 214 + i * 22
			_canvas.draw_rect(Rect2(x, 20, 16, 24), col)
			if c.carries_defuser and team == 0:
				_canvas.draw_rect(Rect2(x, 46, 16, 4), GOLD)
	# Objective and phase hints.
	var line := ""
	if my_side == Catalog.Side.ATTACK:
		line = "Objectif : %s" % (House.SITES[game.site].name + " (%s / %s)" % [game.bombs[0].room, game.bombs[1].room] if game.site_known else "inconnu, repérez-le avec vos drones")
	else:
		line = "Défendez : %s (%s / %s)" % [House.SITES[game.site].name, game.bombs[0].room, game.bombs[1].room]
	if game.phase == "prep" and my_side == Catalog.Side.DEFENSE:
		line += "   ·   Renforts : %d" % game.reinforcements[Catalog.Side.DEFENSE]
	if game.phase == "prep":
		line += "   ·   [%s] passer la préparation" % Assets.key_label("fast_forward")
	_center_text(cx, 104, line, 15, Color(1, 1, 1, 0.85))


func _draw_compass(vp: Vector2, p: Player) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null or game.house == null:
		return
	var forward := -cam.global_basis.z
	var heading := wrapf(rad_to_deg(atan2(forward.x, -forward.z)), 0.0, 360.0)
	var center := vp.x * 0.5
	var y := 126.0
	var directions := ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
	_panel(Rect2(center - 133, y - 16, 266, 44))
	for tick in range(floori(heading / 15.0) - 4, floori(heading / 15.0) + 6):
		var offset := (tick * 15.0 - heading) * 2.0
		if absf(offset) > 120.0:
			continue
		var x := center + offset
		if posmod(tick, 3) == 0:
			_center_text(x, y, directions[posmod(roundi(tick / 3.0), 8)], 13, Color.WHITE)
		else:
			_canvas.draw_line(Vector2(x, y - 6), Vector2(x, y - 2), Color.WHITE)
	_canvas.draw_line(Vector2(center, y + 1), Vector2(center, y + 6), GOLD, 2.0)
	var location := game.house.room_at(p.global_position if p.mode == "body" else cam.global_position)
	_center_text(center, y + 23, "%03d° · %s" % [roundi(heading) % 360, location], 14, GOLD)


func _draw_status(vp: Vector2, p: Player) -> void:
	# Operator and health, bottom left (the bottom centre stays free).
	var x := 28.0
	var y := vp.y - 40.0
	_panel(Rect2(x - 12, y - 78, 330, 100))
	var op_col: Color = p.op.color
	_canvas.draw_rect(Rect2(x - 12, y - 78, 5, 100), op_col)
	_text(Vector2(x, y - 52), "%s  ·  %s" % [p.op.name, "ATTAQUE" if p.side == Catalog.Side.ATTACK else "DÉFENSE"], 16, op_col)
	var ratio := clampf(p.health / p.max_health, 0.0, 1.0)
	_canvas.draw_rect(Rect2(x, y - 30, 250, 14), Color(0.15, 0.15, 0.15, 0.85))
	_canvas.draw_rect(Rect2(x, y - 30, 250 * ratio, 14), Color(0.95, 0.95, 0.95) if ratio > 0.35 else ENEMY)
	_text(Vector2(x + 262, y - 15), str(ceili(p.health)), 22, Color.WHITE)
	var wounds := PackedStringArray()
	if p.leg_wound:
		wounds.append("jambe")
	if p.arm_wound:
		wounds.append("bras")
	if not wounds.is_empty():
		_right_text(x + 316, y - 52, "Blessé : " + ", ".join(wounds), 13, ENEMY)
	if p.carries_defuser:
		_text(Vector2(x, y + 8), "Vous portez le désamorceur", 14, GOLD)
	elif p.is_revealed():
		_text(Vector2(x, y + 8), "Vous êtes repéré !", 14, ENEMY)
	# Weapon, ammo, gadgets: bottom right.
	var rx := vp.x - 28.0
	var w := p.weapon()
	_panel(Rect2(rx - 330, y - 120, 342, 142))
	_right_text(rx, y - 92, str(w.data.name), 16, Color(1, 1, 1, 0.8))
	var ammo_col := Color.WHITE if w.ammo > int(w.data.mag) * 0.25 else ENEMY
	_right_text(rx - 70, y - 50, str(w.ammo), 40, ammo_col)
	_right_text(rx, y - 50, "/ %d" % w.reserve, 20, Color(1, 1, 1, 0.7))
	if w.reloading():
		_right_text(rx, y - 30, "RECHARGEMENT…", 13, GOLD)
	var lines: Array = []
	lines.append([Assets.key_label("gadget_unique"), p.op.unique])
	lines.append([Assets.key_label("gadget_extra"), p.op.extra])
	var gy := y - 8.0
	for l in lines:
		var gid: String = l[1]
		var n := p.gadget_count(gid)
		var col := Color(1, 1, 1, 0.9) if n > 0 else Color(1, 1, 1, 0.35)
		_right_text(rx, gy, "[%s] %s ×%d" % [l[0], Catalog.GADGETS[gid].name, n], 14, col)
		gy += 18.0
	if p.side == Catalog.Side.ATTACK:
		_right_text(rx, gy, "[%s] Drone ×%d" % [Assets.key_label("drone"), p.gadget_count("drone")], 14, Color(1, 1, 1, 0.9))
	else:
		_right_text(rx, gy, "[%s] Caméras" % Assets.key_label("drone"), 14, Color(1, 1, 1, 0.9))


func _draw_body(vp: Vector2, p: Player) -> void:
	var c := vp * 0.5
	var w := p.weapon()
	var cam := p.cam
	if p.scoped():
		_draw_scope(vp)
	elif p.ads < 0.6:
		var moving := clampf(Vector2(p.velocity.x, p.velocity.z).length() / 3.5, 0.0, 1.0)
		var spread := float(w.data.spread) * (1.0 + moving * 0.7) + w.bloom
		var gap := 5.0 + spread * vp.y / cam.fov
		var col := Color(1, 1, 1, 0.9 * (1.0 - p.ads))
		for d in [Vector2.RIGHT, Vector2.LEFT, Vector2.UP, Vector2.DOWN]:
			_canvas.draw_line(c + d * gap, c + d * (gap + 9.0), Color(0, 0, 0, 0.5 * col.a), 4.0)
			_canvas.draw_line(c + d * gap, c + d * (gap + 9.0), col, 2.0)
	else:
		_canvas.draw_circle(c, 2.0, Color(1, 0.3, 0.2, 0.9))
	if _hit > 0.0:
		var hc := (ENEMY if _hit_head else Color.WHITE)
		hc.a = _hit
		for d in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			_canvas.draw_line(c + d * 7.0, c + d * 15.0, hc, 2.5)
	if _kill_t > 0.0:
		_center_text(c.x, c.y + 70, "+100  ÉLIMINATION" + ("  (TÊTE)" if _kill_head else ""), 18, Color(GOLD.r, GOLD.g, GOLD.b, minf(_kill_t, 1.0)))
	if p.interact_progress > 0.0:
		var r := Rect2(c.x - 160, c.y + 110, 320, 12)
		_text(Vector2(c.x - 160, c.y + 102), p.interact_label, 15, Color.WHITE)
		_canvas.draw_rect(r, Color(0, 0, 0, 0.6))
		_canvas.draw_rect(Rect2(r.position, Vector2(r.size.x * clampf(p.interact_progress, 0.0, 1.0), r.size.y)), GOLD)
	elif p.interact_hint != "":
		_center_text(c.x, c.y + 120, p.interact_hint, 16, Color(1, 1, 1, 0.95))


## Looking through a rifle scope: black around a round field, fine cross and stadia lines.
func _draw_scope(vp: Vector2) -> void:
	var c := vp * 0.5
	var r := vp.y * 0.46
	var far := vp.length()
	_canvas.draw_arc(c, r + far * 0.5, 0.0, TAU, 96, Color.BLACK, far)
	_canvas.draw_arc(c, r - 6.0, 0.0, TAU, 96, Color(0, 0, 0, 0.35), 14.0)
	var ink := Color(0.02, 0.02, 0.02, 0.95)
	for d in [Vector2.RIGHT, Vector2.LEFT, Vector2.DOWN]:
		_canvas.draw_line(c + d * r * 0.22, c + d * r, ink, 5.0)
	_canvas.draw_line(c + Vector2.UP * r * 0.22, c + Vector2.UP * r, ink, 2.0)
	for d in [Vector2.RIGHT, Vector2.LEFT, Vector2.UP, Vector2.DOWN]:
		_canvas.draw_line(c + d * 2.0, c + d * r * 0.22, ink, 1.2)
	for i in range(1, 4):
		var y := c.y + r * 0.055 * i
		_canvas.draw_line(Vector2(c.x - 6.0, y), Vector2(c.x + 6.0, y), ink, 1.2)
	_canvas.draw_circle(c, 1.6, Color(0.9, 0.15, 0.1, 0.9))


func _draw_drone(vp: Vector2, p: Player) -> void:
	var c := vp * 0.5
	_frame(vp, Color(0.6, 0.9, 1.0, 0.5))
	_canvas.draw_arc(c, 18.0, 0, TAU, 32, Color(0.6, 0.9, 1.0, 0.8), 1.5)
	_canvas.draw_circle(c, 2.0, Color(0.6, 0.9, 1.0, 0.9))
	_text(Vector2(40, 150), "DRONE", 26, Color(0.6, 0.9, 1.0))
	var back := "" if game.phase == "prep" else "   [%s] revenir" % Assets.key_label("drone")
	_text(Vector2(40, 176), "[Clic gauche] marquer   [%s] sauter%s" % [Assets.key_label("vault"), back], 14, Color(1, 1, 1, 0.85))
	if p.drone and is_instance_valid(p.drone):
		_text(Vector2(40, 198), game.house.room_at(p.drone.global_position + Vector3.UP * 0.3), 15, GOLD)


func _draw_cams(vp: Vector2, _p: Player) -> void:
	var y := 0.0
	while y < vp.y:
		_canvas.draw_line(Vector2(0, y), Vector2(vp.x, y), Color(0, 0, 0, 0.12), 1.0)
		y += 4.0
	_frame(vp, Color(1, 1, 1, 0.35))
	if game.cams.is_empty():
		return
	var k = game.cams[game.cam_index]
	_canvas.draw_circle(Vector2(52, 160), 7.0, ENEMY if int(game.clock * 2.0) % 2 == 0 else Color(0.4, 0.1, 0.1))
	_text(Vector2(68, 168), "CAMÉRA : %s  (%d/%d)" % [k.cam_name, game.cam_index + 1, game.cams.size()], 22, Color.WHITE)
	var alive: int = game.cams.filter(func(x): return x.alive).size()
	_text(Vector2(68, 192), "%d caméra(s) en état   ·   [%s]/[%s] ou clic droit : changer   ·   clic gauche : marquer   ·   [%s] quitter" % [alive, Assets.key_label("move_left"), Assets.key_label("move_right"), Assets.key_label("drone")], 14, Color(1, 1, 1, 0.8))


func _draw_dead(vp: Vector2, p: Player) -> void:
	_panel(Rect2(vp.x * 0.5 - 300, vp.y - 120, 600, 70))
	var who := p.spectate_target.display_name if p.spectate_target and is_instance_valid(p.spectate_target) else "personne"
	_center_text(vp.x * 0.5, vp.y - 88, "Vous êtes éliminé · vous regardez %s" % who, 20, Color.WHITE)
	var extra := "   ·   [%s] caméras" % Assets.key_label("drone") if p.side == Catalog.Side.DEFENSE else ""
	_center_text(vp.x * 0.5, vp.y - 62, "Clic gauche / droit : joueur suivant%s" % extra, 14, Color(1, 1, 1, 0.75))


func _frame(vp: Vector2, col: Color) -> void:
	var m := 24.0
	var l := 60.0
	for corner in [Vector2(m, m), Vector2(vp.x - m, m), Vector2(m, vp.y - m), Vector2(vp.x - m, vp.y - m)]:
		var sx := 1.0 if corner.x < vp.x * 0.5 else -1.0
		var sy := 1.0 if corner.y < vp.y * 0.5 else -1.0
		_canvas.draw_line(corner, corner + Vector2(l * sx, 0), col, 2.0)
		_canvas.draw_line(corner, corner + Vector2(0, l * sy), col, 2.0)


## Under fire: the edges of the view darken and close in.
func _draw_suppression(vp: Vector2, amount: float) -> void:
	var steps := 6
	for i in steps:
		var t := 28.0 + i * 22.0 * amount
		var col := Color(0, 0, 0, 0.11 * amount * (1.0 - float(i) / steps))
		_canvas.draw_rect(Rect2(0, 0, vp.x, t), col)
		_canvas.draw_rect(Rect2(0, vp.y - t, vp.x, t), col)
		_canvas.draw_rect(Rect2(0, t, t, vp.y - 2 * t), col)
		_canvas.draw_rect(Rect2(vp.x - t, t, t, vp.y - 2 * t), col)


func _draw_damage(vp: Vector2, p: Player) -> void:
	var a := p.damage_flash
	var edge := Color(0.8, 0.05, 0.05, 0.35 * a)
	var t := 70.0
	_canvas.draw_rect(Rect2(0, 0, vp.x, t), edge)
	_canvas.draw_rect(Rect2(0, vp.y - t, vp.x, t), edge)
	_canvas.draw_rect(Rect2(0, t, t, vp.y - 2 * t), edge)
	_canvas.draw_rect(Rect2(vp.x - t, t, t, vp.y - 2 * t), edge)
	if p.damage_dir.length() > 0.1:
		var local := p.global_transform.basis.inverse() * p.damage_dir
		var ang := atan2(local.x, -local.z)
		var c := vp * 0.5
		var dir := Vector2(sin(ang), -cos(ang))
		var tip := c + dir * 150.0
		var side := Vector2(-dir.y, dir.x) * 16.0
		_canvas.draw_colored_polygon(PackedVector2Array([tip, c + dir * 125.0 + side, c + dir * 125.0 - side]), Color(1, 0.15, 0.1, 0.8 * a))


func _draw_markers(_vp: Vector2) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null or game.house == null:
		return
	var my_side := game.player_side()
	var me := game.player
	for c in game.combatants:
		var cc := c as Combatant
		if not cc.alive or cc == me:
			continue
		var pos := cc.global_position + Vector3.UP * 2.05
		if cc.side == my_side:
			if game.autotest:
				continue
			_marker(cam, pos, cc.display_name, ALLY, "ally")
		elif cc.is_revealed():
			_marker(cam, pos, cc.display_name, ENEMY, "enemy")
	for pg in game.pings:
		if int(pg.side) == my_side or game.autotest:
			_marker(cam, pg.pos, game.house.room_at(pg.pos), GOLD, "ping")
	if game.site_known:
		for b in game.bombs:
			if b.has("node") and is_instance_valid(b.node):
				_marker(cam, (b.node as Node3D).global_position + Vector3.UP * 0.8, "Bombe " + str(b.letter), Color(1.0, 0.6, 0.2), "objective")
	if game.planted and is_instance_valid(game.defuser_node):
		_marker(cam, game.defuser_node.global_position + Vector3.UP * 0.6, "Désamorceur", ENEMY, "objective")
	if game.dropped_defuser and is_instance_valid(game.dropped_defuser) and my_side == Catalog.Side.ATTACK:
		_marker(cam, game.dropped_defuser.global_position + Vector3.UP * 0.6, "Désamorceur à terre", GOLD, "objective")


func _marker(cam: Camera3D, pos: Vector3, label: String, col: Color, kind: String) -> void:
	if cam.is_position_behind(pos):
		return
	var sp := cam.unproject_position(pos)
	var dist := cam.global_position.distance_to(pos)
	if kind == "ally" and dist > 45.0:
		return
	# Right at the camera the projection blows up (and the polygons fail to triangulate).
	if dist < 0.3 or not sp.is_finite() or absf(sp.x) > 20000.0 or absf(sp.y) > 20000.0:
		return
	match kind:
		"enemy":
			var s := 8.0
			_canvas.draw_colored_polygon(PackedVector2Array([sp + Vector2(0, -s), sp + Vector2(s, 0), sp + Vector2(0, s), sp + Vector2(-s, 0)]), col)
		"ally":
			_canvas.draw_colored_polygon(PackedVector2Array([sp + Vector2(-5, -4), sp + Vector2(5, -4), sp + Vector2(0, 4)]), col)
		"ping":
			_canvas.draw_arc(sp, 9.0, 0, TAU, 20, col, 2.5)
			_canvas.draw_circle(sp, 2.5, col)
		_:
			_canvas.draw_rect(Rect2(sp - Vector2(6, 6), Vector2(12, 12)), col, false, 2.5)
	var txt := label
	if kind != "ally":
		txt = (label + "  " if label != "" else "") + "%d m" % roundi(dist)
	_center_text(sp.x, sp.y - 12, txt, 13, Color(col.r, col.g, col.b, 0.95))


func _draw_feed(vp: Vector2) -> void:
	var y := 40.0
	for f in game.feed:
		_right_text(vp.x - 24, y, f.text, 15, f.color)
		y += 22.0


func _draw_banner(vp: Vector2) -> void:
	var won := game.last_winner_team == 0
	var col := ALLY if won else ENEMY
	_panel(Rect2(0, vp.y * 0.22, vp.x, 110), 0.6)
	_center_text(vp.x * 0.5, vp.y * 0.22 + 58, game.banner, 46, col)
	_center_text(vp.x * 0.5, vp.y * 0.22 + 92, "%s   ·   %d - %d" % [game.banner_sub, game.team_score[0], game.team_score[1]], 18, Color.WHITE)


func _draw_scoreboard(vp: Vector2) -> void:
	var w := 760.0
	var x := vp.x * 0.5 - w * 0.5
	var y := vp.y * 0.42
	_panel(Rect2(x, y, w, 330), 0.75)
	var cols := [x + 20, x + 260, x + 450, x + 540, x + 630]
	var heads := ["JOUEUR", "OPÉRATEUR", "ÉLIM.", "MORTS", "SCORE"]
	for i in heads.size():
		_text(Vector2(cols[i], y + 28), heads[i], 13, Color(1, 1, 1, 0.6))
	var row := y + 54.0
	for team in 2:
		var side := game.team_side(team)
		var members: Array = game.combatants.filter(func(c): return (c as Combatant).side == side)
		var col := ALLY if team == 0 else ENEMY
		for c in members:
			var cc := c as Combatant
			var st: Dictionary = game.stats.get(cc.display_name, {"kills": 0, "deaths": 0, "score": 0})
			var counted := game.phase == "end"
			var k: int = int(st.kills) + (0 if counted else cc.kills)
			var d: int = int(st.deaths) + (0 if counted else cc.deaths)
			var s: int = int(st.score) + (0 if counted else cc.score)
			var rc := col if cc.alive else Color(col.r, col.g, col.b, 0.45)
			_text(Vector2(cols[0], row), cc.display_name + ("  (vous)" if cc == game.player else ""), 15, rc)
			_text(Vector2(cols[1], row), str(cc.op.name), 15, rc)
			_text(Vector2(cols[2], row), str(k), 15, rc)
			_text(Vector2(cols[3], row), str(d), 15, rc)
			_text(Vector2(cols[4], row), str(s), 15, rc)
			row += 25.0
		row += 10.0
