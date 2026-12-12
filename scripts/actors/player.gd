class_name Player
extends Combatant
## The human operator: first-person body, viewmodel, interactions, drone and camera views.

const INTERACT_RANGE := 1.7
## Bone frame (glTF) to gun frame (barrel along -Z, +Y up), as on the third-person body.
const BONE_TO_GUN := Basis(Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(0, -1, 0))
## What each gun throws out of its ejection port, and when (seconds after the shot).
const EJECTS := {"cal12": ["fx_shell", 0.3], "v762": ["fx_casing", 0.55], "m44": []}
const RAPPEL_SPEED := 2.45
const THROW_RELEASE := 0.45

var mode := "body"  # body, drone, cams, dead
var head: Node3D
var cam: Camera3D
var vm_cam: Camera3D
var vm_root: Node3D
var vm_gun: Node3D
var vm_layer: CanvasLayer
var vm_arms: Node3D
var vm_tree: AnimationTree
var pitch := 0.0
var ads := 0.0
var barricades_left := 2
var interact_label := ""
var interact_progress := 0.0
var interact_hint := ""
var message := ""
var message_until := 0.0
var spectate_target: Combatant
var drone: Node3D
var cam_index := 0
var damage_flash := 0.0
var damage_dir := Vector3.ZERO

var _kick := 0.0
var _bob := 0.0
var _recoil_debt := 0.0  # pitch climbed by recoil and not yet pulled down: partly recovers after a burst
var _land_dip := 0.0
var _shake := Vector2.ZERO
var _whiz_at := 0.0
var _cam_attr: CameraAttributesPractical  # the world's exposure, plus depth of field while aiming
var _focus := 20.0
var _sway := Vector2.ZERO
var _interact_kind := ""
var _interact_target: Variant = null
var _interact_time := 0.0
var _vaulting := false
var _traverse_requested := false
var _rappel := {}
var _rope: MeshInstance3D
var _held_gadget: Node3D
var _weapon_clearance := 0.0
var _wall_lower := 0.0
var _lean_target := 0.0
var _spectate_yaw := 0.0
var _sprinting := false
var _sprint := 0.0
var _lower := 0.0
var _vm_was_reloading := false
var _vm_skel: Skeleton3D
var _vm_bones := {}  # bone name -> BoneAttachment3D
var _vm_parts: Array[Node] = []  # gun pieces moved onto the magazine and action bones
var _vm_lib: AnimationLibrary
var _vm_clip := ""
var _vm_clip_end := 0.0


func _ready() -> void:
	is_player = true
	head = Node3D.new()
	head.position.y = STAND_EYE
	add_child(head)
	cam = Camera3D.new()
	cam.fov = float(Assets.settings.fov)
	cam.near = 0.03
	cam.far = 400.0
	cam.cull_mask = 0xFFFFF & ~(Assets.R_VIEWMODEL | Assets.R_SELF)
	head.add_child(cam)
	cam.current = true
	var we := get_tree().get_first_node_in_group("world_env") as WorldEnvironment
	if we and we.camera_attributes is CameraAttributesPractical:
		_cam_attr = we.camera_attributes.duplicate() as CameraAttributesPractical
		cam.attributes = _cam_attr
	_build_viewmodel()
	visual = CharacterVisual.new()
	add_child(visual)
	visual.build(op_id, game.suit_color(side), Color(op.color), false, Assets.R_SELF)
	visual.set_weapon(weapon().id)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _build_viewmodel() -> void:
	vm_layer = CanvasLayer.new()
	vm_layer.layer = -1
	add_child(vm_layer)
	var container := SubViewportContainer.new()
	container.stretch = true
	container.set_anchors_preset(Control.PRESET_FULL_RECT)
	container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vm_layer.add_child(container)
	var sv := SubViewport.new()
	sv.transparent_bg = true
	sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	sv.add_to_group("viewmodel_vp")
	container.add_child(sv)
	vm_cam = Camera3D.new()
	vm_cam.fov = 64.0
	vm_cam.near = 0.01
	vm_cam.far = 10.0
	vm_cam.cull_mask = Assets.R_VIEWMODEL
	vm_cam.environment = Assets.viewmodel_environment(get_world_3d().environment)
	sv.add_child(vm_cam)
	Assets.apply_graphics()
	vm_root = Node3D.new()
	vm_root.name = "Viewmodel"
	add_child(vm_root)
	vm_root.top_level = true
	# First-person arms (tools/blender/build_fp.py): armature space is the camera's, so the rig
	# sits at the origin of vm_root, which follows the camera.
	vm_arms = Assets.model("fp_arms")
	vm_root.add_child(vm_arms)
	var suit: Color = game.suit_color(side)
	Assets.tint(vm_arms, Assets.flat(suit.darkened(0.45), 0.8), Assets.flat(Color(op.color), 0.6), Assets.flat(suit, 0.9))
	for mi in vm_arms.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).extra_cull_margin = 2.0
	_vm_skel = vm_arms.find_child("Skeleton3D", true, false) as Skeleton3D
	for bone in ["weapon", "gun_mag", "gun_action", "held_l"]:
		if _vm_skel.find_bone(bone) < 0:
			continue
		var att := BoneAttachment3D.new()
		att.bone_name = bone
		_vm_skel.add_child(att)
		_vm_bones[bone] = att
	var ap := vm_arms.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_vm_lib = ap.get_animation_library("")
	for n in _vm_lib.get_animation_list():
		if str(n).ends_with("_Idle") or str(n).ends_with("_Ads") or str(n).ends_with("_Sprint"):
			_vm_lib.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	_build_vm_tree()
	Assets.set_render_layer(vm_arms, Assets.R_VIEWMODEL)
	_refresh_viewmodel()


