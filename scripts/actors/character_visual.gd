class_name CharacterVisual
extends Node3D
## Third-person operator: the game's own body, gear and animations (tools/blender/build_operator.py).
## Layers: locomotion in 8 directions (hips, spine, legs), an aim layer on the chest and arms blended
## by aim pitch and lean, one-shot gestures (reload, throw, melee, hit), work poses, and deaths.

const MODEL := "res://assets/breche/operator.glb"
const UPPER := ["chest", "neck", "head", "shoulder_l", "upper_arm_l", "forearm_l", "hand_l",
	"shoulder_r", "upper_arm_r", "forearm_r", "hand_r", "weapon"]
const LOCO := [["Idle", 0.0, 0.0], ["Walk_F", 0.0, 2.0], ["Walk_B", 0.0, -2.0], ["Walk_L", -2.0, 0.0],
	["Walk_R", 2.0, 0.0], ["Jog_F", 0.0, 3.6], ["Jog_B", 0.0, -3.6], ["Jog_L", -3.6, 0.0], ["Jog_R", 3.6, 0.0],
	["Sprint", 0.0, 5.4]]
const CROUCH := [["Crouch_Idle", 0.0, 0.0], ["Crouch_F", 0.0, 1.75], ["Crouch_B", 0.0, -1.75],
	["Crouch_L", -1.75, 0.0], ["Crouch_R", 1.75, 0.0]]
const BONE_TO_GUN := Basis(Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(0, -1, 0))
const AIM_PITCH_MAX := 1.05  # radians covered by the Aim_*_U / Aim_*_D poses
const RELOAD_LEN := {"Reload": 2.4, "Reload_Pistol": 1.6}
const KNEEL_ACTIONS := ["plant", "disable"]
const WORK_ACTIONS := ["reinforce", "barricade"]

var aim_pitch := 0.0
var lean := 0.0
var model: Node3D
var skeleton: Skeleton3D
var tree: AnimationTree
var player: AnimationPlayer
var gun: Node3D
var _gun_id := ""
var _pistol := false
var _weapon_idx := -1
var _grip := Transform3D()
var _layer := Assets.R_WORLD
var _dead := false
var _up := 1.0


## Builds the operator `op_id` (Catalog.OPERATORS). `female` only picks the body of an operator
## whose body is not fixed (the recruit).
func build(op_id: String, suit: Color, accent: Color, female := false, render_layer := Assets.R_WORLD) -> void:
	_layer = render_layer
	model = Assets.scene(MODEL).instantiate()
	add_child(model)
	skeleton = model.find_child("Skeleton3D", true, false) as Skeleton3D
	_dress(op_id, female)
	Assets.tint(model, Assets.flat(suit.darkened(0.45), 0.8), Assets.flat(accent, 0.6), Assets.flat(suit, 0.9))
	# The weapon bone: origin in the fist on the grip, +Y along the barrel, +Z up (Blender bone axes).
	_weapon_idx = skeleton.find_bone("weapon")
	player = model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	player.active = false
	_animations()
	Assets.set_render_layer(self, render_layer)


## Keeps the body, head and gear of one character and frees every other mesh of the model.
## Each character has its own Gear_<look> and Head_<look> (the recruit: Head_recrue_m or _f);
## a model without them has one shared Gear.
func _dress(op_id: String, female: bool) -> void:
	var info: Dictionary = Catalog.OPERATORS.get(op_id, {})
	var look: String = info.get("look", op_id)
	var body: String = info.get("body", "")
	if body != "":
		female = body == "F"
	var meshes := {}
	for n in skeleton.get_children():
		if n is MeshInstance3D:
			meshes[String(n.name)] = n
	var keep := ["Body_F" if female else "Body_M", "Gear_" + look if meshes.has("Gear_" + look) else "Gear"]
	for head in ["Head_%s_%s" % [look, "f" if female else "m"], "Head_" + look]:
		if meshes.has(head):
			keep.append(head)
			break
	for mesh_name: String in meshes:
		if mesh_name not in keep:
			var mi: Node = meshes[mesh_name]
			skeleton.remove_child(mi)
			mi.free()


## Names of the meshes this visual shows, for the tests.
func mesh_names() -> PackedStringArray:
	var out := PackedStringArray()
	for n in skeleton.get_children():
		if n is MeshInstance3D:
			out.append(String(n.name))
	return out


