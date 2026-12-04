extends Node
## Autoload "Assets": input map, settings, materials, models, guns and sounds.

# Physics layers (bit values).
const L_WORLD := 1
const L_BODY := 2
const L_HITBOX := 4
const L_BARRICADE := 8
const L_GADGET := 16
const L_DRONE := 32
const BULLET_MASK := L_WORLD | L_HITBOX | L_BARRICADE | L_GADGET | L_DRONE
const SIGHT_MASK := L_WORLD | L_BARRICADE

# Render layers (bit values).
const R_WORLD := 1
const R_VIEWMODEL := 2
const R_SELF := 4
const R_DRONE := 8

const PH := "res://assets/polyhaven/"
const OWN := "res://assets/breche/"
const GUNS := "res://assets/quaternius/guns/FBX/"
const CHARS := "res://assets/quaternius/chars/Universal Base Characters[Standard]/"
const UAL := "res://assets/quaternius/anim/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb"

var settings := {
	"sensitivity": 0.12,
	"fov": 85.0,
	"volume": 0.8,
	"difficulty": 1,
	"bots_fill": true,
}

var _scenes := {}
var _materials := {}
var _textures := {}
var _sounds := {}
var _anim_lib: AnimationLibrary


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_setup_inputs()
	load_settings()


# ---------------------------------------------------------------- input

func _setup_inputs() -> void:
	# Physical keys: the WASD positions are ZQSD on an AZERTY keyboard, so both layouts work.
	var keys := {
		"move_forward": [KEY_W], "move_back": [KEY_S], "move_left": [KEY_A], "move_right": [KEY_D],
		"sprint": [KEY_SHIFT], "crouch": [KEY_C, KEY_CTRL], "vault": [KEY_SPACE],
		"lean_left": [KEY_Q], "lean_right": [KEY_E], "reload": [KEY_R], "interact": [KEY_F],
		"melee": [KEY_V], "primary": [KEY_1], "secondary": [KEY_2], "gadget_unique": [KEY_3],
		"gadget_extra": [KEY_4], "drone": [KEY_5], "scoreboard": [KEY_TAB], "pause": [KEY_ESCAPE],
		"fast_forward": [KEY_N], "ping": [KEY_T],
	}
	for action in keys:
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		for k in keys[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = k
			InputMap.action_add_event(action, ev)
	var mouse := {"fire": MOUSE_BUTTON_LEFT, "aim": MOUSE_BUTTON_RIGHT}
	for action in mouse:
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		var mb := InputEventMouseButton.new()
		mb.button_index = mouse[action]
		InputMap.action_add_event(action, mb)


## The key name as printed on the player's own keyboard layout.
func key_label(action: String) -> String:
	var events := InputMap.action_get_events(action)
	if events.is_empty():
		return "?"
	var ev := events[0]
	if ev is InputEventKey:
		var code := DisplayServer.keyboard_get_keycode_from_physical((ev as InputEventKey).physical_keycode)
		return OS.get_keycode_string(code)
	if ev is InputEventMouseButton:
		return "Clic gauche" if (ev as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT else "Clic droit"
	return "?"


# ---------------------------------------------------------------- settings

func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load("user://settings.cfg") == OK:
		for k in settings:
			settings[k] = cfg.get_value("settings", k, settings[k])
	apply_volume()


func save_settings() -> void:
	var cfg := ConfigFile.new()
	for k in settings:
		cfg.set_value("settings", k, settings[k])
	cfg.save("user://settings.cfg")
	apply_volume()


func apply_volume() -> void:
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(float(settings.volume), 0.001)))


# ---------------------------------------------------------------- textures and materials

func tex(id: String, map: String) -> Texture2D:
	var key := id + "/" + map
	if not _textures.has(key):
		_textures[key] = load("%stextures/%s/%s_%s_1k.jpg" % [PH, id, id, map])
	return _textures[key]