## Idle and aim blended by `ads`, sprint over them, and one slot for the one-off clips
## (Fire, Reload, Draw, Melee, Throw) whose animation is chosen when it is played.
func _build_vm_tree() -> void:
	vm_tree = AnimationTree.new()
	vm_arms.add_child(vm_tree)
	vm_tree.add_animation_library("", _vm_lib)
	var bt := AnimationNodeBlendTree.new()
	for n in ["idle", "ads", "sprint", "act"]:
		bt.add_node(n, AnimationNodeAnimation.new())
	bt.add_node("aim", AnimationNodeBlend2.new())
	bt.connect_node("aim", 0, "idle")
	bt.connect_node("aim", 1, "ads")
	bt.add_node("run", AnimationNodeBlend2.new())
	bt.connect_node("run", 0, "aim")
	bt.connect_node("run", 1, "sprint")
	bt.add_node("act_speed", AnimationNodeTimeScale.new())
	bt.connect_node("act_speed", 0, "act")
	var shot := AnimationNodeOneShot.new()
	shot.fadein_time = 0.08
	shot.fadeout_time = 0.15
	bt.add_node("shot", shot)
	bt.connect_node("shot", 0, "run")
	bt.connect_node("shot", 1, "act_speed")
	bt.connect_node("output", 0, "shot")
	vm_tree.tree_root = bt
	vm_tree.active = true


func _vm_node(n: String) -> AnimationNode:
	return (vm_tree.tree_root as AnimationNodeBlendTree).get_node(n)


func _vm_anim(clip: String) -> String:
	return "%s_%s" % [weapon().id, clip]