func _blend_space(points: Array) -> AnimationNodeBlendSpace2D:
	var bs := AnimationNodeBlendSpace2D.new()
	bs.min_space = Vector2(-6, -6)
	bs.max_space = Vector2(6, 6)
	for p in points:
		var a := AnimationNodeAnimation.new()
		a.animation = p[0]
		bs.add_blend_point(a, Vector2(p[1], p[2]), -1, StringName(p[0]))
	return bs


func _aim_space(prefix: String) -> AnimationNodeBlendSpace2D:
	var bs := AnimationNodeBlendSpace2D.new()
	bs.min_space = Vector2(-1, -1)
	bs.max_space = Vector2(1, 1)
	for l in [["L", -1.0], ["C", 0.0], ["R", 1.0]]:
		for p in [["D", -1.0], ["M", 0.0], ["U", 1.0]]:
			var a := AnimationNodeAnimation.new()
			a.animation = "%s_%s_%s" % [prefix, l[0], p[0]]
			bs.add_blend_point(a, Vector2(l[1], p[1]), -1, StringName(a.animation))
	return bs


func _filtered(node: AnimationNode) -> void:
	node.filter_enabled = true
	for b in UPPER:
		node.set_filter_path(NodePath("Armature/Skeleton3D:" + b), true)


func _one_shot(bt: AnimationNodeBlendTree, node_name: String, anim: String, input: String) -> String:
	var a := AnimationNodeAnimation.new()
	a.animation = anim
	bt.add_node(node_name + "_anim", a)
	bt.add_node(node_name + "_speed", AnimationNodeTimeScale.new())
	bt.connect_node(node_name + "_speed", 0, node_name + "_anim")
	var shot := AnimationNodeOneShot.new()
	shot.fadein_time = 0.12
	shot.fadeout_time = 0.2
	_filtered(shot)
	bt.add_node(node_name, shot)
	bt.connect_node(node_name, 0, input)
	bt.connect_node(node_name, 1, node_name + "_speed")
	return node_name


func _animations() -> void:
	tree = AnimationTree.new()
	model.add_child(tree)
	tree.add_animation_library("", Assets.anim_library())
	var bt := AnimationNodeBlendTree.new()
	bt.add_node("loco", _blend_space(LOCO))
	bt.add_node("crouch", _blend_space(CROUCH))
	bt.add_node("cb", AnimationNodeBlend2.new())
	bt.connect_node("cb", 0, "loco")
	bt.connect_node("cb", 1, "crouch")
	bt.add_node("aim_rifle", _aim_space("Aim"))
	bt.add_node("aim_pistol", _aim_space("PAim"))
	bt.add_node("aim", AnimationNodeBlend2.new())
	bt.connect_node("aim", 0, "aim_rifle")
	bt.connect_node("aim", 1, "aim_pistol")
	var up := AnimationNodeBlend2.new()
	_filtered(up)
	bt.add_node("up", up)
	bt.connect_node("up", 0, "cb")
	bt.connect_node("up", 1, "aim")
	var last := _one_shot(bt, "hit", "Hit", "up")
	last = _one_shot(bt, "reload", "Reload", last)
	last = _one_shot(bt, "reload_p", "Reload_Pistol", last)
	last = _one_shot(bt, "throw", "Throw", last)
	last = _one_shot(bt, "melee", "Melee", last)
	for pair in [["kneel", "Kneel_Work"], ["work", "Stand_Work"]]:
		var a := AnimationNodeAnimation.new()
		a.animation = pair[1]
		bt.add_node(pair[0] + "_anim", a)
		bt.add_node(pair[0], AnimationNodeBlend2.new())
		bt.connect_node(pair[0], 0, last)
		bt.connect_node(pair[0], 1, pair[0] + "_anim")
		last = pair[0]
	bt.connect_node("output", 0, last)
	tree.tree_root = bt
	tree.active = true
	tree.set("parameters/up/blend_amount", 1.0)
	tree.set("parameters/aim/blend_amount", 1.0 if _pistol else 0.0)


func set_weapon(weapon_id: String) -> void:
	if weapon_id == _gun_id:
		return
	_gun_id = weapon_id
	if gun:
		gun.queue_free()
	gun = Assets.gun(weapon_id, _layer)
	add_child(gun)
	var data: Dictionary = Catalog.WEAPONS[weapon_id]
	_pistol = float(data.length) < 0.4
	# Gun models point -Z with +Y up and have their origin in the fist: only turned onto the bone.
	_grip = Transform3D(BONE_TO_GUN, Vector3())
	if tree:
		tree.set("parameters/aim/blend_amount", 1.0 if _pistol else 0.0)


