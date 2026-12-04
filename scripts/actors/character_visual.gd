class_name CharacterVisual
extends Node3D
## Third-person operator: Quaternius base body in a combat suit, tactical gear, a gun in the hands,
## and Universal Animation Library moves (walk, run, crouch, aim, kneel, death).

const UNIFORM_SHADER := preload("res://scripts/actors/uniform.gdshader")
const UPPER_BONES := ["spine_01", "spine_02", "spine_03", "neck_01", "Head", "clavicle_l", "upperarm_l",
	"lowerarm_l", "hand_l", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r"]
const FACE := {
	"Male": [Vector4(0.0, 0.0, 0.345, 0.36), Vector4(0.23, 0.31, 0.5, 0.49), Vector4(0.36, 0.0, 0.76, 0.32)],
	"Female": [Vector4(0.0, 0.0, 0.36, 0.335), Vector4(0.25, 0.3, 0.47, 0.46), Vector4(0.33, 0.0, 0.72, 0.3)],
}

var aim_pitch := 0.0
var model: Node3D
var skeleton: Skeleton3D
var tree: AnimationTree
var player: AnimationPlayer
var gun: Node3D
var _gun_id := ""
var _hand_idx := -1
var _layer := Assets.R_WORLD
var _dead := false
var _gear_items: Array = []


func build(suit: Color, accent: Color, female: bool, render_layer := Assets.R_WORLD) -> void:
	_layer = render_layer
	var kind := "Female" if female else "Male"
	model = Assets.scene(Assets.CHARS + "Base Characters/Godot - UE/Superhero_%s_FullBody.gltf" % kind).instantiate()
	model.rotation.y = PI
	add_child(model)
	skeleton = model.find_child("Skeleton3D", true, false) as Skeleton3D
	_hand_idx = skeleton.find_bone("hand_r")
	for mi in skeleton.get_children():
		if mi is MeshInstance3D:
			var m := mi as MeshInstance3D
			var base := m.mesh.surface_get_material(0) as StandardMaterial3D
			if base and base.resource_name.begins_with("MI_Superhero"):
				var sm := ShaderMaterial.new()
				sm.shader = UNIFORM_SHADER
				sm.set_shader_parameter("albedo_tex", base.albedo_texture)
				sm.set_shader_parameter("normal_tex", base.normal_texture)
				sm.set_shader_parameter("suit", suit)
				sm.set_shader_parameter("glove", Color(0.07, 0.07, 0.08))
				sm.set_shader_parameter("face_rect", FACE[kind][0])
				sm.set_shader_parameter("ear_rect", FACE[kind][1])
				sm.set_shader_parameter("hand_rect", FACE[kind][2])
				m.material_override = sm
			elif base and base.resource_name.begins_with("MI_Hair"):
				m.visible = false
	_gear(suit, accent)
	_animations()
	Assets.set_render_layer(self, render_layer)


## Transform of the skeleton in this node's space (rest pose).
func _skel_to_self() -> Transform3D:
	var xf := Transform3D.IDENTITY
	var n: Node = skeleton
	var chain: Array = []
	while n != self and n != null:
		if n is Node3D:
			chain.push_front((n as Node3D).transform)
		n = n.get_parent()
	for t in chain:
		xf = xf * (t as Transform3D)
	return xf


## Gear follows a bone without its scale (the animations and the body do not use the same bone scales).
func _attach(bone: String, mesh: Mesh, mat: Material, self_offset: Vector3, size_basis := Basis()) -> void:
	var idx := skeleton.find_bone(bone)
	if idx < 0:
		return
	var bone_self := _skel_to_self() * skeleton.get_bone_global_rest(idx)
	bone_self.basis = bone_self.basis.orthonormalized()
	var desired := Transform3D(size_basis, bone_self.origin + self_offset)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	add_child(mi)
	mi.transform = desired
	_gear_items.append([mi, idx, bone_self.affine_inverse() * desired])


func _gear(suit: Color, accent: Color) -> void:
	var dark := Assets.flat(suit.darkened(0.45), 0.8)
	var acc := Assets.flat(accent, 0.6)
	var helmet := SphereMesh.new()
	helmet.radius = 0.118
	helmet.height = 0.17
	helmet.is_hemisphere = true
	_attach("Head", helmet, dark, Vector3(0, 0.06, 0.012), Basis().scaled(Vector3(1.0, 1.0, 1.12)))
	var visor := BoxMesh.new()
	visor.size = Vector3(0.18, 0.03, 0.03)
	_attach("Head", visor, Assets.flat(Color(0.05, 0.05, 0.06), 0.2, 0.6), Vector3(0, 0.06, -0.11))
	var vest := BoxMesh.new()
	vest.size = Vector3(0.38, 0.4, 0.27)
	_attach("spine_03", vest, dark, Vector3(0, -0.06, 0.0))
	var plate := BoxMesh.new()
	plate.size = Vector3(0.3, 0.26, 0.04)
	_attach("spine_03", plate, acc, Vector3(0, -0.04, -0.15))
	var pouch := BoxMesh.new()
	pouch.size = Vector3(0.09, 0.11, 0.06)
	for x in [-0.12, 0.0, 0.12]:
		_attach("spine_02", pouch, dark, Vector3(x, 0.0, -0.17))
	var pack := BoxMesh.new()
	pack.size = Vector3(0.3, 0.34, 0.14)
	_attach("spine_03", pack, dark, Vector3(0, -0.1, 0.2))
	var pad := BoxMesh.new()
	pad.size = Vector3(0.11, 0.12, 0.05)
	_attach("calf_l", pad, dark, Vector3(0, 0.04, -0.07))
	_attach("calf_r", pad, dark, Vector3(0, 0.04, -0.07))
	var boot := BoxMesh.new()
	boot.size = Vector3(0.12, 0.13, 0.27)
	var leather := Assets.flat(Color(0.09, 0.08, 0.07), 0.75)
	_attach("foot_l", boot, leather, Vector3(0, -0.04, -0.05))
	_attach("foot_r", boot, leather, Vector3(0, -0.04, -0.05))
	var band := BoxMesh.new()
	band.size = Vector3(0.1, 0.06, 0.1)
	_attach("upperarm_l", band, acc, Vector3(0, -0.05, 0))


func _animations() -> void:
	var lib := Assets.anim_library()
	player = AnimationPlayer.new()
	player.name = "DeathPlayer"
	model.add_child(player)
	player.add_animation_library("", lib)
	player.active = false
	tree = AnimationTree.new()
	model.add_child(tree)
	tree.add_animation_library("", lib)
	var bt := AnimationNodeBlendTree.new()
	var loco := AnimationNodeBlendSpace1D.new()
	for pair in [["Idle", 0.0], ["Walk", 1.6], ["Jog_Fwd", 3.6], ["Sprint", 6.0]]:
		var a := AnimationNodeAnimation.new()
		a.animation = pair[0]
		loco.add_blend_point(a, pair[1], -1, StringName(pair[0]))
	loco.min_space = 0.0
	loco.max_space = 6.0
	var crouch := AnimationNodeBlendSpace1D.new()
	for pair in [["Crouch_Idle", 0.0], ["Crouch_Fwd", 1.6]]:
		var a := AnimationNodeAnimation.new()
		a.animation = pair[0]
		crouch.add_blend_point(a, pair[1], -1, StringName(pair[0]))
	crouch.min_space = 0.0
	crouch.max_space = 2.0
	bt.add_node("loco", loco)
	bt.add_node("crouch", crouch)
	bt.add_node("cb", AnimationNodeBlend2.new())
	bt.connect_node("cb", 0, "loco")
	bt.connect_node("cb", 1, "crouch")
	var aim := AnimationNodeAnimation.new()
	aim.animation = "Pistol_Aim_Neutral"
	bt.add_node("aim", aim)
	var up := AnimationNodeBlend2.new()
	up.filter_enabled = true
	for b in UPPER_BONES:
		up.set_filter_path(NodePath("Armature/Skeleton3D:" + b), true)
	bt.add_node("up", up)
	bt.connect_node("up", 0, "cb")
	bt.connect_node("up", 1, "aim")
	var kneel := AnimationNodeAnimation.new()
	kneel.animation = "Fixing_Kneeling"
	bt.add_node("kneel_anim", kneel)
	bt.add_node("kneel", AnimationNodeBlend2.new())
	bt.connect_node("kneel", 0, "up")
	bt.connect_node("kneel", 1, "kneel_anim")
	var punch := AnimationNodeAnimation.new()
	punch.animation = "Punch_Jab"
	bt.add_node("punch", punch)
	var shot := AnimationNodeOneShot.new()
	shot.filter_enabled = true
	for b in UPPER_BONES:
		shot.set_filter_path(NodePath("Armature/Skeleton3D:" + b), true)
	shot.fadein_time = 0.08
	shot.fadeout_time = 0.15
	bt.add_node("act", shot)
	bt.connect_node("act", 0, "kneel")
	bt.connect_node("act", 1, "punch")
	bt.connect_node("output", 0, "act")
	tree.tree_root = bt
	tree.active = true
	tree.set("parameters/up/blend_amount", 1.0)


func set_weapon(weapon_id: String) -> void:
	if weapon_id == _gun_id:
		return
	_gun_id = weapon_id
	if gun:
		gun.queue_free()
	gun = Assets.gun(weapon_id, _layer)
	add_child(gun)


func update_anim(speed: float, crouching: bool, busy: String, alive: bool) -> void:
	if not alive or _dead or tree == null:
		return
	tree.set("parameters/loco/blend_position", speed)
	tree.set("parameters/crouch/blend_position", speed)
	var cb: float = tree.get("parameters/cb/blend_amount")
	tree.set("parameters/cb/blend_amount", move_toward(cb, 1.0 if crouching else 0.0, 0.12))
	var kneel_target := 1.0 if busy in ["plant", "disable", "reinforce", "barricade"] else 0.0
	var kn: float = tree.get("parameters/kneel/blend_amount")
	tree.set("parameters/kneel/blend_amount", move_toward(kn, kneel_target, 0.1))


func action(_anim: String) -> void:
	if tree and not _dead:
		tree.set("parameters/act/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)


func flash() -> void:
	if gun and gun.has_meta("muzzle"):
		Effects.muzzle_flash(gun, gun.get_meta("muzzle"), _layer)


func play_death() -> void:
	_dead = true
	tree.active = false
	player.active = true
	player.play("Death01")
	if gun:
		var tw := create_tween()
		tw.tween_property(gun, "position", gun.position + Vector3(0, -0.9, 0), 0.6)


func _process(_delta: float) -> void:
	if skeleton == null:
		return
	var skel_xf := skeleton.global_transform
	for g in _gear_items:
		var bp := skel_xf * skeleton.get_bone_global_pose(g[1])
		bp.basis = bp.basis.orthonormalized()
		(g[0] as MeshInstance3D).global_transform = bp * (g[2] as Transform3D)
	if gun == null or _dead:
		return
	var hand := skeleton.global_transform * skeleton.get_bone_global_pose(_hand_idx)
	var basis := global_transform.basis.orthonormalized() * Basis(Vector3.RIGHT, aim_pitch)
	var len: float = Catalog.WEAPONS[_gun_id].length
	gun.global_transform = Transform3D(basis, hand.origin + basis * Vector3(-0.02, 0.05, -len * 0.22))
