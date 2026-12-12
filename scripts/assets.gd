extends Node
## Autoload "Assets": input map, settings, materials, models, guns and sounds.

# Physics layers (bit values).
const L_WORLD := 1
const L_BODY := 2
const L_HITBOX := 4
const L_BARRICADE := 8
const L_GADGET := 16
const L_DRONE := 32
const L_AUDIO := 64  # room volumes giving their reverb to the sounds played inside
const L_PROP := 128  # loose props (cardboard boxes, chairs): pushed, shot and blown about
const BULLET_MASK := L_WORLD | L_HITBOX | L_BARRICADE | L_GADGET | L_DRONE | L_PROP
## What muffles a sound between its source and the listener.
const OCCLUDE_MASK := L_WORLD | L_BARRICADE
const SIGHT_MASK := L_WORLD | L_BARRICADE

# Render layers (bit values).
const R_WORLD := 1
const R_VIEWMODEL := 2
const R_SELF := 4
const R_DRONE := 8

const PH := "res://assets/polyhaven/"
const OWN := "res://assets/breche/"
const OPERATOR := "res://assets/breche/operator.glb"

var settings := {
	"sensitivity": 0.12,
	"fov": 85.0,
	"volume": 0.8,
	"difficulty": 1,
	"bots_fill": true,
	"quality": 2,
}

var _scenes := {}
var _materials := {}
var _textures := {}
var _sounds := {}
var _anim_lib: AnimationLibrary


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_setup_inputs()
	_setup_audio()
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
		var code := (ev as InputEventKey).physical_keycode
		if DisplayServer.get_name() != "headless":
			code = DisplayServer.keyboard_get_keycode_from_physical(code)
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


## Graphics quality 0 (low), 1 (medium), 2 (high), 3 (ultra): resolution scale, anti-aliasing, shadows,
## the costly screen effects, and at ultra real-time global illumination (SDFGI) instead of SSIL.
## Applied live to whatever is in the scene tree.
func apply_graphics() -> void:
	var q := clampi(int(settings.quality), 0, 3)
	var root := get_tree().root
	root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if q == 0 else Viewport.SCALING_3D_MODE_BILINEAR
	root.scaling_3d_scale = 0.75 if q == 0 else 1.0
	root.msaa_3d = Viewport.MSAA_2X if q >= 2 else Viewport.MSAA_DISABLED
	root.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if q == 0 else Viewport.SCREEN_SPACE_AA_SMAA
	root.positional_shadow_atlas_size = 4096 if q >= 2 else 2048
	RenderingServer.directional_shadow_atlas_set_size(4096 if q >= 2 else 2048, true)
	RenderingServer.environment_set_ssao_quality(
		[RenderingServer.ENV_SSAO_QUALITY_LOW, RenderingServer.ENV_SSAO_QUALITY_MEDIUM, RenderingServer.ENV_SSAO_QUALITY_HIGH, RenderingServer.ENV_SSAO_QUALITY_HIGH][q],
		q < 2, 0.5, 2, 50.0, 300.0)
	for we in get_tree().get_nodes_in_group("world_env"):
		var env := (we as WorldEnvironment).environment
		env.ssao_enabled = q >= 1
		env.ssil_enabled = q == 2
		env.volumetric_fog_enabled = q >= 2
		env.sdfgi_enabled = q >= 3
		env.ssr_enabled = q >= 2
		if q >= 3:
			env.sdfgi_use_occlusion = true
			env.sdfgi_cascades = 4
			env.sdfgi_min_cell_size = 0.15
			env.sdfgi_energy = 0.9
	for l in get_tree().get_nodes_in_group("room_light"):
		(l as Light3D).shadow_enabled = q >= 1
	var soft: int = [RenderingServer.SHADOW_QUALITY_HARD, RenderingServer.SHADOW_QUALITY_SOFT_LOW, RenderingServer.SHADOW_QUALITY_SOFT_HIGH, RenderingServer.SHADOW_QUALITY_SOFT_ULTRA][q]
	RenderingServer.directional_soft_shadow_filter_set_quality(soft)
	RenderingServer.positional_soft_shadow_filter_set_quality(soft)
	for n in get_tree().get_nodes_in_group("dust"):
		(n as GPUParticles3D).visible = q >= 1
	for n in get_tree().get_nodes_in_group("grime"):
		(n as Decal).visible = q >= 1
	for vp in get_tree().get_nodes_in_group("viewmodel_vp"):
		(vp as SubViewport).msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X, Viewport.MSAA_4X][q]


