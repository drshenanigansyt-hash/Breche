class_name Weapon
extends RefCounted
## Ammunition and timing of one gun carried by an operator.

var id: String
var data: Dictionary
var ammo: int
var reserve: int
var cooldown := 0.0
var reload_left := 0.0
var bloom := 0.0  # extra spread from sustained fire, degrees
var shot_index := 0  # shots in the current burst (recoil pattern), back to 0 after a pause
var since_shot := 10.0


func _init(weapon_id: String) -> void:
	id = weapon_id
	data = Catalog.WEAPONS[weapon_id]
	ammo = data.mag
	reserve = data.reserve


func tick(delta: float) -> void:
	cooldown = maxf(cooldown - delta, 0.0)
	since_shot += delta
	if since_shot > 0.32:
		shot_index = 0
	bloom = maxf(bloom - delta * 6.0, 0.0)
	if reload_left > 0.0:
		reload_left -= delta
		if reload_left <= 0.0:
			var need: int = int(data.mag) - ammo
			var take := mini(need, reserve)
			ammo += take
			reserve -= take


## The kick of the next shot in degrees: x sideways (+ right), y up. Follows the gun's drift pattern,
## with the first shots climbing hardest, plus a little noise.
func next_recoil() -> Vector2:
	var i := shot_index
	shot_index += 1
	since_shot = 0.0
	var climb := 1.15 if i < 3 else (1.0 if i < 10 else 0.85)
	var drift: Array = data.get("drift", [0.0])
	var bias := float(drift[mini(floori(i / 8.0), drift.size() - 1)])
	var h := float(data.recoil_h) * (bias + randf_range(-0.35, 0.35))
	return Vector2(h, float(data.recoil) * climb * randf_range(0.92, 1.08))


func can_fire() -> bool:
	return ammo > 0 and cooldown <= 0.0 and reload_left <= 0.0


func can_reload() -> bool:
	return reload_left <= 0.0 and ammo < int(data.mag) and reserve > 0


func start_reload() -> bool:
	if not can_reload():
		return false
	reload_left = float(data.reload)
	return true


func cancel_reload() -> void:
	reload_left = 0.0


func reloading() -> bool:
	return reload_left > 0.0