## Plays a one-off clip of the current gun, stretched to `seconds` if given.
func _vm_play(clip: String, seconds := 0.0, speed := 1.0) -> void:
	var anim := _vm_anim(clip)
	if vm_tree == null or not _vm_lib.has_animation(anim):
		return
	var length := _vm_lib.get_animation(anim).length
	if seconds > 0.0:
		speed = length / seconds
	(_vm_node("act") as AnimationNodeAnimation).animation = anim
	var shot := _vm_node("shot") as AnimationNodeOneShot
	shot.fadein_time = 0.0 if clip in ["Draw", "Fire"] else 0.08
	shot.fadeout_time = minf(0.15, length / speed * 0.4)
	vm_tree.set("parameters/act_speed/scale", speed)
	vm_tree.set("parameters/shot/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)
	_vm_clip = clip
	_vm_clip_end = Time.get_ticks_msec() / 1000.0 + length / speed


## A gesture asked for by a gadget (the left hand throwing it).
func viewmodel_gesture(clip: String) -> void:
	_vm_play(clip)


func prepare_throw(id: String) -> float:
	var hand := _vm_bones.get("held_l") as Node3D
	if hand == null:
		viewmodel_gesture("Throw")
		return 0.0
	release_gadget()
	_held_gadget = Assets.model(id)
	hand.add_child(_held_gadget)
	_held_gadget.basis = BONE_TO_GUN
	Assets.set_render_layer(_held_gadget, Assets.R_VIEWMODEL)
	viewmodel_gesture("Throw")
	return THROW_RELEASE


func release_gadget() -> void:
	if is_instance_valid(_held_gadget):
		_held_gadget.queue_free()
		_held_gadget = null


func _refresh_viewmodel() -> void:
	if vm_gun:
		vm_gun.queue_free()
	for n in _vm_parts:
		if is_instance_valid(n):
			n.queue_free()
	_vm_parts.clear()
	var wid := weapon().id
	vm_gun = Assets.gun(wid, Assets.R_VIEWMODEL)
	(_vm_bones["weapon"] as Node3D).add_child(vm_gun)
	vm_gun.transform = Transform3D(BONE_TO_GUN, Vector3.ZERO)
	# Magazine (shell, cylinder) and action (slide, pump, bolt, hammer) ride their own bones.
	for pair in [["mag", "gun_mag"], ["action", "gun_action"]]:
		if not vm_gun.has_meta(pair[0]):
			continue
		var part := vm_gun.get_meta(pair[0]) as Node3D
		part.get_parent().remove_child(part)
		(_vm_bones[pair[1]] as Node3D).add_child(part)
		part.transform = Transform3D(BONE_TO_GUN, Vector3.ZERO)
		_vm_parts.append(part)
	for pair in [["idle", "Idle"], ["ads", "Ads"], ["sprint", "Sprint"]]:
		(_vm_node(pair[0]) as AnimationNodeAnimation).animation = _vm_anim(pair[1])
	_vm_was_reloading = false
	_vm_play("Draw")


## True while looking through a magnifying scope (the HUD draws it, the gun is hidden).
func scoped() -> bool:
	return mode == "body" and alive and ads > 0.92 and float(weapon().data.zoom) >= 2.0


func aim_direction() -> Vector3:
	return -cam.global_transform.basis.z


func say(text: String, seconds := 2.5) -> void:
	message = text
	message_until = game.clock + seconds


# ---------------------------------------------------------------- input

func _unhandled_input(event: InputEvent) -> void:
	if game == null or not game.running or get_tree().paused:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var rel := (event as InputEventMouseMotion).relative * float(Assets.settings.sensitivity) * 0.01
		if ads > 0.5:
			rel *= 0.7 / float(weapon().data.zoom) * 1.3
		match mode:
			"body":
				rotate_y(-rel.x)
				pitch = clampf(pitch - rel.y, -1.45, 1.45)
				_sway += Vector2(rel.x, rel.y)
				# Pulling down against the climb pays off the recoil that would have come back.
				if rel.y > 0.0:
					_recoil_debt = maxf(_recoil_debt - rel.y, 0.0)
			"drone":
				if is_instance_valid(drone):
					drone.call("look", rel)
			"cams":
				game.cams_look(rel)
			"dead":
				_spectate_yaw -= rel.x
	if event.is_action_pressed("drone"):
		_toggle_view()
	if event.is_action_pressed("scoreboard"):
		pass
	if mode == "cams":
		if event.is_action_pressed("move_left") or (event is InputEventMouseButton and (event as InputEventMouseButton).pressed and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_RIGHT):
			game.cams_cycle(-1)
		elif event.is_action_pressed("move_right") or event.is_action_pressed("fire"):
			if event.is_action_pressed("fire"):
				game.cams_ping(self)
			else:
				game.cams_cycle(1)
	elif mode == "drone" and is_instance_valid(drone):
		if event.is_action_pressed("fire"):
			drone.call("ping", self)
		if event.is_action_pressed("vault"):
			drone.call("hop")
	elif mode == "dead":
		if event.is_action_pressed("fire"):
			_next_spectate(1)
		if event.is_action_pressed("aim"):
			_next_spectate(-1)
	elif mode == "body" and alive:
		if event.is_action_pressed("crouch") and _rappel.is_empty():
			crouching = not crouching
		if event.is_action_pressed("reload"):
			if weapon().start_reload():
				Assets.play3d("reload", global_position + Vector3.UP, -4.0, 18.0)
		if event.is_action_pressed("primary"):
			_switch(0)
		if event.is_action_pressed("secondary"):
			_switch(1)
		if event is InputEventMouseButton and (event as InputEventMouseButton).pressed:
			var bi := (event as InputEventMouseButton).button_index
			if bi == MOUSE_BUTTON_WHEEL_UP or bi == MOUSE_BUTTON_WHEEL_DOWN:
				_switch(1 - current)
		if event.is_action_pressed("melee") and busy_action == "":
			melee()
			_vm_play("Melee")
		if event.is_action_pressed("gadget_unique"):
			_use_gadget(op.unique)
		if event.is_action_pressed("gadget_extra"):
			_use_gadget(op.extra)
		if event.is_action_pressed("vault"):
			_traverse_requested = true
		if event.is_action_pressed("interact") and not _rappel.is_empty():
			_end_rappel()
		if event.is_action_pressed("ping"):
			_ping()
		if event.is_action_pressed("fire") and not bool(weapon().data.auto):
			_try_fire()


func _switch(i: int) -> void:
	if i == current or is_instance_valid(_held_gadget):
		return
	switch_weapon(i)
	_refresh_viewmodel()


func _use_gadget(id: String) -> void:
	if not _rappel.is_empty() or is_instance_valid(_held_gadget):
		return
	if game.phase == "prep" and side == Catalog.Side.ATTACK:
		return
	var result: String = Gadgets.use(self, id)
	if result != "":
		say(result)


func _toggle_view() -> void:
	if not _rappel.is_empty() or is_instance_valid(_held_gadget):
		return
	if not alive:
		if side == Catalog.Side.DEFENSE:
			mode = "cams" if mode == "dead" else "dead"
			_apply_view()
		return
	if side == Catalog.Side.ATTACK:
		if mode == "drone":
			if game.phase == "prep":
				return
			mode = "body"
		else:
			if not is_instance_valid(drone) or not drone.call("is_alive"):
				if gadget_count("drone") <= 0:
					say("Plus de drone.")
					return
				use_gadget_charge("drone")
				drone = Gadgets.throw_drone(self)
			mode = "drone"
	else:
		mode = "cams" if mode == "body" else "body"
	_apply_view()


func enter_drone(d: Node3D) -> void:
	drone = d
	mode = "drone"
	_apply_view()


func leave_special_view() -> void:
	if alive:
		mode = "body"
	else:
		mode = "dead"
	_apply_view()


func _apply_view() -> void:
	busy_action = ""
	_interact_kind = ""
	match mode:
		"body":
			cam.current = true
			vm_layer.visible = true
			cam.cull_mask = 0xFFFFF & ~(Assets.R_VIEWMODEL | Assets.R_SELF)
		"drone":
			vm_layer.visible = false
			if is_instance_valid(drone):
				drone.call("make_current")
			Assets.play2d("camera_switch", -6.0)
		"cams":
			vm_layer.visible = false
			game.cams_enter()
			Assets.play2d("camera_switch", -6.0)
		"dead":
			vm_layer.visible = false
			cam.current = true
			cam.cull_mask = 0xFFFFF & ~Assets.R_VIEWMODEL
	game.view_changed(self)


# ---------------------------------------------------------------- per frame

func _physics_process(delta: float) -> void:
	if game == null or not game.running:
		return
	update_body(delta)
	if _traverse_requested:
		_traverse_requested = false
		if mode == "body" and alive:
			if not _rappel.is_empty():
				_enter_rappel_window()
			elif not _begin_rappel():
				_try_vault()
	if not _rappel.is_empty():
		_step_rappel(Input.get_vector("move_left", "move_right", "move_forward", "move_back"), delta)
		return
	apply_gravity(delta)
	var wish := Vector3.ZERO
	if mode == "body" and alive and not _vaulting:
		_weapon_clearance = _close_to_wall()
		var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		wish = (global_transform.basis * Vector3(input.x, 0, input.y))
		var spd := move_speed()
		var sprinting := Input.is_action_pressed("sprint") and input.y < -0.3 and not aiming and busy_action == "" and not leg_wound
		_sprinting = sprinting
		if sprinting:
			spd *= 1.45
			if crouching:
				crouching = false
		wish = wish.limit_length(1.0) * spd
		aiming = Input.is_action_pressed("aim") and busy_action == "" and not sprinting and not weapon().reloading() and _weapon_clearance < 0.45 and not is_instance_valid(_held_gadget)
		_lean_target = 0.0
		if Input.is_action_pressed("lean_left") and not sprinting:
			_lean_target = -1.0
		elif Input.is_action_pressed("lean_right") and not sprinting:
			_lean_target = 1.0
		if Input.is_action_pressed("fire") and bool(weapon().data.auto):
			_try_fire()
		_update_interaction(delta)
		if interact_hint.is_empty() and _can_rappel() and not house.rappel_near(global_position, forward()).is_empty():
			interact_hint = "%s : Prendre la corde" % Assets.key_label("vault")
	else:
		aiming = false
		_sprinting = false
		_lean_target = 0.0
		if busy_action != "":
			busy_action = ""
	lean = move_toward(lean, _lean_target, delta * 5.0)
	if _lean_target != 0.0 and _lean_blocked():
		lean = move_toward(lean, 0.0, delta * 10.0)
	# Weight: getting going and turning take a moment, stopping a little less; the air barely steers.
	var flat_vel := Vector3(velocity.x, 0, velocity.z)
	var accel := 8.5 if wish.length() > flat_vel.length() + 0.05 else 11.0
	if _sprinting:
		accel = 5.5
	if not is_on_floor():
		accel = 1.5
	velocity.x = lerpf(velocity.x, wish.x, minf(accel * delta, 1.0))
	velocity.z = lerpf(velocity.z, wish.z, minf(accel * delta, 1.0))
	if not _vaulting:
		move_and_slide()
		push_props()
	if alive and game.is_in_wire(self):
		slowed_until = game.clock + 0.2


func _process(delta: float) -> void:
	if game == null or not game.running:
		return
	ads = move_toward(ads, 1.0 if aiming else 0.0, delta * 7.0)
	# Recoil recovery: after a burst the muzzle settles back down part of the way it climbed.
	if weapon().since_shot > 0.1 and _recoil_debt > 0.0:
		var back := _recoil_debt * minf(delta * 7.0, 1.0)
		_recoil_debt -= back
		pitch = clampf(pitch - back * 0.6, -1.45, 1.45)
	var eye := eye_height()
	var speed := Vector2(velocity.x, velocity.z).length()
	var walk := clampf(speed / 3.5, 0.0, 1.2) * (1.0 - ads * 0.8) if is_on_floor() and mode == "body" else 0.0
	var bob_y := absf(sin(_bob)) * 0.022 * walk - 0.011 * walk
	_land_dip = move_toward(_land_dip, 0.0, delta * 1.6)
	head.position = head.position.lerp(Vector3(lean * 0.32, eye + bob_y - _land_dip * 0.16, 0), minf(delta * 12.0, 1.0))
	# Suppressed: the view trembles; a wounded arm keeps a slow waver.
	var tremble := suppression * 0.012 + (0.004 if arm_wound else 0.0)
	_shake = _shake.lerp(Vector2(randf_range(-1, 1), randf_range(-1, 1)) * tremble, minf(delta * 14.0, 1.0))
	head.rotation = Vector3(pitch + _shake.y, _shake.x, -lean * 0.17 + sin(_bob * 0.5) * 0.004 * walk)
	var base_fov := float(Assets.settings.fov)
	cam.fov = lerpf(base_fov, base_fov / float(weapon().data.zoom), ads)
	visual.aim_pitch = pitch
	visual.visible = true
	damage_flash = maxf(damage_flash - delta * 1.5, 0.0)
	_update_focus(delta)
	_update_viewmodel(delta)
	if mode == "dead":
		_update_spectate(delta)


func _update_viewmodel(delta: float) -> void:
	vm_cam.global_transform = cam.global_transform
	if mode == "body":
		vm_layer.visible = not scoped()
	var w := weapon()
	var speed := Vector2(velocity.x, velocity.z).length()
	_bob += delta * speed * 2.2
	var walk := clampf(speed / 3.5, 0.0, 1.0) * (1.0 - _sprint)
	var bob := Vector3(sin(_bob) * 0.008, absf(cos(_bob)) * 0.009, 0) * walk * (1.0 - ads * 0.85)
	_sway = _sway.lerp(Vector2.ZERO, minf(delta * 8.0, 1.0))
	_kick = move_toward(_kick, 0.0, delta * 9.0)
	_sprint = move_toward(_sprint, 1.0 if _sprinting else 0.0, delta * 6.0)
	_lower = move_toward(_lower, 1.0 if (busy_action != "" or mode != "body") else 0.0, delta * 4.0)
	_wall_lower = move_toward(_wall_lower, _weapon_clearance if mode == "body" else 0.0, delta * 5.0)
	vm_tree.set("parameters/aim/blend_amount", ads)
	vm_tree.set("parameters/run/blend_amount", _sprint)
	# Reloads are started from several places (key, empty magazine): played when they begin.
	var r := w.reloading()
	var now := Time.get_ticks_msec() / 1000.0
	if r and not _vm_was_reloading:
		_vm_play("Reload", float(w.data.reload))
	elif not r and _vm_was_reloading and _vm_clip == "Reload" and now < _vm_clip_end - 0.15:
		vm_tree.set("parameters/shot/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)
	_vm_was_reloading = r
	var still := 1.0 - ads * 0.6
	var pos := bob + Vector3(-_sway.x * 0.4 * still, _sway.y * 0.4 * still, _kick * 0.04)
	pos += Vector3(0, -0.3, 0.05) * smoothstep(0.0, 1.0, _lower)
	pos += Vector3(0, -0.12, 0.12) * _wall_lower
	var local_vel := global_transform.basis.inverse() * velocity
	var roll := _sway.x * 0.6 * still - local_vel.x * 0.012 * (1.0 - ads * 0.7)
	if arm_wound:
		roll += sin(Time.get_ticks_msec() * 0.0021) * 0.01 * still
	pos.y -= _land_dip * 0.05
	var rot := Basis(Vector3.RIGHT, _kick * 0.08 * still - _wall_lower * 0.35) * Basis(Vector3.FORWARD, roll)
	if not _rappel.is_empty():
		rot *= Basis(Vector3.FORWARD, sin(_bob * 0.8) * 0.018 * still)
	vm_root.global_transform = cam.global_transform * Transform3D(rot, pos)


## Aiming down sights, the eye focuses where the sights point: what lies well beyond goes soft.
## High quality and up; not through a magnifying scope (it draws its own view).
func _update_focus(delta: float) -> void:
	if _cam_attr == null:
		return
	var on := ads > 0.05 and mode == "body" and not scoped() and int(Assets.settings.quality) >= 2
	_cam_attr.dof_blur_far_enabled = on
	if not on:
		return
	var from := cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from + aim_direction() * 150.0, Assets.SIGHT_MASK, [get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	var dist := from.distance_to(hit.position) if not hit.is_empty() else 150.0
	_focus = lerpf(_focus, dist, minf(delta * 6.0, 1.0))
	_cam_attr.dof_blur_far_distance = _focus + 3.0 + _focus * 0.3
	_cam_attr.dof_blur_far_transition = 6.0 + _focus * 0.5
	_cam_attr.dof_blur_amount = 0.06 * ads


func _lean_blocked() -> bool:
	var space := get_world_3d().direct_space_state
	var from := global_transform * Vector3(0, eye_height(), 0)
	var to := global_transform * Vector3(lean * 0.45, eye_height(), 0)
	var q := PhysicsRayQueryParameters3D.create(from, to, Assets.L_WORLD | Assets.L_BARRICADE, [get_rid()])
	return not space.intersect_ray(q).is_empty()


func _close_to_wall() -> float:
	var origin := cam.global_position
	var reach := 0.68 if current == 0 else 0.44
	var ray := PhysicsRayQueryParameters3D.create(origin, origin + aim_direction() * reach, Assets.L_WORLD | Assets.L_BARRICADE, [get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(ray)
	if hit.is_empty():
		return 0.0
	return 1.0 - smoothstep(0.16, reach, origin.distance_to(hit.position))


func _try_fire() -> void:
	if not alive or busy_action != "" or mode != "body" or is_instance_valid(_held_gadget) or _weapon_clearance > 0.92:
		return
	var w := weapon()
	if w.ammo <= 0 and w.reload_left <= 0.0:
		if w.start_reload():
			Assets.play3d("reload", global_position + Vector3.UP, -4.0, 18.0)
		else:
			Assets.play2d("empty_click", -6.0)
		return
	if not w.can_fire():
		return
	var moving := clampf(Vector2(velocity.x, velocity.z).length() / 3.5, 0.0, 1.0)
	var spread := lerpf(float(w.data.spread) * (1.0 + moving * 0.7), float(w.data.ads_spread), ads) + w.bloom * lerpf(1.0, 0.35, ads)
	if crouching:
		spread *= 0.8
	spread *= (1.0 + suppression * 0.6) * (1.3 if arm_wound else 1.0)
	var origin := cam.global_position
	var ends := fire(origin, aim_direction(), spread)
	Effects.muzzle_flash(vm_gun, vm_gun.get_meta("muzzle"), Assets.R_VIEWMODEL, Effects.flash_kind(w.id))
	if _vm_lib.has_animation(_vm_anim("Fire")):
		_vm_play("Fire", 0.0, maxf(1.0, _vm_lib.get_animation(_vm_anim("Fire")).length / (60.0 / float(w.data.rpm))))
	_eject(w.id)
	var muzzle_world: Vector3 = vm_gun.global_transform * (vm_gun.get_meta("muzzle") as Vector3)
	for e in ends:
		if randf() < 0.35:
			Effects.tracer(muzzle_world, e)
	_kick = 1.0
	var kick := w.next_recoil() * lerpf(1.0, 0.75, ads) * (0.8 if crouching else 1.0) * (1.25 if arm_wound else 1.0)
	var climb := deg_to_rad(kick.y)
	pitch = clampf(pitch + climb, -1.45, 1.45)
	_recoil_debt += climb
	rotate_y(-deg_to_rad(kick.x))


## The spent case (or shell) out of the ejection port, in the viewmodel's layer.
func _eject(wid: String) -> void:
	if not vm_gun.has_meta("eject"):
		return
	var e: Array = EJECTS.get(wid, ["fx_casing", 0.0])
	if e.is_empty():
		return
	var gun := vm_gun
	if float(e[1]) > 0.0:
		await get_tree().create_timer(float(e[1]), false).timeout
		if not is_instance_valid(gun) or gun != vm_gun:
			return
	var t := gun.global_transform
	var at: Vector3 = t * (gun.get_meta("eject") as Vector3)
	var vel := t.basis * Vector3(randf_range(1.4, 1.9), randf_range(1.0, 1.5), randf_range(0.0, 0.4)) + velocity
	Effects.casing(str(e[0]), Transform3D(t.basis, at), vel, Assets.R_VIEWMODEL)


func _try_vault() -> void:
	if _vaulting or not is_on_floor():
		return
	var space := get_world_3d().direct_space_state
	var fwd := forward()
	var base := global_position
	var knee := PhysicsRayQueryParameters3D.create(base + Vector3(0, 0.55, 0), base + Vector3(0, 0.55, 0) + fwd * 1.0, Assets.L_WORLD | Assets.L_BARRICADE, [get_rid()])
	var knee_hit := space.intersect_ray(knee)
	if knee_hit.is_empty():
		return
	var high := PhysicsRayQueryParameters3D.create(base + Vector3(0, 1.45, 0), base + Vector3(0, 1.45, 0) + fwd * 1.2, Assets.L_WORLD | Assets.L_BARRICADE, [get_rid()])
	if not space.intersect_ray(high).is_empty():
		return
	var probe: Vector3 = knee_hit.position + fwd * 0.2 + Vector3(0, 1.0, 0)
	var down := PhysicsRayQueryParameters3D.create(probe, probe - Vector3(0, 1.4, 0), Assets.L_WORLD | Assets.L_BARRICADE, [get_rid()])
	var top_hit := space.intersect_ray(down)
	var top: float = top_hit.position.y if not top_hit.is_empty() else base.y + 1.0
	if top - base.y > 1.3:
		return
	_vaulting = true
	var over: Vector3 = knee_hit.position + fwd * 0.75
	over.y = top + 0.1
	var tw := create_tween()
	tw.tween_property(self, "global_position", Vector3(base.x, top + 0.15, base.z) + fwd * 0.2, 0.18)
	tw.tween_property(self, "global_position", over, 0.22)
	tw.tween_callback(func(): _vaulting = false)
	Assets.play3d("vault", global_position, -4.0, 15.0)
	game.make_noise(global_position, 12.0, self)


func _can_rappel() -> bool:
	return side == Catalog.Side.ATTACK and game.phase == "action" and is_on_floor() and busy_action.is_empty() and not _vaulting


func _begin_rappel() -> bool:
	if not _can_rappel():
		return false
	var route := house.rappel_near(global_position, forward())
	if route.is_empty():
		return false
	var foot: Vector3 = route.foot
	if test_move(global_transform, foot - global_position):
		return false
	_rappel = route
	global_position = foot
	var outward: Vector3 = route.outward
	look_at(global_position - outward)
	crouching = true
	lean = 0.0
	_lean_target = 0.0
	_sprinting = false
	velocity = Vector3.ZERO
	if not is_instance_valid(_rope):
		_rope = MeshInstance3D.new()
		var mesh := CylinderMesh.new()
		mesh.top_radius = 0.009
		mesh.bottom_radius = 0.009
		mesh.height = 1.0
		mesh.radial_segments = 8
		_rope.mesh = mesh
		_rope.material_override = Assets.flat(Color(0.115, 0.13, 0.11), 0.91)
		_rope.top_level = true
		add_child(_rope)
	_rope.visible = true
	_update_rope()
	game.make_noise(global_position, 7.0, self)
	return true


func _step_rappel(input: Vector2, delta: float) -> void:
	var foot: Vector3 = _rappel.foot
	var tangent: Vector3 = _rappel.tangent
	var span: float = _rappel.width
	var side_offset := clampf((global_position - foot).dot(tangent) + input.x * delta * 1.35, -span, span)
	var y := clampf(global_position.y - input.y * delta * RAPPEL_SPEED, foot.y, float(_rappel.entry_y))
	var target := Vector3(foot.x, y, foot.z) + tangent * side_offset
	var before := global_position
	move_and_collide(target - before)
	velocity = (global_position - before) / maxf(delta, 0.0001)
	if input.y > 0.15 and y <= foot.y + 0.001:
		_end_rappel()
		return
	_weapon_clearance = _close_to_wall()
	aiming = Input.is_action_pressed("aim") and not weapon().reloading() and _weapon_clearance < 0.65
	if Input.is_action_pressed("fire") and bool(weapon().data.auto):
		_try_fire()
	var near := absf(global_position.y - float(_rappel.entry_y)) < 0.16
	interact_hint = "%s : Entrer par la fenêtre   %s : Lâcher la corde" % [Assets.key_label("vault"), Assets.key_label("interact")] if near else "%s / %s : Monter / descendre   %s : Lâcher" % [Assets.key_label("move_forward"), Assets.key_label("move_back"), Assets.key_label("interact")]
	_update_rope()


func _update_rope() -> void:
	var tangent: Vector3 = _rappel.tangent
	var a: Vector3 = (_rappel.anchor as Vector3) + tangent * 0.31
	var b := global_position + Vector3.UP * 0.78 + tangent * 0.29
	var line := a - b
	var axis := line.normalized()
	var x := Vector3.FORWARD.cross(axis).normalized()
	var basis := Basis(x, axis, x.cross(axis)).scaled_local(Vector3(1.0, line.length(), 1.0))
	_rope.global_transform = Transform3D(basis, (a + b) * 0.5)


func _enter_rappel_window() -> bool:
	if _rappel.is_empty() or absf(global_position.y - float(_rappel.entry_y)) >= 0.16:
		return false
	var old_height := _capsule.height
	_capsule.height = 0.97
	_col.position.y = _capsule.height * 0.5
	var motion: Vector3 = -_rappel.outward * 1.23
	if test_move(global_transform, motion, null, 0.005):
		_capsule.height = old_height
		_col.position.y = old_height * 0.5
		say("L’ouverture est obstruée.")
		return false
	move_and_collide(motion, false, 0.005)
	_end_rappel()
	Assets.play3d("vault", global_position, -4.0, 15.0)
	game.make_noise(global_position, 12.0, self)
	return true


func _end_rappel() -> void:
	_rappel = {}
	if is_instance_valid(_rope):
		_rope.visible = false
	velocity = Vector3.ZERO
	interact_hint = ""


func _ping() -> void:
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(cam.global_position, cam.global_position + aim_direction() * 80.0, Assets.BULLET_MASK, hit_exclusions())
	q.collide_with_areas = true
	var hit := space.intersect_ray(q)
	if hit.is_empty():
		return
	var col: Object = hit.collider
	if col is Area3D and (col as Area3D).has_meta("owner"):
		var c := (col as Area3D).get_meta("owner") as Combatant
		if c.side != side:
			game.spot(c, 4.0, self)
			return
	game.add_ping(hit.position, side)


# ---------------------------------------------------------------- interactions (hold F)

func _update_interaction(delta: float) -> void:
	var kind := ""
	var target: Variant = null
	var label := ""
	var duration := 0.0
	var bomb: Dictionary = game.bomb_near(global_position, 1.8)
	if side == Catalog.Side.ATTACK:
		if carries_defuser and not bomb.is_empty() and game.phase == "action" and not game.planted:
			kind = "plant"
			target = bomb
			label = "Poser le désamorceur sur la bombe " + str(bomb.letter)
			duration = 7.0
	else:
		if game.planted and game.defuser_node and is_instance_valid(game.defuser_node) and global_position.distance_to(game.defuser_node.global_position) < 1.8:
			kind = "disable"
			target = game.defuser_node
			label = "Désactiver le désamorceur"
			duration = 7.0
		else:
			var panel := _facing_panel()
			if panel and game.reinforcements[side] > 0:
				kind = "reinforce"
				target = panel
				label = "Renforcer le mur (%d restants)" % game.reinforcements[side]
				duration = 1.5 if op_id == "rempart" else 3.0
			else:
				var slot: Dictionary = house.barricade_slot_near(global_position, 1.3)
				if not slot.is_empty() and barricades_left > 0 and (slot.node == null or not is_instance_valid(slot.node) or (slot.node as Destructible).is_open()):
					kind = "barricade"
					target = slot
					label = "Barricader (%d)" % barricades_left
					duration = 1.5
	interact_hint = ("Maintenir %s : %s" % [Assets.key_label("interact"), label]) if kind != "" else ""
	if kind == "":
		var door := house.door_facing(cam.global_position, aim_direction())
		if door:
			interact_hint = "%s : %s la porte" % [Assets.key_label("interact"), "Fermer" if door.is_open else "Ouvrir"]
			if Input.is_action_just_pressed("interact"):
				door.toggle(global_position)
	if kind == "" or not Input.is_action_pressed("interact"):
		if busy_action != "":
			busy_action = ""
		_interact_kind = ""
		interact_progress = 0.0
		interact_label = ""
		return
	if kind != _interact_kind or target != _interact_target:
		_interact_kind = kind
		_interact_target = target
		_interact_time = 0.0
		if kind == "plant":
			Assets.play3d("plant_start", global_position, 0.0, 30.0)
	busy_action = kind
	crouching = kind in ["plant", "disable"]
	_interact_time += delta
	interact_progress = _interact_time / duration
	interact_label = label
	if kind == "plant" or kind == "disable":
		game.make_noise(global_position, 14.0, self)
	if _interact_time >= duration:
		match kind:
			"plant":
				game.plant(self, target)
			"disable":
				game.disable(self)
			"reinforce":
				if (target as Destructible).can_reinforce():
					game.reinforcements[side] -= 1
					(target as Destructible).reinforce(global_position)
					score += 10
			"barricade":
				house.place_barricade(target)
				barricades_left -= 1
		busy_action = ""
		_interact_kind = ""
		interact_progress = 0.0


func _facing_panel() -> Destructible:
	var space := get_world_3d().direct_space_state
	var from := cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from + aim_direction() * INTERACT_RANGE, Assets.L_WORLD, [get_rid()])
	var hit := space.intersect_ray(q)
	if hit.is_empty() or not (hit.collider is Destructible):
		return null
	var d := hit.collider as Destructible
	return d if d.can_reinforce() else null


# ---------------------------------------------------------------- damage, death, spectating

func on_landed(speed: float) -> void:
	_land_dip = clampf((speed - 3.0) / 8.0, 0.15, 0.7)


func on_suppressed(_amount: float, at: Vector3) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if now - _whiz_at > 0.07:
		_whiz_at = now
		Assets.play3d("whiz", at, -2.0, 14.0, randf_range(0.9, 1.15))


func on_damaged(_amount: float, attacker: Combatant) -> void:
	damage_flash = 1.0
	if attacker:
		damage_dir = attacker.global_position - global_position
	Assets.play2d("hurt", -4.0)


func die(killer: Combatant, headshot := false) -> void:
	_end_rappel()
	release_gadget()
	super.die(killer, headshot)
	mode = "dead"
	_apply_view()
	_next_spectate(1)


func _next_spectate(dir: int) -> void:
	var mates: Array = game.alive_of(side)
	if mates.is_empty():
		spectate_target = null
		return
	var i := mates.find(spectate_target)
	spectate_target = mates[(i + dir + mates.size()) % mates.size()]


func _update_spectate(_delta: float) -> void:
	if spectate_target == null or not is_instance_valid(spectate_target) or not spectate_target.alive:
		_next_spectate(1)
		if spectate_target == null:
			cam.global_position = global_position + Vector3(0, 3, 3)
			return
	var t := spectate_target
	var yaw := t.rotation.y + _spectate_yaw
	var back := Vector3(sin(yaw), 0, cos(yaw)) * 2.6
	var target := t.global_position + Vector3(0, 1.6, 0)
	var desired := target + back + Vector3(0, 0.5, 0)
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(target, desired, Assets.L_WORLD)
	var hit := space.intersect_ray(q)
	if not hit.is_empty():
		desired = (hit.position as Vector3).lerp(target, 0.15)
	cam.global_position = desired
	cam.look_at(target, Vector3.UP)