## PBR material from a Poly Haven texture set (diffuse, OpenGL normal, AO/roughness/metal).
func pbr(id: String, uv_scale := 1.0, world_triplanar := true, tint := Color.WHITE) -> StandardMaterial3D:
	var key := "%s|%s|%s|%s" % [id, uv_scale, world_triplanar, tint]
	if _materials.has(key):
		return _materials[key]
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex(id, "diff")
	m.albedo_color = tint
	m.normal_enabled = true
	m.normal_texture = tex(id, "nor_gl")
	m.roughness_texture = tex(id, "arm")
	m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
	m.metallic = 1.0
	m.metallic_texture = tex(id, "arm")
	m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
	m.ao_enabled = true
	m.ao_texture = tex(id, "arm")
	m.ao_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if world_triplanar:
		m.uv1_triplanar = true
		m.uv1_world_triplanar = true
		m.uv1_triplanar_sharpness = 8.0
	m.uv1_scale = Vector3.ONE * uv_scale
	_materials[key] = m
	return m


func flat(color: Color, roughness := 0.7, metallic := 0.0, emission := Color.BLACK) -> StandardMaterial3D:
	var key := "flat|%s|%s|%s|%s" % [color, roughness, metallic, emission]
	if _materials.has(key):
		return _materials[key]
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = roughness
	m.metallic = metallic
	if color.a < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if emission != Color.BLACK:
		m.emission_enabled = true
		m.emission = emission
		m.emission_energy_multiplier = 2.0
	_materials[key] = m
	return m


# ---------------------------------------------------------------- models

func scene(path: String) -> PackedScene:
	if not _scenes.has(path):
		_scenes[path] = load(path)
	return _scenes[path]


## One of the game's own models (tools/blender/build_models.py), facing -Z.
func model(id: String) -> Node3D:
	return scene(OWN + id + ".glb").instantiate()


## Recolours the "Tint_Main" and "Tint_Accent" surfaces of an own model (team and operator colours).
func tint(node: Node, main: Material, accent: Material = null) -> void:
	for n in node.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i)
			if mat == null:
				continue
			if mat.resource_name.begins_with("Tint_Main"):
				mi.set_surface_override_material(i, main)
			elif accent != null and mat.resource_name.begins_with("Tint_Accent"):
				mi.set_surface_override_material(i, accent)


## A Poly Haven model at real scale. With `collide`, a static box matching its bounds is added.
func prop(id: String, collide := false, layer := L_WORLD, height := 0.0) -> Node3D:
	var inst: Node3D = scene("%smodels/%s/%s.gltf" % [PH, id, id]).instantiate()
	if height > 0.0:
		inst.scale = Vector3.ONE * (height / maxf(aabb_of(inst).size.y, 0.01))
	if collide:
		var root := StaticBody3D.new()
		root.collision_layer = layer
		root.collision_mask = 0
		root.add_child(inst)
		var box := aabb_of(inst)
		box = AABB(box.position * inst.scale, box.size * inst.scale)
		var shape := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = box.size.max(Vector3.ONE * 0.05)
		shape.shape = bs
		shape.position = box.get_center()
		root.add_child(shape)
		return root
	return inst


func aabb_of(node: Node) -> AABB:
	var acc: Array = []
	_collect_aabb(node, Transform3D.IDENTITY, acc, true)
	return acc[0] if acc.size() > 0 else AABB()


func _collect_aabb(n: Node, xf: Transform3D, acc: Array, is_root: bool) -> void:
	var t := xf
	if n is Node3D and not is_root:
		t = xf * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh:
		var a: AABB = t * (n as MeshInstance3D).mesh.get_aabb()
		if acc.is_empty():
			acc.append(a)
		else:
			acc[0] = acc[0].merge(a)
	for c in n.get_children():
		_collect_aabb(c, t, acc, false)