## The world's look (sky, tonemap, adjustments) for the first-person arms, without the screen
## effects: the arms viewport would otherwise pay SSAO, SSIL and volumetric fog a second time.
func viewmodel_environment(world: Environment) -> Environment:
	if world == null:
		return null
	var env := world.duplicate() as Environment
	env.ssao_enabled = false
	env.ssil_enabled = false
	env.ssr_enabled = false
	env.sdfgi_enabled = false
	env.volumetric_fog_enabled = false
	env.ssr_enabled = false
	env.fog_enabled = false
	return env


# ---------------------------------------------------------------- textures and materials

func tex(id: String, map: String) -> Texture2D:
	var key := id + "/" + map
	if not _textures.has(key):
		_textures[key] = load("%stextures/%s/%s_%s_2k.jpg" % [PH, id, id, map])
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


## Recolours the "Tint_Main", "Tint_Accent" and "Tint_Suit" surfaces of an own model (team and operator colours).
func tint(node: Node, main: Material, accent: Material = null, suit: Material = null) -> void:
	for n in node.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i)
			if mat == null:
				continue
			var want: Material = null
			if mat.resource_name.begins_with("Tint_Main"):
				want = main
			elif accent != null and mat.resource_name.begins_with("Tint_Accent"):
				want = accent
			elif suit != null and mat.resource_name.begins_with("Tint_Suit"):
				want = suit
			if want != null:
				mi.set_surface_override_material(i, _tinted(mat, want, mi.mesh, i))


## A baked model keeps its maps under the team colour. Its colour map (one atlas for the whole model)
## is kept when the part of it this surface uses is neutral grey (weave, wear), scaled so that its mean
## comes out as the tint; a coloured or unreadable one is dropped. A plain model takes the flat material.
func _tinted(original: Material, flat_mat: Material, mesh: Mesh, surface: int) -> Material:
	var src := original as BaseMaterial3D
	var flat := flat_mat as BaseMaterial3D
	if src == null or flat == null or (src.normal_texture == null and src.roughness_texture == null and src.albedo_texture == null):
		return flat_mat
	var key := "tint|%d|%s" % [src.get_instance_id(), flat.albedo_color]
	if not _materials.has(key):
		var d := src.duplicate() as BaseMaterial3D
		d.albedo_color = flat.albedo_color
		if src.albedo_texture:
			var mean := _region_mean(src.albedo_texture, mesh, surface)
			if not neutral_map(mean):
				d.albedo_texture = null
			else:
				# Shading multiplies in linear space: colour = tint / mean of the map.
				var m := mean.srgb_to_linear()
				var want := flat.albedo_color.srgb_to_linear()
				d.albedo_color = Color(want.r / maxf(m.r, 0.02), want.g / maxf(m.g, 0.02), want.b / maxf(m.b, 0.02)).linear_to_srgb()
		_materials[key] = d
	return _materials[key]


var _texture_means := {}
var _small_maps := {}


## Whether a colour map whose used part averages `mean` can stay under a tint: neutral grey only.
static func neutral_map(mean: Color) -> bool:
	return mean.r >= 0.0 and maxf(mean.r, maxf(mean.g, mean.b)) - minf(mean.r, minf(mean.g, mean.b)) <= 0.06


## Mean colour of `tex` where `surface` of `mesh` maps it (cached). Red below zero when unknown
## (no mesh data without a renderer).
func _region_mean(tex: Texture2D, mesh: Mesh, surface: int) -> Color:
	var key := "%d|%d|%d" % [tex.get_instance_id(), mesh.get_instance_id(), surface]
	if not _texture_means.has(key):
		var arrays := mesh.surface_get_arrays(surface)
		var uvs := PackedVector2Array()
		if arrays.size() > Mesh.ARRAY_TEX_UV and arrays[Mesh.ARRAY_TEX_UV] != null:
			uvs = arrays[Mesh.ARRAY_TEX_UV]
		_texture_means[key] = map_mean(tex, uvs)
	return _texture_means[key]