## local_velocity: x toward the operator's right, y forward (m/s).
func update_anim(local_velocity: Vector2, crouching: bool, busy: String, alive: bool) -> void:
	if not alive or _dead or tree == null:
		return
	tree.set("parameters/loco/blend_position", local_velocity)
	tree.set("parameters/crouch/blend_position", local_velocity)
	var cb: float = tree.get("parameters/cb/blend_amount")
	tree.set("parameters/cb/blend_amount", move_toward(cb, 1.0 if crouching else 0.0, 0.12))
	# Sprinting: the gun comes down to the low ready of the sprint animation.
	var sprinting := local_velocity.y > 4.4 and not crouching
	_up = move_toward(_up, 0.0 if sprinting else 1.0, 0.1)
	tree.set("parameters/up/blend_amount", _up)
	var aim_pos := Vector2(clampf(lean, -1.0, 1.0), clampf(aim_pitch / AIM_PITCH_MAX, -1.0, 1.0))
	tree.set("parameters/aim_rifle/blend_position", aim_pos)
	tree.set("parameters/aim_pistol/blend_position", aim_pos)
	var kn: float = tree.get("parameters/kneel/blend_amount")
	tree.set("parameters/kneel/blend_amount", move_toward(kn, 1.0 if busy in KNEEL_ACTIONS else 0.0, 0.1))
	var wk: float = tree.get("parameters/work/blend_amount")
	tree.set("parameters/work/blend_amount", move_toward(wk, 1.0 if busy in WORK_ACTIONS else 0.0, 0.1))


## Gestures: "melee" (any unknown name), "throw", "hit".
func action(anim: String) -> void:
	if tree == null or _dead:
		return
	var node := "melee"
	if anim == "throw" or anim == "hit":
		node = anim
	tree.set("parameters/%s/request" % node, AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)


## Plays the reload gesture over `seconds` (the weapon's reload time).
func reload(seconds: float) -> void:
	if tree == null or _dead:
		return
	var node := "reload_p" if _pistol else "reload"
	var length: float = RELOAD_LEN["Reload_Pistol" if _pistol else "Reload"]
	tree.set("parameters/%s_speed/scale" % node, length / maxf(seconds, 0.2))
	tree.set("parameters/%s/request" % node, AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)


func cancel_reload() -> void:
	if tree == null:
		return
	for node in ["reload", "reload_p"]:
		tree.set("parameters/%s/request" % node, AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)


func flash() -> void:
	if gun and gun.has_meta("muzzle"):
		Effects.muzzle_flash(gun, gun.get_meta("muzzle"), _layer, Effects.flash_kind(_gun_id))


## fall_forward: shot from behind.
func play_death(fall_forward := false) -> void:
	if _dead:
		return
	_dead = true
	tree.active = false
	player.active = true
	player.play("Death_F" if fall_forward else "Death_B")


## Ragdoll bodies: bone -> [capsule radius, length (0: up to the child bone), mass kg]. The bones
## left out (shoulders, neck, hands, feet) ride along with their parent.
const RAGDOLL := {
	"hips": [0.13, 0.0, 12.0], "spine": [0.12, 0.0, 9.0], "chest": [0.15, 0.0, 14.0], "head": [0.1, 0.22, 5.0],
	"upper_arm_l": [0.05, 0.0, 2.5], "forearm_l": [0.045, 0.0, 1.8], "upper_arm_r": [0.05, 0.0, 2.5], "forearm_r": [0.045, 0.0, 1.8],
	"thigh_l": [0.075, 0.0, 8.0], "shin_l": [0.055, 0.0, 4.0], "thigh_r": [0.075, 0.0, 8.0], "shin_r": [0.055, 0.0, 4.0],
}
## Joint swing and twist limits (degrees) per bone; the hips are the root and have no joint.
const RAGDOLL_LIMITS := {"spine": [25.0, 15.0], "chest": [25.0, 15.0], "head": [40.0, 35.0],
	"upper_arm_l": [80.0, 40.0], "upper_arm_r": [80.0, 40.0], "forearm_l": [70.0, 10.0], "forearm_r": [70.0, 10.0],
	"thigh_l": [60.0, 15.0], "thigh_r": [60.0, 15.0], "shin_l": [65.0, 5.0], "shin_r": [65.0, 5.0]}