## Gun model, length normalised, barrel along -Z, centred on its bounding box.
## Its metadata "muzzle" is the barrel tip in the returned node's space.
func gun(weapon_id: String, render_layer := R_WORLD) -> Node3D:
	var w: Dictionary = Catalog.WEAPONS[weapon_id]
	var src: String = w.model
	var inner: Node3D
	if src.begins_with("q:"):
		inner = scene(GUNS + src.substr(2) + ".fbx").instantiate()
		_tune_gun_materials(inner)
	else:
		inner = scene("%smodels/%s/%s.gltf" % [PH, src.substr(3), src.substr(3)]).instantiate()
	var box := aabb_of(inner)
	var s: float = float(w.length) / maxf(box.size.x, 0.001)
	var root := Node3D.new()
	root.name = "Gun_" + weapon_id
	var pivot := Node3D.new()
	root.add_child(pivot)
	pivot.add_child(inner)
	inner.position = -box.get_center()
	pivot.scale = Vector3.ONE * s
	pivot.rotation.y = PI / 2.0
	var muzzle_y := box.size.y * 0.22 * s
	root.set_meta("muzzle", Vector3(0, muzzle_y, -float(w.length) * 0.5))
	root.set_meta("height", box.size.y * s)
	set_render_layer(root, render_layer)
	return root


func _tune_gun_materials(n: Node) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var base := mi.mesh.surface_get_material(i) as StandardMaterial3D
			if base == null:
				continue
			var key := "gun|" + base.resource_name + str(base.albedo_color)
			if not _materials.has(key):
				var m := base.duplicate() as StandardMaterial3D
				var lname := base.resource_name.to_lower()
				if lname.contains("wood"):
					m.metallic = 0.0
					m.roughness = 0.62
				elif lname.contains("light") or lname == "metal":
					m.metallic = 0.85
					m.roughness = 0.32
				else:
					m.metallic = 0.55
					m.roughness = 0.42
				m.normal_enabled = true
				m.normal_texture = tex("metal_plate_02", "nor_gl")
				m.normal_scale = 0.35
				m.uv1_triplanar = true
				m.uv1_scale = Vector3.ONE * 3.0
				_materials[key] = m
			mi.set_surface_override_material(i, _materials[key])
	for c in n.get_children():
		_tune_gun_materials(c)


func set_render_layer(n: Node, layer: int) -> void:
	if n is VisualInstance3D:
		(n as VisualInstance3D).layers = layer
	if n is GeometryInstance3D and layer == R_VIEWMODEL:
		(n as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for c in n.get_children():
		set_render_layer(c, layer)


func anim_library() -> AnimationLibrary:
	if _anim_lib:
		return _anim_lib
	var src: Node = scene(UAL).instantiate()
	var ap := src.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_anim_lib = AnimationLibrary.new()
	for anim_name in ap.get_animation_list():
		var a: Animation = ap.get_animation(anim_name)
		if anim_name in ["Idle", "Walk", "Jog_Fwd", "Sprint", "Crouch_Idle", "Crouch_Fwd", "Pistol_Aim_Neutral", "Pistol_Idle", "Fixing_Kneeling"]:
			a.loop_mode = Animation.LOOP_LINEAR
		_anim_lib.add_animation(anim_name, a)
	src.free()
	return _anim_lib


# ---------------------------------------------------------------- sounds

func sfx(sound_name: String) -> AudioStream:
	if not _sounds.has(sound_name):
		var path := "res://sounds/%s.wav" % sound_name
		_sounds[sound_name] = load(path) if ResourceLoader.exists(path) else null
	return _sounds[sound_name]


## Positional one-shot sound. max_distance in metres.
func play3d(sound_name: String, pos: Vector3, volume_db := 0.0, max_distance := 40.0, pitch := 1.0) -> void:
	var stream := sfx(sound_name)
	var tree := get_tree()
	if stream == null or tree.current_scene == null:
		return
	var p := AudioStreamPlayer3D.new()
	p.stream = stream
	p.volume_db = volume_db
	p.max_distance = max_distance
	p.unit_size = 6.0
	p.pitch_scale = pitch * randf_range(0.95, 1.05)
	p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
	tree.current_scene.add_child(p)
	p.global_position = pos
	p.play()
	p.finished.connect(p.queue_free)


func play2d(sound_name: String, volume_db := 0.0, pitch := 1.0) -> void:
	var stream := sfx(sound_name)
	var tree := get_tree()
	if stream == null or tree.current_scene == null:
		return
	var p := AudioStreamPlayer.new()
	p.stream = stream
	p.volume_db = volume_db
	p.pitch_scale = pitch
	tree.current_scene.add_child(p)
	p.play()
	p.finished.connect(p.queue_free)