## Mean colour of `tex` sampled at the given UVs (up to 4000 of them). Red below zero when unknown.
func map_mean(tex: Texture2D, uvs: PackedVector2Array) -> Color:
	var mean := Color(-1, -1, -1)
	var img := _small_map(tex)
	if img != null and not uvs.is_empty():
		var w := img.get_width()
		var h := img.get_height()
		var sum := Color(0, 0, 0, 0)
		var count := 0
		for k in range(0, uvs.size(), maxi(1, floori(uvs.size() / 4000.0))):
			var uv := uvs[k]
			sum += img.get_pixel(clampi(int(fposmod(uv.x, 1.0) * w), 0, w - 1), clampi(int(fposmod(uv.y, 1.0) * h), 0, h - 1))
			count += 1
		mean = sum / float(count)
	return mean


## A 256 px decoded copy of a texture (cached), for colour sampling.
func _small_map(tex: Texture2D) -> Image:
	var id := tex.get_instance_id()
	if not _small_maps.has(id):
		var img := tex.get_image()
		if img != null and not img.is_empty():
			if img.is_compressed():
				img.decompress()
			img.convert(Image.FORMAT_RGBA8)
			img.resize(256, 256, Image.INTERPOLATE_TRILINEAR)
		else:
			img = null
		_small_maps[id] = img
	return _small_maps[id]


## A Poly Haven model (or, with `own`, one of the game's own) at real scale. With `collide`, a static
## box matching its bounds is added; with a `mass`, it is a loose prop instead (RigidBody3D on L_PROP).
func prop(id: String, collide := false, layer := L_WORLD, height := 0.0, own := false, mass := 0.0) -> Node3D:
	var inst: Node3D = model(id) if own else scene("%smodels/%s/%s.gltf" % [PH, id, id]).instantiate()
	if height > 0.0:
		inst.scale = Vector3.ONE * (height / maxf(aabb_of(inst).size.y, 0.01))
	if collide and mass > 0.0:
		var rb := RigidBody3D.new()
		rb.collision_layer = L_PROP
		rb.collision_mask = L_WORLD | L_BARRICADE | L_PROP | L_BODY
		rb.mass = mass
		rb.add_to_group("props")
		rb.add_child(inst)
		var bounds := aabb_of(inst)
		bounds = AABB(bounds.position * inst.scale, bounds.size * inst.scale)
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = bounds.size.max(Vector3.ONE * 0.05)
		cs.shape = bs
		cs.position = bounds.get_center()
		rb.add_child(cs)
		rb.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
		rb.center_of_mass = bounds.get_center() - Vector3(0, bounds.size.y * 0.15, 0)
		return rb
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


## One of the game's own guns (tools/blender/build_weapons.py): origin in the fist on the grip, barrel
## along -Z. Metadata: "muzzle", "sight" and "eject" (positions in the gun's space), "mag" and "action"
## (the moving parts, Node3D at the gun's origin), "parts_rest" (their transforms at rest).
func gun(weapon_id: String, render_layer := R_WORLD) -> Node3D:
	var root: Node3D = scene(OWN + "w_" + weapon_id + ".glb").instantiate()
	root.name = "Gun_" + weapon_id
	for key in ["Muzzle", "Sight", "Eject"]:
		var n := root.find_child("%s_%s" % [key, weapon_id], true, false) as Node3D
		if n:
			root.set_meta(key.to_lower(), relative_transform(root, n).origin)
	for key in ["Mag", "Action"]:
		var n := root.find_child("%s_%s" % [key, weapon_id], true, false) as Node3D
		if n:
			root.set_meta(key.to_lower(), n)
	# Sight glass: clear on reflex sights (the reticle shows through), darker on a magnifying scope.
	var scope := float(Catalog.WEAPONS[weapon_id].zoom) >= 2.0
	for n in root.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i)
			if mat and mat.resource_name.begins_with("W_Lens"):
				mi.set_surface_override_material(i, _lens(scope))
	set_render_layer(root, render_layer)
	return root


func _lens(scope: bool) -> StandardMaterial3D:
	var key := "lens|%s" % scope
	if _materials.has(key):
		return _materials[key]
	var m := StandardMaterial3D.new()
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(0.12, 0.2, 0.26, 0.8) if scope else Color(0.45, 0.65, 0.75, 0.1)
	m.roughness = 0.03
	m.metallic = 0.2
	m.metallic_specular = 1.0
	_materials[key] = m
	return m