var _ragdoll: PhysicalBoneSimulator3D


## The body goes limp: physical bones take over from the animation, the bone nearest `at` gets
## `impulse`, all of them the body's `velocity`. False if the skeleton cannot (the death clip then plays).
func ragdoll(impulse: Vector3, at: Vector3, velocity := Vector3.ZERO) -> bool:
	if skeleton == null or _dead:
		return false
	_dead = true
	tree.active = false
	player.active = false
	_ragdoll = PhysicalBoneSimulator3D.new()
	skeleton.add_child(_ragdoll)
	var nearest: PhysicalBone3D = null
	var nearest_d := 1e9
	for bone_name: String in RAGDOLL:
		var i := skeleton.find_bone(bone_name)
		if i < 0:
			continue
		var spec: Array = RAGDOLL[bone_name]
		var length := float(spec[1])
		if length <= 0.0:
			for child in skeleton.get_bone_children(i):
				length = maxf(length, skeleton.get_bone_rest(child).origin.length())
		var pb := PhysicalBone3D.new()
		pb.name = "PB_" + bone_name
		pb.bone_name = bone_name
		pb.mass = float(spec[2])
		pb.friction = 0.8
		pb.linear_damp = 0.4
		pb.angular_damp = 2.5
		pb.collision_layer = 0
		pb.collision_mask = Assets.L_WORLD | Assets.L_BARRICADE | Assets.L_PROP
		if RAGDOLL_LIMITS.has(bone_name):
			var lim: Array = RAGDOLL_LIMITS[bone_name]
			pb.joint_type = PhysicalBone3D.JOINT_TYPE_CONE
			pb.set("joint_constraints/swing_span", float(lim[0]))
			pb.set("joint_constraints/twist_span", float(lim[1]))
			pb.set("joint_constraints/softness", 0.8)
			pb.set("joint_constraints/relaxation", 1.0)
		# Bone frame: +Y runs along the bone. The capsule covers it from head to tail.
		var shape := CapsuleShape3D.new()
		shape.radius = float(spec[0])
		shape.height = maxf(length, shape.radius * 2.0 + 0.01)
		var cs := CollisionShape3D.new()
		cs.shape = shape
		cs.position = Vector3(0, length * 0.5, 0)
		pb.add_child(cs)
		_ragdoll.add_child(pb)
		var d := (skeleton.global_transform * skeleton.get_bone_global_pose(i)).origin.distance_to(at)
		if d < nearest_d:
			nearest_d = d
			nearest = pb
	if _ragdoll.get_child_count() == 0:
		_ragdoll.queue_free()
		_ragdoll = null
		_dead = false
		return false
	_ragdoll.physical_bones_start_simulation()
	for pb in _ragdoll.get_children():
		(pb as PhysicalBone3D).linear_velocity = velocity
	if nearest and impulse.length() > 0.0:
		nearest.apply_central_impulse(impulse)
		# Part of the push carries the whole body (a person hit hard is knocked, not just one limb).
		for pb in _ragdoll.get_children():
			(pb as PhysicalBone3D).apply_central_impulse(impulse * 0.12 * (pb as PhysicalBone3D).mass / 10.0)
	# The gun drops from the hand.
	if gun:
		var t := gun.global_transform
		gun.queue_free()
		gun = null
		_drop_gun(t, velocity + impulse * 0.05)
	return true


func _drop_gun(xform: Transform3D, vel: Vector3) -> void:
	if _gun_id == "":
		return
	var body := RigidBody3D.new()
	body.collision_layer = 0
	body.collision_mask = Assets.L_WORLD | Assets.L_BARRICADE
	body.mass = 3.0
	var model := Assets.gun(_gun_id, _layer)
	body.add_child(model)
	var box := Assets.aabb_of(model)
	var cs := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = box.size.max(Vector3.ONE * 0.04)
	cs.shape = shape
	cs.position = box.get_center()
	body.add_child(cs)
	add_child(body)
	body.top_level = true
	body.global_transform = xform
	body.linear_velocity = vel
	body.angular_velocity = Vector3(randf_range(-4, 4), randf_range(-4, 4), randf_range(-4, 4))


func _process(_delta: float) -> void:
	if skeleton == null or gun == null:
		return
	var bone := skeleton.global_transform * skeleton.get_bone_global_pose(_weapon_idx)
	bone.basis = bone.basis.orthonormalized()
	gun.global_transform = bone * _grip
