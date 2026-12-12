class_name Door
extends AnimatableBody3D
## A hinged wooden door in a doorway. Operators open and close it (bots open the ones in their way),
## bullets go through it, kicks and explosions break it. Its origin is on the hinge: closed, the leaf
## runs along +X in the plane of the wall.

const OPEN_ANGLE := 1.66  # radians, about 95 degrees: the leaf stands off the wall
const SWING_TIME := 0.45
const THICKNESS := 0.045

var slot: Dictionary
var is_open := false
var health := 100.0
var width := 0.9
var height := 2.0
## +1: opens toward +Z of the slot (the room in front), -1 toward the back.
var swing := 1.0

var _closed_basis: Basis
var _angle := 0.0
var _tween: Tween
var _check := 0.0


func setup(p_slot: Dictionary, p_swing: float, start_open: bool) -> void:
	slot = p_slot
	swing = p_swing
	width = float(slot.w) - 0.04
	height = float(slot.h) - 0.02
	name = "Porte"
	add_to_group("doors")
	collision_layer = Assets.L_BARRICADE
	collision_mask = 0
	sync_to_physics = true
	var xf: Transform3D = slot.xf
	_closed_basis = xf.basis
	transform = Transform3D(xf.basis, xf.origin + xf.basis.x * 0.02)
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(width, height, THICKNESS)
	cs.shape = box
	cs.position = Vector3(width * 0.5, height * 0.5, 0)
	add_child(cs)
	var leaf := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = box.size
	leaf.mesh = bm
	leaf.material_override = Assets.flat(Color(0.9, 0.88, 0.83), 0.5)
	leaf.position = cs.position
	add_child(leaf)
	# Two recessed panels on each face, and a handle on both sides.
	var panel_mat := Assets.flat(Color(0.84, 0.82, 0.77), 0.55)
	for y in [height * 0.28, height * 0.7]:
		for z in [-1.0, 1.0]:
			var p := MeshInstance3D.new()
			var pm := BoxMesh.new()
			pm.size = Vector3(width * 0.66, height * 0.32, 0.006)
			p.mesh = pm
			p.material_override = panel_mat
			p.position = Vector3(width * 0.5, y, z * (THICKNESS * 0.5 + 0.002))
			add_child(p)
	var metal := Assets.flat(Color(0.72, 0.7, 0.66), 0.3, 0.9)
	for z in [-1.0, 1.0]:
		var h := MeshInstance3D.new()
		var hm := BoxMesh.new()
		hm.size = Vector3(0.13, 0.022, 0.022)
		h.mesh = hm
		h.material_override = metal
		h.position = Vector3(width - 0.12, 1.0, z * (THICKNESS * 0.5 + 0.035))
		add_child(h)
		var rose := MeshInstance3D.new()
		var rm := BoxMesh.new()
		rm.size = Vector3(0.05, 0.05, 0.03)
		rose.mesh = rm
		rose.material_override = metal
		rose.position = Vector3(width - 0.07, 1.0, z * (THICKNESS * 0.5 + 0.012))
		add_child(rose)
	if start_open:
		_set_angle(OPEN_ANGLE)
		is_open = true


func _set_angle(a: float) -> void:
	_angle = a
	basis = _closed_basis * Basis(Vector3.UP, -a * swing)


func center() -> Vector3:
	var xf: Transform3D = slot.xf
	return xf.origin + xf.basis * Vector3(float(slot.w) * 0.5, 1.0, 0.0)


func toggle(_by: Vector3) -> void:
	set_open(not is_open)


func set_open(open: bool, instantly := false) -> void:
	if open == is_open:
		return
	is_open = open
	if _tween:
		_tween.kill()
	var target := OPEN_ANGLE if open else 0.0
	if instantly:
		_set_angle(target)
		return
	_tween = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_tween.tween_method(_set_angle, _angle, target, SWING_TIME * absf(target - _angle) / OPEN_ANGLE)
	Assets.play3d("door_open" if open else "door_close", center(), -2.0, 26.0)
	var game: Node = _game()
	if game:
		game.make_noise(center(), 10.0, null)


## Bots walking up to a closed door open it.
func _physics_process(delta: float) -> void:
	_check -= delta
	if _check > 0.0 or is_open:
		return
	_check = 0.2
	var game: Node = _game()
	if game == null:
		return
	var c := center()
	for b in game.combatants:
		if b is Bot and (b as Bot).alive:
			var p := (b as Bot).global_position
			if Vector2(p.x - c.x, p.z - c.z).length() < 1.25 and absf(p.y + 1.0 - c.y) < 1.2:
				set_open(true)
				return


func _game() -> Node:
	var n: Node = get_parent()
	while n != null and not ("combatants" in n):
		n = n.get_parent()
	return n


## Bullets wear it down (Combatant.shoot_ray), each a few points.
func damage(amount: float) -> void:
	health -= amount
	if health <= 0.0:
		break_apart()


## A kick: bursts a closed door open, splinters it after a few.
func kick(_by: Node) -> void:
	health -= 34.0
	if health <= 0.0:
		break_apart()
		return
	Assets.play3d("wood_break", center(), -6.0, 30.0)
	set_open(true)


func break_apart() -> void:
	if is_queued_for_deletion():
		return
	var c := center()
	Effects.burst(c, -global_transform.basis.z, Color(0.85, 0.82, 0.76), 14, 0.06, false, "wood")
	Effects.dust(c, 1.0, 3)
	Assets.play3d("wood_break", c, 2.0, 40.0)
	if slot.get("door") == self:
		slot.door = null
	queue_free()
