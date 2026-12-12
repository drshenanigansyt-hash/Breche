class_name Door
extends AnimatableBody3D
## A hinged wooden door in a doorway. Operators open and close it (bots open the ones in their way),
## bullets go through it, kicks and explosions break it. Its origin is on the hinge: closed, the leaf
## runs along +X in the plane of the wall.

const OPEN_ANGLE := 1.66  # radians, about 95 degrees: the leaf stands off the wall
const SWING_TIME := 0.45
const THICKNESS := 0.045
## Size of door.glb before it is fitted to a doorway.
const MODEL_W := 0.9
const MODEL_H := 2.0
const MODEL_T := 0.034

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
	_build_model()
	if start_open:
		_set_angle(OPEN_ANGLE)
		is_open = true


## door.glb (0.9 x 2.0 m, origin on the hinge at the bottom, leaf along +X): the leaf and its panels
## stretch to the doorway, the handles keep their size and stay at the same distance from the edge.
func _build_model() -> void:
	var model := Assets.model("door")
	var leaf := Node3D.new()
	leaf.name = "Vantail"
	leaf.scale = Vector3(width / MODEL_W, height / MODEL_H, THICKNESS / MODEL_T)
	add_child(leaf)
	for c in model.get_children():
		var part := c as Node3D
		if part == null:
			continue
		part.owner = null
		model.remove_child(part)
		if part.name.begins_with("Vantail") or part.name.begins_with("Panneau"):
			leaf.add_child(part)
		else:
			part.position.x += width - MODEL_W
			# Move the entire assembly with its face, keeping the joints together.
			part.position.z += signf(part.position.z) * (THICKNESS - MODEL_T) * 0.5
			add_child(part)
	model.free()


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