## Transform of `node` in the space of its ancestor `ancestor` (works outside the scene tree).
func relative_transform(ancestor: Node, node: Node3D) -> Transform3D:
	var t := Transform3D.IDENTITY
	var n: Node = node
	while n != null and n != ancestor:
		if n is Node3D:
			t = (n as Node3D).transform * t
		n = n.get_parent()
	return t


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
	# The operator's own animations (tools/blender/build_operator.py); gestures and deaths play once.
	var src: Node = scene(OPERATOR).instantiate()
	var ap := src.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_anim_lib = AnimationLibrary.new()
	for anim_name in ap.get_animation_list():
		var a: Animation = ap.get_animation(anim_name)
		var once := anim_name.begins_with("Reload") or anim_name in ["Throw", "Melee", "Hit", "Death_F", "Death_B"]
		a.loop_mode = Animation.LOOP_NONE if once else Animation.LOOP_LINEAR
		_anim_lib.add_animation(anim_name, a)
	src.free()
	return _anim_lib


# ---------------------------------------------------------------- sounds

## Buses: sounds heard through one wall, through two or more (darker), and the room reverbs that
## House gives its rooms (Area3D on L_AUDIO): "Room" for small rooms, "Hall" for the large ones.
func _setup_audio() -> void:
	if AudioServer.get_bus_index("Muffled") >= 0:
		return
	var lp1 := AudioEffectLowPassFilter.new()
	lp1.cutoff_hz = 1100.0
	_add_bus("Muffled", [lp1])
	var lp2 := AudioEffectLowPassFilter.new()
	lp2.cutoff_hz = 420.0
	lp2.db = AudioEffectFilter.FILTER_24DB
	_add_bus("Muffled2", [lp2])
	var small := AudioEffectReverb.new()
	small.room_size = 0.32
	small.damping = 0.6
	small.spread = 0.7
	small.hipass = 0.2
	small.predelay_msec = 12.0
	small.dry = 0.0
	small.wet = 0.32
	_add_bus("Room", [small])
	var big := AudioEffectReverb.new()
	big.room_size = 0.6
	big.damping = 0.45
	big.spread = 0.8
	big.hipass = 0.15
	big.predelay_msec = 22.0
	big.dry = 0.0
	big.wet = 0.38
	_add_bus("Hall", [big])


func _add_bus(bus_name: String, effects: Array) -> void:
	var i := AudioServer.bus_count
	AudioServer.add_bus(i)
	AudioServer.set_bus_name(i, bus_name)
	AudioServer.set_bus_send(i, "Master")
	for e in effects:
		AudioServer.add_bus_effect(i, e)


## Walls, floors and barricades between a sound and the listener (the current camera), at most 3.
func walls_between(pos: Vector3) -> int:
	var cam := get_viewport().get_camera_3d()
	if cam == null or not cam.is_inside_tree():
		return 0
	var to := cam.global_position
	var from := pos
	var line := to - from
	if line.length() < 0.3:
		return 0
	from += line.normalized() * 0.15
	var space := cam.get_world_3d().direct_space_state
	var exclude: Array[RID] = []
	var count := 0
	while count < 3:
		var q := PhysicsRayQueryParameters3D.create(from, to, OCCLUDE_MASK, exclude)
		var hit := space.intersect_ray(q)
		if hit.is_empty():
			break
		count += 1
		exclude.append(hit.rid)
	return count

func sfx(sound_name: String) -> AudioStream:
	if not _sounds.has(sound_name):
		var path := "res://sounds/%s.wav" % sound_name
		_sounds[sound_name] = load(path) if ResourceLoader.exists(path) else null
	return _sounds[sound_name]


## Positional one-shot sound. max_distance in metres.
func play3d(sound_name: String, pos: Vector3, volume_db := 0.0, max_distance := 40.0, pitch := 1.0) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var stream := sfx(sound_name)
	var tree := get_tree()
	if stream == null or tree.current_scene == null:
		return
	var p := AudioStreamPlayer3D.new()
	p.stream = stream
	p.max_distance = max_distance
	p.unit_size = 6.0
	p.pitch_scale = pitch * randf_range(0.95, 1.05)
	p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
	p.area_mask = L_AUDIO
	# Heard through walls: quieter and darker, the more walls the darker.
	var walls := walls_between(pos)
	if walls == 1:
		p.bus = &"Muffled"
		volume_db -= 4.0
	elif walls >= 2:
		p.bus = &"Muffled2"
		volume_db -= 7.0 + 3.0 * (walls - 2)
	p.volume_db = volume_db
	tree.current_scene.add_child(p)
	p.global_position = pos
	p.play()
	p.finished.connect(p.queue_free)


func play2d(sound_name: String, volume_db := 0.0, pitch := 1.0) -> void:
	if DisplayServer.get_name() == "headless":
		return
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
