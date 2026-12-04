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


func _init(weapon_id: String) -> void:
	id = weapon_id
	data = Catalog.WEAPONS[weapon_id]
	ammo = data.mag
	reserve = data.reserve


func tick(delta: float) -> void:
	cooldown = maxf(cooldown - delta, 0.0)
	bloom = maxf(bloom - delta * 6.0, 0.0)
	if reload_left > 0.0:
		reload_left -= delta
		if reload_left <= 0.0:
			var need: int = int(data.mag) - ammo
			var take := mini(need, reserve)
			ammo += take
			reserve -= take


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
